# Timer dùng cho polling, đếm ngược và làm mới có điều kiện

Trong Angular, một bộ đếm thời gian có thể phục vụ nhiều mục đích: đếm ngược tới hạn đăng ký, định kỳ lấy trạng thái tác vụ từ API, hoặc làm mới dữ liệu chỉ khi người dùng đang mở màn hình. Cùng dùng đồng hồ, nhưng **quy tắc phát, hủy và chấp nhận kết quả** của mỗi loại khác nhau. Nếu chỉ dùng `setInterval()` hoặc `interval()` mà chưa xác định vòng đời, hệ thống có thể gọi API chồng lên nhau, tiếp tục tải khi tab bị ẩn, hiển thị thời gian sai khi trình duyệt tạm ngưng hoặc để subscription sống sau khi component bị hủy.

Bài thuộc chương **Thời gian và scheduler** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và sự kiện trong Angular bằng Signals, RxJS và NgRx; phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu lỗi thời và kiểm thử chuyển đổi trạng thái. Ta sẽ thiết kế timer như một **nguồn Observable có hợp đồng thời gian**, sau đó kết hợp với trạng thái, HTTP, điều kiện làm mới và công cụ kiểm thử thời gian ảo.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn `timer` hoặc `interval` dựa trên yêu cầu “chạy ngay”, “chạy sau một lần” hoặc “lặp định kỳ”.
2. Phân biệt **nhịp kích hoạt** (tick) với **thời điểm kết thúc tác vụ** (HTTP response), tránh request chồng nhau.
3. Chọn `exhaustMap`, `switchMap`, `concatMap` hoặc `mergeMap` theo chính sách cho phép bỏ qua, hủy, xếp hàng hoặc chạy song song.
4. Đếm ngược theo **deadline thực tế** thay vì cộng/trừ số tick, kể cả khi trình duyệt làm chậm timer.
5. Dừng hoặc khởi động lại polling khi điều kiện UI, kết nối hay vòng đời màn hình thay đổi.
6. Quản lý subscription bằng `AsyncPipe`, `toSignal`, `takeUntilDestroyed` hoặc NgRx Effect tùy chủ sở hữu nguồn.
7. Kiểm thử polling, pause/resume, hủy HTTP và đếm ngược bằng thời gian điều khiển được.

## 2. Phân biệt `timer`, `interval` và scheduler

Cùng là Observable của RxJS, nhưng cách bắt đầu phát khác nhau:

| Cách tạo | Phát lần đầu | Các lần sau | Tự hoàn tất? | Tình huống điển hình |
| --- | --- | --- | --- | --- |
| `timer(5000)` | Sau khoảng 5 giây, phát `0` | Không | Có, sau một giá trị | Trì hoãn một sự kiện hoặc timeout đơn giản. |
| `interval(5000)` | Sau khoảng 5 giây, phát `0` | Mỗi khoảng 5 giây, tăng thành `1`, `2`… | Không | Tick định kỳ khi không cần phát ngay. |
| `timer(0, 5000)` | Phát `0` sau khi được scheduler lên lịch với độ trễ 0 | Mỗi khoảng 5 giây, phát `1`, `2`… | Không | Polling ngay lúc mở màn hình rồi lặp. |
| `timer(2000, 5000)` | Khoảng 2 giây sau subscription | Mỗi khoảng 5 giây tiếp theo | Không | Trì hoãn tick đầu nhưng giữ chu kỳ lâu dài. |

Ví dụ:

```ts
import { interval, timer, take } from 'rxjs';

timer(2000).subscribe(value => console.log('một lần', value));
// Sau khoảng 2 giây: 0, rồi complete.

interval(1000).pipe(take(3)).subscribe(console.log);
// Sau khoảng 1, 2, 3 giây: 0, 1, 2; rồi complete.

timer(0, 1000).pipe(take(3)).subscribe(console.log);
// Tick đầu được lên lịch ngay, sau khoảng 1 và 2 giây có tick tiếp.
// Phát 0, 1, 2 rồi complete.
```

**Lưu ý:** `timer(0, 1000)` không bảo đảm callback chạy đồng bộ ngay trong dòng `subscribe()`; scheduler mặc định phải lên lịch việc phát. Nó cũng **không bảo đảm độ chính xác tuyệt đối** tới từng mili giây. Trình duyệt, tải CPU, tab nền và event loop có thể làm callback đến trễ.

### 2.1. Timer khởi động khi subscribe

`timer(...)` và `interval(...)` là nguồn Observable **cold** theo cách dùng thông thường: tạo biến `const ticks$ = timer(0, 1000)` chưa bắt đầu timer. Khi có subscription, mỗi subscriber độc lập có thể tạo lịch tick của riêng mình.

```ts
const ticks$ = timer(0, 1000);

const subA = ticks$.subscribe(value => console.log('A', value));
const subB = ticks$.subscribe(value => console.log('B', value));

// Hai subscription độc lập có lịch của riêng chúng.
subA.unsubscribe();
subB.unsubscribe();
```

Unsubscribe sẽ giải phóng việc lên lịch thuộc subscription đó. Một template dùng `AsyncPipe` có thể giữ và dọn subscription; khi muốn nhiều consumer dùng **một** nguồn chung, cần cân nhắc `share`/`shareReplay` hoặc service sở hữu lịch tick.

### 2.2. Scheduler quyết định cách lên lịch, không tạo bảo đảm thời gian thực

RxJS `timer` và `interval` dùng `asyncScheduler` theo mặc định, có thể truyền scheduler khác khi có nhu cầu đặc biệt hoặc khi kiểm thử. Scheduler kiểm soát **khi nào công việc được lên lịch, cách công việc được thực thi và cách đọc thời gian**. Nó không làm hệ điều hành hay mạng đảm bảo một request kết thúc trong khoảng cố định.

