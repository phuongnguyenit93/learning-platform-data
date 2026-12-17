# Phân biệt hủy subscription với hủy tác vụ hoặc giao dịch ở máy chủ

## 1. Vấn đề cốt lõi: ngừng nhận kết quả không đồng nghĩa công việc đã dừng

Trong Angular, một luồng RxJS có thể tạo HTTP request khi người dùng tìm kiếm, mở chi tiết sản phẩm, lưu biểu mẫu hoặc gửi đơn hàng. Khi đầu vào thay đổi, ta thường dùng `switchMap()` để hủy đăng ký (*unsubscribe*) yêu cầu trước và chỉ theo dõi kết quả mới nhất.

Điều đó giải quyết một vấn đề quan trọng ở **phía client**: một response cũ không còn được đẩy qua chuỗi Observable đang theo dõi. Nhưng một yêu cầu HTTP có thể đã đến máy chủ. Máy chủ có thể đang xử lý, đã ghi vào cơ sở dữ liệu hoặc đã gọi một hệ thống thanh toán trước khi client hủy đăng ký.

Hãy xét hai hành vi:

- **Tìm kiếm:** người dùng đổi từ khóa từ “bàn phím” sang “chuột”. Kết quả cũ không còn cần thiết; hủy theo dõi request tìm kiếm cũ thường hợp lý.
- **Đặt hàng:** người dùng nhấn “Đặt hàng”, sau đó đóng trang hoặc mạng bị mất. Không nhận được response **không chứng minh** rằng đơn hàng chưa được tạo. Gửi lại yêu cầu mới có thể tạo đơn hàng trùng.

Trong chương **Luồng bậc cao** của module **ANGULAR_REACTIVE_PROGRAMMING**, ta cần phân biệt ba lớp trách nhiệm:

1. **Subscription RxJS:** consumer có tiếp tục nhận `next/error/complete` hay không?
2. **Vận chuyển HTTP:** request hoặc việc chờ response ở trình duyệt có bị hủy không?
3. **Tác vụ/giao dịch nghiệp vụ tại máy chủ:** công việc đã bắt đầu, đã cam kết (*commit*) hay đã được hủy một cách có xác nhận chưa?

Một hành động ở lớp trước **không tự động chứng minh** kết quả của lớp sau. Bài học kết hợp RxJS, Angular Signals và góc nhìn reducer/NgRx để xây dựng giao diện có trạng thái rõ ràng khi kết quả tác vụ chưa xác định.

Sau bài học, bạn có thể:

1. Giải thích chính xác `unsubscribe()`, `switchMap`, `takeUntil` và `finalize` có tác dụng gì trong RxJS.
2. Chọn `switchMap`, `concatMap`, `mergeMap` hoặc `exhaustMap` theo bản chất **đọc dữ liệu** hay **tạo tác dụng phụ**.
3. Biểu diễn trạng thái “đã gửi nhưng chưa biết máy chủ xử lý tới đâu”, không nhầm với “đã hủy thành công”.
4. Thiết kế hợp đồng API gồm định danh thao tác, khóa chống thực hiện trùng và endpoint kiểm tra trạng thái khi cần.
5. Viết code Angular ngăn click trùng ở client nhưng không dựa vào đó như cơ chế đảm bảo giao dịch duy nhất.
6. Kiểm thử việc hủy subscription và kiểm thử riêng kết quả nghiệp vụ trên máy chủ.

## 2. `unsubscribe()` hủy điều gì trong một Observable?

Một Observable mô tả cách dữ liệu được phát tới subscriber. Lời gọi `subscribe()` tạo ra một `Subscription`; `unsubscribe()` đóng subscription đó và thực thi phần dọn dẹp (*teardown*) do nguồn và các toán tử đăng ký.

```ts
import { Observable } from 'rxjs';

const events$ = new Observable<number>(subscriber => {
  const timer = setInterval(() => subscriber.next(Date.now()), 1_000);

  return () => {
    clearInterval(timer);
    console.log('Đã dọn timer của nguồn');
  };
});

const subscription = events$.subscribe({
  next: value => console.log(value),
  complete: () => console.log('Nguồn hoàn thành'),
});

subscription.unsubscribe();
// Timer dừng; callback complete không tự chạy chỉ vì unsubscribe.
```

Trong ví dụ này, nguồn **sở hữu timer**, nên teardown có thể dừng timer thật. Với một nguồn khác, teardown có thể gỡ DOM event listener, đóng WebSocket hoặc hủy theo dõi yêu cầu HTTP. Hiệu quả cụ thể phụ thuộc vào **mã nguồn của Observable và API bên ngoài mà nó sở hữu**.

Phân biệt các cách kết thúc:

| Sự kiện | Ý nghĩa trong RxJS | Điều được bảo đảm |
| --- | --- | --- |
| `subscriber.complete()` | Producer báo luồng kết thúc thành công. | Các observer còn hoạt động nhận `complete`, subscription được dọn. |
| `subscriber.error(err)` | Producer báo luồng kết thúc do lỗi. | Các observer còn hoạt động nhận `error`, subscription được dọn. |
| `subscription.unsubscribe()` | Consumer không tiếp tục nhận dữ liệu từ luồng. | Subscription đóng và chạy teardown; **không** phát `complete` cho observer. |
| `switchMap` chuyển sang inner mới | Ngừng theo dõi inner cũ. | Inner cũ bị unsubscribe; dữ liệu của nó không tiếp tục đi tới subscriber hiện tại. |

**Không suy ra “unsubscribe = rollback”.** Chỉ khi nguồn thực sự điều khiển được công việc cần hủy và có hợp đồng đảm bảo việc hủy, mới có thể kết luận mức độ dừng của công việc ấy.

### `finalize()` không phải thông báo giao dịch thành công

Toán tử `finalize(callback)` chạy khi subscription kết thúc vì `complete`, `error` **hoặc** `unsubscribe`:

```ts
import { finalize } from 'rxjs';

const subscription = someRequest$.pipe(
  finalize(() => {
    console.log('Observable đã ngừng được theo dõi');
  }),
).subscribe({
  next: result => console.log('Nhận response:', result),
  error: err => console.error('Request báo lỗi:', err),
});

// Ở một thời điểm khác:
subscription.unsubscribe();
```

