# Chọn chiến lược polling không tạo yêu cầu chồng lấn

**Polling** là cách client định kỳ hỏi server xem dữ liệu có thay đổi hay chưa. Chẳng hạn, sau khi gửi lệnh xuất báo cáo, trang Angular có thể gọi `GET /api/reports/R01/status` để biết báo cáo đang `PROCESSING` hay đã `DONE`. Nếu server phản hồi chậm hơn chu kỳ polling, một cách triển khai thiếu kiểm soát có thể tạo nhiều HTTP request **đang hoạt động đồng thời**.

Bài học thuộc chương **Thời gian và scheduler** của module `ANGULAR_REACTIVE_PROGRAMMING`: tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp xử lý đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm của bài là chọn một trong hai chính sách **không chồng lấn**: *poll theo nhịp cố định nhưng bỏ qua nhịp khi bận*, hoặc *chờ tác vụ hoàn tất rồi mới đếm thời gian đến lượt tiếp theo*.

## 1. Vấn đề: timer đều đặn không có nghĩa request kết thúc đều đặn

Giả sử client đặt chu kỳ polling là **5 giây**, nhưng một lần gọi API có thể mất **8 giây**:

```text
Thời gian (giây)    0      5      8      10     15
Nhịp timer          T0     T1            T2     T3
Request nếu cứ gọi  [----------R0------]
                           [----------R1------]
                                         [----------R2------]
```

Nếu mỗi nhịp timer đều `subscribe` tới một HTTP request độc lập, **R0 và R1 chồng lấn** trong khoảng giây 5–8. Khi server chậm thêm, số request đồng thời có thể tăng, gây tải không cần thiết hoặc phản hồi đến sai thứ tự.

Một đoạn code dễ mắc lỗi:

```ts
import { interval } from 'rxjs';

// Không khuyến khích: mỗi tick khởi tạo một subscription HTTP độc lập.
interval(5_000).subscribe(() => {
  http.get('/api/reports/R01/status').subscribe(result => {
    console.log(result);
  });
});
```

Vấn đề không chỉ là **nested subscribe** khó quản lý. Ở đây timer không biết HTTP cũ đã hoàn tất chưa, nên mỗi tick đều có thể tạo request mới.

**Định nghĩa cần dùng trong bài:** “Không chồng lấn” nghĩa là trong **một vòng polling do một subscription quản lý**, chỉ có tối đa **một subscription HTTP đang hoạt động** tại cùng thời điểm. Điều này chưa bảo đảm trên toàn ứng dụng nếu nhiều component/tab tạo nhiều vòng polling riêng, và cũng không chứng minh server đã dừng xử lý request sau khi client hủy.

### Ba câu hỏi quyết định chiến lược

1. **Khi đến lượt mới mà lượt cũ còn chạy, làm gì?** Bỏ qua lượt mới, xếp hàng, hay hủy theo dõi lượt cũ?
2. **Khoảng nghỉ tính từ đâu?** Từ thời điểm bắt đầu các lượt theo nhịp timer, hay từ lúc request trước kết thúc?
3. **Khi gặp lỗi, kết quả cuối hoặc component bị hủy, vòng polling kết thúc thế nào?**

Không nên quyết định chỉ bằng con số `5_000`. Chính sách phải được thể hiện bằng toán tử và vòng đời subscription.

## 2. Hai lịch polling không chồng lấn phổ biến

| Chiến lược | Cách lên lịch | Nếu request dài hơn chu kỳ | Khoảng cách các lần bắt đầu |
|---|---|---|---|
| **Nhịp cố định + `exhaustMap`** | `timer(0, period)` phát tick; chỉ tạo HTTP khi không bận | **Bỏ qua** các tick đến khi còn request đang chạy | Xấp xỉ bội số chu kỳ theo lịch timer; có thể giãn do tick bị bỏ |
| **Trễ sau hoàn tất + `repeat({ delay })`** | Bắt đầu ngay; sau khi request **complete** mới đợi khoảng trễ rồi làm lại | Không có tick cần bỏ; lượt sau đợi request trước | Thời lượng request **+** khoảng nghỉ định trước |

Hai chính sách đều có thể bảo đảm không có hai inner HTTP cùng hoạt động **bên trong một subscription**, nhưng đem lại đặc điểm tải server khác nhau.

Ví dụ request đầu mất 8 giây, chu kỳ hoặc khoảng trễ đều 5 giây:

```text
A. timer(0, 5s) + exhaustMap
Tick:       0s     5s     10s    15s    20s
            |------|------|------|------|
HTTP:       [---8s---]    [--...]
            nhận  bỏ      nhận
            Bắt đầu lượt thứ hai ở khoảng t=10s.

B. request hoàn tất rồi repeat({ delay: 5s })
HTTP:       [---8s---].....[---lượt 2---].....
            0s       8s  13s
            Bắt đầu lượt thứ hai ở khoảng t=13s.
```

Thời gian thực tế không tuyệt đối chính xác: scheduler hoạt động trong môi trường JavaScript, chịu tác động của event loop, tab chạy nền và tải thiết bị.

## 3. Cách A: `timer(0, period).pipe(exhaustMap(...))`

`timer(0, 5_000)` phát giá trị đầu **gần như ngay sau khi đăng ký** (lịch bất đồng bộ với delay 0), sau đó tiếp tục phát mỗi khoảng 5 giây. `exhaustMap` biến một tick thành HTTP Observable; khi inner còn hoạt động, tick mới **bị bỏ qua**.

```ts
import { HttpClient } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, exhaustMap, map, of, timer } from 'rxjs';

interface ReportStatus {
  id: string;
  status: 'QUEUED' | 'PROCESSING' | 'DONE' | 'FAILED';
}

type PollEvent =
  | { kind: 'success'; report: ReportStatus }
  | { kind: 'error'; message: string };

// Đặt trong service/component có injection context.
const http = inject(HttpClient);

const reportUpdates$ = timer(0, 5_000).pipe(
  exhaustMap(() =>
    http.get<ReportStatus>('/api/reports/R01/status').pipe(
      map(report => ({ kind: 'success' as const, report })),
      catchError(() =>
        of({ kind: 'error' as const, message: 'Lỗi tải trạng thái' })
      )
    )
  )
);
```