| Scheduler | Ý nghĩa thực tế | Khi cân nhắc dùng |
| --- | --- | --- |
| `asyncScheduler` | Lên lịch công việc theo thời gian, mặc định cho timer/interval. | Polling, delay và các tác vụ có khoảng thời gian. |
| `animationFrameScheduler` | Gắn việc lên lịch với nhịp vẽ khung hình của trình duyệt. | Cập nhật UI liên quan animation; không dùng làm đồng hồ chuẩn cho deadline. |
| `asapScheduler` | Lên lịch bất đồng bộ sớm khi có thể, không phải đồng hồ định kỳ. | Điều phối thứ tự thực thi ngắn hạn, không thay polling theo chu kỳ. |
| `queueScheduler` | Xếp công việc tuần tự trong cùng luồng thực thi theo quy tắc queue. | Điều khiển thứ tự xử lý đồng bộ; không tự chuyển công việc sang luồng CPU khác. |
| `TestScheduler` / virtual time | Mô phỏng thời gian theo frame để kiểm thử. | Xác nhận mốc phát và unsubscribe mà không chờ đồng hồ thật. |

`observeOn` và `subscribeOn` thay đổi ngữ cảnh lên lịch của notifications hoặc subscription; chúng không biến JavaScript trên trình duyệt thành xử lý đa luồng và không thay chính sách hủy HTTP. Chỉ thêm scheduler khi giải quyết một yêu cầu cụ thể về lịch hoặc kiểm thử.

## 3. Polling khác timer đơn thuần ở đâu?

Polling là chu trình **đợi nhịp → bắt đầu request → xử lý kết quả/lỗi → chờ nhịp tiếp theo**, với quy tắc xử lý request chưa hoàn tất.

Ví dụ dashboard muốn tải số tác vụ đang chạy mỗi 15 giây. Nếu viết:

```ts
timer(0, 15_000).subscribe(() => {
  api.getSummary().subscribe(summary => {
    console.log(summary.activeJobs);
  });
});
```

Thì các subscription HTTP được tạo bên trong một `subscribe()` khác, khó quản lý cùng vòng đời. Nếu request kéo dài hơn 15 giây, nhiều request có thể chạy song song hoặc trả về đảo thứ tự. Khi rời trang, dừng subscription timer bên ngoài **không tự động** quản lý tất cả subscription bên trong đã tạo.

Một luồng đúng phải chọn rõ chiến lược cho request đang chạy.

### 3.1. Chính sách khi tick mới đến giữa một HTTP request

Giả sử chu kỳ 10 giây nhưng request đầu tiên mất 16 giây:

| Operator nhận tick | Tick thứ hai khi request đầu chưa xong | Hệ quả |
| --- | --- | --- |
| `mergeMap` | Tạo request thứ hai chạy song song. | Có thể tăng tải và trả kết quả đảo thứ tự; cần quản lý tính hợp lệ của kết quả. |
| `concatMap` | Xếp tick mới vào hàng chờ. | Request chạy tuần tự nhưng hàng chờ có thể tăng vô hạn nếu request luôn chậm hơn chu kỳ. |
| `switchMap` | Hủy subscription request cũ, khởi tạo request mới. | Hợp với “chỉ request mới nhất hợp lệ”, nhưng có nguy cơ **không bao giờ nhận kết quả** nếu mọi request đều chậm hơn chu kỳ. |
| `exhaustMap` | Bỏ qua tick mới khi request cũ còn chạy. | Không chồng request, không tích lũy hàng chờ; phù hợp nhiều bài toán polling đọc dữ liệu. |

Trong bài này ta chọn **`exhaustMap` cho các tick định kỳ**. Mỗi thời điểm tối đa một request đang được inner subscription theo dõi. Khi request hoàn thành hoặc lỗi, tick tiếp theo của nguồn timer mới có thể khởi động request khác. Đây là chính sách *không chồng request, có thể bỏ tick*; không bảo đảm khoảng nghỉ luôn bằng 15 giây tính từ lúc request trước kết thúc.

Nếu mục tiêu thật sự là **đợi 15 giây sau mỗi lần request kết thúc** rồi mới gọi tiếp, cần thiết kế một chuỗi lặp tuần tự có delay sau response, thay vì tick cố định theo lịch bắt đầu.

### 3.2. Timeline khi dùng `exhaustMap`

```text
Chu kỳ 10 giây:

t=0s   tick 0   -> gọi HTTP #1 ---------------- (xong t=16s)
t=10s  tick 1   -> bị bỏ qua (#1 đang chạy)
t=20s  tick 2   -> gọi HTTP #2 --- (xong t=23s)
t=30s  tick 3   -> gọi HTTP #3 ...

Không có hai request đang chạy đồng thời do chuỗi polling này tạo ra.
```

Điểm quan trọng: HTTP trả lỗi không nên làm chết toàn bộ nguồn timer. Hãy xử lý lỗi **trong inner request** trước khi đưa về state.

## 4. Mô hình trạng thái của quá trình polling

Thay vì nhiều biến `loading`, `hasError` và `data` có thể không nhất quán, mô hình hóa trường hợp cụ thể:

```ts
export type PollState<T> =
  | Readonly<{ status: 'paused' }>
  | Readonly<{ status: 'loading' }>
  | Readonly<{ status: 'ready'; data: T }>
  | Readonly<{ status: 'error'; message: string }>;
```

Ở mô hình đơn giản này, mỗi tick phát `loading` rồi `ready` hoặc `error`. Nếu tải thường xuyên và muốn giữ dữ liệu cũ để tránh nhấp nháy, có thể mở rộng thành:

```ts
type RichPollState<T> =
  | { status: 'paused'; lastData?: T }
  | { status: 'loading'; lastData?: T }
  | { status: 'ready'; data: T; updatedAt: number }
  | { status: 'error'; message: string; lastData?: T };
```

Khi dùng `lastData`, cần ghi rõ dữ liệu đó thuộc phiên/khóa nào và có còn phù hợp với ngữ cảnh hiện tại không. Đừng dùng kết quả của dự án A làm dữ liệu của dự án B chỉ vì cần giữ một bảng có nội dung.

## 5. Tạo polling có thể dừng và khởi động lại bằng điều kiện

Một hàm helper nhận điều kiện `enabled$`, hàm tạo HTTP Observable và chu kỳ. Khi điều kiện chuyển từ `true` sang `false`, toàn bộ inner timer **và request đang chạy** phải bị unsubscribe; khi `true` trở lại, bắt đầu bằng tick ngay.