Không được viết `finalize(() => markOrderCanceled())` hoặc `finalize(() => markOrderSucceeded())` khi hai trạng thái đó chỉ có thể do **máy chủ xác nhận**. `finalize` phù hợp để dọn tài nguyên, tắt chỉ báo hoạt động ở tầng client khi đúng nghiệp vụ, hoặc ghi nhận **vòng đời subscription**. Nó không mang thông tin request đã commit hay rollback.

## 3. Hai đường thời gian khác nhau: phía client và phía server

Giả sử client gửi `POST /api/orders` để tạo đơn hàng:

```text
Thời gian      Client / RxJS                         Server / CSDL

t0            subscribe() -> gửi POST   ---------> nhận request
t1            đang chờ response                   -> bắt đầu xử lý
t2            unsubscribe()                        -> đang ghi đơn hàng
              request bị abort/đóng
t3            không còn nhận response              -> COMMIT thành công
t4            UI không biết kết quả                 -> response có thể không tới client
```

Ở `t2`, trình duyệt có thể cố ngắt trao đổi mạng; ở `t3`, server vẫn có thể hoàn tất thao tác đã nhận. Kết quả quan sát từ client là **không nhận được response**, chứ không phải bằng chứng server chưa làm gì.

Những khả năng thực tế sau khi mất kết nối:

| Trạng thái thực tế trên server | Điều client có thể quan sát | Kết luận an toàn |
| --- | --- | --- |
| Request chưa từng đến server | Timeout hoặc lỗi kết nối | Có thể chưa thực hiện, nhưng cần bằng chứng từ hợp đồng API. |
| Server đã nhận nhưng đang xử lý | Client ngắt kết nối hoặc timeout | Kết quả **chưa xác định**. |
| Server đã commit đơn hàng | Response bị mất hoặc client unsubscribe | Kết quả **chưa xác định ở client**, dù server đã thành công. |
| Server từ chối trước khi có tác dụng phụ và trả response xác nhận | Client nhận mã/lỗi được API định nghĩa rõ | Có thể xác định thất bại theo hợp đồng API. |
| Server xác nhận thao tác đã hủy và không thể commit về sau | Client nhận trạng thái hủy cuối cùng đáng tin cậy | Khi ấy mới có cơ sở kết luận đã hủy. |

**Một lỗi mạng không phải luôn là lỗi nghiệp vụ.** Nếu client nhận `HttpErrorResponse` do timeout hoặc mất mạng khi đang gửi lệnh ghi, nó không thể tự suy ra giao dịch đã thất bại. Việc có thể phân loại lỗi 4xx/5xx thành “chắc chắn chưa ghi” phụ thuộc vào **hợp đồng xử lý lỗi cụ thể** của máy chủ, không chỉ dựa trên mã HTTP.

### “Hủy HTTP” trong Angular có giới hạn nào?

`HttpClient` trả Observable. Khi subscription bị hủy, Angular thường hủy yêu cầu HTTP đang thực hiện ở phía client thông qua cơ chế backend truyền tải tương ứng (chẳng hạn XHR hoặc Fetch). Điều này giúp giảm việc chờ response và hạn chế kết quả cũ đi vào giao diện.

Tuy nhiên, **abort ở client không phải lệnh giao dịch phân tán**. Nếu server đã nhận lệnh, việc ngắt đường truyền không đảm bảo server ngừng CPU, ngừng gọi service khác hoặc rollback giao dịch trong cơ sở dữ liệu. Tương tự, `AbortController.abort()` ở Fetch chỉ điều khiển việc hủy theo hợp đồng API client; nó không mặc nhiên hoàn tác một tác dụng phụ đã xảy ra trên server.

## 4. Luồng bậc cao: chọn toán tử theo ý nghĩa của tác vụ

Một *higher-order Observable* là Observable phát ra các Observable khác. Ví dụ từ khóa tìm kiếm phát ra một HTTP Observable cho mỗi từ khóa:

```text
// Mô hình tư duy:
query$ -> Observable<Observable<Product[]>>
```

Các toán tử như `switchMap`, `concatMap`, `mergeMap` và `exhaustMap` vừa ánh xạ sự kiện thành inner Observable, vừa quy định cách đăng ký các inner đó.

| Toán tử | Khi outer phát trong lúc inner trước đang hoạt động | Ví dụ phù hợp | Điều **không** được đảm bảo |
| --- | --- | --- | --- |
| `switchMap` | Unsubscribe inner trước, chuyển sang inner mới. | Tìm kiếm, xem chi tiết mục đang chọn. | Không rollback thao tác ghi đã đến server. |
| `concatMap` | Xếp hàng inner mới, xử lý lần lượt. | Chuỗi thao tác mà thứ tự xử lý ở client quan trọng. | Không tự đảm bảo server có đúng một lần thực hiện hoặc commit theo thứ tự khi có retry từ bên ngoài. |
| `mergeMap` | Cho nhiều inner chạy đồng thời (có thể giới hạn concurrency). | Tải tài nguyên độc lập, nhiều công việc đều phải nhận kết quả. | Không bảo đảm thứ tự hoàn thành; không tự tránh gửi trùng. |
| `exhaustMap` | Bỏ qua outer mới khi inner hiện tại chưa kết thúc. | Chống nhấn nút submit liên tục trong khi request đầu còn chạy. | Không ngăn retry sau khi inner đã kết thúc; không thay thế khóa chống trùng ở server. |

Không có một toán tử “đúng cho mọi HTTP”. Ví dụ, với truy vấn đọc chỉ cần kết quả mới nhất, `switchMap` là lựa chọn thường thấy. Nhưng nếu thay tìm kiếm bằng `POST /api/orders`, việc hủy theo dõi request trước có thể làm client mất bằng chứng về giao dịch vừa gửi.

### `switchMap` bỏ kết quả cũ, không tua ngược thời gian