Để chạy thật, phải có **subscriber** (`subscribe`, `AsyncPipe` hoặc `toSignal`). Ví dụ giả định ứng dụng đã cấu hình `provideHttpClient()` và API trả đúng contract `ReportStatus`.

### Điểm mạnh của `exhaustMap`

- **Không xếp hàng:** tick đến khi HTTP cũ còn hoạt động sẽ không tạo request, cũng không được giữ lại chạy bù.
- **Không chủ động hủy request cũ khi tick mới đến:** request đang chạy có cơ hội hoàn tất.
- **Chu kỳ phát tick tách khỏi thời lượng HTTP:** nếu request thường nhanh hơn chu kỳ, thời điểm bắt đầu gần lịch định sẵn.
- **Lỗi một lượt không giết timer** nếu `catchError` được đặt **bên trong** HTTP Observable như ví dụ.

`exhaustMap` mở cửa nhận tick mới sau khi inner **complete**. Một HTTP trả sự kiện tiến độ ở chế độ `observe: 'events'` có thể phát nhiều `next`; `next` đầu không có nghĩa inner đã kết thúc.

### Ví dụ timeline với HTTP kéo dài

Giả sử timer chạy ở 0, 5, 10, 15 giây:

| Thời điểm | Sự kiện | HTTP đang chạy | Quyết định |
|---|---|---|---|
| `t=0` | Tick đầu tiên | Chưa có | Bắt đầu R0 |
| `t=5` | Tick | R0 chưa complete | Bỏ tick; **không** tạo R1 |
| `t=8` | R0 complete | Không | Trở về rảnh |
| `t=10` | Tick | Không | Bắt đầu R2 |
| `t=15` | Tick | Nếu R2 chưa complete | Bỏ tick này |

Nếu R0 hoàn tất ở `t=8`, `exhaustMap` **không** lập tức tạo request mới ở `t=8`. Nó chờ **tick tiếp theo** của `timer`, tức `t=10` theo lịch ví dụ. Đây là khác biệt căn bản so với chính sách trễ sau hoàn tất.

### Vì sao không dùng `switchMap` chỉ để “chống chồng lấn”?

`switchMap` có thể hủy **subscription HTTP cũ** mỗi khi timer phát tick mới. Nó có thể khiến một request thường cần 8 giây bị hủy theo dõi sau 5 giây, khiến client **không bao giờ nhận kết quả** khi chu kỳ ngắn hơn độ trễ ổn định. Ngay cả khi subscription bị hủy, tác vụ server đã nhận có thể vẫn tiếp tục xử lý.

`exhaustMap` phù hợp hơn khi mục tiêu là **để request hiện tại chạy đến khi hoàn tất và bỏ tick khi bận**.

## 4. Cách B: chờ hoàn tất rồi mới đợi bằng `repeat({ delay })`

Không phải hệ thống nào cũng cần một lịch tick cố định. Nhiều dịch vụ muốn **một lần tải hoàn chỉnh, nghỉ 5 giây, rồi mới tải tiếp**. Với HTTP GET mặc định chỉ phát một response rồi complete, `repeat` có thể diễn đạt trực tiếp điều đó.

```ts
import { defer, catchError, map, of, repeat } from 'rxjs';

// http: HttpClient đã inject; ReportStatus/PollEvent như ở phần trước.
const reportUpdates$ = defer(() =>
  http.get<ReportStatus>('/api/reports/R01/status')
).pipe(
  map(report => ({ kind: 'success' as const, report })),
  catchError(() =>
    of({ kind: 'error' as const, message: 'Lỗi tải trạng thái' })
  ),
  repeat({ delay: 5_000 })
);
```

Diễn biến:

1. Subscription đầu tiên kích hoạt `defer` và bắt đầu một HTTP request.
2. Khi HTTP phát response rồi complete, giá trị được đẩy đến subscriber.
3. `repeat` **chờ 5 giây sau khi upstream complete** rồi đăng ký lại.
4. Subscription mới khiến `defer` gọi `http.get(...)` cho lượt tiếp theo.

Lệnh `defer` làm rõ việc tạo nguồn mới theo subscription; `HttpClient.get(...)` vốn trả một Observable HTTP **cold**, nên cũng có thể dùng Observable đó trực tiếp với `repeat`. Không được thay một Promise đã tạo sẵn rồi giả định `repeat` sẽ tự khởi động lại công việc Promise cho mỗi lượt.

**Điều kiện:** upstream phải **complete**. Nếu dùng nguồn sự kiện không kết thúc như WebSocket, `valueChanges` hay `interval` thay cho HTTP GET, `repeat` sẽ không lập lịch vòng mới theo cách mong muốn.

### Xử lý lỗi khi dùng `repeat`

`repeat` đăng ký lại khi upstream **complete**, không phải khi upstream **error**. Trong ví dụ:

- `catchError` biến lỗi của một lần HTTP thành **một giá trị `error`**, sau đó Observable thay thế `of(...)` complete.
- `repeat` nhìn thấy complete rồi đợi 5 giây để thử lượt tiếp.

Không phải mọi lỗi đều nên tiếp tục polling vô hạn. Lỗi xác thực `401` hoặc quyền truy cập `403` có thể yêu cầu dừng; `429` có thể yêu cầu đợi theo `Retry-After`. Chính sách thực tế cần phân biệt lỗi mạng tạm thời, lỗi quyền và trạng thái nghiệp vụ cuối cùng thay vì mặc định lặp mãi.

### Khi nào nên chọn `repeat`?

