# Không dùng complete để thay thế tín hiệu người dùng hủy

Trong Angular, một màn hình có thể đang tải dữ liệu hoặc thực hiện công việc bất đồng bộ khi người dùng nhấn **Hủy**. Nhiều người nhầm rằng chỉ cần gọi `complete()` trên một `Subject` là có thể báo cho mọi luồng liên quan ngừng hoạt động. Với toán tử phổ biến `takeUntil(cancel$)`, cách hiểu đó **không đúng**: `takeUntil` dừng nguồn chính khi *notifier phát một giá trị `next`*, chứ không phải khi notifier chỉ `complete`.

Bài thuộc chương **Lỗi và hoàn tất** của module `ANGULAR_REACTIVE_PROGRAMMING`, nơi Angular kết hợp **Signals** để giữ trạng thái hiện tại, **RxJS** để điều phối sự kiện, tác vụ đồng bộ/bất đồng bộ và đăng ký/hủy đăng ký, cùng **NgRx** để quản lý action, effect và các chuyển trạng thái có thể kiểm thử. Trọng tâm là phân biệt **hoàn tất một luồng** với **ý định hủy của người dùng**, không suy diễn rằng việc client ngừng nghe tương đương việc backend đã hủy giao dịch.

## 1. Bốn khái niệm cần tách bạch

Trước khi viết code, hãy trả lời: **ai phát tín hiệu, nó có ý nghĩa gì, và ai nhận tín hiệu?**

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **`next(value)`** | Luồng đang phát một giá trị hoặc sự kiện | Người dùng bấm Hủy → `cancel$.next()` |
| **`complete()`** | Một nguồn đã kết thúc bình thường, sẽ không phát giá trị mới | HTTP GET trả response rồi complete; một job Observable kết thúc |
| **`error(err)`** | Một nguồn kết thúc vì lỗi, không phát `complete` sau đó | HTTP trả lỗi mạng; toán tử báo timeout |
| **`unsubscribe()`** | Một subscription cụ thể dừng quan sát; chạy teardown nếu nguồn có | Component rời trang, hủy một subscription HTTP |

Một hành động **Hủy** của người dùng là **sự kiện nghiệp vụ/UI có thời điểm xảy ra**. Còn `complete` nói rằng **nguồn phát đã kết thúc**. Hai thứ không tương đương, dù trong một pipeline hủy có thể dẫn tới observable kết quả `complete`.

Ví dụ:

```ts
import { Subject } from 'rxjs';

const cancelClicks$ = new Subject<void>();

cancelClicks$.subscribe({
  next: () => console.log('Có sự kiện hủy'),
  complete: () => console.log('Nguồn sự kiện hủy đã kết thúc')
});

cancelClicks$.complete();

// Chỉ in: Nguồn sự kiện hủy đã kết thúc
// Không có "Có sự kiện hủy".
```

Cách đặt tên `cancelClicks$` càng cho thấy vấn đề: hoàn tất stream lắng nghe click **không có nghĩa đã có một click**.

## 2. `takeUntil(notifier$)` thực sự nghe điều gì?

`takeUntil(notifier$)` cho các giá trị từ **nguồn chính** đi qua cho tới khi **notifier** phát **một lần `next`**. Khi notifier phát giá trị đó, đầu ra của `takeUntil` lập tức `complete` và ngừng subscription tới nguồn chính.

```text
Nguồn chính:      ---1---2---3---4---5---...
Notifier:         ----------CANCEL
takeUntil:        ---1---2|
                             | = đầu ra complete
```

Dấu `CANCEL` là một **lần phát giá trị** của notifier, không phải lời gọi `notifier.complete()`.

Ví dụ xác định:

```ts
import { Subject, takeUntil } from 'rxjs';

const values$ = new Subject<number>();
const cancel$ = new Subject<void>();

values$.pipe(
  takeUntil(cancel$)
).subscribe({
  next: value => console.log('Nhận:', value),
  complete: () => console.log('Ngừng quan sát')
});

values$.next(1);
values$.next(2);
cancel$.next(); // Đây là tín hiệu hủy.
values$.next(3); // Không đến subscriber.

// Nhận: 1
// Nhận: 2
// Ngừng quan sát
```

Gọi `cancel$.next()` khiến `takeUntil` hoàn tất output **và hủy subscription**. `values$` vẫn là Subject có thể phát cho các consumer khác; ta chỉ dừng **quan sát thông qua pipeline cụ thể**.

### 2.1. Bẫy: chỉ gọi `cancel$.complete()`

```ts
import { Subject, takeUntil } from 'rxjs';

const values$ = new Subject<number>();
const cancel$ = new Subject<void>();

values$.pipe(
  takeUntil(cancel$)
).subscribe({
  next: value => console.log('Nhận:', value),
  complete: () => console.log('Output complete')
});

values$.next(1);
cancel$.complete(); // KHÔNG phải sự kiện hủy với takeUntil.
values$.next(2);

// Nhận: 1
// Nhận: 2
// Không có "Output complete" tại thời điểm cancel$.complete().
```

Tại sao? Vì `takeUntil` đã quan sát notifier và thấy **notifier kết thúc mà chưa từng phát `next`**. Nó hiểu rằng sẽ không có tín hiệu dừng nào từ notifier đó nữa, nên tiếp tục quan sát nguồn chính cho đến khi nguồn chính complete/error hoặc bị hủy bởi cơ chế khác.

Nếu sau đó nguồn chính cũng complete, output mới complete. Việc output complete lúc ấy **không chứng minh** tín hiệu hủy trước đó đã thành công.

### 2.2. Muốn phát tín hiệu Hủy một lần rồi đóng notifier

Nếu notifier chỉ dùng cho **một vòng đời hủy duy nhất**, thứ tự hợp lệ là:

```ts
cancel$.next();     // Báo hủy: takeUntil nhận được tín hiệu.
cancel$.complete(); // Kết thúc chính notifier sau đó.
```