```mermaid
sequenceDiagram
    participant UI as Angular UI
    participant R as switchMap / HttpClient
    participant S as Máy chủ
    UI->>R: query = A
    R->>S: GET A
    UI->>R: query = B
    Note over R: Unsubscribe GET A
    R->>S: GET B
    S-->>R: Kết quả B
    R-->>UI: Hiển thị B
    Note over S: GET A có thể đã được xử lý
    Note over R: Kết quả A không được phát tới UI hiện hành
```

Với yêu cầu **đọc**, việc bỏ kết quả của A là điều cần thiết để giữ giao diện nhất quán với truy vấn B. Với yêu cầu **ghi**, dù UI không nhận response của A, hành động A vẫn có thể tạo thay đổi. Do đó cần thiết kế phần nghiệp vụ phía máy chủ phù hợp.

## 5. Ví dụ Angular: tìm kiếm dùng `switchMap` an toàn theo ngữ nghĩa

Trường hợp này người dùng nhập từ khóa, API trả danh sách sản phẩm. Kết quả từ khóa mới thay thế nhu cầu xem kết quả từ khóa cũ. Giả định ứng dụng đã cấu hình `provideHttpClient()` và endpoint minh họa `GET /api/products?q=...` trả về `Product[]`.

```ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

interface Product {
  readonly id: string;
  readonly name: string;
}

type SearchState =
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; items: readonly Product[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="search">Tìm sản phẩm</label>
    <input
      id="search"
      type="search"
      [value]="query()"
      (input)="changeQuery($event)"
    />

    @if (state(); as current) {
      @switch (current.kind) {
        @case ('loading') {
          <p role="status">Đang tìm "{{ current.query }}"...</p>
        }
        @case ('error') {
          <p role="alert">{{ current.message }}</p>
        }
        @case ('ready') {
          <p>{{ current.items.length }} sản phẩm cho "{{ current.query }}"</p>
          <ul>
            @for (item of current.items; track item.id) {
              <li>{{ item.name }}</li>
            } @empty {
              <li>Không có sản phẩm phù hợp.</li>
            }
          </ul>
        }
      }
    }
  `,
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);
  readonly query = signal('');

  readonly state = toSignal(
    toObservable(this.query).pipe(
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(query =>
        timer(300).pipe(
          switchMap(() =>
            this.http.get<readonly Product[]>('/api/products', {
              params: { q: query },
            }),
          ),
          map((items): SearchState => ({
            kind: 'ready',
            query,
            items,
          })),
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              query,
              message: 'Không thể tải kết quả. Hãy thử lại.',
            }),
          ),
          startWith({ kind: 'loading', query } as SearchState),
        ),
      ),
    ),
    { initialValue: { kind: 'loading', query: '' } as SearchState },
  );

  changeQuery(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
```

Điểm then chốt:

1. `query` là Signal chứa giá trị hiện hành. `toObservable()` đưa các thay đổi ổn định của nó vào chuỗi RxJS.
2. `switchMap(query => ...)` ở **ngoài** thời gian chờ bảo đảm emission mới hủy ngay subscription của truy vấn cũ, kể cả khi đang chờ 300 ms hoặc đang đợi HTTP.
3. `startWith({ kind: 'loading', query })` phát trạng thái tải cho từng truy vấn, `catchError` tạo trạng thái lỗi mà không làm hỏng luồng nhập liệu tiếp theo.
4. `toSignal()` quản lý subscription theo vòng đời injection context của component; khi component bị hủy, subscription nguồn và inner đang hoạt động được dọn.
5. `ready` với `items = []` nghĩa là máy chủ trả thành công nhưng không có kết quả. Điều này khác `error` hoặc `loading`.

Việc hủy một lần `GET` cũ nhằm **không dùng response cũ để cập nhật UI**. Nó không phải một tuyên bố về việc máy chủ đã dừng mọi phần xử lý của GET. Vì endpoint được thiết kế để **đọc**, sự khác biệt đó thường ít rủi ro nghiệp vụ hơn so với các thao tác ghi.

### Độ trễ mạng không quyết định giá trị nào được hiển thị

```text
t0       query = "bàn"  -> nhánh A bắt đầu, UI loading A
t1       HTTP A đang đợi response
t2       query = "chuột" -> unsubscribe A, nhánh B bắt đầu
t3       HTTP B trả về "chuột" -> UI ready B
t4       HTTP A có thể vẫn hoàn tất ở server
         nhưng không có emission A đến subscriber UI hiện hành
```

Đây là **tính đúng đắn của luồng quan sát**. Nó chưa nói gì về việc một transaction ở máy chủ được commit hay rollback.

## 6. Vì sao `switchMap` có thể nguy hiểm với thao tác tạo đơn hàng?

Hãy giả sử một component phát lệnh tạo đơn hàng khi người dùng nhấn nút:

```ts
// CÁCH LÀM KHÔNG PHÙ HỢP cho nghiệp vụ tạo đơn hàng.
const createOrderResult$ = submitClick$.pipe(
  switchMap(() =>
    http.post('/api/orders', {
      productId: 'P01',
      quantity: 1,
    }),
  ),
);
```

Nếu người dùng nhấn lần thứ hai trước khi request đầu trả về, `switchMap` hủy subscription của lần đầu rồi gửi request lần hai. Điều đó **không xác nhận** lệnh thứ nhất đã bị hủy ở máy chủ:

```text
Nhấn A           POST A gửi đi   ---> máy chủ bắt đầu ghi đơn hàng A
Nhấn B           unsubscribe A   ---> server vẫn có thể COMMIT A
                 POST B gửi đi   ---> server có thể COMMIT B
Giao diện        chỉ thấy kết quả B
Thực tế          có thể tồn tại hai đơn hàng nếu API không chống trùng
```

Đổi thành `exhaustMap` có thể bỏ click B trong khi A đang chạy. Tuy vậy, sau khi A kết thúc do lỗi kết nối, timeout hoặc unsubscribe, người dùng có thể click lại; nếu request đầu đã commit, lần sau vẫn có nguy cơ tạo thêm đơn hàng. Vì thế **điều phối ở client và tính duy nhất ở server là hai biện pháp bổ sung nhau**.

### Phân biệt hành động theo nghiệp vụ

| Nhu cầu | Luồng RxJS phía client | Hợp đồng máy chủ cần cân nhắc |
| --- | --- | --- |
| Tìm kiếm thay thế từ khóa | `switchMap` | API đọc, cho phép bỏ kết quả cũ. |
| Lấy chi tiết mục đang chọn | `switchMap` | Không gắn dữ liệu của ID cũ vào ID mới. |
| Ghi log mỗi sự kiện độc lập | `mergeMap` có giới hạn đồng thời hoặc hàng đợi phù hợp | Chấp nhận/giải quyết trùng, thất bại, thứ tự và backpressure theo nghiệp vụ. |
| Lưu thay đổi cần đúng thứ tự | `concatMap` | Version/ETag, kiểm soát cạnh tranh, idempotency và xử lý mất kết nối. |
| Nhấn “Đặt hàng” khi đã có request đang chạy | `exhaustMap` hoặc khóa nút gửi trong trạng thái pending | Khóa idempotency và trạng thái thao tác để tránh giao dịch trùng. |
| Hủy một đơn hàng đã gửi | Một lệnh hủy nghiệp vụ riêng, có phản hồi/trạng thái | Máy chủ quyết định có thể hủy hay đã commit; không chỉ dùng HTTP abort. |

`concatMap` chỉ xếp thứ tự việc **đăng ký** những inner Observable trong một pipeline. Nó không tự đảm bảo một hệ thống phân tán thực hiện đúng một lần, và không bảo vệ khỏi request được gửi từ thiết bị khác hoặc một lần retry sau khi client mất trạng thái.

## 7. Trạng thái của thao tác ghi phải có “kết quả chưa xác định”

Với tìm kiếm, sau lỗi có thể hiện “Không tải được dữ liệu” và thử lại. Với thao tác tạo đơn hàng, trạng thái “lỗi mạng” không nhất thiết bằng “đơn hàng chưa tạo”.

Một mô hình trạng thái hữu ích:

```ts
type CreateOrderState =
  | { kind: 'idle' }
  | { kind: 'pending'; operationId: string }
  | { kind: 'unknown'; operationId: string }
  | { kind: 'confirmed'; operationId: string; orderId: string }
  | { kind: 'rejected'; operationId: string; reason: string };
```

| Trạng thái | Ý nghĩa đối với người dùng | Có nên cho gửi lại với khóa mới ngay không? |
| --- | --- | --- |
| `idle` | Chưa gửi ý định tạo đơn hàng. | Có thể bắt đầu một ý định mới. |
| `pending` | Client đã gửi yêu cầu, đang đợi kết quả. | Không; tránh click trùng trong khi chờ. |
| `unknown` | Không nhận được xác nhận đáng tin cậy; server có thể đã xử lý. | Không; trước hết kiểm tra trạng thái thao tác hoặc retry theo hợp đồng với **cùng khóa**. |
| `confirmed` | Máy chủ xác nhận đã tạo đơn hàng. | Không gửi lại cùng ý định; chuyển tới kết quả đơn hàng. |
| `rejected` | Máy chủ xác nhận yêu cầu không được áp dụng theo hợp đồng. | Có thể sửa dữ liệu và tạo ý định mới nếu nghiệp vụ cho phép. |

Một sơ đồ chuyển trạng thái:

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Pending: Gửi yêu cầu với operationId
    Pending --> Confirmed: Server xác nhận thành công
    Pending --> Rejected: Server xác nhận không thực hiện
    Pending --> Unknown: Mất response / timeout / client abort
    Unknown --> Unknown: Server báo đang xử lý / kiểm tra thất bại
    Unknown --> Confirmed: Tra cứu thấy đã commit
    Unknown --> Rejected: Tra cứu thấy thất bại cuối cùng
```

**“Unknown” không phải “failed”.** Đôi khi giao diện cần thông báo “Đã gửi yêu cầu, đang kiểm tra kết quả; không gửi lại lúc này” thay vì “Tạo đơn hàng thất bại”. Việc phân biệt này ngăn người dùng vô tình thao tác lần nữa vì phản hồi bị mất.

## 8. Hợp đồng API giúp xác định kết quả sau khi mất response

RxJS không thể thay thế tính nhất quán nghiệp vụ phía server. Nếu cần an toàn khi retry lệnh tạo đơn hàng, hãy thống nhất một hợp đồng giả định như sau:

| Endpoint / cơ chế | Vai trò |
| --- | --- |
| `POST /api/orders` kèm `Idempotency-Key` | Tạo hoặc trả lại kết quả của **cùng một ý định**; server lưu ánh xạ khóa tới thao tác/kết quả. |
| `GET /api/operations/{operationId}` | Tra cứu trạng thái máy chủ của ý định đã gửi sau timeout hoặc mất response. |
| `POST /api/operations/{operationId}/cancel` (nếu có) | **Yêu cầu** server hủy công việc; phản hồi có thể là đang xử lý, đã hủy, đã hoàn tất hoặc không thể hủy. |
| Trạng thái cuối `succeeded / failed / canceled` | Chỉ có giá trị nếu server bảo đảm trạng thái cuối và quy tắc chuyển trạng thái phù hợp. |

Đây là **thiết kế API minh họa**, không phải chức năng mà Angular hoặc RxJS tự cung cấp. Muốn khóa idempotency có hiệu lực, server phải thực sự triển khai: xác định phạm vi duy nhất của khóa (ví dụ theo tài khoản), ràng buộc khóa với **cùng payload**, lưu trạng thái một cách nhất quán và quy định thời hạn còn hiệu lực. Nếu nhận cùng khóa nhưng payload khác, server phải có quy tắc từ chối/xử lý rõ ràng.

Định danh `operationId` có thể do client tạo hoặc server cấp, miễn là client **có cách giữ và tra cứu cùng một ý định** khi phản hồi ban đầu bị mất. Trong ví dụ tiếp theo, client dùng mã UUID làm khóa; API giả định chấp nhận giá trị ấy làm `operationId`. Nếu API thực tế dùng hai mã riêng, phải thiết kế ánh xạ giữa chúng.

### Retry đúng nghĩa giữ nguyên định danh ý định

```text
Ý định A: tạo 1 đơn hàng với payload P
  |
  +--> POST(P, Idempotency-Key = K) --> response bị mất
  |
  +--> GET /operations/K          --> succeeded, orderId = O

Nếu API cho phép retry cùng thao tác:
  +--> POST(P, Idempotency-Key = K) --> trả cùng kết quả cho A

Sai nếu tự xem là ý định mới:
  +--> POST(P, Idempotency-Key = K2) --> có thể tạo đơn hàng thứ hai
```

Việc gửi lại **cùng khóa và cùng payload** chỉ an toàn khi server có cam kết idempotency phù hợp và trong phạm vi hiệu lực của khóa. Trả lời `404/not_found` từ endpoint trạng thái **chưa chắc** chứng minh request ban đầu chưa được thực thi: nó có thể đang trên đường tới server, chưa lập bản ghi theo dõi hoặc đã hết thời gian lưu. Phải theo hợp đồng API để quyết định bước tiếp theo.

### Yêu cầu hủy giao dịch cũng có kết quả bất định

Một nút “Hủy đặt hàng” có thể gửi lệnh hủy theo `operationId`. Máy chủ có thể trả:

- `canceled`: hủy đã thành công theo quy tắc nghiệp vụ, không còn commit về sau.
- `too_late` hoặc `succeeded`: thao tác đã hoàn tất, không thể hủy tại giai đoạn này.
- `cancel_requested` / `processing`: đã nhận lệnh hủy nhưng chưa xác nhận kết quả cuối.
- Lỗi mạng: client **chưa biết** lệnh hủy đã được nhận hay chưa.

Chỉ hiển thị “Đã hủy đơn hàng” khi có **xác nhận cuối có ý nghĩa**. Đừng gọi `unsubscribe()` rồi cập nhật UI thành `canceled` một cách tự suy diễn.

## 9. Ví dụ Angular: chống click trùng và kiểm tra kết quả giao dịch

Ví dụ sau có hai phần:

1. Service giao tiếp với các endpoint minh họa theo hợp đồng trên.
2. Component dùng `exhaustMap` để tránh đồng thời gửi nhiều request từ các lần click liên tiếp, và giữ trạng thái `unknown` khi mất khả năng xác nhận.

### Service giao tiếp với máy chủ

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export interface OrderInput {
  readonly productId: string;
  readonly quantity: number;
}

export interface OrderReceipt {
  readonly orderId: string;
  readonly operationId: string;
}

export type OperationStatus =
  | { kind: 'processing' }
  | { kind: 'succeeded'; receipt: OrderReceipt }
  | { kind: 'failed'; reason: string };

@Injectable({ providedIn: 'root' })
export class OrderApi {
  private readonly http = inject(HttpClient);

  createOrder(
    payload: OrderInput,
    operationId: string,
  ): Observable<OrderReceipt> {
    return this.http.post<OrderReceipt>('/api/orders', payload, {
      headers: { 'Idempotency-Key': operationId },
    });
  }

  getStatus(operationId: string): Observable<OperationStatus> {
    const safeId = encodeURIComponent(operationId);
    return this.http.get<OperationStatus>('/api/operations/' + safeId);
  }
}
```

Điểm quan trọng không nằm ở tên header mà ở **hợp đồng thực thi từ phía server**. Việc client tự gửi một `Idempotency-Key` không có hiệu lực chống trùng nếu API bỏ qua header hoặc không lưu trạng thái khóa một cách đáng tin cậy.

### Component quản lý trạng thái giao dịch

Ví dụ này dùng `crypto.randomUUID()` khi người dùng tạo một ý định mới trong trình duyệt. Trong hệ thống thực, cần một cách tạo ID phù hợp với môi trường chạy và lưu giữ ID khi phải tiếp tục kiểm tra qua điều hướng/khởi động lại ứng dụng.

```ts
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  EMPTY,
  Subject,
  catchError,
  exhaustMap,
  take,
  tap,
} from 'rxjs';
import { OrderApi, OrderInput } from './order-api';