```ts
import {
  Observable,
  catchError,
  defer,
  distinctUntilChanged,
  exhaustMap,
  map,
  of,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

export type PollState<T> =
  | Readonly<{ status: 'paused' }>
  | Readonly<{ status: 'loading' }>
  | Readonly<{ status: 'ready'; data: T }>
  | Readonly<{ status: 'error'; message: string }>;

export function pollWhileEnabled<T>(
  enabled$: Observable<boolean>,
  fetch: () => Observable<T>,
  periodMs: number,
): Observable<PollState<T>> {
  if (!Number.isFinite(periodMs) || periodMs <= 0) {
    throw new RangeError('periodMs phải là số dương');
  }

  return enabled$.pipe(
    distinctUntilChanged(),
    switchMap(enabled => {
      if (!enabled) {
        return of<PollState<T>>({ status: 'paused' });
      }

      return timer(0, periodMs).pipe(
        exhaustMap(() => defer(fetch).pipe(
          map((data): PollState<T> => ({ status: 'ready', data })),
          catchError(() => of<PollState<T>>({
            status: 'error',
            message: 'Không thể làm mới dữ liệu.',
          })),
          startWith({ status: 'loading' } as PollState<T>),
        )),
      );
    }),
  );
}
```

Có **hai operator với hai trách nhiệm khác nhau**:

- `switchMap` **ở ngoài** xử lý thay đổi **điều kiện cho phép polling**. Khi điều kiện tắt, nó unsubscribe timer và inner HTTP đang theo dõi; khi điều kiện bật lại, tạo một lịch tick mới.
- `exhaustMap` **ở trong** xử lý các **tick**. Nếu request trước đang chạy, tick tới bị bỏ qua; không có hàng chờ hoặc request chồng nhau.

`defer(fetch)` đảm bảo hàm `fetch` được gọi khi tick tạo inner subscription và biến ngoại lệ đồng bộ phát sinh trong `fetch` thành lỗi Observable có thể đi qua `catchError`. Đặt `catchError` bên **trong** inner request để lỗi một lần gọi không kết thúc polling; tick tiếp theo vẫn được xem xét.

Đây là **Observable cold**: chưa có subscriber thì chưa gọi `fetch`. Nếu có hai subscriber độc lập vào kết quả trực tiếp của `pollWhileEnabled`, có thể có **hai lịch và hai request**; với nhiều consumer cần chia sẻ ở producer hoặc dùng `shareReplay` có chính sách vòng đời rõ ràng.

### 5.1. Tắt điều kiện sẽ hủy cả HTTP đang chạy

```mermaid
flowchart TD
    A[enabled$ phát true] --> B[switchMap mở timer 0, period]
    B --> C[tick]
    C --> D{Đang có HTTP?}
    D -->|Không| E[exhaustMap gọi fetch]
    D -->|Có| F[Bỏ tick]
    E --> G[ready hoặc error rồi chờ tick tiếp]
    G --> C
    H[enabled$ phát false] --> I[switchMap unsubscribe timer + inner HTTP]
    I --> J[Phát paused]
    K[enabled$ phát true trở lại] --> B
```

Unsubscribe một request Angular `HttpClient` đang chờ **thường hủy phần HTTP phía client**, nhưng không cam kết server đã dừng xử lý. Vì thế helper này nên dùng cho **truy vấn đọc** hoặc những tác vụ mà việc hủy phía client không gây hiểu nhầm về kết quả nghiệp vụ. Với thanh toán, gửi lệnh ghi hoặc nghiệp vụ bắt buộc thực hiện đủ, cần chính sách khác.

### 5.2. Tắt nhận tick mới nhưng vẫn cho request hiện tại hoàn thành?

Helper trên định nghĩa rõ “pause” = **ngừng timer và hủy request hiện tại**. Đây là một lựa chọn hợp lệ, nhưng không phải lựa chọn duy nhất. Nếu sản phẩm yêu cầu “không bắt đầu lượt mới khi bị ẩn, nhưng để request đã gửi hoàn tất”, phải thiết kế scope subscription khác, ví dụ tách kênh điều khiển lịch tick khỏi kênh xử lý request và giữ kết quả có khóa hợp lệ. Không nên mặc nhiên thay `switchMap` bằng `mergeMap` vì sẽ tạo nhiều lịch polling cùng tồn tại.

## 6. Ví dụ Angular: chỉ polling khi bật tự động làm mới và tab đang hiển thị

Một trang dashboard cho phép bật/tắt tự làm mới bằng checkbox. Nếu tab bị ẩn, ta tạm dừng request để tránh tiêu thụ tài nguyên. Khi tab hiện lại, polling phát tick ngay để lấy snapshot mới nhất.

### 6.1. API đọc dữ liệu

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export type Summary = Readonly<{
  activeJobs: number;
  updatedAt: string;
}>;

@Injectable({ providedIn: 'root' })
export class SummaryApi {
  private readonly http = inject(HttpClient);

  getSummary(): Observable<Summary> {
    return this.http.get<Summary>('/api/dashboard/summary');
  }
}
```

`updatedAt` là một chuỗi thời điểm do API trả theo contract ứng dụng; UI cần định dạng và múi giờ phù hợp khi hiển thị. Ví dụ giả định ứng dụng đã cấu hình `provideHttpClient()` và backend có endpoint tương ứng.

### 6.2. Component với form, visibility và PollState

```ts
import { DOCUMENT, AsyncPipe, isPlatformBrowser } from '@angular/common';
import { Component, PLATFORM_ID, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  combineLatest,
  defer,
  distinctUntilChanged,
  fromEvent,
  map,
  of,
  shareReplay,
  startWith,
} from 'rxjs';

// SummaryApi, Summary, PollState và pollWhileEnabled
// được khai báo/import từ feature tương ứng.

@Component({
  selector: 'app-dashboard-summary',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  template: `
    <label>
      <input type="checkbox" [formControl]="autoRefresh" />
      Tự làm mới mỗi 15 giây khi tab hiển thị
    </label>

    @if (state$ | async; as state) {
      @switch (state.status) {
        @case ('paused') {
          <p>Đã tạm dừng làm mới.</p>
        }
        @case ('loading') {
          <p>Đang tải số liệu...</p>
        }
        @case ('error') {
          <p>{{ state.message }}</p>
        }
        @case ('ready') {
          <p>Đang chạy: {{ state.data.activeJobs }} tác vụ</p>
          <p>Cập nhật: {{ state.data.updatedAt }}</p>
        }
      }
    }
  `,
})
export class DashboardSummaryComponent {
  private readonly api = inject(SummaryApi);
  private readonly doc = inject(DOCUMENT);
  private readonly platformId = inject(PLATFORM_ID);