Bước `complete()` thứ hai **không phải** thứ khiến `takeUntil` hủy nguồn. Nó chỉ đóng notifier để không còn sự kiện nào được phát từ đó trong tương lai.

Đừng tái sử dụng chính Subject đã `complete` cho các lần công việc mới. Subject đó không thể phát `next` nữa. Nếu màn hình cho phép **Thử lại** nhiều lần, nên quản lý notifier theo từng lượt hoặc dùng một event stream có vòng đời rõ ràng, không đóng vĩnh viễn nó ở lần hủy đầu.

### 2.3. Notifier rỗng và notifier phát ngay

```ts
import { EMPTY, of, takeUntil } from 'rxjs';

of(1, 2, 3).pipe(
  takeUntil(EMPTY)
).subscribe(value => console.log('A:', value));

// A: 1
// A: 2
// A: 3

of(1, 2, 3).pipe(
  takeUntil(of('cancel'))
).subscribe({
  next: value => console.log('B:', value),
  complete: () => console.log('B hoàn tất')
});

// Chỉ in "B hoàn tất".
```

`EMPTY` chỉ complete, không phát giá trị nên không dừng nguồn. Ngược lại, `of('cancel')` phát `next('cancel')` đồng bộ, khiến đầu ra `takeUntil` hoàn tất trước khi các giá trị từ nguồn chính được chuyển đến.

**Lưu ý về lỗi notifier:** nếu notifier `error` trước khi phát tín hiệu hủy, output của `takeUntil` cũng `error`. Đó là một lỗi, không phải một lần hủy bình thường.

## 3. Hoàn tất bình thường không đồng nghĩa hoàn thành nghiệp vụ

Một HTTP GET thường phát một response rồi `complete`. Nếu dùng `takeUntil(cancel$)`, cả hai con đường sau đều có thể khiến **output** gọi handler `complete`:

1. HTTP thật sự đã trả response và complete.
2. Người dùng phát `cancel$.next()` nên `takeUntil` hoàn tất output **sớm**.

Vì vậy, mẫu sau **sai về ngữ nghĩa**:

```ts
import { takeUntil } from 'rxjs';

// Không khuyến khích.
http.get('/api/reports/R01').pipe(
  takeUntil(cancel$)
).subscribe({
  complete: () => {
    // SAI: complete cũng chạy khi cancel$ đã phát!
    showSuccessMessage();
  }
});
```

`complete` chỉ cho biết Observable **kết thúc theo đường hoàn tất**, không xác nhận kết quả nghiệp vụ thành công. Tương tự, `finalize` có thể chạy sau thành công, lỗi **hoặc unsubscribe**, nên không dùng `finalize` như tín hiệu “đã lưu thành công”.

Cách phân vai đúng:

| Việc cần làm | Vị trí phù hợp |
|---|---|
| Ghi nhận response server hợp lệ | Handler `next` hoặc toán tử `map` chuyển response thành trạng thái thành công |
| Xử lý lỗi HTTP | `catchError`/handler `error`, có phân biệt lỗi mạng và lỗi nghiệp vụ |
| Người dùng hủy | Handler/phương thức nhận **sự kiện hủy** và cập nhật trạng thái `cancelled` |
| Luôn dọn spinner/tài nguyên | `finalize` hoặc thiết kế state lifecycle, nhưng không tự đánh dấu thành công |
| Chấm dứt nghe khi hủy | `takeUntil(cancel$)` với notifier **phát `next`** |
| Chấm dứt nghe khi component destroy | `takeUntilDestroyed`, `toSignal`, `AsyncPipe` hoặc cơ chế vòng đời Angular tương ứng |

Sơ đồ:

```mermaid
flowchart TD
  A["Người dùng bấm Tải"] --> B["Bắt đầu HTTP Observable"]
  B --> C{"Sự kiện nào đến trước?"}
  C -->|"Server trả response"| D["next: dữ liệu / thành công được xác nhận"]
  C -->|"HTTP lỗi"| E["error hoặc trạng thái lỗi"]
  C -->|"Người dùng bấm Hủy"| F["cancel$.next()"]
  F --> G["takeUntil dừng subscription"]
  D --> H["Dọn tài nguyên"]
  E --> H
  G --> H
  G --> I["UI hiển thị Đã hủy theo dõi"]
```

Ở nhánh Hủy, **không** có suy luận “server đã hoàn tất thành công” hoặc “server chắc chắn đã ngừng công việc”.

## 4. `unsubscribe` ngừng theo dõi, không phải một API hủy nghiệp vụ

RxJS `Subscription.unsubscribe()` ngừng gửi thông báo tới subscriber đó và chạy teardown nếu Observable định nghĩa teardown. Với HTTP Observable của Angular, unsubscribe thường khiến phía client hủy yêu cầu HTTP đang được theo dõi, tùy backend HTTP và giai đoạn request. Nhưng **request đã tới server vẫn có thể tiếp tục xử lý**.

Ví dụ đơn giản:

```ts
import { interval } from 'rxjs';

const subscription = interval(1_000).subscribe(value => {
  console.log('Tick:', value);
});

// Trong một handler khác khi không muốn quan sát nữa:
subscription.unsubscribe();
```

Từ thời điểm đó subscriber trên không nhận tick mới. Nhưng đây là một thao tác kỹ thuật trên một subscription, **không tự thể hiện lý do** là “người dùng chủ động hủy”, “component bị destroy” hay “đổi bộ lọc”.

### Promise có thể vẫn đang chạy

```ts
import { from } from 'rxjs';

let resolveTask!: (value: string) => void;

const task = new Promise<string>(resolve => {
  resolveTask = resolve;
});

const subscription = from(task).subscribe(value => {
  console.log('Kết quả:', value);
});

subscription.unsubscribe();
resolveTask('Đã xong');

// Không in "Kết quả: Đã xong", nhưng Promise đã resolve.
```