type OrderUiState =
  | { kind: 'idle' }
  | { kind: 'pending'; operationId: string }
  | { kind: 'unknown'; operationId: string }
  | { kind: 'confirmed'; operationId: string; orderId: string }
  | { kind: 'rejected'; operationId: string; reason: string };

@Component({
  selector: 'app-create-order',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button
      type="button"
      [disabled]="state().kind !== 'idle'"
      (click)="submit()"
    >
      Đặt hàng
    </button>

    @switch (state().kind) {
      @case ('idle') { <p>Chưa đặt hàng.</p> }
      @case ('pending') { <p role="status">Đang gửi đơn hàng...</p> }
      @case ('unknown') {
        <p role="status">
          Chưa xác định kết quả. Vui lòng kiểm tra trạng thái.
        </p>
        <button type="button" (click)="checkStatus()">
          Kiểm tra kết quả
        </button>
      }
      @case ('confirmed') { <p>Đơn hàng đã được tạo.</p> }
      @case ('rejected') { <p role="alert">Yêu cầu bị từ chối.</p> }
    }
  `,
})
export class CreateOrderComponent {
  private readonly api = inject(OrderApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly click$ = new Subject<void>();

  readonly state = signal<OrderUiState>({ kind: 'idle' });
  private readonly payload: OrderInput = {
    productId: 'P01',
    quantity: 1,
  };

  constructor() {
    this.click$.pipe(
      exhaustMap(() => {
        const operationId = crypto.randomUUID();
        this.state.set({ kind: 'pending', operationId });

        return this.api.createOrder(this.payload, operationId).pipe(
          tap(receipt => this.state.set({
            kind: 'confirmed',
            operationId,
            orderId: receipt.orderId,
          })),
          catchError(() => {
            // Chưa có bằng chứng server đã rollback hoặc từ chối.
            this.state.set({ kind: 'unknown', operationId });
            return EMPTY;
          }),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe();
  }

  submit(): void {
    if (this.state().kind !== 'idle') return;
    this.click$.next();
  }

  checkStatus(): void {
    const current = this.state();
    if (current.kind !== 'unknown') return;

    this.api.getStatus(current.operationId).pipe(
      take(1),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe({
      next: result => {
        switch (result.kind) {
          case 'processing':
            // Tiếp tục giữ trạng thái chưa có kết quả cuối.
            break;
          case 'succeeded':
            this.state.set({
              kind: 'confirmed',
              operationId: current.operationId,
              orderId: result.receipt.orderId,
            });
            break;
          case 'failed':
            this.state.set({
              kind: 'rejected',
              operationId: current.operationId,
              reason: result.reason,
            });
            break;
        }
      },
      error: () => {
        // Tra cứu lỗi vẫn không chứng minh đơn hàng đã bị hủy.
      },
    });
  }
}
```

**Phạm vi ví dụ:** component giả định backend có endpoint idempotent và endpoint trạng thái đúng như đã mô tả. Mọi lỗi từ `createOrder` tạm được biểu diễn bảo thủ là `unknown`; một hệ thống thực có thể phân loại “rejected” ngay nếu server trả lỗi xác nhận giao dịch không áp dụng. Ví dụ tránh tự gửi lại trong trạng thái `unknown` hoặc `confirmed`.

`exhaustMap` bỏ qua click mới khi request trong inner còn chạy; cờ `state` cũng chặn tạo ý định mới sau khi inner báo lỗi hoặc thành công. Tuy nhiên, việc hủy component bằng `takeUntilDestroyed` có thể dừng subscription client **trước khi kết quả từ server đến**. Khi cần phục hồi sau điều hướng, tải lại trang hoặc đăng nhập lại, phải lưu `operationId` và trạng thái đang chờ trong service/store hoặc một nơi lưu trữ được thiết kế phù hợp; đồng thời có quy trình tra cứu lại từ server. Bản thân state cục bộ của component không sống qua lúc component bị hủy.

Phần tra cứu trạng thái là một **yêu cầu đọc**; có thể cho phép người dùng kiểm tra lại nhiều lần với giới hạn tần suất phù hợp. Trong ứng dụng có nhiều nguồn cập nhật, cần bảo vệ khỏi response tra cứu cũ cập nhật sai một operationId mới. Ví dụ chỉ cho tạo một ý định mỗi lần tồn tại component, nên không phát sinh trường hợp chuyển operationId trong khi một lần tra cứu cũ đang chạy.

## 10. Hủy subscription, hủy bằng lệnh nghiệp vụ và timeout là ba chuyện khác nhau

### Hủy subscription khi component bị phá hủy

Angular hỗ trợ `takeUntilDestroyed()` và `toSignal()` để đóng subscription theo vòng đời component. Với tác vụ đọc, điều này thường là đủ để không cập nhật UI đã hủy. Với lệnh ghi đang chạy, cần có **quy trình khôi phục kết quả** sau khi component biến mất.

### Một lỗi thứ tự toán tử thường gặp

Với `takeUntil(cancel$)`, vị trí có thể làm khác kết quả hủy inner:

```ts
// Có thể KHÔNG hủy ngay inner đang chạy:
const notEnough$ = trigger$.pipe(
  takeUntil(cancel$),
  switchMap(value => startWork$(value)),
);

// Hủy cả chuỗi và inner hiện hành khi cancel$ phát:
const cancelCurrent$ = trigger$.pipe(
  switchMap(value => startWork$(value)),
  takeUntil(cancel$),
);
```

Trong ví dụ, `trigger$` là nguồn sự kiện, `cancel$` là tín hiệu yêu cầu dừng phía client, và `startWork$(value)` trả Observable của công việc. Ở cách đầu, `takeUntil` chỉ làm **outer hoàn thành**; `switchMap` có thể tiếp tục giữ inner hiện tại đến khi inner kết thúc. Ở cách sau, `takeUntil` nằm cuối nên unsubscribe toàn bộ subscription downstream và cả inner đang theo dõi.

Nếu inner là lệnh ghi lên máy chủ, **cả cách sau cũng chỉ hủy subscription**, không tự rollback giao dịch đã nhận. Đây là ví dụ cho thấy cần phân biệt: “đã dọn đúng inner ở client” và “server xác nhận công việc đã bị hủy”.

### Timeout

`timeout` hoặc cơ chế timeout HTTP giới hạn thời gian **chờ** của client. Khi timeout, chuỗi có thể báo lỗi và hủy upstream subscription. Điều này không chứng minh rằng request chưa đến server hoặc server đã dừng xử lý.

Nếu thao tác đang tạo đơn hàng, timeout thường dẫn đến trạng thái `unknown` cho đến khi có xác nhận. Nếu thao tác chỉ đọc danh sách, timeout có thể dẫn đến `error` và người dùng thử lại.

### Hủy nghiệp vụ

Muốn hủy công việc thực sự ở server cần một API hoặc cơ chế phía server hỗ trợ, với quy tắc rõ:

1. Gửi yêu cầu hủy bằng một định danh thao tác đã biết.
2. Server kiểm tra trạng thái hiện tại và khả năng hủy.
3. Server trả lại **kết quả được bảo đảm** hoặc một trạng thái trung gian cần theo dõi.
4. Client hiển thị `canceled` chỉ khi có xác nhận cuối và không còn đường commit sau đó theo hợp đồng.

Ngay cả khi server nhận yêu cầu hủy, nếu thao tác đã commit hoặc đã có tác dụng phụ ở hệ thống ngoài thì có thể không hoàn tác hoàn toàn. Khi cần, nghiệp vụ phải định nghĩa **thao tác bù trừ** (ví dụ yêu cầu hoàn tiền), có trạng thái và xác nhận riêng. Không nên đánh đồng bù trừ với rollback một transaction cục bộ.

## 11. Kiểm thử: tách kiểm chứng RxJS khỏi kết quả nghiệp vụ

Kiểm thử RxJS có thể chứng minh subscription được hủy và kết quả cũ không đến consumer. Nhưng để chứng minh giao dịch duy nhất hoặc rollback đã xảy ra, cần test **hợp đồng backend**, không thể chỉ dựa vào marble test.

### 11.1. Marble test: `switchMap` hủy inner A

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('switchMap và subscription', () => {
  it('không phát kết quả A sau khi đã nhận truy vấn B', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
      const queries$ = hot('-a---b------|', {
        a: 'A',
        b: 'B',
      });
      const responseA$ = cold('--------x|', { x: 'A-result' });
      const responseB$ = cold('--y|', { y: 'B-result' });

      const result$ = queries$.pipe(
        switchMap(query => query === 'A' ? responseA$ : responseB$),
      );

      expectObservable(result$).toBe('-------y----|', {
        y: 'B-result',
      });
      expectSubscriptions(responseA$.subscriptions).toBe('-^---!');
      expectSubscriptions(responseB$.subscriptions).toBe('-----^--!');
    });
  });
});
```

Giải thích theo thời gian ảo:

- A được đăng ký tại frame 1.
- B xuất hiện tại frame 5, làm inner A bị unsubscribe ở frame 5.
- A vốn sẽ phát kết quả muộn hơn nên kết quả đó không có mặt ở đầu ra.
- Inner B phát kết quả tại frame 7; subscriber nhận `B-result` và luồng hoàn thành khi outer hoàn thành.

Test này **chỉ chứng minh hành vi của RxJS**: A được unsubscribe và kết quả A bị bỏ. Nó **không** chứng minh công việc tương ứng ở server đã dừng. Nếu A là `POST` tạo đơn hàng đã đến server, có thể server vẫn commit sau frame 5.

### 11.2. Kiểm thử Angular ở phía HTTP client

Khi dùng HTTP testing backend của Angular, có thể kiểm tra request A đang chờ, phát truy vấn B và xác minh request A đã bị hủy ở tầng client. Đồng thời kiểm tra rằng template hiển thị `loading B` rồi `ready B`, không hiển thị dữ liệu A. Điều này bảo vệ chức năng tìm kiếm và vòng đời component.

Nếu test chỉ mock HTTP tại client, **không** được dùng kết quả ấy để kết luận DB server đã rollback. Mô hình mock không có database, hàng đợi công việc hay hệ thống ngoài.

### 11.3. Kiểm thử tích hợp backend cho lệnh ghi

Những ca quan trọng cần có trên môi trường test của backend:

| Ca | Cách thử | Bất biến cần xác nhận |
| --- | --- | --- |
| Retry cùng khóa | Gửi hai `POST` cùng `Idempotency-Key` và payload. | Theo hợp đồng, chỉ một ý định được áp dụng; kết quả hai lần tương thích. |
| Cùng khóa, payload khác | Gửi khóa K với payload P rồi với payload Q. | Server từ chối hoặc xử lý xung đột theo hợp đồng; không âm thầm coi thành hai ý định hợp lệ. |
| Mất response sau commit | Server commit nhưng cố tình ngắt đường trả response. | Client vào `unknown`; tra cứu theo K tìm được kết quả đã commit. |
| Client abort khi server đang chạy | Hủy HTTP phía client giữa chừng. | Không dựa vào abort để khẳng định rollback; trạng thái cuối được xác minh ở server. |
| Hai request đồng thời cùng khóa | Phát hai request K cùng lúc. | Idempotency phía server xử lý an toàn cả cạnh tranh đồng thời. |
| Hủy khi chưa commit | Gửi lệnh hủy trong giai đoạn cho phép. | Server xác nhận trạng thái `canceled` và không commit sau đó. |
| Hủy sau khi commit | Yêu cầu hủy khi giao dịch đã hoàn tất. | Server trả kết quả “quá muộn/đã hoàn tất” hoặc chuyển sang quy trình bù trừ, không báo hủy giả. |
| Mất trạng thái client rồi mở lại | Giữ khóa K và khôi phục từ service/store hoặc nguồn được thiết kế. | Không tạo khóa mới cho cùng ý định khi chưa biết kết quả. |

Các bài test tích hợp phải gắn với **hợp đồng API thật**; endpoint và tên trạng thái ở bài chỉ là ví dụ. Nếu backend không hỗ trợ idempotency và tra cứu trạng thái, cần chỉ rõ giới hạn an toàn của việc retry ở client và bổ sung thiết kế server trước khi tuyên bố “giao dịch đúng một lần”.

## 12. Các lỗi thiết kế cần tránh

### Lỗi 1: “Bấm hủy rồi gọi `unsubscribe()`, vậy là đơn hàng đã hủy”

Sai vì `unsubscribe()` chỉ chấm dứt subscription theo hợp đồng RxJS. Nếu yêu cầu đã được máy chủ nhận và commit, lệnh hủy ở client không ngăn kết quả nghiệp vụ. **Cần trạng thái hủy được máy chủ xác nhận**.

### Lỗi 2: “`finalize()` chạy nên giao dịch kết thúc thành công”

Sai vì `finalize` cũng chạy khi lỗi và khi hủy đăng ký. Chỉ cập nhật `confirmed` theo response đáng tin hoặc kết quả tra cứu trạng thái.

### Lỗi 3: “Thêm `exhaustMap` thì chắc chắn không tạo đơn hàng trùng”

`exhaustMap` chỉ loại các lần click **trong lúc inner đang hoạt động ở subscriber hiện tại**. Khi mất kết nối, mở lại trang hoặc dùng thiết bị khác, request mới vẫn có thể được gửi. Cần cơ chế idempotency phía server.

### Lỗi 4: “Timeout nghĩa là server chưa xử lý”

Timeout chỉ cho biết client đã chờ quá lâu theo giới hạn. Đối với thao tác ghi, phải xem đây là kết quả chưa chắc chắn trừ khi server có bằng chứng cuối được định nghĩa rõ.

### Lỗi 5: “Cho người dùng thử lại bằng cách tạo khóa mới”

Nếu ý định cũ đã commit nhưng response bị mất, khóa mới có thể khiến server coi đây là ý định mới và tạo tác dụng phụ trùng. Cần lưu khóa của ý định cũ, tra cứu trạng thái hoặc retry **cùng khóa và payload** theo chính sách của backend.

### Lỗi 6: “Đặt `takeUntil` trước `switchMap` vẫn hủy được inner”

Khi outer hoàn thành, `switchMap` có thể tiếp tục chờ inner hiện tại. Nếu cần hủy subscription của inner, phải đặt cơ chế teardown tại đúng vị trí. Nhưng hủy đúng inner **vẫn không có nghĩa** transaction trên máy chủ bị rollback.

### Lỗi 7: “NgRx đã quản lý action nên không cần hợp đồng máy chủ”

NgRx effect có thể dùng `switchMap/exhaustMap/concatMap` để phối hợp lệnh; reducer có thể giữ `pending/unknown/confirmed`, selector giúp giao diện nhất quán. Tuy nhiên Store không tự cung cấp idempotency trên backend hoặc xác nhận kết quả khi response mất. Nếu action `createOrderRequested` có thể được dispatch lại sau khi mất mạng, vẫn cần định danh cùng ý định và cơ chế kiểm tra trạng thái.

## 13. Bài tập thực hành: tìm kiếm và gửi đơn hàng

**Bối cảnh:** Bạn phát triển màn hình Angular cho phép tìm sản phẩm và nhấn nút tạo đơn hàng. Tìm kiếm dùng `GET /api/products`; tạo đơn dùng một `POST` có thể mất kết nối sau khi server đã nhận lệnh. Máy chủ có thể cung cấp khóa idempotency và endpoint trạng thái theo hợp đồng giả định ở phần 8.

**Dữ kiện thời gian:**

- Tại `t = 0 ms`, người dùng tìm “bàn phím”; request tìm kiếm A bắt đầu.
- Tại `t = 100 ms`, người dùng đổi từ khóa sang “chuột”; request tìm kiếm B bắt đầu.
- Tại `t = 200 ms`, server hoàn tất kết quả A; tại `t = 250 ms`, server hoàn tất B.
- Ở thao tác khác, người dùng gửi `POST` tạo đơn hàng với khóa K; client mất kết nối khi server vẫn có thể đang xử lý. Người dùng mở lại màn hình trước khi biết giao dịch đã commit hay chưa.

**Yêu cầu:**

1. Chọn toán tử cho luồng tìm kiếm và nêu rõ tại sao kết quả A không được ghi đè B. Phân biệt hủy subscription A và công việc A ở server.
2. Chọn cách hạn chế click gửi đơn trùng trong lúc một request đang chạy. Giải thích vì sao cách này chưa đảm bảo chỉ một đơn hàng được tạo.
3. Thiết kế trạng thái UI ít nhất gồm `idle`, `pending`, `unknown`, `confirmed` và `rejected`, mỗi trạng thái có điều kiện chuyển rõ ràng.
4. Mô tả định danh thao tác K được tạo, lưu và dùng như thế nào trong yêu cầu đầu, việc tra cứu trạng thái và retry nếu API cho phép.
5. Giả sử server đã commit đơn hàng K nhưng response đầu bị mất. Viết diễn biến đúng của UI từ `pending → unknown → confirmed` sau khi tra cứu.
6. Nếu người dùng nhấn “Hủy”, mô tả request hoặc quy trình server cần có, và kết quả nào mới cho phép UI hiển thị “Đã hủy”.
7. Viết marble test cho `switchMap` bỏ kết quả A. Liệt kê ít nhất hai test tích hợp cần backend để kiểm chứng không tạo đơn trùng hoặc xác nhận hủy cuối.
8. Trình bày cách dọn subscription khi component bị hủy và cách khôi phục trạng thái giao dịch khi quay lại trang.

### Gợi ý tự đối chiếu

- Ở luồng đọc, “không dùng kết quả A” là mong muốn chính; `switchMap` xử lý được trách nhiệm này.
- Ở luồng tạo đơn, “không còn nhận response A” **không chứng minh** “A chưa tạo đơn”.
- Trong tình huống mất response nhưng server commit, UI cần giữ `operationId = K` để tra cứu; không tự sinh K2 rồi gửi lại như một đơn mới.
- `exhaustMap` giúp tránh nhiều click đồng thời ở client nhưng backend vẫn cần cơ chế idempotency, trạng thái cuối và xử lý cạnh tranh.
- “Đã hủy” phải đến từ kết quả nghiệp vụ có xác nhận, không đến từ `unsubscribe`, `finalize` hay timeout.

## 14. Tổng kết

1. **Subscription, HTTP transport và giao dịch server là ba lớp khác nhau.** `unsubscribe` dừng việc theo dõi và thực thi teardown ở client; không tự rollback công việc server.
2. **`switchMap` phù hợp với kết quả mới nhất của luồng đọc.** Nó hủy inner cũ để không cập nhật UI bằng dữ liệu đã lỗi thời.
3. **Các toán tử flattening thể hiện chính sách điều phối ở client.** `concatMap` xếp hàng, `mergeMap` cho chạy song song, `exhaustMap` bỏ kích hoạt mới khi đang bận; không toán tử nào tự bảo đảm giao dịch server đúng một lần.
4. **Không nhận response thì phải xem xét trạng thái chưa xác định.** Với thao tác ghi, lỗi mạng, timeout hoặc client abort có thể xảy ra trước hoặc sau commit.
5. **Tính duy nhất cần hợp đồng backend.** Dùng định danh ý định, khóa idempotency, kiểm tra trạng thái và cơ chế hủy nghiệp vụ khi API hỗ trợ.
6. **Đừng dùng `finalize` như xác nhận thành công/hủy.** Nó chạy vì complete, error hoặc unsubscribe.
7. **Angular Signals/NgRx lưu trạng thái có nghĩa.** Mô hình `pending/unknown/confirmed/rejected` giúp giao diện không tuyên bố sai kết quả và tránh retry thiếu kiểm soát.
8. **Kiểm thử đúng ranh giới.** Marble/HTTP mock chứng minh hành vi subscription; test tích hợp backend chứng minh idempotency, commit, hủy hoặc bù trừ theo hợp đồng nghiệp vụ.