Ưu tiên khi yêu cầu là **ít nhất 5 giây nghỉ giữa thời điểm kết thúc một request và thời điểm bắt đầu request kế tiếp**. Chính sách này dễ tránh gây tải quá nhanh khi server chậm: request càng lâu thì khoảng cách bắt đầu càng xa.

Nếu UI cần theo nhịp đồng hồ tương đối cố định (ví dụ cập nhật dashboard mỗi 5 giây khi request đủ nhanh), `timer + exhaustMap` thường trực quan hơn.

## 5. Vì sao `concatMap` và `mergeMap` chưa chắc đúng?

Các toán tử mapping điều khiển concurrency theo cách khác nhau:

| Cách làm | Có thể có HTTP chồng lấn trong một subscription? | Nếu tick đến khi bận | Rủi ro |
|---|---|---|---|
| `mergeMap` mặc định | **Có** | Tạo thêm request đồng thời | Tăng tải, phản hồi đến lệch thứ tự |
| `switchMap` | Không còn **subscription client** cho request cũ | Ngừng theo dõi request cũ để chuyển sang mới | Có thể không bao giờ nhận response nếu API chậm hơn chu kỳ; backend vẫn có thể đang xử lý |
| `concatMap` | Không | **Xếp hàng** tick | Tick tích tụ; khi server chậm có thể tải liên tục để chạy bù |
| `exhaustMap` | Không | **Bỏ qua** tick | Bỏ những lượt cập nhật trong khi chờ, theo đúng chính sách |
| `repeat({ delay })` cho HTTP hữu hạn | Không | Không có tick cố định; chỉ tạo lượt tiếp sau complete + delay | Tốc độ cập nhật giảm khi request chậm |

**`concatMap` cũng tránh chồng lấn nhưng không tránh backlog.** Ví dụ timer phát mỗi 5 giây nhưng mỗi HTTP mất 12 giây: tick tích tụ trong hàng đợi. Khi một HTTP kết thúc, `concatMap` có thể khởi động request kế tiếp **ngay lập tức**, không có khoảng nghỉ bảo vệ server.

**`mergeMap` với concurrency `1`** cũng tuần tự hóa request, nhưng các trigger vẫn có thể được đệm chờ. Giới hạn đồng thời bằng 1 không tự đồng nghĩa **bỏ qua** trigger.

**`debounceTime` và `throttleTime`** giới hạn nhịp phát của một luồng trigger, không theo dõi chính xác trạng thái HTTP đang chạy. Đừng thay `exhaustMap` bằng một khoảng debounce/throttle cố định khi yêu cầu là “đang có request thì không khởi tạo request mới”.

## 6. Quản lý timeout: request không thể được phép treo mãi

Với `exhaustMap`, nếu inner HTTP không bao giờ hoàn tất, **mọi tick tiếp theo đều bị bỏ**. Với `repeat`, nếu một lượt HTTP không complete, **không có lượt kế tiếp**. Do đó, với các API có thể bị treo, nên quy định **thời gian tối đa cho mỗi lượt** và cách xử lý sau timeout.

```ts
import {
  catchError, exhaustMap, map, of, timer, timeout
} from 'rxjs';

// http: HttpClient; ReportStatus và PollEvent như trước.
const status$ = timer(0, 5_000).pipe(
  exhaustMap(() =>
    http.get<ReportStatus>('/api/reports/R01/status').pipe(
      timeout({ first: 10_000 }),
      map(report => ({ kind: 'success' as const, report })),
      catchError(() =>
        of({
          kind: 'error' as const,
          message: 'Lượt polling lỗi hoặc quá thời hạn'
        })
      )
    )
  )
);
```

`timeout({ first: 10_000 })` yêu cầu lần `next` đầu tiên của request phải đến trong khoảng 10 giây, nếu không sẽ phát lỗi timeout và unsubscribe upstream. Với HTTP GET mặc định, lần `next` thường là response body; nếu dùng `observe: 'events'`, lần `next` đầu có thể chỉ là sự kiện `Sent`, nên cần xem xét `timeout({ each: ... })` hoặc logic timeout dành riêng cho response cuối cùng.

Sau timeout, `catchError` **bên trong** inner tạo một giá trị lỗi rồi complete, giải phóng trạng thái bận. Timer sẽ có cơ hội nhận một tick tiếp theo.

**Hai giới hạn không thể bỏ qua:**

- Hủy subscription HTTP không có nghĩa backend chắc chắn ngừng xử lý tác vụ đã nhận.
- Nếu timeout ngắn hơn độ trễ hợp lệ thường gặp, nhiều request có thể bị hủy ở client rồi được gửi lại; phải cân nhắc tác động tải server và chính sách vận hành.

Với API trạng thái kiểu GET/idempotent, retry thường ít rủi ro nghiệp vụ hơn so với POST tạo giao dịch. Tuy nhiên, **GET cũng có chi phí tài nguyên** và không nên retry không giới hạn.

## 7. Thiết kế lỗi, retry và backoff không phá bảo đảm một-request

Một hệ thống sản xuất thường cần ba quyết định riêng:

1. **Lỗi này có thể thử lại không?** Ví dụ mạng tạm ngắt, máy chủ `503`; khác với `401`.
2. **Nếu thử lại, đợi bao lâu?** Cố định, tăng dần, theo header `Retry-After`, có jitter để tránh nhiều client đồng loạt gọi.
3. **Một lượt được tính kết thúc khi nào?** Khi HTTP thành công hoặc khi các lần thử lại của lượt đó đã dừng và phát trạng thái cuối cùng.

Ví dụ thêm số lần retry có giới hạn **bên trong inner**:

```ts
import {
  catchError, exhaustMap, map, of, retry, timer, timeout
} from 'rxjs';

// Ví dụ minh họa cho lỗi được xem là tạm thời.
// Trong ứng dụng thực cần kiểm tra mã HTTP trước khi quyết định retry.
const status$ = timer(0, 5_000).pipe(
  exhaustMap(() =>
    http.get<ReportStatus>('/api/reports/R01/status').pipe(
      timeout({ first: 10_000 }),
      retry({
        count: 2,
        delay: (_error, retryCount) => timer(retryCount * 1_000)
      }),
      map(report => ({ kind: 'success' as const, report })),
      catchError(() =>
        of({ kind: 'error' as const, message: 'Hết số lần thử' })
      )
    )
  )
);
```

Trong ví dụ `retry({ count: 2 })` cho phép tối đa **hai lần thử lại** sau lần gọi đầu. Vì retry nằm trong inner của `exhaustMap`, các tick của timer trong lúc retry vẫn **bị bỏ**: không có hai subscription từ **hai tick khác nhau** hoạt động cùng lúc trong pipeline này.

Việc unsubscribe request cũ trước khi thử lại bảo vệ concurrency ở phía subscription, nhưng không tuyệt đối bảo vệ concurrency bên server nếu request trước đã tới server và vẫn được xử lý sau khi client hủy. Với GET trạng thái, nên thiết kế giới hạn tải, timeout và số client hợp lý.

### Backoff và jitter

Sau các lỗi liên tiếp, polling mỗi 5 giây có thể tiếp tục gây tải cho server đang gặp sự cố. Chính sách tăng dần có thể dùng:

- Lỗi lần 1: đợi 5 giây.
- Lỗi lần 2: đợi 10 giây.
- Lỗi lần 3: đợi 20 giây.
- Có giới hạn tối đa, ví dụ 60 giây; cộng thêm jitter ngẫu nhiên để phân tán lượt gọi.

Nếu server gửi `Retry-After`, ưu tiên tôn trọng hướng dẫn đó theo contract HTTP. Có thể triển khai policy với một state machine hoặc chuỗi `defer`/`expand`/timer tùy nhu cầu. Không nên thêm backoff tùy tiện khi yêu cầu polling đơn giản chỉ cần fixed-delay.

## 8. Angular: service polling và Signal giữ trạng thái hiện tại

Ví dụ tương đối hoàn chỉnh: người dùng mở màn hình theo dõi đơn hàng `O-123`. Màn hình poll mỗi 5 giây; khi request mất hơn 5 giây, các tick mới bị bỏ. Khi trạng thái đơn được backend xác nhận là `DONE` hoặc `FAILED`, polling **phát trạng thái cuối cùng rồi hoàn tất**.

### 8.1. Service chịu trách nhiệm gọi API và chính sách thời gian

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import {
  Observable, catchError, exhaustMap, map, of,
  takeWhile, timer, timeout
} from 'rxjs';

export interface OrderSnapshot {
  id: string;
  status: 'PENDING' | 'PROCESSING' | 'DONE' | 'FAILED';
}

export type OrderPollState =
  | { kind: 'loading' }
  | { kind: 'ready'; order: OrderSnapshot }
  | { kind: 'error'; message: string };

@Injectable({ providedIn: 'root' })
export class OrderPollingService {
  private readonly http = inject(HttpClient);

  pollOrder$(orderId: string): Observable<OrderPollState> {
    const encodedId = encodeURIComponent(orderId);

    return timer(0, 5_000).pipe(
      exhaustMap(() =>
        this.http.get<OrderSnapshot>('/api/orders/' + encodedId).pipe(
          timeout({ first: 10_000 }),
          map(order => ({ kind: 'ready' as const, order })),
          catchError(() =>
            of({
              kind: 'error' as const,
              message: 'Không đọc được trạng thái đơn hàng'
            })
          )
        )
      ),
      takeWhile(
        event =>
          event.kind !== 'ready' ||
          (event.order.status !== 'DONE' &&
           event.order.status !== 'FAILED'),
        true
      )
    );
  }
}
```

Ý nghĩa của `takeWhile(..., true)`:

- Với `PENDING` hoặc `PROCESSING`, tiếp tục polling.
- Với `DONE` hoặc `FAILED`, **vẫn phát** trạng thái cuối cùng nhờ `inclusive = true`, rồi complete và dọn timer.
- Với thông báo `error` tạm thời, không dừng trong ví dụ; chờ tick kế tiếp. Ứng dụng thật có thể dừng khi lỗi không thể phục hồi (ví dụ không có quyền truy cập).

**Không lấy `FAILED` nghiệp vụ làm lỗi RxJS mặc định.** Một đơn hàng thất bại là một trạng thái hợp lệ do backend trả về; việc Observable `error` là lỗi trong quá trình lấy dữ liệu. Chúng có ý nghĩa khác nhau và cần được hiển thị đúng.

### 8.2. Component đọc bằng `toSignal`, không tự subscribe thủ công

```ts
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  OrderPollingService
} from './order-polling.service';

@Component({
  selector: 'app-order-monitor',
  standalone: true,
  template: `
    <section>
      <h2>Đơn hàng O-123</h2>
      <p>{{ statusText() }}</p>
    </section>
  `
})
export class OrderMonitorComponent {
  private readonly polling = inject(OrderPollingService);

  readonly pollState = toSignal(
    this.polling.pollOrder$('O-123'),
    { initialValue: { kind: 'loading' } as const }
  );