  readonly autoRefresh = new FormControl(true, { nonNullable: true });

  private readonly enabledByUser$ = defer(() =>
    this.autoRefresh.valueChanges.pipe(
      startWith(this.autoRefresh.value),
    ),
  );

  private readonly visible$ = defer(() => {
    if (!isPlatformBrowser(this.platformId)) {
      // Không truy cập các sự kiện trình duyệt khi render phía server.
      return of(false);
    }

    return fromEvent(this.doc, 'visibilitychange').pipe(
      startWith(null),
      map(() => !this.doc.hidden),
      distinctUntilChanged(),
    );
  });

  private readonly shouldPoll$ = combineLatest([
    this.enabledByUser$,
    this.visible$,
  ]).pipe(
    map(([enabledByUser, visible]) => enabledByUser && visible),
    distinctUntilChanged(),
  );

  readonly state$ = pollWhileEnabled(
    this.shouldPoll$,
    () => this.api.getSummary(),
    15_000,
  ).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

**Đường đi dữ liệu** có bốn bước: checkbox phát trạng thái `enabledByUser$`, `visibilitychange` phát `visible$`, `combineLatest` tạo `shouldPoll$`, rồi helper quyết định lúc nào tạo/hủy timer và HTTP. Template chỉ đọc `state$` qua một `AsyncPipe`, tự unsubscribe khi view bị hủy.

`defer` giúp giá trị ban đầu của checkbox và thuộc tính `document.hidden` được đọc **vào thời điểm subscription**, tránh giữ snapshot cũ nếu form đã thay đổi trước khi view đăng ký. `startWith` ở cả hai nguồn đảm bảo `combineLatest` có đủ giá trị ngay từ lần đầu.

Ví dụ dùng `DOCUMENT` và `PLATFORM_ID` thay vì truy cập thẳng `window` ở field initializer; phía server trả `false` để không vô tình khởi động polling. Ở ứng dụng có hydration hoặc cơ chế dữ liệu server chuyển xuống client, lifecycle cần được thiết kế phù hợp với việc client khởi tạo lại component.

**Lưu ý về Page Visibility:** `document.hidden` báo tab bị ẩn, không phải kết luận người dùng đang thực sự nhìn màn hình. Trình duyệt có thể throttling timer khi tab nền, pin yếu hoặc CPU bận. Một cờ `navigator.onLine` nếu được dùng thêm chỉ là tín hiệu gần đúng về kết nối, không chứng minh endpoint API đang hoạt động; lỗi HTTP vẫn phải được xử lý.

### 6.3. Tránh nhấp nháy loading và dữ liệu lỗi thời

Ở mỗi tick, helper phát `loading`, nên bảng có thể tạm biến mất khi đang làm mới. Nếu UX cần giữ số liệu cũ, định nghĩa state `refreshing({ lastData })` hoặc dùng `scan` để lưu snapshot gần nhất trong **cùng phạm vi khóa dữ liệu**. Cần tách “dữ liệu đang hiển thị” và “request đang làm mới” cho rõ; không lấy `finalize(() => loading = false)` của request cũ để thay đổi cờ loading của request mới.

Nếu dashboard có `projectId` từ Router, hãy đặt thêm `switchMap(projectId => ...)` ở cấp **ngoài** helper và mang `projectId` trong state để request dự án cũ không thể ghi đè dữ liệu dự án mới. `shareReplay` không thay thế việc gắn khóa cho kết quả.

## 7. Làm mới thủ công và định kỳ có cùng yêu cầu nghiệp vụ không?

Nút “Làm mới ngay” có thể được gộp vào các tick, nhưng cần quyết định xem nó có **được ưu tiên hơn request đang chạy** hay không.

### 7.1. Làm mới thủ công chỉ khi chưa có request

```ts
import { Subject, exhaustMap, merge, timer } from 'rxjs';

const manualRefresh = new Subject<void>();

const trigger$ = merge(
  timer(0, 15_000),
  manualRefresh,
);

const refresh$ = trigger$.pipe(
  exhaustMap(() => api.getSummary()),
);
```

Đoạn này minh họa nguyên tắc; `api` là instance API hợp lệ. Khi HTTP đang chạy, cả tick timer và yêu cầu bấm nút mới đều bị `exhaustMap` bỏ qua. Điều này có thể phù hợp nếu nút làm mới phải tránh gửi trùng, nhưng cần truyền đạt hành vi cho người dùng.

### 7.2. Làm mới thủ công phải ưu tiên hơn polling

Nếu bấm “Làm mới ngay” có nghĩa “hủy truy vấn cũ và khởi động truy vấn mới”, không thể dùng nguyên xi một `exhaustMap` cho mọi trigger. Cần định nghĩa luồng điều khiển ưu tiên, ví dụ nút bấm yêu cầu chuyển **phiên refresh** và `switchMap` hủy phiên cũ; timer thường vẫn dùng `exhaustMap` để tránh chồng request trong một phiên.

Lựa chọn operator phụ thuộc hợp đồng:

| Hành động | Chính sách thường phù hợp | Câu hỏi cần trả lời |
| --- | --- | --- |
| Tick polling định kỳ | `exhaustMap` | Có được bỏ tick nếu request cũ vẫn chạy không? |
| Người dùng chọn bộ lọc truy vấn server mới | `switchMap` | Kết quả cũ có trở nên lỗi thời ngay không? |
| Người dùng gửi nhiều lệnh ghi cần giữ thứ tự | `concatMap` | Có cần thực hiện đủ từng lệnh không? |
| Nhiều tác vụ độc lập được phép song song | `mergeMap` | Có giới hạn số request đồng thời và xử lý thứ tự kết quả không? |
| Nút refresh thủ công | Tùy yêu cầu; đôi khi `exhaustMap`, đôi khi `switchMap` | Bấm liên tiếp phải bỏ qua hay thay request trước? |

Không mặc định dùng `switchMap` cho các lệnh ghi quan trọng: unsubscribe phía client **không đồng nghĩa** backend hoàn tác lệnh đã nhận.

## 8. Đếm ngược theo deadline, không theo số tick

Đếm ngược đến một thời điểm cụ thể khác với polling. Nếu mỗi tick làm `remaining--`, trình duyệt trì hoãn timer 10 giây nhưng chỉ phát một tick khi tab hoạt động lại, đồng hồ hiển thị sẽ **chậm hơn thực tế**.

Ví dụ cách dễ sai:

```ts
// Không nên dùng khi biểu diễn hạn chót theo thời gian thực.
const remaining$ = interval(1000).pipe(
  scan(remaining => remaining - 1, 60),
);
```

`scan` giảm một đơn vị trên mỗi tick quan sát được; nó không biết đã trôi qua bao nhiêu thời gian vật lý giữa hai tick. Ngoài ra, emission đầu của `interval(1000)` chỉ xuất hiện sau 1 giây, cần tự xử lý trạng thái ban đầu.

**Giải pháp:** lưu deadline dưới dạng epoch milliseconds và tính lại thời gian còn lại ở mỗi tick.

### 8.1. Hàm đếm ngược có thể kiểm thử

```ts
import {
  Observable,
  SchedulerLike,
  asyncScheduler,
  distinctUntilChanged,
  map,
  takeWhile,
  timer,
} from 'rxjs';

export function countdownTo$(
  deadlineMs: number,
  scheduler: SchedulerLike = asyncScheduler,
): Observable<number> {
  return timer(0, 1000, scheduler).pipe(
    map(() => Math.max(
      0,
      Math.ceil((deadlineMs - scheduler.now()) / 1000),
    )),
    distinctUntilChanged(),
    takeWhile(seconds => seconds > 0, true),
  );
}
```

Ý nghĩa của từng bước:

1. `timer(0, 1000, scheduler)` kích hoạt ngay theo scheduler, sau đó lấy lại thời gian khoảng mỗi giây.
2. `scheduler.now()` cung cấp mốc thời gian phù hợp với scheduler đang dùng, giúp thay bằng thời gian ảo trong test.
3. `Math.ceil(...)` hiển thị số giây **còn lại** khi thời gian chưa đến deadline; `Math.max(0, ...)` chặn số âm.
4. `distinctUntilChanged()` tránh phát lại cùng một con số nếu scheduler hoặc đồng hồ có biến động nhỏ.
5. `takeWhile(seconds => seconds > 0, true)` phát cả giá trị `0` cuối cùng rồi hoàn tất.

Nếu deadline đã qua ngay khi subscribe, lần tick đầu sẽ phát `0` và kết thúc. Nếu tab bị tạm ngưng 20 giây, tick đầu tiên khi hoạt động lại **tính lại từ deadline** thay vì chỉ trừ 1 giây. Các callback vẫn không được bảo đảm chạy đúng khoảnh khắc deadline; muốn thực hiện hành động trên server đúng hạn thì server phải là nơi kiểm tra thời điểm và quyền hạn.

### 8.2. Ví dụ Angular với thời hạn của một mã xác nhận

```ts
import { AsyncPipe } from '@angular/common';
import { Component, Input, OnChanges, SimpleChanges } from '@angular/core';
import { Observable } from 'rxjs';

// countdownTo$ được import từ helper ở trên.
@Component({
  selector: 'app-deadline-counter',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (secondsLeft$ | async; as left) {
      <p>Đã tính được {{ left }} giây còn lại.</p>
    } @else {
      <p>Hết thời gian hoặc chưa có hạn chót.</p>
    }
  `,
})
export class DeadlineCounterComponent implements OnChanges {
  @Input({ required: true }) deadlineMs!: number;
  secondsLeft$?: Observable<number>;

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['deadlineMs'] && Number.isFinite(this.deadlineMs)) {
      this.secondsLeft$ = countdownTo$(this.deadlineMs);
    }
  }
}
```

**Cảnh báo về ví dụ template:** `@if (secondsLeft$ | async; as left)` xem `0` là falsy và đi vào nhánh `@else`; cách này phù hợp nếu nhánh else có thông điệp hết hạn. Nếu cần **hiển thị rõ “0 giây”**, đừng dùng truthiness của số làm điều kiện. Có thể giữ số trong một object state hoặc dùng biểu thức kiểm tra `value !== null` để phân biệt `0` với “chưa có dữ liệu”.

Với deadline do backend cấp, cần chuẩn hóa múi giờ/epoch chính xác. Client có thể sai đồng hồ; nếu thời gian hết hạn quyết định bảo mật, hãy dùng server để **xác nhận hiệu lực** khi thực hiện lệnh. Countdown ở UI là thông tin hỗ trợ, không phải cơ chế bảo vệ hạn dùng.

### 8.3. Bộ đếm chỉ là duration từ lúc bắt đầu

Nếu sản phẩm muốn “đếm 10 giây hoạt động của UI” và không quan tâm thời gian tạm ngưng, có thể dùng `take(11)`/`scan` trên tick và định nghĩa rõ quy tắc pause/resume. Với thời hạn tuyệt đối, luôn ưu tiên deadline.

## 9. Điều kiện làm mới phức tạp: hiển thị, kết nối và quyền người dùng

`combineLatest` có thể kết hợp nhiều nguồn **đồng bộ** thành một điều kiện:

```ts
const shouldPoll$ = combineLatest([
  userEnabled$,
  visible$,
  onlineHint$,
  selectedProjectId$,
]).pipe(
  map(([enabled, visible, online, projectId]) =>
    enabled && visible && online && projectId !== null,
  ),
  distinctUntilChanged(),
);
```

Ví dụ giả định các nguồn đã được định nghĩa và **mỗi nguồn có emission đầu**. Nếu nguồn như `valueChanges` chưa phát lần nào, `combineLatest` chưa phát điều kiện tổng hợp; dùng `startWith` hoặc `BehaviorSubject` hợp lý cho giá trị ban đầu. Tên `onlineHint$` nhấn mạnh rằng “đang online” do trình duyệt báo không thay thế kết quả HTTP.

Nếu `selectedProjectId$` đổi từ A sang B trong khi `shouldPoll$` vẫn bằng `true`, operator `distinctUntilChanged()` trên **boolean** có thể **không phát gì**: helper sẽ tiếp tục request với project A nếu `fetch` đã chụp ID A khi bắt đầu. Vì vậy, khi khóa ngữ cảnh thay đổi, phải đưa **khóa** vào hợp đồng hủy:

```ts
const perProjectState$ = selectedProjectId$.pipe(
  distinctUntilChanged(),
  switchMap(projectId => {
    if (projectId === null) {
      return of({ status: 'missing-project' } as const);
    }

    return pollWhileEnabled(
      isPollingAllowed$,
      () => api.getForProject(projectId),
      15_000,
    ).pipe(
      map(state => ({ projectId, ...state })),
    );
  }),
);
```

Ở đây `isPollingAllowed$` là Observable boolean điều kiện UI/visibility; `api.getForProject` là API đọc dữ liệu theo ID. `switchMap` bên ngoài đổi **phạm vi dự án**, hủy mọi timer/request của A rồi bắt đầu phạm vi B. Mọi emission mang `projectId` tương ứng và không bị gắn nhầm. Đây là lý do không nên chỉ dùng một boolean `enabled` nếu còn những nguồn quyết định *dữ liệu của ai* đang được tải.

## 10. Subscription và teardown trong Angular

Timer có thể chạy vô hạn, nên luôn xác định ai sở hữu việc đăng ký:

| Cách tiêu thụ | Ai subscribe? | Khi nào teardown? | Sử dụng |
| --- | --- | --- | --- |
| `{{ state$ | async }}` | `AsyncPipe` | Khi view bị hủy hoặc đầu vào pipe đổi. | Render polling state ra template. |
| `toSignal(state$, { initialValue: ... })` | Angular RxJS interop subscribe ngay khi tạo. | Mặc định khi injection context sở hữu nó bị hủy. | View đọc trạng thái như Signal. |
| `state$.pipe(takeUntilDestroyed(destroyRef)).subscribe(...)` | Component/service gọi subscribe. | Khi `DestroyRef` tương ứng bị hủy. | Side effect ngoài render. |
| NgRx Effect | Runtime NgRx đăng ký Effect. | Theo scope đăng ký Effect và operator xử lý tác vụ con. | Polling thuộc feature/toàn ứng dụng. |

Trong ví dụ component `DashboardSummaryComponent`, `AsyncPipe` là consumer duy nhất; khi view biến mất, nó unsubscribe `state$`, khiến `shareReplay({ refCount: true })` ngắt upstream và helper dọn timer/request. Nếu `state$` được cung cấp từ service root và nhiều view chia sẻ, cần định nghĩa **consumer cuối cùng** có được phép ngắt polling hay service phải giữ polling cho một mục đích rộng hơn.

### 10.1. Vì sao `takeUntilDestroyed` không thay `switchMap`?

`takeUntilDestroyed` chỉ giải quyết **khi context bị hủy**. Nó không hủy request cũ khi `projectId` hoặc điều kiện polling thay đổi trong lúc component còn sống.

Nếu subscribe thủ công, thường đặt operator cleanup sau chuỗi higher-order để hủy cả inner công việc:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

// Đặt trong class có injection context:
private readonly destroyRef = inject(DestroyRef);

start(): void {
  this.projectId$.pipe(
    switchMap(id => this.api.getForProject(id)),
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(data => this.consume(data));
}
```