`from(promise)` không cung cấp cách hủy công việc Promise đã khởi động chỉ bằng unsubscribe. Nếu sử dụng `fetch`, có thể thiết kế `AbortController` và gọi `controller.abort()` khi hủy, nhưng việc hủy ở browser cũng không đảm bảo backend rollback lệnh đã được nhận.

**Phân biệt ba lớp hủy:**

- **Hủy hiển thị/quan sát:** UI không còn nhận hoặc dùng kết quả.
- **Hủy vận chuyển:** HTTP/browser cố gắng ngừng request hoặc đọc response.
- **Hủy nghiệp vụ:** server nhận lệnh hủy theo hợp đồng riêng, xử lý trạng thái job/giao dịch và xác nhận kết quả.

Ví dụ xuất báo cáo dài hạn: người dùng bấm “Hủy tạo báo cáo” có thể đòi hỏi `POST /api/reports/R01/cancel` để backend dừng job. Chỉ unsubscribe khỏi `GET /api/reports/R01/status` **không hủy** job báo cáo. Nếu người dùng chỉ bấm “Đóng màn hình theo dõi”, dừng polling là đủ và không nhất thiết phải gửi command hủy job.

## 5. Không dùng `complete` của Subject để phát lệnh đến mọi consumer

`Subject<T>` vừa là Observable cho người quan sát, vừa là nơi chủ sở hữu có thể gọi `next`, `error`, `complete`. Gọi `complete` kết thúc **toàn bộ nguồn Subject**; về sau consumer mới subscribe có thể nhận `complete` ngay mà không có các giá trị đã phát trước đó.

```ts
import { Subject } from 'rxjs';

const events$ = new Subject<string>();

events$.subscribe({
  next: event => console.log('A:', event),
  complete: () => console.log('A: nguồn kết thúc')
});

events$.next('started');
events$.complete();
events$.next('cancelled'); // Không được phát.

events$.subscribe({
  next: event => console.log('B:', event),
  complete: () => console.log('B: nguồn kết thúc')
});

// A: started
// A: nguồn kết thúc
// B: nguồn kết thúc
```

Một service chia sẻ Subject giữa nhiều component **không nên `complete()`** chỉ vì một component phát sự kiện hủy. Hành động đó có thể kết thúc kênh giao tiếp của những component khác.

Nếu cần gửi **một sự kiện hủy có kiểu**, gửi bằng `next`:

```ts
import { Subject } from 'rxjs';

type WorkflowEvent =
  | { type: 'started'; requestId: string }
  | { type: 'cancel-requested'; requestId: string }
  | { type: 'cancel-confirmed'; requestId: string };

const eventsSubject = new Subject<WorkflowEvent>();
const events$ = eventsSubject.asObservable();

// Chủ sở hữu của Subject:
eventsSubject.next({
  type: 'cancel-requested',
  requestId: 'req-01'
});
```

Ví dụ phân biệt **người dùng yêu cầu hủy** với **backend xác nhận đã hủy**. Hai sự kiện có thể cách nhau bởi một HTTP request, và không được giả định rằng `cancel-requested` lập tức có nghĩa `cancel-confirmed`.

## 6. Angular: nút Tải, nút Hủy, Signal và RxJS

Tình huống cụ thể: component tải một báo cáo từ API. Người dùng có thể:

- Bấm **Tải** để bắt đầu.
- Bấm **Hủy tải** khi HTTP chưa có response; việc này chỉ hủy **việc nhận bản tải xuống**, không phải hủy job backend.
- Bấm **Tải lại** sau một lần hủy hoặc lỗi.
- Rời component, khiến mọi subscription thuộc component phải được dọn.

### 6.1. Mô hình trạng thái tường minh

Trạng thái UI có thể biểu diễn bằng một union type thay vì nhiều boolean mâu thuẫn:

```ts
interface Report {
  id: string;
  title: string;
}

type DownloadState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; report: Report }
  | { kind: 'error'; message: string }
  | { kind: 'cancelled' };
```

`success` phải xuất phát từ **response API hợp lệ**; `cancelled` xuất phát từ **ý định Hủy**. Một lệnh `complete()` tự thân không mang đủ thông tin để phân biệt hai trạng thái ấy.

### 6.2. Component với `takeUntil` đặt trong inner

```ts
import { HttpClient } from '@angular/common/http';
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, exhaustMap, map, of, takeUntil
} from 'rxjs';

interface Report {
  id: string;
  title: string;
}

type DownloadState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; report: Report }
  | { kind: 'error'; message: string }
  | { kind: 'cancelled' };

@Component({
  selector: 'app-report-download',
  standalone: true,
  template: `
    <button type="button" (click)="start()"
      [disabled]="state().kind === 'loading'">
      Tải
    </button>
    <button type="button" (click)="cancel()"
      [disabled]="state().kind !== 'loading'">
      Hủy tải
    </button>

    @switch (state().kind) {
      @case ('idle') { <p>Chưa tải báo cáo.</p> }
      @case ('loading') { <p>Đang tải...</p> }
      @case ('cancelled') { <p>Đã hủy theo dõi lượt tải.</p> }
      @case ('error') { <p>{{ errorMessage() }}</p> }
      @case ('success') { <p>{{ reportTitle() }}</p> }
    }
  `
})
export class ReportDownloadComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private readonly startRequests$ = new Subject<void>();
  private readonly cancelRequests$ = new Subject<void>();

  readonly state = signal<DownloadState>({ kind: 'idle' });

  readonly errorMessage = () => {
    const current = this.state();
    return current.kind === 'error' ? current.message : '';
  };

  readonly reportTitle = () => {
    const current = this.state();
    return current.kind === 'success' ? current.report.title : '';
  };

  constructor() {
    this.startRequests$.pipe(
      exhaustMap(() => {
        this.state.set({ kind: 'loading' });

        return this.http.get<Report>('/api/reports/R01').pipe(
          map(report => ({ kind: 'success', report } as const)),
          catchError(() =>
            of({ kind: 'error', message: 'Tải báo cáo thất bại' } as const)
          ),
          // Chỉ hủy lần HTTP hiện tại, không kết thúc stream startRequests$.
          takeUntil(this.cancelRequests$)
        );
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(nextState => this.state.set(nextState));
  }

  start(): void {
    if (this.state().kind === 'loading') return;
    this.startRequests$.next();
  }

  cancel(): void {
    if (this.state().kind !== 'loading') return;

    // Tín hiệu hủy là một next, không phải complete.
    this.cancelRequests$.next();
    this.state.set({ kind: 'cancelled' });
  }
}
```