  readonly statusText = computed(() => {
    const state = this.pollState();

    switch (state.kind) {
      case 'loading':
        return 'Đang đọc trạng thái...';
      case 'error':
        return state.message;
      case 'ready':
        return 'Trạng thái: ' + state.order.status;
    }
  });
}
```

`toSignal` được tạo trong ngữ cảnh injection của component, subscribe nguồn Observable và tự dọn theo vòng đời component mặc định. `computed` chỉ suy ra văn bản từ **trạng thái hiện tại**, không tự phát HTTP request. Khi backend trả trạng thái cuối, `takeWhile` hoàn tất nguồn và `pollState()` giữ lại giá trị terminal để hiển thị.

Đoạn code minh họa cần ứng dụng đã cấu hình `provideHttpClient()`, API đúng contract `OrderSnapshot`, và cung cấp ID thực tế qua route input thay vì hard-code `'O-123'`. Khi route đổi ID mà component được **tái sử dụng**, cần thiết kế lại nguồn polling theo ID mới (ví dụ `switchMap` từ stream ID, hoặc một state/query layer tương ứng); không nên để mã đơn cũ tiếp tục hiển thị.

### 8.3. Nếu chỉ muốn refresh trễ sau khi request complete

Có thể xây một phương thức khác trong service bằng `repeat`:

```ts
import {
  catchError, defer, map, of, repeat, takeWhile, timeout
} from 'rxjs';

// Trong OrderPollingService:
pollOrderAfterCompletion$(orderId: string): Observable<OrderPollState> {
  const url = '/api/orders/' + encodeURIComponent(orderId);

  return defer(() => this.http.get<OrderSnapshot>(url)).pipe(
    timeout({ first: 10_000 }),
    map(order => ({ kind: 'ready' as const, order })),
    catchError(() =>
      of({
        kind: 'error' as const,
        message: 'Lượt tải trạng thái thất bại'
      })
    ),
    repeat({ delay: 5_000 }),
    takeWhile(
      event =>
        event.kind !== 'ready' ||
        (event.order.status !== 'DONE' &&
         event.order.status !== 'FAILED'),
      true
    )
  );
}
```

Ở đây, lần đầu bắt đầu khi subscribe, lần sau chỉ được kích hoạt **sau khi lượt trước complete rồi nghỉ 5 giây**. Khi có trạng thái terminal, `takeWhile(..., true)` phát kết quả đó rồi ngừng subscription trước khi tạo lượt tiếp theo.

## 9. Poll thủ công, tạm dừng tab ẩn và vòng đời màn hình

Nếu người dùng có nút **Làm mới ngay**, có thể hợp nhất tick timer và sự kiện click thành **cùng một luồng kích hoạt**, rồi đặt `exhaustMap` ở sau:

```ts
import { Subject, exhaustMap, merge, timer } from 'rxjs';

// Đặt trong component/feature với vòng đời phù hợp.
const refreshClicks$ = new Subject<void>();
const automaticTicks$ = timer(0, 5_000);

const triggers$ = merge(automaticTicks$, refreshClicks$);

const results$ = triggers$.pipe(
  exhaustMap(() => http.get('/api/reports/R01/status'))
);

// Khi người dùng bấm Làm mới:
// refreshClicks$.next();
```

Chính sách là: **nếu đang có HTTP thì click làm mới cũng bị bỏ**, không được xếp hàng. Nếu sản phẩm yêu cầu “click mới phải được đáp ứng sau khi request hiện tại kết thúc”, không thể chỉ dùng `exhaustMap` mà cần lưu một **pending refresh** hoặc thay đổi chính sách.

### Tạm dừng khi tab không hiển thị

Polling có thể không cần thiết khi tab đã ẩn. Một mô hình thường dùng là:

```text
document.visibilitychange
    -> visible = true  -> bắt đầu/vào lại poll$
    -> visible = false -> unsubscribe vòng polling hiện tại
    -> visible = true  -> tạo vòng polling mới, tải ngay
```

Một cách triển khai RxJS trong **môi trường browser** là dùng `fromEvent(document, 'visibilitychange')`, `startWith` trạng thái hiển thị ban đầu, `distinctUntilChanged` rồi `switchMap(visible => visible ? poll$ : EMPTY)`. Khi ẩn, `switchMap` unsubscribe khỏi polling cũ; khi hiện, một subscription mới được tạo.

Trong Angular có **server-side rendering**, không tham chiếu biến toàn cục `document` một cách vô điều kiện. Dùng `DOCUMENT`/`PLATFORM_ID` và kiểm tra `isPlatformBrowser` trước khi đăng ký event của browser, hoặc trừu tượng hóa visibility thành service dùng được ở môi trường tương ứng.

**Lưu ý về vòng đời:** ngừng polling khi tab ẩn không chứng minh một HTTP request vừa gửi đã bị backend hủy. Với API ghi dữ liệu quan trọng, không đồng nhất việc ẩn tab với hủy nghiệp vụ. Khi tab hiện lại, tải một snapshot mới từ server để đồng bộ trạng thái.

### Không nên polling khi không có nhu cầu thực

Các điều kiện dừng thường gồm: component bị hủy, người dùng logout, job đã `DONE/FAILED`, đã quá hạn chờ, tab ẩn, hoặc không còn subscriber quan tâm. Khi backend hỗ trợ **SSE** hoặc **WebSocket**, việc nhận cập nhật được đẩy có thể giảm số GET định kỳ; cần cân nhắc khả năng reconnect và chính sách vận hành trước khi chọn.

## 10. Chia sẻ một vòng polling thay vì tạo nhiều vòng song song

`timer(...)` và `HttpClient.get(...)` thông thường là nguồn **cold**: nếu hai component subscribe độc lập vào **hai Observable polling khác nhau**, mỗi component có vòng timer và request riêng.

Ngay cả khi **mỗi vòng riêng** dùng `exhaustMap`, các vòng này vẫn có thể cùng gọi server ở một thời điểm. Vì vậy “không chồng lấn” chỉ là cam kết trong **phạm vi subscription**, không phải toàn ứng dụng.

Ví dụ khi nhiều component cần cùng theo dõi một báo cáo:

```ts
import { Injectable, inject } from '@angular/core';
import { shareReplay } from 'rxjs';
import { OrderPollingService } from './order-polling.service';

@Injectable()
export class OrderMonitorFacade {
  private readonly polling = inject(OrderPollingService);