Đoạn code là khung minh họa, giả định `projectId$`, `api` và `consume` là thành viên đã khai báo trong lớp. Chỉ gọi `start()` một lần cho một vòng đời mong muốn; `takeUntilDestroyed` không tự chặn việc gọi `subscribe()` nhiều lần.

### 10.2. NgRx Effect cho polling

Một feature NgRx có thể nhận action `started`, `paused`, `stopped`. Có thể dùng `switchMap` để tạo và ngắt toàn bộ phiên polling, `exhaustMap` để tránh request chồng trong phiên và `takeUntil` để hủy khi rời feature:

```ts
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Injectable, inject } from '@angular/core';
import { of, timer } from 'rxjs';
import {
  catchError,
  exhaustMap,
  map,
  switchMap,
  takeUntil,
} from 'rxjs/operators';

@Injectable()
export class DashboardEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(SummaryApi);

  readonly poll$ = createEffect(() => this.actions$.pipe(
    ofType(DashboardActions.started),
    switchMap(() => timer(0, 15_000).pipe(
      exhaustMap(() => this.api.getSummary().pipe(
        map(summary => DashboardApiActions.loaded({ summary })),
        catchError(() => of(DashboardApiActions.loadFailed())),
      )),
      takeUntil(this.actions$.pipe(
        ofType(DashboardActions.paused, DashboardActions.stopped),
      )),
    )),
  ));
}
```