Giả định ứng dụng đã đăng ký `provideHttpClient()` và `GET /api/reports/R01` trả về một object `Report` hợp lệ. Ví dụ cố ý tập trung vào **lượt tải một báo cáo**; ở ứng dụng thật, ID báo cáo nên đến từ route, input hoặc store và được xác nhận quyền truy cập.

**Phân tích thiết kế:**

1. `startRequests$` chứa các lần yêu cầu Tải, không phải một cờ boolean “đang tải”.
2. `exhaustMap` không nhận yêu cầu Tải khác trong lúc HTTP inner vẫn chạy; nó không cần tự tạo hàng đợi.
3. `this.state.set({ kind: 'loading' })` thông báo trạng thái hiện tại tới template.
4. `cancelRequests$.next()` kích hoạt `takeUntil` **bên trong** inner, khiến HTTP subscription hiện tại bị dừng. Lúc đó `exhaustMap` quay về trạng thái sẵn sàng nhận lần Tải kế tiếp.
5. `this.state.set({ kind: 'cancelled' })` là chuyển đổi **UI state** do người dùng yêu cầu. Không dựa vào `complete` của HTTP làm bằng chứng đã hủy.
6. `catchError` nằm trong inner để lỗi một lần tải không làm chết toàn bộ luồng `startRequests$`.
7. `takeUntilDestroyed(this.destroyRef)` xử lý **vòng đời component**, khác với nút Hủy của người dùng.

**Vì sao không gọi `cancelRequests$.complete()` ở phương thức `cancel()`?** Vì component còn cho phép Tải lại. Nếu Subject bị complete, lần bấm Hủy thứ hai không thể phát `next`; lượt tải tiếp theo sẽ không còn bị hủy bằng notifier đó. Trong phiên bản này, `cancelRequests$` sống cùng component và được dùng cho từng lần hủy khi có inner đang chạy.

Nếu muốn một notifier chỉ dùng một lần cho mỗi request, có thể tạo Subject riêng cho **mỗi lượt** và hoàn tất notifier sau khi phát `next`. Đó là một thiết kế khác, nhưng phải đảm bảo không lấy nhầm notifier của lượt cũ.

### 6.3. Kết quả cũ và trạng thái bị hủy

Khi `takeUntil(cancelRequests$)` hủy subscription HTTP trước khi response đến, response từ subscription đó không được đẩy tới subscriber cuối để ghi đè `cancelled`. Tuy nhiên, nếu response đã được xử lý **trước sự kiện Hủy**, trạng thái có thể đã chuyển thành `success` và `cancel()` sẽ không làm gì vì chỉ cho hủy khi `loading`.

Khi cần phân biệt nhiều request, thêm `requestId` vào state và đối chiếu response với request hiện hành. Điều này đặc biệt quan trọng khi nhiều API, Effect hoặc nhiều màn hình cùng ghi vào một state dùng chung.

## 7. Vị trí `takeUntil` trong higher-order pipeline là quyết định kiến trúc

Đây là lỗi quan trọng hơn việc quên `next`: **đặt `takeUntil` ở ngoài hay ở trong `switchMap`/`exhaustMap` có ý nghĩa khác nhau.**

### 7.1. Đặt ngoài: Hủy toàn bộ pipeline và không thể Tải lại qua cùng subscription

```ts
import { Subject, switchMap, takeUntil } from 'rxjs';

const start$ = new Subject<void>();
const cancel$ = new Subject<void>();

const subscription = start$.pipe(
  switchMap(() => http.get('/api/report')),
  takeUntil(cancel$)
).subscribe();

// Khi cancel$.next() xảy ra:
// takeUntil hoàn tất toàn bộ output và dọn cả subscription start$.
// start$.next() sau đó không còn khởi động HTTP trong subscription này.
```

Cách đặt ngoài phù hợp nếu yêu cầu thực sự là **dừng hẳn toàn bộ vòng quan sát** và sẽ không dùng lại subscription đó. Nhưng với nút **Hủy lượt hiện tại rồi Tải lại**, cách này sai yêu cầu.

### 7.2. Đặt trong: chỉ hủy tác vụ hiện tại, outer vẫn nhận sự kiện mới

```ts
const subscription = start$.pipe(
  switchMap(() =>
    http.get('/api/report').pipe(
      takeUntil(cancel$)
    )
  )
).subscribe();

// cancel$.next(): hủy inner HTTP hiện tại.
// start$.next() sau đó: outer vẫn còn sống, tạo inner mới.
```

Tương tự, nếu muốn ưu tiên request đầu trong lúc bận, có thể thay `switchMap` bằng `exhaustMap` nhưng **giữ `takeUntil(cancel$)` trong inner**. Đừng chuyển toán tử hủy ra ngoài chỉ để code ngắn hơn mà không xét vòng đời.

**Đặc biệt với `concatMap`:** nếu đã xếp hàng nhiều công việc, cancel inner hiện tại không tự xóa các công việc đã đệm trong `concatMap`. Sau khi inner complete do hủy, `concatMap` có thể chạy ngay công việc kế tiếp trong hàng đợi. Muốn “hủy cả hàng đợi” phải thiết kế cơ chế dừng phiên/queue riêng. `takeUntil` ở inner không làm điều đó.