  // Một instance được giữ trong phạm vi provider của facade.
  readonly state$ = this.polling.pollOrder$('O-123').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

Khi **nhiều consumer subscribe vào cùng `facade.state$`**, `shareReplay` chia sẻ upstream subscription trong vòng đời hoạt động và phát lại giá trị gần nhất cho consumer mới. `refCount: true` cho phép unsubscribe upstream khi không còn người quan sát, phù hợp nếu cần tạm dừng polling khi feature không được sử dụng.

Nhưng:

- Nếu gọi `pollOrder$('O-123').pipe(shareReplay(...))` **riêng ở mỗi component**, các component vẫn tạo **những Observable riêng**, không chia sẻ vòng timer thực sự.
- `shareReplay` không tự giải quyết invalidation, quyền truy cập, đổi ID, cache TTL hay trường hợp giá trị terminal đã được giữ trong nguồn hoàn tất.
- Một tab trình duyệt khác hoặc một process khác vẫn có thể tạo polling riêng. Bảo vệ tải ở quy mô toàn hệ thống cần chính sách backend, cache hoặc điều phối phù hợp.
- Cần chọn phạm vi provider và vòng đời facade theo nhu cầu; không dùng singleton toàn cục cho dữ liệu riêng của từng người dùng/đơn hàng mà thiếu khóa và quyền sở hữu rõ ràng.

## 11. NgRx: đặt polling ở Effect khi vòng đời vượt khỏi component

Khi trạng thái một job được nhiều màn hình dùng, NgRx có thể làm nơi điều phối action và trạng thái. **Effect** sở hữu HTTP polling, **reducer** cập nhật kết quả đồng bộ, **selector** hoặc `selectSignal` cho UI đọc.

Sơ đồ luồng:

```mermaid
flowchart LR
    A["Action: monitorStarted(reportId)"] --> B["Effect: bắt đầu polling"]
    B --> C["Timer hoặc chu kỳ sau complete"]
    C --> D{"HTTP đang chạy?"}
    D -- "Có" --> E["Bỏ tick (exhaustMap)"]
    D -- "Không" --> F["GET trạng thái"]
    F --> G["Action: statusReceived hoặc pollFailed"]
    G --> H["Reducer cập nhật state"]
    H --> I["Selector / selectSignal cho UI"]
    G --> C
    J["monitorStopped hoặc kết thúc job"] --> K["Dừng subscription polling"]
```

Sơ đồ mang tính trách nhiệm: với cách timer thực tế, tick mới do scheduler phát độc lập chứ không chờ action kết quả quay lại.

Trong Effect, nếu thiết kế lệnh bắt đầu theo dõi:

```ts
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createAction, props } from '@ngrx/store';
import { Injectable, inject } from '@angular/core';
import { catchError, exhaustMap, map, of, takeUntil, timer } from 'rxjs';
import { HttpClient } from '@angular/common/http';

export const monitorStarted = createAction(
  '[Report] Monitor Started',
  props<{ reportId: string }>()
);
export const monitorStopped = createAction(
  '[Report] Monitor Stopped'
);
export const statusReceived = createAction(
  '[Report API] Status Received',
  props<{ status: string }>()
);
export const pollFailed = createAction(
  '[Report API] Poll Failed'
);

@Injectable()
export class ReportPollingEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly monitor$ = createEffect(() =>
    this.actions$.pipe(
      ofType(monitorStarted),
      exhaustMap(({ reportId }) =>
        timer(0, 5_000).pipe(
          exhaustMap(() =>
            this.http.get<{ status: string }>(
              '/api/reports/' + encodeURIComponent(reportId) + '/status'
            ).pipe(
              map(result => statusReceived({ status: result.status })),
              catchError(() => of(pollFailed()))
            )
          ),
          takeUntil(this.actions$.pipe(ofType(monitorStopped)))
        )
      )
    )
  );
}
```

Chú ý **hai tầng `exhaustMap`** mang hai ý nghĩa khác nhau:

1. Tầng ngoài: khi đã có **một phiên giám sát** đang hoạt động, action `monitorStarted` thứ hai **bị bỏ qua**.
2. Tầng trong: khi đang chạy một HTTP trong phiên đó, **tick mới bị bỏ**.

`takeUntil(monitorStopped)` kết thúc phiên giám sát đang chạy. Khi phiên được dọn, tầng ngoài trở lại trạng thái chấp nhận `monitorStarted` mới. Tuy nhiên, đoạn minh họa **chưa tự dừng khi job DONE**, và nếu `monitorStarted` cho **reportId khác** tới trong lúc phiên cũ còn chạy, action mới cũng bị bỏ. Trong sản phẩm thật, phải xác định hợp đồng: **một report tại một thời điểm**, hay cho phép đổi report ID. Với đổi ID, thường cần `switchMap` ở tầng quản lý **phiên**, trong khi **mỗi phiên** vẫn dùng `exhaustMap` để chặn request chồng lấn.

Vì `reportId` gắn với dữ liệu server có thể đổi, nên action/status trong dự án thật cần mang `reportId` hoặc `requestId` để reducer tránh ghi kết quả của báo cáo khác. Effect cũng cần cơ chế dừng khi terminal, logout, thay đổi quyền hoặc hết thời hạn; đoạn trên chỉ minh họa cấu trúc chính.

## 12. Scheduler, độ trễ thực tế và kiểm thử thời gian

### 12.1. `timer` và `interval` bắt đầu khác nhau

```ts
import { interval, take, timer } from 'rxjs';

// Phát tick đầu sau khoảng 5 giây.
interval(5_000).pipe(take(2)).subscribe(console.log);

// Phát tick đầu gần như ngay rồi tiếp tục mỗi khoảng 5 giây.
timer(0, 5_000).pipe(take(2)).subscribe(console.log);
```

Cả hai là nguồn thời gian bất đồng bộ theo scheduler mặc định. Giá trị chúng phát thường là các số `0, 1, 2, ...`, **không phải** timestamp Unix. Để có thời điểm thực tế, dùng phép biến đổi `map(() => Date.now())` nếu cần và hiểu rằng đồng hồ hệ thống không nhất thiết đơn điệu.

Theo mặc định, `timer`/`interval` dùng `asyncScheduler` trong RxJS. Scheduler quyết định **khi nào công việc được lập lịch thực thi**, không bảo đảm ứng dụng chạy đúng từng mili-giây bất chấp event loop hay browser bị throttling ở tab ẩn.

### 12.2. Kiểm thử không cần chờ 5 giây thật

Có thể inject scheduler vào `timer` để test bằng `TestScheduler`, hoặc dùng `fakeAsync`/`tick` của Angular để tiến thời gian ảo. Mục tiêu không phải kiểm tra browser timer có chính xác tuyệt đối, mà là xác nhận:

- Tick đầu bắt đầu một request.
- Tick tiếp theo trong lúc request chưa xong **không** tạo request thứ hai.
- Khi request complete, tick tương lai mới tạo request mới.
- Lỗi/timeout không làm treo toàn bộ polling nếu chính sách cho phép tiếp tục.
- Subscription được hủy khi component/feature kết thúc.

Một test Angular dùng `HttpTestingController` và `fakeAsync`:

```ts
import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { exhaustMap, timer } from 'rxjs';

describe('polling không chồng lấn', () => {
  it('bỏ tick ở giây 5 và 10 khi request đầu chưa xong', fakeAsync(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });

    const http = TestBed.inject(HttpClient);
    const httpMock = TestBed.inject(HttpTestingController);
    const received: string[] = [];

    const subscription = timer(0, 5_000).pipe(
      exhaustMap(() =>
        http.get<{ status: string }>('/api/reports/R01/status')
      )
    ).subscribe(result => received.push(result.status));

    tick(0);
    const request1 = httpMock.expectOne('/api/reports/R01/status');

    // t=5s và t=10s: HTTP đầu vẫn chờ => không có request mới.
    tick(11_000);
    httpMock.expectNone('/api/reports/R01/status');

    request1.flush({ status: 'PROCESSING' });

    // t=15s: tick tiếp theo được chấp nhận.
    tick(4_000);
    const request2 = httpMock.expectOne('/api/reports/R01/status');
    request2.flush({ status: 'DONE' });

    expect(received).toEqual(['PROCESSING', 'DONE']);

    subscription.unsubscribe();
    httpMock.verify();
  }));
});
```

Test trên dùng thời gian ảo nên không chờ thật 15 giây. `request1` chỉ được `flush` sau `t=11s`; các tick `t=5s` và `t=10s` bị bỏ. Sau khi HTTP đầu complete, tick `t=15s` tạo request thứ hai.

Với chiến lược **fixed-delay sau complete**, thay nguồn bằng `defer(() => http.get(...)).pipe(repeat({ delay: 5_000 }))` rồi kiểm tra rằng **thời điểm request tiếp theo bằng thời điểm complete trước + 5 giây**, không phải lịch timer tuyệt đối. Mỗi test cần dọn subscription và xác nhận không còn request chưa xử lý.

### 12.3. Kiểm thử biên quan trọng

| Ca thử | Mong đợi với `timer + exhaustMap` | Mong đợi với `repeat({ delay })` |
|---|---|---|
| HTTP hoàn tất nhanh hơn 5 giây | Request sau bắt đầu ở tick theo lịch tiếp theo | Request sau bắt đầu **5 giây sau complete** |
| HTTP mất 8 giây | Tick ở giây 5 bị bỏ; tick giây 10 mới có thể chạy | Request sau sớm nhất ở giây 13 |
| HTTP liên tục lỗi | Nếu lỗi được bắt trong inner, timer tiếp tục | Nếu lỗi được đổi thành giá trị rồi complete, repeat tiếp tục |
| HTTP không phát/không complete | Bỏ mọi tick sau trong lúc bận | Không lên lịch request mới |
| Job `DONE` | Cần thêm điều kiện dừng và giữ emission terminal | Cần thêm điều kiện dừng và giữ emission terminal |
| Component bị hủy | Dọn timer và inner subscription đang chạy | Dọn subscription và cả timer chờ repeat |
| Hai consumer tạo hai polling Observable độc lập | Có thể có hai request song song từ hai vòng | Cũng có thể có hai request song song từ hai vòng |

## 13. Bài tập thực hành

### Bài A — Dự đoán lịch bắt đầu request

Một vòng polling có chu kỳ 4 giây. Request đầu bắt đầu lúc `t=0` và hoàn tất lúc `t=7`. Giả sử request sau hoàn tất rất nhanh.

1. Với `timer(0, 4_000) + exhaustMap`, request thứ hai có thể bắt đầu sớm nhất ở giây nào?
2. Với fixed-delay `repeat({ delay: 4_000 })`, request thứ hai bắt đầu sớm nhất ở giây nào?
3. Có request nào bị xếp hàng chạy bù ở hai chiến lược này không?

<details>
<summary>Đáp án bài A</summary>

1. Với `exhaustMap`, tick `t=4` bị bỏ vì request đầu chưa complete; tick tiếp theo ở `t=8` có thể bắt đầu request thứ hai.
2. Với `repeat({ delay: 4_000 })`, chờ 4 giây kể từ lúc request hoàn tất ở `t=7`; request thứ hai bắt đầu ở khoảng `t=11`.
3. Không. `exhaustMap` bỏ tick khi bận, còn `repeat` không tạo tick độc lập trong lúc request đang chạy.

</details>

### Bài B — Nhận diện vấn đề của từng toán tử

`timer(0, 5_000)` tạo tick, còn mỗi HTTP cần 12 giây:

- Vì sao `mergeMap` có thể gây request chồng lấn?
- Vì sao `concatMap` không chồng lấn nhưng có thể vẫn gây tải lớn?
- Vì sao `switchMap` có thể khiến UI không bao giờ nhận response?
- Vì sao `exhaustMap` đáp ứng yêu cầu “đang bận thì bỏ tick”?

<details>
<summary>Đáp án bài B</summary>

`mergeMap` có thể mở request mới khi request cũ chưa xong. `concatMap` xếp hàng những tick đã đến; khi request cũ complete có thể lập tức chạy các request trong hàng đợi, không có thời gian nghỉ. `switchMap` chuyển subscription sang request mới mỗi 5 giây, có thể hủy theo dõi request cũ trước khi nó trả kết quả sau 12 giây. `exhaustMap` giữ inner đầu đang hoạt động và bỏ tick mới, chỉ nhận tick mới sau khi inner hoàn tất.

</details>

### Bài C — Lỗi HTTP có làm polling dừng vĩnh viễn không?

Cho đoạn code:

```ts
const polling$ = timer(0, 5_000).pipe(
  exhaustMap(() => http.get('/api/status'))
);
```

Nếu một request HTTP phát `error`, điều gì xảy ra? Hãy sửa để phát trạng thái lỗi nhưng vẫn tiếp tục các lượt sau.

<details>
<summary>Đáp án bài C</summary>

Lỗi inner chưa xử lý đi ra ngoài `exhaustMap`, khiến cả `polling$` error và kết thúc subscription. Có thể chuyển lỗi thành một giá trị bên trong inner:

```ts
import { catchError, exhaustMap, map, of, timer } from 'rxjs';

const polling$ = timer(0, 5_000).pipe(
  exhaustMap(() =>
    http.get('/api/status').pipe(
      map(data => ({ kind: 'ready' as const, data })),
      catchError(() =>
        of({ kind: 'error' as const, message: 'Lỗi API' })
      )
    )
  )
);
```

Tùy contract, một lỗi quyền truy cập có thể cần dừng hẳn; ví dụ này chỉ mô tả chính sách tiếp tục sau lỗi tạm thời.

</details>

### Bài D — Bảo đảm “không trùng request” trên nhiều component

Hai component cùng gọi `service.pollOrder$('O-123').pipe(exhaustMap(...))` rồi subscribe riêng. Mỗi component đều không có request chồng lấn trong chính vòng của nó, nhưng backend vẫn nhận hai request cùng thời điểm.

1. Vì sao `exhaustMap` chưa bảo đảm toàn cục?
2. Thiết kế nào giúp cả hai dùng cùng một vòng?
3. Nếu người dùng mở hai tab, giải pháp ở câu 2 đã đủ chưa?

<details>
<summary>Đáp án bài D</summary>

1. Mỗi subscription là một vòng polling riêng; `exhaustMap` chỉ kiểm soát concurrency **trong vòng đó**.
2. Có thể giữ **một Observable polling dùng chung ở feature facade/service**, kết hợp `shareReplay({ bufferSize: 1, refCount: true })` và phạm vi provider phù hợp để consumer subscribe cùng một instance.
3. Chưa. Các tab có thể tạo vòng riêng. Nếu cần giới hạn tải toàn hệ thống, phải cân nhắc cache, backend rate limiting, chia sẻ theo kiến trúc phù hợp hoặc chuyển sang server-push.

</details>

## 14. Checklist trước khi đưa polling vào Angular

- [ ] Đã xác định polling cần **nhịp gần cố định** hay **nghỉ sau khi request hoàn tất**?
- [ ] Nếu tick đến khi HTTP chưa complete, sẽ **bỏ tick**, **xếp hàng** hay **hủy request cũ**? Có đúng nghiệp vụ không?
- [ ] Có tránh `setInterval(...subscribe(...))` và nested subscribe không kiểm soát không?
- [ ] Với `exhaustMap`, đã đặt `catchError` **bên trong inner** để một lỗi tạm không làm chết timer chưa?
- [ ] Với `repeat`, upstream có chắc complete và lỗi có chính sách xử lý rõ không?
- [ ] Đã đặt timeout hợp lý cho request treo, không quá ngắn so với độ trễ hợp lệ chưa?
- [ ] Có giới hạn retry, backoff/jitter và tôn trọng `Retry-After` khi cần không?
- [ ] Khi nhận trạng thái terminal, đã **phát kết quả cuối rồi dừng polling** chưa?
- [ ] Vòng đời màn hình được quản lý bằng `takeUntilDestroyed`, `toSignal`, `AsyncPipe` hoặc owner phù hợp chưa?
- [ ] Tab ẩn, logout hoặc đổi ID có cần dừng hoặc khởi động lại polling không?
- [ ] Có nhiều subscriber/component/tab nào vô tình tạo **nhiều vòng polling độc lập** không?
- [ ] Với NgRx, Effect đã quản lý cả **phiên monitor** lẫn **từng HTTP request**, và action có mang đúng entity ID không?
- [ ] Nếu backend hỗ trợ SSE/WebSocket, polling có còn là phương án phù hợp về chi phí không?
- [ ] Đã kiểm thử thời gian ảo, request dài hơn chu kỳ, lỗi/timeout, complete terminal và unsubscribe chưa?

**Ghi nhớ:** Để polling không tạo request chồng lấn **trong một vòng subscription**, dùng **`timer(0, period) + exhaustMap`** khi muốn nhịp cố định và bỏ qua tick lúc đang bận; dùng **HTTP Observable hữu hạn + `repeat({ delay })`** khi muốn đợi request hoàn tất rồi mới nghỉ một khoảng. Không dùng `concatMap` nếu không muốn hàng đợi, không dùng `switchMap` để vô tình hủy theo dõi request chậm. Cuối cùng, chiến lược thời gian chỉ là một phần: Angular còn cần quản lý subscription, Signal/Store hiển thị state, điểm dừng terminal, timeout, lỗi và chia sẻ vòng polling theo đúng phạm vi.