Đây là ví dụ minh họa các action đã được định nghĩa trong feature; `DashboardApiActions.loadFailed` không mang payload để giữ snippet ngắn. NgRx runtime giữ subscription của Effect, không cần tự `subscribe()` trong `createEffect`. Khi action `paused` hoặc `stopped` đến, `takeUntil` nằm trong inner polling pipeline ngắt timer và request đang chạy. `started` mới thay phiên polling cũ nhờ `switchMap`; cần thiết kế action theo scope nếu nhiều dashboard có thể đồng thời mở.

Reducer sở hữu state `loading`, `ready`, `error` và có thể lưu thời điểm `lastUpdatedAt`. Đừng tạo một `BehaviorSubject` thứ hai làm nguồn sự thật cho cùng phần dữ liệu Store.

## 11. Kiểm thử với thời gian điều khiển được

Timer và polling cần kiểm tra **khi nào** bắt đầu/dừng, số request đang chạy và thứ tự state; chỉ đợi 15 giây thật trong test vừa chậm vừa dễ bị nhiễu do môi trường.

### 11.1. Kiểm thử `exhaustMap` không tạo HTTP chồng và pause thực sự hủy

Sử dụng Angular `fakeAsync`/`tick` để điều khiển timer của RxJS. Fake API dùng `Subject`, cho phép giữ request chưa hoàn tất rồi chủ động hoàn thành:

```ts
import { fakeAsync, tick } from '@angular/core/testing';
import { Observable, Subject, finalize } from 'rxjs';

describe('pollWhileEnabled', () => {
  it('bỏ tick khi request chậm, hủy khi pause và chạy lại khi resume',
    fakeAsync(() => {
      const enabled$ = new Subject<boolean>();
      const requests: Subject<string>[] = [];
      const released: number[] = [];
      const statuses: string[] = [];

      const load = (): Observable<string> => {
        const id = requests.length;
        const response$ = new Subject<string>();
        requests.push(response$);
        return response$.pipe(finalize(() => released.push(id)));
      };

      const subscription = pollWhileEnabled(
        enabled$,
        load,
        1000,
      ).subscribe(state => statuses.push(state.status));

      enabled$.next(true);
      tick(0);
      expect(requests.length).toBe(1);
      expect(statuses).toEqual(['loading']);

      tick(3000); // Tick 1s, 2s, 3s bị bỏ qua: #0 vẫn đang chờ.
      expect(requests.length).toBe(1);

      requests[0].next('first');
      requests[0].complete();
      expect(statuses).toEqual(['loading', 'ready']);
      expect(released).toEqual([0]);

      tick(1000); // Tick tiếp theo tạo request #1.
      expect(requests.length).toBe(2);

      enabled$.next(false); // Hủy request #1 và timer.
      expect(released).toEqual([0, 1]);
      expect(statuses[statuses.length - 1]).toBe('paused');

      tick(5000);
      expect(requests.length).toBe(2); // Không tạo request khi pause.

      enabled$.next(true);
      tick(0);
      expect(requests.length).toBe(3); // Resume gọi ngay.

      subscription.unsubscribe();
      expect(released).toEqual([0, 1, 2]);
    }),
  );
});
```

Test kiểm tra cả **không chồng request** lẫn **ngắt subscription của request đang hoạt động**. `finalize` của fake response chạy khi inner subscription hoàn tất hoặc bị hủy; với HTTP thật có thể dùng `HttpTestingController` và kiểm tra `TestRequest.cancelled`.

Lưu ý: test kiểm tra callback teardown tại tầng RxJS. Nó không chứng minh server thật đã hủy tác vụ, vì kết quả đó phụ thuộc transport và backend.

### 11.2. Kiểm thử countdown bằng `TestScheduler`

Có thể đưa `TestScheduler` vào tham số scheduler của `countdownTo$`; thời gian và mốc `now()` sẽ được điều khiển bằng thời gian ảo:

```ts
import { TestScheduler } from 'rxjs/testing';

describe('countdownTo$', () => {
  it('phát 3, 2, 1, 0 và hoàn tất theo deadline 2500ms', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ expectObservable }) => {
      expectObservable(countdownTo$(2500, scheduler)).toBe(
        'a 999ms b 999ms c 999ms (d|)',
        { a: 3, b: 2, c: 1, d: 0 },
      );
    });
  });
});
```

Ở thời gian ảo `0ms` còn 2,5 giây nên làm tròn lên thành `3`; mốc `1000ms` còn 1,5 giây thành `2`; `2000ms` còn 0,5 giây thành `1`; `3000ms` phát `0` và hoàn tất. Không có delay thật hoặc sự phụ thuộc vào tốc độ máy.

Khi kiểm thử một ứng dụng dùng `Date.now()` ở nhiều chỗ, nên thống nhất một nguồn clock có thể thay thế trong test; đừng mix thời gian ảo của scheduler với đồng hồ thật ngoài ý muốn.

### 11.3. Ma trận kiểm thử nên có

| Trường hợp | Điều cần xác minh |
| --- | --- |
| `timer(0, period)` vừa được subscribe | Tick đầu xảy ra khi scheduler xử lý độ trễ 0; chưa cần đợi một chu kỳ. |
| Request lâu hơn chu kỳ | `exhaustMap` không mở request thứ hai và không xếp hàng tick. |
| Request lỗi | State `error` được phát; tick tiếp theo vẫn tạo request mới. |
| Toggle `enabled` sang false khi HTTP còn chờ | Timer và inner request bị unsubscribe, state chuyển `paused`. |
| Toggle `enabled` sang true | Một lịch mới bắt đầu bằng tick 0, không nhân đôi lịch cũ. |
| Tab bị ẩn/hiện | Điều kiện tổng hợp phản ánh visibility và không tiếp tục tải khi ẩn. |
| Đổi `projectId` | Request của khóa trước bị hủy; kết quả cũ không thành `ready` cho khóa mới. |
| Component bị hủy | Subscription của template hoặc code tiêu thụ bị dọn, timer không còn hoạt động. |
| Countdown đã quá hạn lúc subscribe | Phát `0` rồi complete. |
| Browser trì hoãn timer nhiều giây | Countdown tính từ deadline thực tế, không chỉ trừ một đơn vị tick. |
| Hai consumer đọc cùng state | Chỉ chia sẻ request theo thiết kế; không tạo HTTP bất ngờ. |

## 12. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| `interval(15000)` nhưng kỳ vọng gọi HTTP ngay khi mở trang | Chờ 15 giây mới có dữ liệu. | `timer(0, 15000)` hoặc phát trigger đầu phù hợp. |
| `timer(...).subscribe(() => api.get().subscribe(...))` | Subscription lồng nhau, request cũ khó hủy. | Dùng higher-order operator `exhaustMap`/`switchMap` theo chính sách. |
| Dùng `mergeMap` cho mọi tick | Request có thể chồng và kết quả đến đảo thứ tự. | `exhaustMap` khi muốn bỏ tick đang bận; chọn song song khi thực sự cần. |
| Dùng `concatMap` khi HTTP luôn chậm hơn chu kỳ | Hàng chờ tick tăng dần. | Bỏ tick hoặc đổi mô hình lịch sau mỗi lần hoàn tất. |
| Dùng `switchMap` cho polling với request luôn lâu hơn chu kỳ | Request liên tục bị hủy, UI có thể không bao giờ nhận dữ liệu. | `exhaustMap` hoặc tăng chu kỳ theo thời lượng request. |
| Đặt `catchError` ngoài toàn bộ timer | Một lỗi HTTP làm polling ngừng hoàn toàn. | Xử lý lỗi ở trong inner request. |
| Tắt checkbox nhưng chỉ ẩn UI | Timer/HTTP vẫn chạy ngầm. | Ánh xạ điều kiện vào luồng bằng `switchMap` để unsubscribe. |
| Chỉ dùng `takeUntilDestroyed` | Không hủy request cũ khi filter/khóa thay đổi lúc view vẫn sống. | Tách điều kiện dừng và thay khóa bằng operator tương ứng. |
| `remaining--` cho countdown deadline | Đồng hồ chạy chậm khi tab bị throttling. | Tính `deadline - now()` ở từng tick. |
| Coi `navigator.onLine` là kiểm chứng backend | Báo online dù endpoint không truy cập được. | Dùng nó như tín hiệu gợi ý, vẫn bắt lỗi HTTP. |
| `finalize(() => success = true)` | Hủy/lỗi cũng bị coi là thành công. | Phát state success từ response; `finalize` chỉ dùng cho cleanup/quan sát. |
| Timer trong root service nhưng không có hợp đồng ownership | Có thể chạy cả khi không còn consumer. | Xác định scope service, refCount hoặc stop action rõ ràng. |
| Cập nhật state bằng kết quả của ID đã đổi | Dữ liệu cũ gắn sang màn hình mới. | `switchMap` theo khóa và state mang `projectId`/`requestId`. |