### 7.3. Outer complete không luôn dừng inner đang chạy

Một nhầm lẫn khác: “Khi outer `Subject` complete, mọi HTTP do `mergeMap`/`concatMap`/`switchMap`/`exhaustMap` sinh ra sẽ tự hủy ngay.”

Thực tế các toán tử làm phẳng thường cho inner hiện hoạt tiếp tục tới khi kết thúc trước khi output complete (trừ khi downstream bị unsubscribe hoặc toán tử có chính sách chuyển/cancel inner). Ví dụ:

```ts
import { Subject, exhaustMap } from 'rxjs';

const outer$ = new Subject<void>();
const inner$ = new Subject<number>();

let completed = false;

outer$.pipe(
  exhaustMap(() => inner$)
).subscribe({
  complete: () => { completed = true; }
});

outer$.next();
outer$.complete();

console.log(completed); // false: inner$ còn sống.

inner$.complete();
console.log(completed); // true
```

Vì vậy **không dùng `outer.complete()` như một thủ tục hủy inner đang hoạt động**. Nếu cần dừng ngay, hãy dùng notifier `next` với toán tử đúng vị trí hoặc unsubscribe vòng quan sát ở nơi sở hữu nó.

## 8. Khi nào dùng `takeUntilDestroyed` thay vì tự tạo `destroy$`?

Trước đây, nhiều component Angular tự tạo:

```ts
private readonly destroy$ = new Subject<void>();

ngOnDestroy(): void {
  this.destroy$.next();
  this.destroy$.complete();
}
```

Trong các bản Angular hỗ trợ `@angular/core/rxjs-interop`, `takeUntilDestroyed` thường rõ hơn:

```ts
import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';

@Component({
  selector: 'app-counter',
  standalone: true,
  template: `<p>Theo dõi hoạt động</p>`
})
export class CounterComponent {
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    interval(1_000).pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(value => console.log('Tick:', value));
  }
}
```

`takeUntilDestroyed` dọn subscription khi component bị hủy. Nó **không** có nghĩa “người dùng đã nhấn Hủy”; đôi khi người dùng rời trang không phải vì muốn hủy tác vụ nghiệp vụ. Ví dụ nếu một đơn hàng đã được gửi đi, backend có thể đang xử lý dù component checkout biến mất.

Các cơ chế nên phân biệt:

| Nguồn dừng | Cách mô hình hóa | Ý nghĩa |
|---|---|---|
| Người dùng bấm Hủy trong màn hình | Event stream `cancel$` phát `next`, hoặc handler chủ động gọi unsubscribe phù hợp | Dừng thao tác/quan sát theo yêu cầu UI |
| Component bị destroy | `takeUntilDestroyed`, `toSignal`, `AsyncPipe` hoặc teardown hợp lệ | Dọn tài nguyên thuộc vòng đời component |
| API trả đủ dữ liệu | Nguồn HTTP tự `complete` | Công việc tải phía client hoàn tất |
| Job trên backend xác nhận bị hủy | Response/event có trạng thái `CANCELLED` có thẩm quyền | Hủy nghiệp vụ đã được xác nhận |
| User logout hoặc phiên không hợp lệ | Luồng phiên phát sự kiện hoặc chuyển state có kiểu | Dừng các tác vụ theo chính sách bảo mật và quyền |

Nếu dùng một notifier cho nhiều nguyên nhân, đừng làm mất thông tin nguyên nhân khi UX hoặc nghiệp vụ cần phân biệt chúng.

## 9. Event, state và cancellation trong Signals và NgRx

### 9.1. Signal lưu trạng thái hiện tại, không thay thế một lần phát event

`signal<boolean>(false)` có thể biểu diễn `isLoading`, còn `signal<'idle' | 'cancelled'>(...)` có thể biểu diễn trạng thái hiện tại của UI. Nhưng việc lặp lại `set(true)` không được thiết kế để bảo toàn **mỗi lần người dùng nhấn Hủy** như một event riêng lẻ.

Đừng dùng `effect(() => { if (cancelFlag()) ... })` để phát các command quan trọng chỉ dựa trên boolean mà không có chiến lược nhận diện mỗi lần xảy ra. Với nút Hủy, xử lý trong handler `cancel()` hoặc một luồng sự kiện có quyền sở hữu rõ ràng thường minh bạch hơn; sau đó cập nhật Signal để template đọc trạng thái đã xử lý.

Một sơ đồ trách nhiệm:

```text
Người dùng bấm Hủy
    → sự kiện cancelRequested (mỗi lần xảy ra)
    → dừng subscription hoặc gọi API hủy nghiệp vụ
    → cập nhật Signal/Store: trạng thái hiện tại
    → template hiển thị thông báo phù hợp
```

### 9.2. NgRx: action Hủy phải là action, không phải `complete` trên `Actions`

Trong NgRx, `Actions` là dòng các action được dispatch. Không bao giờ gọi `complete()` trên kênh `Actions` để thông báo một người dùng muốn hủy lượt tải. Thay vào đó, dispatch action có ý nghĩa:

```ts
import { createAction, props } from '@ngrx/store';

export const reportLoadRequested = createAction(
  '[Report] Load Requested',
  props<{ reportId: string; requestId: string }>()
);

export const reportLoadCancelled = createAction(
  '[Report] Load Cancelled',
  props<{ requestId: string }>()
);

export const reportLoadSucceeded = createAction(
  '[Report API] Load Succeeded',
  props<{ requestId: string; title: string }>()
);

export const reportLoadFailed = createAction(
  '[Report API] Load Failed',
  props<{ requestId: string; message: string }>()
);
```

Một Effect có thể hủy **inner HTTP hiện tại** khi nhận action `reportLoadCancelled` có cùng `requestId`:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, filter, map, of, switchMap, takeUntil
} from 'rxjs';

import {
  reportLoadRequested,
  reportLoadCancelled,
  reportLoadSucceeded,
  reportLoadFailed
} from './report.actions';

interface ReportResponse {
  title: string;
}

@Injectable()
export class ReportEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(reportLoadRequested),
      switchMap(({ reportId, requestId }) =>
        this.http.get<ReportResponse>(
          '/api/reports/' + encodeURIComponent(reportId)
        ).pipe(
          map(report => reportLoadSucceeded({
            requestId,
            title: report.title
          })),
          catchError(() =>
            of(reportLoadFailed({
              requestId,
              message: 'Không tải được báo cáo'
            }))
          ),
          takeUntil(
            this.actions$.pipe(
              ofType(reportLoadCancelled),
              filter(event => event.requestId === requestId)
            )
          )
        )
      )
    )
  );
}
```

Mẫu này đặt `takeUntil` **bên trong `switchMap`**, nên khi action Hủy được dispatch, Effect **chỉ ngừng inner HTTP của lượt hiện tại**; nguồn `Actions` vẫn sống để đón action `reportLoadRequested` sau đó. Việc lọc `requestId` ngăn một action Hủy của lượt khác dừng nhầm request đang chạy.

Trong ứng dụng thực cần đăng ký Effect và cấu hình HttpClient. Ngoài ra, `switchMap` của ví dụ có chủ đích chỉ theo dõi **request mới nhất** trên cùng Effect; khi cần đồng thời nhiều report khác ID, cần chiến lược concurrency theo khóa khác, không tự giả định `switchMap` theo toàn bộ action luôn hợp lệ.

**Reducer** xử lý `reportLoadCancelled` để đưa **UI state** của request tương ứng sang `cancelled`. Không suy diễn điều này từ `complete` của HTTP: reducer không trực tiếp nghe `complete`. Nếu Effect cần báo server đã xác nhận hủy một job dài hạn, đó nên là **action kết quả riêng** sau khi API hủy trả về.

### 9.3. Nếu không có request ID

Với ứng dụng chỉ cho phép một lượt tải tại một thời điểm, một action cancel đơn giản cũng có thể đủ; nhưng khi nhiều component, tab, entity hoặc thao tác đồng thời xuất hiện, ID giúp:

- Nhận biết kết quả nào thuộc lượt nào.
- Hủy đúng lượt và không hủy nhầm công việc khác.
- Tránh response cũ ghi đè trạng thái request mới.
- Kiểm thử sự kiện đến sai thứ tự và quyền sở hữu tác vụ.

Việc đánh dấu `cancelled` trong Store có thể chỉ phản ánh **ý định client dừng quan sát**. Nó không đồng nghĩa server chắc chắn ngừng một command có tác dụng phụ.

## 10. Trường hợp `firstValueFrom` làm lộ ra sự khác biệt

`firstValueFrom(source$)` tạo Promise sẽ resolve với **giá trị `next` đầu tiên**. Nếu `source$` complete mà chưa phát giá trị nào, Promise mặc định **reject với `EmptyError`**.

```ts
import { Subject, firstValueFrom, takeUntil } from 'rxjs';

const response$ = new Subject<string>();
const cancel$ = new Subject<void>();

const resultPromise = firstValueFrom(
  response$.pipe(takeUntil(cancel$))
);

cancel$.next();

resultPromise.catch(error => {
  console.log(error.name); // EmptyError
});
```

Trong ví dụ này, `takeUntil` hoàn tất output vì người dùng phát Hủy, nhưng `firstValueFrom` không có dữ liệu để resolve. Nó reject với `EmptyError`; điều này **không có nghĩa nguồn HTTP đã lỗi**.

Nếu nghiệp vụ cho phép không có kết quả, có thể dùng `firstValueFrom` với `defaultValue` thích hợp, nhưng phải giữ ranh giới **hủy** và **kết quả rỗng** rõ ràng. Ví dụ:

```ts
import { firstValueFrom, takeUntil } from 'rxjs';

const result = await firstValueFrom(
  response$.pipe(takeUntil(cancel$)),
  { defaultValue: null }
);

// null có thể là do hủy trước khi có dữ liệu, hoặc nguồn tự
// hoàn tất rỗng. Cần thêm tín hiệu/kiểu để phân biệt nếu nghiệp vụ cần.
```

Đừng bắt mọi `EmptyError` rồi tự gắn nhãn “người dùng hủy”. Một HTTP source có thể complete rỗng vì điều kiện khác, hoặc một operator upstream lọc mất tất cả giá trị.

## 11. Các tình huống sai và cách sửa

| Cách làm dễ sai | Hệ quả | Hướng đúng |
|---|---|---|
| `cancel$.complete()` để dừng `takeUntil(cancel$)` | **Không có `next`**, nguồn chính vẫn tiếp tục | `cancel$.next()`; có thể complete notifier sau đó nếu chỉ dùng một lượt |
| `complete` handler cập nhật UI thành `success` | Hủy bằng `takeUntil` cũng khiến output complete | Cập nhật thành công từ response/action có thẩm quyền |
| Dùng `finalize(() => markSuccess())` | `finalize` chạy cả khi error và unsubscribe | Chỉ dùng `finalize` cho cleanup; phân loại kết quả riêng |
| Gọi `sharedSubject.complete()` khi một màn hình rời đi | Kết thúc kênh chung của consumer khác | Chỉ unsubscribe của consumer hoặc dọn theo component |
| Đặt `takeUntil(cancel$)` **ngoài** `switchMap` rồi muốn thử lại | Hủy luôn outer subscription, không nghe start mới | Đặt `takeUntil` trong inner nếu muốn hủy một lượt |
| Reuse một `Subject` đã complete cho nhiều lượt Hủy | Các lời gọi `next` về sau vô hiệu | Notifier sống trong feature hoặc tạo notifier riêng từng lượt |
| Dùng `takeWhile(() => !cancelled)` để dừng ngay | Predicate chỉ được xét khi nguồn lại phát | `takeUntil(cancel$)` với event `next` |
| Tưởng unsubscribe `from(Promise)` hủy tác vụ | Promise có thể tiếp tục | Cơ chế hủy thực như `AbortController` nếu nguồn hỗ trợ |
| Tưởng hủy HTTP POST đồng nghĩa rollback | Server có thể vẫn xử lý lệnh đã nhận | API hủy nghiệp vụ, đối chiếu trạng thái, idempotency |
| Dispatch action hủy nhưng không lọc theo request | Có thể hủy nhầm request khác | Gắn `requestId`/entity key vào action và effect |

### Dừng do predicate khác với dừng do event

`takeWhile(value => value.status !== 'DONE')` kiểm tra **dữ liệu vừa phát** và có thể tự dừng khi thấy trạng thái cuối. `takeUntil(cancel$)` phản ứng với **sự kiện độc lập** do user/feature phát. Đây là hai tín hiệu khác bản chất; có thể kết hợp chúng trong cùng pipeline để xử lý cả điều kiện server hoàn tất lẫn người dùng Hủy, nhưng không dùng một cơ chế để giả lập cơ chế kia.

## 12. Kiểm thử: phân biệt notifier complete và notifier next

Chủ đề này rất phù hợp với kiểm thử đơn vị vì `Subject` phát đồng bộ, không cần đợi timer.

### 12.1. Notifier chỉ complete không hủy nguồn

```ts
import { Subject, takeUntil } from 'rxjs';