## 13. Bài thực hành: dashboard trạng thái job và đếm ngược phiên

Một ứng dụng Angular hiển thị trạng thái xử lý của một job theo `jobId`. Khi người dùng mở job, ứng dụng gọi `GET /api/jobs/{jobId}/summary` ngay và sau đó định kỳ mỗi **5 giây**. HTTP có thể kéo dài **8 giây**. Người dùng có checkbox `autoRefresh` và có thể chuyển sang job khác hoặc đóng tab. Mỗi phiên theo dõi còn có deadline hết hạn sau **90 giây** kể từ thời điểm server xác nhận bắt đầu phiên.

Dữ kiện minh họa của một phiên:

| Mốc | Sự kiện |
| --- | --- |
| `t=0s` | Mở job A; bắt đầu HTTP A#1; deadline phiên là `t=90s`. |
| `t=5s` | Tick đến nhưng A#1 chưa xong (mất 8s). |
| `t=8s` | A#1 hoàn tất. |
| `t=10s` | Tick tiếp theo; có thể bắt đầu A#2. |
| `t=12s` | Người dùng tắt `autoRefresh` khi A#2 đang chờ. |
| `t=20s` | Người dùng bật lại tự làm mới. |
| `t=24s` | Người dùng chuyển từ job A sang job B. |

Các mốc là **giây tương đối từ đầu phiên**. Không cộng dữ liệu của job A và B với nhau; mỗi job là một ngữ cảnh độc lập. API có thể báo `ready`, `error` hoặc trạng thái job đang xử lý; bài tập này chỉ yêu cầu thiết kế vòng đời lấy dữ liệu và countdown.

**Nhiệm vụ:**

1. Chọn `timer`/`interval` cho việc gọi HTTP ngay rồi lặp 5 giây. Với request mất 8 giây, giải thích `exhaustMap`, `switchMap` và `concatMap` khác nhau ở `t=5s`.
2. Thiết kế luồng điều kiện từ `autoRefresh` và visibility; mô tả chính xác khi nào timer và HTTP phải bị unsubscribe.
3. Đưa `jobId` vào lớp điều phối để tại `t=24s` không thể nhận dữ liệu A như thể đó là kết quả của B.
4. Viết state cho `paused`, `loading`, `ready` và `error`. Khi một request lỗi, tick sau có được tiếp tục hay không?
5. Viết `countdownTo$(deadlineMs)` hiển thị số giây còn lại theo thời gian thực. Nếu tab bị tạm ngưng từ `t=30s` tới `t=55s`, số giây còn lại sau khi hoạt động trở lại phải là bao nhiêu?
6. Đề xuất tối thiểu bốn test về request chồng, pause/resume, đổi job và countdown khi tab bị trì hoãn.

### Gợi ý tự đối chiếu

- `timer(0, 5000)` phát tick đầu ngay theo scheduler; `exhaustMap` bỏ tick tại `t=5s` khi A#1 còn chạy, rồi nhận tick tại `t=10s` vì A#1 hoàn tất ở `t=8s`.
- `switchMap` dùng cho **đổi job** hoặc **tắt/bật điều kiện**, đặt ngoài phiên polling để hủy timer và HTTP cũ. `exhaustMap` dùng **trong phiên** để bỏ tick khi bận.
- Khi tắt ở `t=12s`, theo hợp đồng helper của bài này, A#2 bị unsubscribe; bật lại ở `t=20s` tạo lịch mới và gọi ngay. Đổi job ở `t=24s` hủy request hiện tại của A.
- Deadline phiên bắt đầu ở `t=0s` và kết thúc `t=90s`; sau khi tab hoạt động lại ở `t=55s`, còn **35 giây**, không phải 60 giây.
- Nếu backend quy định deadline riêng cho job B hoặc cấp lại phiên khi đổi job, phải dùng deadline mới do backend trả; không tự tái sử dụng deadline của job A.

## 14. Checklist review timer và scheduler

- [ ] Đã chọn phát ngay hay chờ một chu kỳ (`timer(0, p)` so với `interval(p)`).
- [ ] Chu kỳ có đơn vị rõ ràng (mili giây trong RxJS) và giá trị dương hợp lệ.
- [ ] Mỗi tick có chính sách khi request còn chạy: bỏ, hủy, xếp hàng hay song song.
- [ ] Lỗi một HTTP request không vô tình kết thúc luồng polling.
- [ ] Pause/resume thật sự ảnh hưởng tới subscription và tài nguyên, không chỉ ẩn UI.
- [ ] Đổi khóa ngữ cảnh hủy hoặc vô hiệu hóa request cũ; state mang khóa phù hợp.
- [ ] Countdown dựa trên deadline/clock, không cộng trừ mù theo số tick.
- [ ] Đã tính tới throttling, visibility, SSR và độ lệch đồng hồ client.
- [ ] Consumer sở hữu vòng đời subscription qua `AsyncPipe`/`toSignal`/`takeUntilDestroyed`/NgRx.
- [ ] Nếu chia sẻ polling, `shareReplay`/cache có điều kiện dừng và làm mới rõ ràng.
- [ ] Test kiểm soát thời gian, kiểm tra số request, hủy và emissions cuối cùng.

**Ghi nhớ:** Timer chỉ quyết định **lúc nào một cơ hội thực hiện tác vụ xuất hiện**. Chính sách `exhaustMap`/`switchMap` quyết định **có thực hiện tác vụ đó và tác vụ cũ còn hiệu lực hay không**; điều kiện polling quyết định **khi nào toàn bộ phiên phải ngừng**; deadline quyết định **bao nhiêu thời gian thực sự còn lại**. Tách bốn trách nhiệm này giúp Angular Signals, RxJS và NgRx phối hợp nhất quán, dễ hủy và dễ kiểm thử.