describe('takeUntil và cancel notifier', () => {
  it('không ngừng nguồn khi notifier chỉ complete', () => {
    const source$ = new Subject<number>();
    const cancel$ = new Subject<void>();
    const values: number[] = [];
    let outputCompleted = false;

    source$.pipe(takeUntil(cancel$)).subscribe({
      next: value => values.push(value),
      complete: () => { outputCompleted = true; }
    });

    source$.next(1);
    cancel$.complete();
    source$.next(2);

    expect(values).toEqual([1, 2]);
    expect(outputCompleted).toBeFalse();

    source$.complete();
    expect(outputCompleted).toBeTrue();
  });
});
```

Test này trực tiếp bắt lỗi hiểu nhầm “notifier complete là hủy”. Nguồn còn phát `2` sau khi notifier complete, nên kết luận không thể mơ hồ.

### 12.2. Notifier next thật sự dừng nguồn

```ts
import { Subject, takeUntil } from 'rxjs';

it('ngừng nhận và complete output khi cancel phát next', () => {
  const source$ = new Subject<number>();
  const cancel$ = new Subject<void>();
  const values: number[] = [];
  let outputCompleted = false;

  source$.pipe(takeUntil(cancel$)).subscribe({
    next: value => values.push(value),
    complete: () => { outputCompleted = true; }
  });

  source$.next(1);
  cancel$.next();
  source$.next(2);

  expect(values).toEqual([1]);
  expect(outputCompleted).toBeTrue();

  cancel$.complete();
  source$.complete();
});
```

### 12.3. Hủy inner vẫn cho phép chạy lượt tiếp theo

```ts
import { Subject, switchMap, takeUntil } from 'rxjs';

it('hủy inner hiện tại nhưng outer vẫn nhận start tiếp theo', () => {
  const starts$ = new Subject<void>();
  const cancel$ = new Subject<void>();
  const jobs: Subject<number>[] = [];
  const values: number[] = [];

  const subscription = starts$.pipe(
    switchMap(() => {
      const job$ = new Subject<number>();
      jobs.push(job$);
      return job$.pipe(takeUntil(cancel$));
    })
  ).subscribe(value => values.push(value));

  starts$.next();          // Tạo jobs[0].
  jobs[0].next(10);
  cancel$.next();          // Hủy inner jobs[0].
  jobs[0].next(20);        // Không nhận.

  starts$.next();          // Outer còn hoạt động, tạo jobs[1].
  jobs[1].next(30);

  expect(jobs.length).toBe(2);
  expect(values).toEqual([10, 30]);

  subscription.unsubscribe();
});
```

### 12.4. Kiểm thử Angular HTTP theo hai nhánh

Với `HttpTestingController`, có thể giữ request pending để xác minh:

1. Khi bấm Hủy, subscription không còn nhận response, state chuyển sang `cancelled`.
2. Nếu đã hủy ở client, request đã bị đánh dấu cancelled trong testing backend có thể được kiểm tra như thuộc tính của request thử nghiệm; dùng `verify({ ignoreCancelled: true })` nếu bài test chủ động hủy request và muốn chỉ kiểm các request chưa hoàn tất.
3. Bấm Tải lại tạo request mới; lỗi hoặc thành công ở lượt mới vẫn được xử lý.
4. Nếu request hoàn tất **trước** thao tác Hủy, UI giữ `success` chứ không tự đổi thành `cancelled`.
5. Component destroy không giữ subscription; mọi vòng đời được dọn.
6. Trong NgRx, action hủy có `requestId` chỉ hủy request khớp ID; action hủy khác ID không ngắt công việc đang chạy.

Khi cần kiểm tra thứ tự thời gian như Hủy đến ngay trước/sau response, dùng mock Observable có thể điều khiển hoặc `TestScheduler`/marble tests. **Không dùng `complete` callback làm giả lập “user cancel” trong test** vì như vậy chỉ kiểm một con đường kết thúc, không kiểm sự kiện thật.

## 13. Bài tập tự thực hành

### Bài A — Dự đoán output

Xét đoạn code:

```ts
import { Subject, takeUntil } from 'rxjs';

const data$ = new Subject<number>();
const stop$ = new Subject<void>();
const received: number[] = [];

data$.pipe(takeUntil(stop$)).subscribe(value => received.push(value));

data$.next(1);
stop$.complete();
data$.next(2);
data$.complete();
```

**Câu hỏi:** `received` là gì? Vì sao?

<details>
<summary>Đáp án bài A</summary>

`received` là `[1, 2]`. `stop$.complete()` chỉ đóng notifier, không phát `next` nên `takeUntil` không hủy nguồn. Sau đó `data$.next(2)` vẫn đến subscriber. Đến `data$.complete()`, output mới complete bình thường.

</details>

### Bài B — Sửa handler Hủy

Đoạn code:

```ts
const stop$ = new Subject<void>();

data$.pipe(takeUntil(stop$)).subscribe({
  complete: () => console.log('Đã lưu thành công')
});

function cancel() {
  stop$.complete();
}
```

Hãy nêu **hai lỗi ngữ nghĩa** và đề xuất sửa.

<details>
<summary>Đáp án bài B</summary>

**Lỗi 1:** `stop$.complete()` không hủy nguồn vì notifier chưa phát `next`; cần `stop$.next()`. Với notifier dùng một lượt có thể `complete()` sau `next()`, nhưng không tái sử dụng Subject đã complete.

**Lỗi 2:** callback `complete` không thể xác định “đã lưu thành công”: nó cũng chạy khi `takeUntil` hủy. Chỉ xác nhận lưu thành công khi API trả response hợp lệ, và xử lý `cancelled` riêng từ ý định người dùng. `finalize` chỉ dành cho cleanup.

</details>

### Bài C — Hủy lượt hiện tại nhưng còn cho phép Tải lại

Có một luồng `loadClicks$` phát mỗi lần nhấn Tải, `cancelClicks$` phát khi nhấn Hủy, còn `api.load()` trả Observable HTTP.

Hãy chọn vị trí `takeUntil(cancelClicks$)` để lần Hủy chỉ dừng HTTP hiện tại, không kết thúc `loadClicks$`.

<details>
<summary>Gợi ý bài C</summary>

```ts
import { switchMap, takeUntil } from 'rxjs';

const result$ = loadClicks$.pipe(
  switchMap(() =>
    api.load().pipe(
      takeUntil(cancelClicks$)
    )
  )
);
```

Đặt `takeUntil` trong inner; nguồn outer vẫn có thể nhận một lần nhấn Tải khác sau khi hủy. Nếu dùng `takeUntil` ngoài `switchMap`, nó có thể hoàn tất toàn bộ output, ngừng lắng nghe `loadClicks$`.

</details>

### Bài D — Đóng màn hình có phải là hủy job server không?

Một ứng dụng bắt đầu xuất file lớn bằng `POST /api/reports`, nhận `jobId` rồi theo dõi `GET /api/reports/{jobId}/status`. Người dùng bấm **Đóng cửa sổ theo dõi**, và một người khác bấm **Hủy tạo báo cáo**.

Hãy mô tả hai luồng hành động khác nhau và trạng thái nào có thể coi là có thẩm quyền.

<details>
<summary>Gợi ý bài D</summary>

- **Đóng cửa sổ theo dõi:** unsubscribe polling/status stream ở component; job backend có thể vẫn tiếp tục. UI không được ghi rằng job đã bị hủy.
- **Hủy tạo báo cáo:** gửi một **command hủy nghiệp vụ** tới backend (ví dụ endpoint cancel do hệ thống quy định), theo dõi kết quả và chỉ xác nhận job `CANCELLED` khi server trả trạng thái có thẩm quyền. Nếu request hủy bị mất phản hồi, cần tra lại trạng thái job thay vì tự suy diễn kết quả.
- NgRx/Signal có thể lưu `cancelRequested`, `cancelling` và `cancelConfirmed` như các trạng thái khác nhau nếu luồng nghiệp vụ cần.

</details>

## 14. Checklist trước khi triển khai nút Hủy

- [ ] Đã định nghĩa Hủy là **đóng UI**, **ngừng nhận HTTP response**, hay **hủy công việc trên server**?
- [ ] Nếu dùng `takeUntil(cancel$)`, notifier có **phát `next`** hay chỉ `complete`?
- [ ] Subject hủy được dùng cho một lượt hay nhiều lượt? Có vô tình complete rồi tái sử dụng không?
- [ ] `takeUntil` được đặt trong inner để hủy một lượt, hay ngoài để kết thúc cả pipeline? Có đúng yêu cầu Tải lại không?
- [ ] Thành công được xác nhận từ **response/action nghiệp vụ**, không dựa vào `complete`/`finalize`?
- [ ] Lỗi từ HTTP và hành động người dùng Hủy đã được phân biệt trong state chưa?
- [ ] Subscription của component được dọn bằng `takeUntilDestroyed`, `toSignal` hoặc `AsyncPipe` khi phù hợp?
- [ ] Có yêu cầu nào phải tiếp tục khi component bị destroy? Tác vụ đó đã có owner phù hợp bên ngoài UI chưa?
- [ ] Nếu HTTP đã gửi tới server, đã tránh kết luận unsubscribe là rollback chưa?
- [ ] Với Promise/fetch, có cơ chế `AbortController` hoặc contract hủy thực tế khi cần không?
- [ ] NgRx action Hủy có `requestId`/entity key để không hủy nhầm request khác không?
- [ ] Có thử tình huống Hủy đến trước response, sau response, trong lúc retry, và sau khi Tải lại không?
- [ ] Đã kiểm thử rõ sự khác biệt giữa `notifier.next()` và `notifier.complete()` chưa?

**Ghi nhớ:** **`complete()` nói rằng một Observable đã kết thúc; nó không tự mô tả sự kiện người dùng Hủy.** Với `takeUntil(cancel$)`, phải có **`cancel$.next()`** để tạo tín hiệu dừng. Đặt toán tử hủy đúng vòng đời (một inner hay cả phiên), dọn subscription Angular độc lập với hành động Hủy, và dùng Signals/NgRx để biểu diễn kết quả có ngữ nghĩa rõ. Cuối cùng, hủy theo dõi ở client **không đồng nghĩa** đã hủy tác vụ trên server.
