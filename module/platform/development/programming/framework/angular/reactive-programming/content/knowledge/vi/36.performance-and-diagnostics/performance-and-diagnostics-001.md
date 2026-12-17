# Theo dõi nguồn phát, subscription và side effect qua log có ngữ cảnh

Khi một ô tìm kiếm Angular “thỉnh thoảng” hiện kết quả cũ, màn hình loading không tắt hoặc cùng một API bị gọi hai lần, việc thêm một lệnh `console.log(value)` thường không đủ để tìm ra nguyên nhân. Một giá trị có thể đi qua **nhiều nguồn phát (source)**, nhiều **subscription**, các operator RxJS, một HTTP request, một phép cập nhật Signal hoặc NgRx Store, rồi mới xuất hiện trên template. Nếu log không cho biết nó thuộc nguồn nào, request nào, component instance nào và lần đăng ký nào, ta dễ kết luận sai: “HTTP trả hai lần”, “subscribe bị leak” hoặc “`switchMap` không hủy request”.

Bài học thuộc chương **Hiệu năng và chẩn đoán** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Đề bài trực tiếp là **“Theo dõi nguồn phát, subscription và side effect qua log có ngữ cảnh”**. Vì thế ta tập trung vào cách gắn **ngữ cảnh đủ để nối một hành động người dùng với các bước xử lý**, quan sát vòng đời subscription mà không làm sai semantics và dùng log làm bằng chứng khi chẩn đoán hiệu năng.

Ví dụ xuyên suốt là một màn hình **Tìm căn hộ cho thuê**: người dùng gõ từ khóa, chọn bộ lọc, thay route, bấm Refresh và lưu ghi chú cá nhân. Một số input chỉ quan tâm *giá trị mới nhất*, còn thao tác lưu là *command cần xử lý*. Ta sẽ xây logger có cấu trúc, operator `traceObservable`, một service search dùng `switchMap`, mô hình log kỳ vọng và bộ kiểm thử chứng minh ý nghĩa của `subscribe`, `next`, `complete`, `error` và `finalize`.

> **Nguyên tắc an toàn:** Log ví dụ chỉ chứa trace ID, request ID, số lượng kết quả, thời gian và các nhãn nghiệp vụ đã được cho phép. Không log mật khẩu, token, địa chỉ thuê, tên khách hàng, số điện thoại, payload HTTP nguyên bản hoặc thông tin nhận dạng nhạy cảm. Ngữ cảnh dùng để chẩn đoán **không** đồng nghĩa cho phép thu thập dữ liệu cá nhân.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt sự kiện **nguồn phát**, **subscription bắt đầu**, **giá trị đi qua operator**, **side effect**, **state commit** và **render**.
2. Giải thích sự khác nhau giữa `complete`, `error`, `unsubscribe` và `finalize`; không đánh đồng cleanup với thành công.
3. Tạo log có cấu trúc với `traceId`, `source`, `subscriptionId`, `requestId`, `ownerId`, `phase` và `durationMs`.
4. Đặt `tap` trước/sau `filter`, `debounceTime` hoặc `switchMap` để biết giá trị bị bỏ ở đâu.
5. Dùng `defer` và `finalize` để nhận ra mỗi lần **nguồn lạnh (cold Observable)** thật sự được subscribe.
6. Quan sát một request bị unsubscribe bởi `switchMap` mà không khẳng định server đã rollback.
7. Phân biệt một HTTP bị gọi hai lần do **hai subscribers** với hai lần do **hai input commands**.
8. Phân tích `shareReplay({refCount:true|false})` khi downstream unsubscribe nhưng upstream có thể vẫn hoạt động.
9. Gắn trace vào vòng đời Angular component bằng `DestroyRef`/`takeUntilDestroyed` hoặc `AsyncPipe`.
10. Ghi log transition của WritableSignal, `computed`, Angular `effect` và NgRx Actions/Effects mà không gây vòng phản ứng.
11. Phân biệt log của **intent**, **API start**, **API outcome**, **state update** và **template update**.
12. Dùng request/correlation IDs để bỏ kết quả lỗi thời và giải thích vì sao IDs không tự hủy server-side work.
13. Dùng đồng hồ có thể mock, log sink dạng interface và test theo chuỗi events thay vì đọc console bằng mắt.
14. Đọc được timeline A→B, nhận ra duplicate subscribe, leak, no-op, re-render thừa và lỗi kéo dài.
15. Thiết kế sampling, redaction, môi trường dev/prod và chính sách giữ log phù hợp.
16. Biết khi nào log đủ để chẩn đoán và khi nào cần **Angular DevTools, Chrome Performance, Network hoặc profiler** để đo chính xác.
17. Viết checklist quan sát cho một vấn đề production mà không làm logging tạo side effect mới.

## 1. Mô hình đường đi của một hành động

Hãy coi một lần gõ tìm kiếm là một chuỗi bước có thể quan sát:

~~~mermaid
flowchart LR
  U[User gõ] --> I[FormControl.valueChanges]
  I --> N[Chuẩn hóa / debounce]
  N --> O[Operator switchMap]
  O --> H[HTTP Observable]
  H --> C[Outcome thành công / lỗi]
  C --> S[Signal / NgRx state]
  S --> V[Template / UI]
~~~

Trên thực tế, mỗi mũi tên có thể là một ranh giới khác nhau:

- **Nguồn phát**: FormControl, DOM event, router param, Subject, NgRx Action, Signal chuyển thành Observable.
- **Subscription**: lời gọi `subscribe()`, `AsyncPipe`, `toSignal`, `rxResource`, `ComponentStore.effect` hoặc NgRx Effect chạy pipeline.
- **Operator**: `map`, `filter`, `debounceTime`, `distinctUntilChanged`, `switchMap`, `retry`.
- **Side effect**: gửi HTTP, ghi analytics, ghi local storage, dispatch action, gọi API.
- **State commit**: `signal.set/update`, `patchState`, NgRx reducer xử lý action outcome.
- **View**: Angular template đọc Signal, `AsyncPipe`, `OnPush`/change detection.

Một thông báo “đã thấy value angular” chưa cho biết giá trị ấy đi từ đâu đến đâu.

### 1.1. Cùng một giá trị có nhiều ý nghĩa

~~~text
Input raw:      "  Angular "
Sau trim:       "Angular"
Sau lowercase:  "angular"
HTTP query:     "angular"
UI query state: "angular"
GET response:   12 kết quả
DOM:            12 cards
~~~

Nếu log chỉ có `angular` bốn lần, không biết đó là duplicate event hay các bước trong pipeline. Hãy đặt tên cho **stage** và lưu một **trace ID chung**.

### 1.2. Cùng một sự kiện có nhiều subscription

~~~text
form.valueChanges
    |
    +-- subscriber A (UI derived state)
    |
    +-- subscriber B (analytics)
    |
    +-- subscriber C (HTTP search)
~~~

Một lần gõ có thể làm xuất hiện ba log `next` vì ba consumers. Ba log không có nghĩa input đã phát ba lần. Muốn phân biệt, cần biết **source** và **subscriptionId**.

### 1.3. Một request có thể kéo dài qua nhiều bước

~~~text
traceId = search-0042
  input.next
  search.accept
  debounce.start
  debounce.end
  http.subscribe
  http.next
  state.commit
  http.complete
  http.finalize(reason=complete)
~~~

Trace chung giúp xâu chuỗi; subscription ID giúp phân biệt các lượt đăng ký; request ID giúp quyết định response có còn hợp lệ để commit state không.

## 2. Phân biệt event log, trace, metric và profiler

| Công cụ | Trả lời tốt câu hỏi | Không tự chứng minh |
| --- | --- | --- |
| **Structured log** | Sự kiện nào diễn ra, thuộc context nào? | CPU chính xác, network được server rollback |
| **Trace/span** | Một hành động đi qua những bước nào và tốn bao lâu? | Mọi event khi sampling thấp |
| **Metric** | Tỷ lệ lỗi, số lần subscribe, độ trễ p95, số request? | Nguyên nhân chi tiết của từng case |
| **Angular DevTools** | Component/Angular rendering, dependency/cập nhật nào đáng chú ý? | Backend đã commit hay chưa |
| **Browser Network** | Request khởi tạo/hoàn tất/cancel, timing phía browser? | Mọi công việc nội bộ server |
| **Chrome Performance/Profiler** | Main-thread work, stack, long tasks, memory? | Semantics của state transition |
| **HTTP server trace** | Request đã tới/hoàn thành tại backend? | User đã nhìn thấy DOM nào nếu không có client trace |

Mục tiêu của bài là log có ngữ cảnh **đủ để đặt giả thuyết đúng**, rồi dùng công cụ đo phù hợp để xác thực.

### 2.1. Không chọn log làm công cụ duy nhất

Nếu người dùng báo “kéo trang giật”, log biết một effect chạy 100 lần có thể gợi ý hướng điều tra, nhưng cần profile main thread và Angular rendering mới biết công việc nào thật sự chậm. **Số dòng log không phải đơn vị hiệu năng.**

### 2.2. Log càng nhiều không nhất thiết càng tốt

Ghi `console.log` cho mỗi lần kéo chuột, scroll hoặc mỗi item trong một list 10.000 phần tử có thể tự làm chậm ứng dụng, làm thay timing và tạo vấn đề mới. Một trace phải cân bằng **độ chi tiết** với **chi phí** và **quyền riêng tư**.

## 3. Những trường ngữ cảnh cần có trong một bản ghi

Đề xuất một schema tối thiểu:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `timestamp` | ISO UTC hoặc số ms | Đặt thứ tự sự kiện giữa các nguồn |
| `elapsedMs` | 237.4 | Đo thời lượng với đồng hồ monotonic |
| `ownerId` | `list-view-3` | Phân biệt hai instances của cùng component |
| `traceId` | `search-0042` | Nối các bước của một user intent |
| `spanId` | `http-0042-1` | Phân biệt công việc con trong trace |
| `subscriptionId` | `s-17` | Phân biệt các lần subscribe |
| `source` | `filter.form` | Nguồn phát |
| `stage` | `http.inner` | Vị trí trong pipeline |
| `event` | `subscribe/next/...` | Điều gì vừa xảy ra |
| `requestId` | `42` | Correlate async outcome và quyền commit |
| `outcome` | `complete/error/unsubscribe` | Phân biệt nguyên nhân kết thúc |
| `durationMs` | 128.2 | Thời gian thực thi một span |
| `details` | `{queryLength:7, resultCount:12}` | Metadata an toàn, không phải payload |

### 3.1. `traceId`, `requestId` và `subscriptionId` khác nhau

- **Trace ID**: đại diện một ý định hoặc một luồng công việc, ví dụ một lần Refresh.
- **Request ID**: định danh lượt HTTP hoặc operation để xác định response cũ/mới.
- **Subscription ID**: định danh việc một observer đăng ký một Observable. Một HTTP có thể bị nhiều subscriptions tạo thành nhiều network requests nếu nguồn lạnh.

Nếu mọi thứ đều đặt chung tên `id`, log khó đọc và có thể đối chiếu sai.

### 3.2. Owner ID nên có lifetime rõ

Một route component có thể được tạo hai lần. `ownerId=list-search-1` và `ownerId=list-search-2` cho biết log thuộc instance nào. Không lấy **user ID thực** làm owner ID, không đưa email/số điện thoại vào tên trace.

### 3.3. Thông tin được phép log

Thay vì:

~~~ts
// Không khuyến nghị: có thể chứa dữ liệu nhạy cảm.
console.log('input', form.getRawValue());
console.log('HTTP response', response);
~~~

Hãy log:

~~~ts
// Chỉ số lượng/loại, không phải nội dung cá nhân.
trace.record({
  event: 'input.accept',
  stage: 'search.form',
  details: { queryLength: normalizedQuery.length },
});
~~~

Log `queryLength` cũng phải tuân thủ chính sách quan sát của sản phẩm; với trường nhạy cảm, ngay cả độ dài có thể không nên thu thập.

## 4. Sự kiện trong RxJS: `subscribe` không phải `next`

Một nguồn RxJS không phát giá trị nếu chưa có subscriber, trừ những nguồn **hot** có vòng đời riêng như `Subject` hoặc event streams đã hoạt động.

~~~ts
import { Observable } from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  console.info('source setup');

  subscriber.next(1);
  subscriber.next(2);
  subscriber.complete();

  return () => console.info('source teardown');
});

console.info('before subscribe');

source$.subscribe(value => {
  console.info('consumer next', value);
});
~~~

Thứ tự minh họa:

~~~text
before subscribe
source setup
consumer next 1
consumer next 2
source teardown
~~~

Ở đây `complete` không được log vì ta chưa gắn handler cho nó. Thêm handler:

~~~ts
source$.subscribe({
  next: value => console.info('next', value),
  error: error => console.error('error', error),
  complete: () => console.info('complete'),
});
~~~

### 4.1. Subscription không đồng nghĩa “mỗi emission là request”

Một `HttpClient.get(...)` điển hình là cold Observable: mỗi subscribe có thể khởi động HTTP mới. Ngược lại `FormControl.valueChanges` là nguồn sự kiện đang hoạt động theo control, và nhiều subscribers có thể quan sát cùng một input event.

### 4.2. Nguồn cold được thực thi lại khi subscribe lại

~~~ts
import { defer, of } from 'rxjs';

let factories = 0;

const source$ = defer(() => {
  factories++;
  return of('OK');
});

source$.subscribe();
source$.subscribe();

expect(factories).toBe(2);
~~~

Một `tap(() => ...)` bên trong `source$` có thể log hai lần không phải vì operator lặp vô cớ, mà vì **hai subscriptions độc lập**.

### 4.3. Hot source có thể phát trước khi một subscriber xuất hiện

~~~ts
import { Subject } from 'rxjs';

const events = new Subject<string>();

events.next('A'); // Chưa có subscriber: không nhận.
events.subscribe(value => console.info(value));
events.next('B'); // In B.
~~~

Không thấy log A không chứng minh source không phát A. Cần instrument tại **nguồn phát** để phân biệt “không phát” và “có phát nhưng chưa ai subscribe”.

### 4.4. Log ở đâu sẽ thấy sự thật ở đó

`tap` quan sát các notifications đi **qua vị trí của nó**, không phải toàn bộ pipeline. Dời `tap` trước/sau `filter` sẽ tạo số log khác nhau dù source thực phát cùng số lần.

## 5. Bốn cách kết thúc một Observable

Cần phân biệt các dấu mốc:

- `complete`: upstream thông báo kết thúc thành công.
- `error`: upstream thông báo lỗi và kết thúc.
- `unsubscribe`: downstream chủ động ngắt đăng ký trước khi nguồn hoàn tất.
- `finalize`: cleanup callback chạy khi subscription kết thúc bằng **complete, error hoặc unsubscribe**.

~~~ts
import {
  finalize,
  interval,
  take,
  tap,
} from 'rxjs';

const subscription = interval(100).pipe(
  tap({
    complete: () => console.info('complete'),
  }),
  finalize(() => console.info('finalize')),
).subscribe();

subscription.unsubscribe(); // Trước khi nguồn complete.
~~~

Với trường hợp này, `finalize` chạy nhưng `tap({complete})` **không** chạy. Nếu log chỉ ghi `finalize` và gắn nhãn “success”, chẩn đoán sẽ sai.

### 5.1. Bảng vòng đời

| Nguồn kết thúc do | `next` | `complete` | `error` | `finalize` |
| --- | --- | --- | --- | --- |
| `of(1,2)` | 1,2 | Có | Không | Có |
| `throwError(...)` | Có thể không | Không | Có | Có |
| `interval(...)` bị unsubscribe | Có thể có | Không | Không | Có |
| `switchMap` hủy inner cũ | Inner đã phát gì thì thấy | Thường không | Thường không | Có |
| `take(1)` hoàn tất | 1 | Có ở output | Không | Có |

Trong một pipeline có nhiều subscriptions, completion của **output** không nhất thiết đồng nghĩa **upstream source đã tự complete**: các operators có thể unsubscribe upstream khi đã đủ dữ liệu.

### 5.2. Error không phải unsubscribe thông thường

Một source lỗi cũng dẫn đến teardown. Vì thế chỉ đếm `finalize` không phân biệt lỗi và hủy chủ động. Cần lưu một biến **termination reason** từ `tap({error,complete})` trước `finalize`.

### 5.3. Cleanup không chứng minh server rollback

Khi HttpClient inner bị unsubscribe, Angular/browser thường cố gắng abort request ở transport phía client. Server có thể **đã nhận, đang xử lý hoặc đã commit một lệnh ghi**. Chỉ ghi `client_unsubscribe`/`transport_cancelled` nếu thật sự có bằng chứng; không ghi `server_cancelled` khi chưa có server trace.

## 6. Đặt `tap` trước/sau operator để tìm điểm rơi

Giả sử user phát bốn input: `'a'`, `'an'`, `'ang'`, `'angular'`.

~~~ts
import {
  debounceTime,
  distinctUntilChanged,
  map,
  tap,
} from 'rxjs';

const normalized$ = source$.pipe(
  tap(value => log('raw.next', { length: value.length })),
  map(value => value.trim().toLowerCase()),
  tap(value => log('normalized.next', { length: value.length })),
  debounceTime(250),
  tap(() => log('debounced.next', {})),
  distinctUntilChanged(),
  tap(() => log('distinct.next', {})),
);
~~~

Đây là **đoạn pipeline minh họa**: `source$` và `log` là input/logger cần khai báo trong bài thực hành cụ thể. Ý nghĩa:

- Log trước `map` cho biết source thực phát gì.
- Log sau `map` cho biết normalization có làm đổi ý nghĩa không.
- Log sau `debounceTime` cho biết những giá trị nào được chấp nhận theo khoảng thời gian.
- Log sau `distinctUntilChanged` cho biết những giá trị còn đi tiếp.

### 6.1. Vì sao chỉ log cuối stream thường thiếu?

Nếu chỉ thấy một output `angular`, không biết trước đó source phát một lần hay bốn lần. Không thể kết luận người dùng có gõ nhiều keystrokes hay `debounceTime` có tác dụng.

### 6.2. Vì sao log tất cả stages không nên bật vĩnh viễn?

Một pipeline có 10 operators × 1.000 events/s sẽ tạo 10.000 log/s nếu log mỗi stage. Production nên dùng sampling hoặc đo counter/rate trước, bật trace chi tiết theo **một request/session debug được cho phép** khi cần.

### 6.3. `tap` không biến stream thành shared source

~~~ts
const traced$ = http.get('/api/listings').pipe(
  tap(() => log('http.next', {})),
);
traced$.subscribe();
traced$.subscribe();
~~~

Hai subscriptions vẫn có thể tạo hai HTTP requests. `tap` chỉ quan sát, không chia sẻ. Khi chẩn đoán “API gọi đôi”, kiểm tra **nơi subscribe và chia sẻ upstream** trước khi kết luận backend trả trùng.

## 7. Bộ quy tắc đặt tên event log

Dùng tên **sự kiện đã xảy ra**, không dùng câu hứa hoặc kết luận mơ hồ.

| Log không rõ | Log gợi ý | Lý do |
| --- | --- | --- |
| `start` | `search.input.accepted` | Có nguồn và hành động |
| `loading` | `search.state.loading` | Rõ state đã được commit |
| `sub` | `http.subscribe` | Rõ một registration |
| `done` | `http.complete` | Phân biệt complete và cancel |
| `finish` | `http.finalize` + `reason` | Finalize có 3 nguyên nhân |
| `ok` | `search.response.accepted` | Chỉ response hợp lệ được commit |
| `cancel` | `http.inner.unsubscribed` | Chỉ khẳng định client lifecycle |
| `error` | `http.error` + `category` | Không log raw token/stack |
| `render` | `view.render.observed` | Chỉ log khi thực sự quan sát |
| `duplicate` | `source.subscription.count_exceeded` | Có bằng chứng và giới hạn |

### 7.1. Tách intent, start, outcome, commit

~~~text
search.input.accepted      -> người dùng đã yêu cầu
http.subscribe             -> một Observable HTTP có subscriber
http.next                  -> HTTP Observable phát response
search.response.accepted   -> response còn quyền áp dụng
search.state.committed     -> state owner đã ghi
view.render.observed       -> một lần UI có kết quả được quan sát
~~~

Không suy “UI đã hiển thị” chỉ từ `http.next`; error ở mapping, stale guard hoặc change detection có thể ngăn kết quả xuất hiện.

### 7.2. Hai log có cùng timestamp vẫn có thứ tự

Timestamp độ phân giải millisecond có thể trùng nhau. Với luồng nội bộ, thêm `sequence` tăng dần trong sink theo một owner/scope hoặc dùng `performance.now()` để đo elapsed. Đừng tự kết luận thứ tự nhân quả từ timestamp khi các log được gửi bất đồng bộ tới dịch vụ bên ngoài.


## 8. Thiết kế log sink có cấu trúc, thay vì phụ thuộc `console.log`

Để test được logic chẩn đoán, ta tách **logic sinh bản ghi** khỏi nơi hiển thị/gửi bản ghi. Mỗi bản ghi giữ thông tin ngữ cảnh cố định; sink quyết định in console, lưu bộ nhớ test hay gửi telemetry.

~~~ts
// trace.types.ts
export type TraceEndReason =
  | 'complete'
  | 'error'
  | 'unsubscribe';

export type TraceMetadata = Readonly<
  Record<string, string | number | boolean | null>
>;

export interface TraceContext {
  readonly ownerId: string;
  readonly traceId: string;
  readonly requestId?: number;
}

export interface TraceRecord extends TraceContext {
  readonly stage: string;
  readonly event: string;
  readonly atMs: number;
  readonly subscriptionId?: string;
  readonly endReason?: TraceEndReason;
  readonly durationMs?: number;
  readonly metadata?: TraceMetadata;
}

export interface TraceSink {
  record(entry: TraceRecord): void;
}

export interface TraceClock {
  nowMs(): number;
}
~~~

### 8.1. Một Clock thay cho đọc đồng hồ rải rác

~~~ts
// trace.clock.ts
import { TraceClock } from './trace.types';

export const monotonicClock: TraceClock = {
  nowMs: () => performance.now(),
};
~~~

`performance.now()` cho phép đo **khoảng thời gian** tốt hơn đồng hồ lịch `Date.now()` vì là monotonic theo môi trường hỗ trợ. Khi SSR hoặc chạy test không có API này, hãy cung cấp Clock tương ứng nền tảng qua DI/factory, không gọi global không tồn tại. Không dùng elapsed từ máy client để suy ra thời gian làm việc chính xác của server.

### 8.2. Sink cho unit test

~~~ts
// memory-trace.sink.ts
import {
  TraceRecord,
  TraceSink,
} from './trace.types';

export class MemoryTraceSink implements TraceSink {
  readonly records: TraceRecord[] = [];

  record(entry: TraceRecord): void {
    this.records.push(entry);
  }

  clear(): void {
    this.records.length = 0;
  }
}
~~~

Trong test, ta assert `records.map(record=>record.event)`, `subscriptionId` và `endReason`; không phải chụp ảnh console rồi so thủ công.

### 8.3. Sink cho debug ở trình duyệt

~~~ts
// console-trace.sink.ts
import { Injectable, isDevMode } from '@angular/core';
import {
  TraceRecord,
  TraceSink,
} from './trace.types';

@Injectable({ providedIn: 'root' })
export class ConsoleTraceSink implements TraceSink {
  record(entry: TraceRecord): void {
    if (!isDevMode()) {
      return;
    }

    // Tất cả fields phải được redacted trước khi tới đây.
    // Logger không được thay đổi logic luồng do lỗi ghi log.
    try {
      console.debug('[reactive-trace]', entry);
    } catch {
      // Không biến lỗi ghi log thành lỗi của luồng nghiệp vụ.
    }
  }
}
~~~

Đây là **logger demo cho môi trường phát triển**, không phải policy telemetry production. Production cần kiểm soát mức độ log, sampling, access control, retention và phép bỏ dữ liệu nhạy cảm trước khi bản ghi rời thiết bị.

### 8.4. Sink không nên gây side effect có khả năng thay đổi xử lý

Nếu `sink.record` ném exception, một operator `tap` có thể khiến Observable báo `error` thay vì chạy business logic như bình thường. Một sink an toàn nên giới hạn chi phí, tránh chặn main thread và xử lý lỗi nội bộ. Khi test bằng `MemoryTraceSink`, thao tác push array có thể rất đơn giản; môi trường production đòi hỏi cơ chế bảo vệ tốt hơn.

## 9. Operator `traceObservable`: ghi theo từng subscription

Điểm mấu chốt là **mỗi lượt subscribe có một lifetime riêng**. Nếu tạo `subscriptionId` ngoài `defer` và dùng lại khi hai subscribers đăng ký, log sẽ gộp sai hai đường xử lý.

~~~ts
// trace-observable.ts
import {
  defer,
  finalize,
  MonoTypeOperatorFunction,
  tap,
} from 'rxjs';
import {
  TraceClock,
  TraceContext,
  TraceEndReason,
  TraceSink,
} from './trace.types';

export function traceObservable<T>(
  stage: string,
  contextFactory: () => TraceContext,
  sink: TraceSink,
  clock: TraceClock,
): MonoTypeOperatorFunction<T> {
  let counter = 0;

  return source$ =>
    defer(() => {
      // Snapshot context tại thời điểm subscribe.
      const context = contextFactory();
      const subscriptionId =
        stage + '/sub-' + (++counter);
      const startedAt = clock.nowMs();

      // Nếu không có complete/error, teardown là unsubscribe.
      let endReason: TraceEndReason = 'unsubscribe';

      const write = (
        event: string,
        extra: {
          readonly endReason?: TraceEndReason;
          readonly durationMs?: number;
        } = {},
      ) => sink.record({
        ...context,
        stage,
        event,
        subscriptionId,
        atMs: clock.nowMs(),
        ...extra,
      });

      write('observable.subscribe');

      return source$.pipe(
        tap({
          // Không log raw payload: chỉ sự kiện phát đã xảy ra.
          next: () => write('observable.next'),

          error: () => {
            endReason = 'error';
            write('observable.error');
          },

          complete: () => {
            endReason = 'complete';
            write('observable.complete');
          },
        }),

        finalize(() => {
          write('observable.finalize', {
            endReason,
            durationMs:
              Math.max(0, clock.nowMs() - startedAt),
          });
        }),
      );
    });
}
~~~

### 9.1. Tại sao phải dùng `defer`?

~~~ts
const traced$ = api.getListings().pipe(
  traceObservable(
    'http.listings',
    () => ({
      ownerId: 'listing-view-1',
      traceId: 'search-17',
      requestId: 17,
    }),
    sink,
    clock,
  ),
);
~~~

Lúc tạo `traced$`, chưa có HTTP hoặc subscription. Mỗi khi một consumer subscribe, `defer` lấy snapshot context, tăng counter và ghi `observable.subscribe`. Nguồn lạnh bắt đầu theo lần đăng ký tương ứng.

### 9.2. Vì sao không dùng `new Date()` cho elapsed?

Một clock lịch có thể bị điều chỉnh khi hệ thống đồng bộ thời gian. Đo **duration** nên dựa trên clock monotonic. `atMs` trong ví dụ cũng là giá trị theo clock đo, nên không phải timestamp UTC mang qua nhiều thiết bị. Nếu cần log tập trung, bổ sung một **wall-clock timestamp riêng** đã được đồng bộ, và giữ elapsed monotonic để đo thời gian.

### 9.3. `finalize` có kết quả như thế nào?

~~~text
Observable of(1):
  observable.subscribe
  observable.next
  observable.complete
  observable.finalize endReason=complete

Observable throwError:
  observable.subscribe
  observable.error
  observable.finalize endReason=error

Observable bị unsubscribe:
  observable.subscribe
  [0 hoặc nhiều observable.next]
  observable.finalize endReason=unsubscribe
~~~

Khi một operator như `take(1)` hoàn thành **downstream**, upstream bị unsubscribe sau một value mà không nhất thiết gọi complete callback của nó. Hãy đặt trace ở đúng phía để không hiểu sai.

### 9.4. Vì sao không log trực tiếp giá trị `T`?

Operator dùng `tap({next:()=>...})` cố tình không truy cập nội dung. Một type `T` có thể là object chứa email, địa chỉ, token, hồ sơ người thuê. Khi cần metadata, tạo một allowlist mapper **tại chỗ đã biết domain** (ví dụ `resultCount`), không stringify mọi payload theo mặc định.

### 9.5. Giới hạn của subscription ID

`counter` thuộc một operator instance. Nếu tạo nhiều operator instances đều có stage `'http.listings'`, hai ID nội bộ có thể trùng. Để xuất telemetry tập trung, ghép `ownerId + stage + subscriptionId` hoặc cấp ID từ một owner-scoped/global sequence generator. Trong bài, `ownerId` và `traceId` phân biệt các instances.

## 10. Kiểm thử operator với nguồn đồng bộ, lỗi và hủy

Ta dùng fake clock để tránh test phụ thuộc thời gian thực.

~~~ts
// trace-observable.spec.ts
import {
  NEVER,
  of,
  throwError,
} from 'rxjs';

import { MemoryTraceSink } from './memory-trace.sink';
import { traceObservable } from './trace-observable';
import { TraceClock } from './trace.types';

class FakeClock implements TraceClock {
  private currentMs = 0;

  nowMs(): number {
    return this.currentMs;
  }

  advance(ms: number): void {
    this.currentMs += ms;
  }
}

const context = () => ({
  ownerId: 'test-owner',
  traceId: 'case-1',
  requestId: 1,
});
~~~

### 10.1. `of`: có subscribe, next, complete, finalize

~~~ts
it('ghi đúng lifetime khi nguồn complete', () => {
  const sink = new MemoryTraceSink();
  const clock = new FakeClock();

  const observed: number[] = [];

  of(10, 20).pipe(
    traceObservable('numbers', context, sink, clock),
  ).subscribe(value => observed.push(value));

  expect(observed).toEqual([10, 20]);

  expect(sink.records.map(r => r.event)).toEqual([
    'observable.subscribe',
    'observable.next',
    'observable.next',
    'observable.complete',
    'observable.finalize',
  ]);

  const finalRecord = sink.records.at(-1)!;

  expect(finalRecord.endReason).toBe('complete');
  expect(finalRecord.durationMs).toBe(0);
});
~~~

### 10.2. `throwError`: lỗi và finalize, không có complete

~~~ts
it('ghi error khác complete', () => {
  const sink = new MemoryTraceSink();
  const clock = new FakeClock();

  throwError(() => new Error('offline')).pipe(
    traceObservable('api.error', context, sink, clock),
  ).subscribe({
    error: () => {
      // Test intentionally handles the error.
    },
  });

  expect(sink.records.map(r => r.event)).toEqual([
    'observable.subscribe',
    'observable.error',
    'observable.finalize',
  ]);

  expect(sink.records.at(-1)?.endReason)
    .toBe('error');
});
~~~

Không cần ghi raw `Error.message` để chứng minh event error. Trong production, nếu phải phân loại lỗi, dùng category/status allowlist thay vì stack chứa thông tin nhạy cảm.

### 10.3. `NEVER`: unsubscribe nhưng không complete

~~~ts
it('unsubscribe chạy finalize với lý do unsubscribe', () => {
  const sink = new MemoryTraceSink();
  const clock = new FakeClock();

  const subscription = NEVER.pipe(
    traceObservable('never', context, sink, clock),
  ).subscribe();

  clock.advance(125);
  subscription.unsubscribe();

  expect(sink.records.map(r => r.event)).toEqual([
    'observable.subscribe',
    'observable.finalize',
  ]);

  const finalRecord = sink.records.at(-1)!;

  expect(finalRecord.endReason).toBe('unsubscribe');
  expect(finalRecord.durationMs).toBe(125);
});
~~~

`NEVER` không phát next/error/complete. Test này rất hữu ích để đảm bảo logger không nhầm **cancellation** thành **success**.

### 10.4. Hai subscriptions có ID khác nhau

~~~ts
it('mỗi subscribe có subscriptionId riêng', () => {
  const sink = new MemoryTraceSink();
  const clock = new FakeClock();

  const stream$ = of('OK').pipe(
    traceObservable('cold', context, sink, clock),
  );

  stream$.subscribe();
  stream$.subscribe();

  const starts = sink.records.filter(r =>
    r.event === 'observable.subscribe',
  );

  expect(starts.length).toBe(2);
  expect(starts[0].subscriptionId)
    .not.toBe(starts[1].subscriptionId);
});
~~~

Nếu hai HTTP được gọi do hai subscribers cùng nguồn lạnh, test trên cho thấy cần phân biệt subscription instances; không kết luận hai `next` đồng nghĩa source phát hai input.

## 11. Log ngữ cảnh phải gắn với input, không chỉ với stream dài hạn

Một stream `FormControl.valueChanges` có thể có **một** subscription suốt đời component nhưng nhận hàng trăm emissions. Nếu `traceObservable` chụp `traceId` khi subscribe nguồn FormControl, nó không thể tự biết mỗi lần user gõ thuộc trace ID mới nào.

### 11.1. Thêm correlation ID ở nơi command được tạo

~~~ts
export interface SearchIntent {
  readonly term: string;
  readonly traceId: string;
  readonly requestId: number;
  readonly ownerId: string;
  readonly source: 'form' | 'refresh' | 'route';
}

let nextRequestId = 0;

function makeIntent(
  rawTerm: string,
  ownerId: string,
  source: SearchIntent['source'],
): SearchIntent {
  const requestId = ++nextRequestId;

  return {
    term: rawTerm.trim().toLowerCase(),
    traceId: 'search-' + requestId,
    requestId,
    ownerId,
    source,
  };
}
~~~

Đây là factory demo ở **một owner**. Với nhiều owners, cung cấp sequence generator phù hợp để không trùng trace IDs trong hệ telemetry tập trung; khi đưa trace xuyên service/backend, thường dùng trace context chuẩn thay vì tự ghép ID ngắn.

### 11.2. Log metadata của từng command

~~~ts
const intent = makeIntent(
  'Angular',
  'listing-view-2',
  'form',
);

sink.record({
  ownerId: intent.ownerId,
  traceId: intent.traceId,
  requestId: intent.requestId,
  stage: 'search.input',
  event: 'search.input.accepted',
  atMs: clock.nowMs(),
  metadata: {
    source: intent.source,
    queryLength: intent.term.length,
  },
});
~~~

Không log toàn bộ `term` nếu người dùng có thể nhập địa chỉ cá nhân hoặc thông tin nhạy cảm vào ô search.

### 11.3. Với `switchMap`, context inner phải lấy từ command tương ứng

~~~ts
input$.pipe(
  switchMap(intent =>
    api.search(intent.term).pipe(
      traceObservable(
        'http.search',
        () => ({
          ownerId: intent.ownerId,
          traceId: intent.traceId,
          requestId: intent.requestId,
        }),
        sink,
        clock,
      ),
    ),
  ),
);
~~~

`intent` được closure giữ cho đúng inner; response của A không thể bị log nhầm với `traceId` B chỉ vì một biến “currentTraceId” ngoài pipeline đã thay đổi.

### 11.4. Đừng dùng biến mutable global `currentTraceId` cho mọi request

~~~ts
// Rủi ro:
let currentTraceId = '';

const result$ = input$.pipe(
  tap(intent => {
    currentTraceId = intent.traceId;
  }),
  mergeMap(intent =>
    api.search(intent.term).pipe(
      tap(() => log(currentTraceId)),
    ),
  ),
);
~~~

Khi A và B chạy song song, callback A có thể đọc ID B. Chỉ log kết quả theo **correlation context được capture riêng** từ command A.

## 12. Hai loại thời gian: latency và thứ tự sự kiện

Một bản ghi có thể cần cả hai:

- **Wall time**: một timestamp UTC để đối chiếu với log backend, thường không monotonic tuyệt đối.
- **Elapsed monotonic**: số milliseconds từ đầu một span để đo latency cục bộ.

~~~text
client wall time: 2026-12-16T03:40:00.000Z
traceId: search-42
http.subscribe: elapsed=0ms
http.finalize: elapsed=182.7ms
endReason: complete
~~~

### 12.1. Không dùng độ lệch hai máy làm latency chính xác

Client clock và server clock có thể lệch. `serverFinishedAt - clientStartedAt` không phải HTTP latency tin cậy trừ khi có hệ thống đồng bộ clock/correlate phù hợp. Dùng browser Network Timing hoặc tracer instrumentation theo chuẩn nếu cần đo network details.

### 12.2. `durationMs` phải thuộc cùng một span

Nếu A bắt đầu rồi B bắt đầu, đừng gán `durationMs = end(B)-start(A)` chỉ vì một biến `startTime` mutable đã bị thay. `defer` ở operator trên lưu `startedAt` **riêng cho mỗi subscription**.

### 12.3. Log có thể đến hệ thống tập trung lệch thứ tự

Các bản ghi gửi qua HTTP telemetry, worker hoặc batching có thể tới sau nhau. Phân tích phải dùng correlation IDs, stage và sequence; không suy chỉ từ thứ tự dòng xuất hiện trên một dashboard.


## 13. Ví dụ xuyên suốt: màn hình tìm căn hộ và ba điểm khó chẩn đoán

Ứng dụng giả định có API:

~~~http
GET /api/listings?q=studio

[
  {
    "id": "p1",
    "title": "Căn hộ studio",
    "monthlyRent": 8500000
  }
]
~~~

Đây là dữ liệu **minh họa**, không phải giá thuê hoặc endpoint thật của một doanh nghiệp. UI gồm ô tìm kiếm, nút Refresh, trạng thái tải và danh sách kết quả.

Ba lỗi ta muốn phân biệt:

1. **Request thừa:** gọi GET hai lần vì component kết nối `valueChanges` hai lần, hoặc vì hai consumers subscribe vào cold HTTP.
2. **Kết quả cũ:** GET A trả về trong lúc user đã chọn query B. Cần biết A có bị unsubscribe không, và B có quyền commit không.
3. **Sai trạng thái loading:** callback cleanup của A làm UI hết loading dù B vẫn pending. Cần biết cleanup thuộc `requestId` nào.

### 13.1. Chính sách nghiệp vụ

- Text `'  Studio  '` được chuẩn hóa thành `'studio'`; đây là giả định API search không phân biệt hoa thường.
- User gõ thì trì hoãn gửi GET 200 ms để giảm request.
- **Ngay khi input mới tới**, GET cũ bị unsubscribe.
- User bấm Refresh thì gửi GET ngay, kể cả query không đổi.
- Query rỗng trở về `idle`, clear danh sách và hủy GET cũ.
- GET `[]` thành công là `ready` với 0 kết quả, không phải lỗi.
- HTTP error chuyển `error`, lần search/Refresh sau vẫn hoạt động.
- Chỉ response có request ID **đang loading** mới được phép commit.
- Không log text tìm kiếm hoặc response đầy đủ; chỉ `queryLength` và `resultCount`.

### 13.2. State union

~~~ts
// listing-search.models.ts
export interface Listing {
  readonly id: string;
  readonly title: string;
  readonly monthlyRent: number;
}

export type SearchStatus =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'debouncing';
      readonly requestId: number;
    }
  | {
      readonly kind: 'loading';
      readonly requestId: number;
    }
  | {
      readonly kind: 'ready';
      readonly requestId: number;
    }
  | {
      readonly kind: 'error';
      readonly requestId: number;
      readonly category: 'network' | 'unknown';
    };

export interface ListingSearchViewState {
  readonly query: string;
  readonly listings: readonly Listing[];
  readonly status: SearchStatus;
}
~~~

Dùng **một Signal state object** giúp việc commit query, danh sách và status nhất quán khi một transition cần cập nhật nhiều fields. Với nhiều Signal riêng, một consumer đồng bộ có thể quan sát trạng thái trung gian giữa các lần `set`.

## 14. ID generator và Clock: tạo ranh giới dễ kiểm thử

~~~ts
// trace-infrastructure.ts
import {
  Injectable,
  InjectionToken,
} from '@angular/core';
import { TraceClock } from './trace.types';
import { monotonicClock } from './trace.clock';

@Injectable({ providedIn: 'root' })
export class TraceIds {
  private nextId = 0;

  next(prefix: string): string {
    this.nextId += 1;
    return prefix + '-' + this.nextId;
  }
}

export const TRACE_CLOCK = new InjectionToken<TraceClock>(
  'TRACE_CLOCK',
  {
    providedIn: 'root',
    factory: () => monotonicClock,
  },
);
~~~

`TraceIds` demo chỉ cần duy nhất **trong một Angular app instance**. Khi nhiều tabs, SSR requests hoặc services độc lập gửi log về cùng backend, nó không bảo đảm uniqueness toàn hệ thống. Production nên dựa trên trace context chuẩn hoặc generator phù hợp bảo mật, không dùng sequence ngắn như một định danh toàn cục.

### 14.1. Vì sao không tạo ID bằng `Date.now()`?

Hai event trong cùng millisecond có thể có ID trùng, nhất là trên máy nhanh. Sequence nhỏ đủ cho demo/test; trong production dùng ID generator thích hợp. `Date.now` cũng không phải đồng hồ thích hợp để đo duration.

### 14.2. Counter request và trace ID có lifetime khác

Trong state service, `requestId` là số tăng theo instance để so outcome cũ/mới. `traceId` có thể là chuỗi sinh từ một service riêng để liên kết spans. Khi user mở hai components, cả hai có thể có `requestId=1` nhưng `ownerId` khác; kết hợp các fields mới phân biệt được.

## 15. Dựng Angular service có logging theo từng request

Dưới đây là ví dụ hoàn chỉnh. Nó dùng `Subject<SearchIntent>` cho **command events** và một WritableSignal private cho **trạng thái hiện hành**.

~~~ts
// listing-search.state.ts
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  EMPTY,
  Observable,
  Subject,
  catchError,
  of,
  switchMap,
  tap,
  timer,
} from 'rxjs';

import {
  Listing,
  ListingSearchViewState,
} from './listing-search.models';
import { ConsoleTraceSink } from './console-trace.sink';
import { traceObservable } from './trace-observable';
import {
  TRACE_CLOCK,
  TraceIds,
} from './trace-infrastructure';
import { TraceSink } from './trace.types';

type InputSource = 'form' | 'refresh';

interface SearchIntent {
  readonly ownerId: string;
  readonly traceId: string;
  readonly requestId: number;
  readonly term: string;
  readonly source: InputSource;
}

@Injectable()
export class ListingSearchState {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly ids = inject(TraceIds);
  private readonly clock = inject(TRACE_CLOCK);
  private readonly sink: TraceSink = inject(ConsoleTraceSink);

  readonly ownerId = this.ids.next('listing-view');

  private nextRequestId = 0;
  private connectedToForm = false;
  private readonly inputs = new Subject<SearchIntent>();

  private readonly _view = signal<ListingSearchViewState>({
    query: '',
    listings: [],
    status: { kind: 'idle' },
  });

  readonly view = this._view.asReadonly();
  readonly listings = computed(() => this.view().listings);
  readonly status = computed(() => this.view().status);
  readonly resultCount = computed(() =>
    this.listings().length,
  );

  constructor() {
    this.inputs.pipe(
      tap(intent => this.record(
        intent,
        'search.input',
        'search.intent.received',
        {
          source: intent.source,
          queryLength: intent.term.length,
        },
      )),

      // Raw command mới unsubscribe inner hiện hành ngay.
      switchMap(intent => {
        if (!intent.term) {
          this._view.set({
            query: '',
            listings: [],
            status: { kind: 'idle' },
          });

          this.record(
            intent,
            'search.state',
            'search.state.idle',
          );

          return EMPTY;
        }

        this._view.update(old => ({
          ...old,
          query: intent.term,
          status: {
            kind: 'debouncing',
            requestId: intent.requestId,
          },
        }));

        this.record(
          intent,
          'search.state',
          'search.state.debouncing',
        );

        const ready$ =
          intent.source === 'refresh'
            ? of(0)
            : timer(200);

        return ready$.pipe(
          switchMap(() => {
            this._view.update(old => ({
              ...old,
              status: {
                kind: 'loading',
                requestId: intent.requestId,
              },
            }));

            this.record(
              intent,
              'search.state',
              'search.state.loading',
            );

            return this.http.get<readonly Listing[]>(
              '/api/listings',
              { params: { q: intent.term } },
            ).pipe(
              traceObservable(
                'http.listings',
                () => ({
                  ownerId: intent.ownerId,
                  traceId: intent.traceId,
                  requestId: intent.requestId,
                }),
                this.sink,
                this.clock,
              ),

              tap(listings => {
                const status = this._view().status;

                if (
                  status.kind !== 'loading' ||
                  status.requestId !== intent.requestId
                ) {
                  this.record(
                    intent,
                    'search.state',
                    'search.response.discarded',
                  );
                  return;
                }

                this._view.update(old => ({
                  ...old,
                  listings: listings.map(item => ({
                    ...item,
                  })),
                  status: {
                    kind: 'ready',
                    requestId: intent.requestId,
                  },
                }));

                this.record(
                  intent,
                  'search.state',
                  'search.state.committed',
                  { resultCount: listings.length },
                );
              }),

              catchError(() => {
                const status = this._view().status;

                if (
                  status.kind === 'loading' &&
                  status.requestId === intent.requestId
                ) {
                  this._view.update(old => ({
                    ...old,
                    status: {
                      kind: 'error',
                      requestId: intent.requestId,
                      category: 'unknown',
                    },
                  }));

                  this.record(
                    intent,
                    'search.state',
                    'search.state.error',
                    { category: 'unknown' },
                  );
                }

                // Error được xử lý trong HTTP inner.
                return EMPTY;
              }),
            );
          }),
        );
      }),

      takeUntilDestroyed(this.destroyRef),
    ).subscribe();
  }

  connectTerms(source$: Observable<string>): void {
    if (this.connectedToForm) {
      // Không tạo thêm subscription ngoài ý muốn.
      return;
    }

    this.connectedToForm = true;

    source$.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(term => this.search(term, 'form'));
  }

  search(rawTerm: string, source: InputSource): void {
    const term = rawTerm.trim().toLowerCase();
    const requestId = ++this.nextRequestId;

    const intent: SearchIntent = {
      term,
      source,
      requestId,
      ownerId: this.ownerId,
      traceId: this.ids.next('search'),
    };

    this.inputs.next(intent);
  }

  private record(
    intent: SearchIntent,
    stage: string,
    event: string,
    metadata?: Readonly<
      Record<string, string | number | boolean | null>
    >,
  ): void {
    this.sink.record({
      ownerId: intent.ownerId,
      traceId: intent.traceId,
      requestId: intent.requestId,
      stage,
      event,
      metadata,
      atMs: this.clock.nowMs(),
    });
  }
}
~~~

**Lưu ý tương thích:** Snippet dùng Angular hiện đại với `takeUntilDestroyed`, `signal`, `computed`, standalone providers và RxJS. `TRACE_CLOCK` cùng các helpers đã được định nghĩa ở các mục trước; khi tách thành file thật, imports cần đúng với cấu trúc dự án.

### 15.1. Vì sao `switchMap` được đặt trước timer?

Nếu đặt `debounceTime(200)` **trước** `switchMap`, GET A đang pending có thể tiếp tục cho đến khi input B vượt qua 200 ms. Ở đây, `switchMap` nhận **raw command B ngay**, unsubscribe HTTP A trước rồi mới chờ timer của B.

### 15.2. Tại sao `traceObservable` phải ở trước `catchError`?

Muốn log error của **HTTP source**, đặt trace ở trong HTTP inner trước `catchError`. Nếu `catchError` biến lỗi thành `EMPTY` rồi đặt trace sau đó, operator trace có thể ghi `complete` cho chuỗi đã được recovery, khiến bạn tưởng HTTP thành công.

### 15.3. Vì sao log `http.next` trước `search.state.committed`?

`traceObservable` nằm trước `tap` commit; nó log notification đến từ HTTP trước khi state được cập nhật. Điều này giúp phân biệt:

- Response thực sự đến (`observable.next`).
- Response được chấp nhận (`search.state.committed`).
- Response bị bỏ vì không còn request hiện hành (`search.response.discarded`).

Đừng biến “HTTP response đã về” thành “UI đã hiển thị” khi chưa xác minh state/render.

### 15.4. Vì sao không luôn clear listings lúc loading?

Ví dụ giữ list cũ trong state khi `debouncing/loading/error` và để template chỉ hiển thị data ở `ready`. Điều này tránh reset list liên tục khi user gõ; một UX stale-while-revalidate có thể hiển thị rõ data cũ kèm trạng thái riêng. Cần test policy chứ không coi stale data là mặc định đúng.

### 15.5. Một điểm cần cân nhắc về log volume

Mỗi input gõ tạo `search.intent.received` và `search.state.debouncing`, mỗi HTTP tạo nhiều lifecycle events. Trong production, có thể chỉ bật log chi tiết cho một số traces hoặc lỗi, thay vì ghi mọi keystroke của tất cả người dùng.

### 15.6. Khi nguồn lỗi ở vòng ngoài

`catchError` của ví dụ xử lý lỗi HTTP trong inner. Nếu một callback logging, normalization hoặc operator ở **outer** ném lỗi không được bắt, toàn bộ subscription có thể kết thúc. Test/giới hạn lỗi của sink và input validation vẫn quan trọng. Không tự kết luận “catchError cho HTTP” bảo đảm không bao giờ mất stream.

## 16. Gắn service với component Angular và lifetime phù hợp

~~~ts
// listing-search.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  OnInit,
} from '@angular/core';
import {
  FormControl,
  ReactiveFormsModule,
} from '@angular/forms';
import { ListingSearchState } from './listing-search.state';

@Component({
  selector: 'app-listing-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  providers: [ListingSearchState],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <label for="listing-term">Tìm căn hộ</label>
      <input
        id="listing-term"
        [formControl]="term"
      />

      <button
        type="button"
        (click)="refresh()"
      >
        Làm mới
      </button>

      @if (state.status(); as status) {
        @switch (status.kind) {
          @case ('idle') {
            <p>Nhập từ khóa để bắt đầu.</p>
          }
          @case ('debouncing') {
            <p>Đang nhận từ khóa...</p>
          }
          @case ('loading') {
            <p role="status">Đang tải...</p>
          }
          @case ('error') {
            <p role="alert">
              Tải thất bại. Có thể thử lại.
            </p>
          }
          @case ('ready') {
            <p>{{ state.resultCount() }} kết quả</p>
            <ul>
              @for (
                item of state.listings();
                track item.id
              ) {
                <li>{{ item.title }}</li>
              }
            </ul>
          }
        }
      }
    </section>
  `,
})
export class ListingSearchComponent implements OnInit {
  readonly state = inject(ListingSearchState);

  readonly term = new FormControl('', {
    nonNullable: true,
  });

  ngOnInit(): void {
    this.state.connectTerms(this.term.valueChanges);
  }

  refresh(): void {
    this.state.search(
      this.term.value,
      'refresh',
    );
  }
}
~~~

### 16.1. Vì sao không subscribe ở mỗi lần click?

`connectTerms` chỉ nối nguồn FormControl một lần, có guard chống gắn hai lần, và `takeUntilDestroyed(this.destroyRef)` quản lý subscription theo instance của `ListingSearchState`. Nếu code chạy `this.state.connectTerms(...)` trong mọi click hoặc `ngAfterViewChecked` mà không có guard, có thể có nhiều nguồn input được đăng ký song song.

### 16.2. Khi component bị destroy

Vì `ListingSearchState` được provide trong `providers` của component, khi component injector thực sự destroy, `DestroyRef` của service phát teardown. Inner `switchMap` đang chờ timer hoặc HTTP bị unsubscribe; `traceObservable.finalize` của HTTP đang active sẽ log `endReason='unsubscribe'`.

### 16.3. Component root vs shared owner

Nếu chuyển `ListingSearchState` lên root provider, rời route **không tự** destroy instance root. Khi đó cần quyết định source nào phải ngừng, có cần lưu kết quả chung không và có cần explicit cancel/reset khi đổi user không. Logger `ownerId` giúp phát hiện một subscription thuộc owner đã không còn hiển thị.

### 16.4. Log không phải phép đo render tự động

Log `search.state.committed` đến ngay sau `_view.update`, nhưng Angular change detection/`OnPush` có lịch riêng. Nếu muốn đo “user nhìn thấy danh sách” cần test DOM/Angular DevTools hoặc instrumentation render được thiết kế đúng; không đánh dấu `ui.rendered` ở ngay callback HTTP.

## 17. Đọc timeline chuẩn của search A → search B

Giả sử user bấm Refresh query A, khi HTTP A đang pending thì gõ B. B chưa gửi HTTP ngay vì chờ 200 ms.

~~~text
time | ownerId  | requestId | stage         | event
-----+----------+-----------+---------------+-------------------------
  0  | view-1   | 1         | search.input  | search.intent.received
  0  | view-1   | 1         | search.state  | search.state.debouncing
  0  | view-1   | 1         | search.state  | search.state.loading
  0  | view-1   | 1         | http.listings | observable.subscribe
 60  | view-1   | 2         | search.input  | search.intent.received
 60  | view-1   | 1         | http.listings | observable.finalize
     |          |           |               | endReason=unsubscribe
 60  | view-1   | 2         | search.state  | search.state.debouncing
260  | view-1   | 2         | search.state  | search.state.loading
260  | view-1   | 2         | http.listings | observable.subscribe
340  | view-1   | 2         | http.listings | observable.next
340  | view-1   | 2         | search.state  | search.state.committed
340  | view-1   | 2         | http.listings | observable.complete
340  | view-1   | 2         | http.listings | observable.finalize
     |          |           |               | endReason=complete
~~~

Thứ tự này phản ánh code ví dụ: `tap` input chạy **trước** `switchMap` unsubscribe A; rồi projection B đặt status debouncing. Đây là **timeline giả định** để tập đọc log, không phải kết quả benchmark đo thực tế.

### 17.1. Điều gì được chứng minh?

- Request A có subscription đã được tạo (`observable.subscribe`).
- Input B đi vào pipeline.
- Subscription của A kết thúc do unsubscribe, không phải complete/error.
- B chờ timer rồi mới gửi HTTP.
- Response B được commit, sau đó HTTP B complete/finalize.

### 17.2. Điều gì chưa được chứng minh?

- Server A chắc chắn không xử lý hoặc không charge quota.
- Network A chưa gửi bytes nào.
- DOM đã render đúng vào t=340 ms.
- Query B sẽ luôn nhanh 80 ms.
- Không có subscription khác ngoài owner này ở toàn ứng dụng.

Muốn xác minh các điều đó cần thêm nguồn quan sát tương ứng.


### 17.3. Khi log thiếu `http.subscribe`

Nếu thấy `search.state.loading` nhưng không thấy HTTP subscribe, có thể code ném lỗi trước `HttpClient`, logger bị tắt, pipeline chưa được subscribe hoặc log sampling đã loại bản ghi. Không vội kết luận “backend không nhận request”. Đối chiếu Network tab và test exact subscription.

## 18. Test log và request cùng nhau: không đoán bằng mắt

Ta viết test quan sát **hai tầng**:

1. `HttpTestingController` xác minh HTTP nào được gửi, cái nào bị unsubscribe.
2. `MemoryTraceSink` xác minh event stream, IDs và termination reasons.

Điều này quan trọng vì một log có thể bị bật/tắt theo môi trường; còn một HTTP đã bị mock controller ghi nhận là bằng chứng ở tầng client testing.

### 18.1. Chuẩn bị TestBed

~~~ts
// listing-search.state.spec.ts
import {
  provideHttpClient,
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';
import { Subject } from 'rxjs';

import { ListingSearchState } from './listing-search.state';
import { ConsoleTraceSink } from './console-trace.sink';
import { MemoryTraceSink } from './memory-trace.sink';

function setupSearchTest() {
  const sink = new MemoryTraceSink();

  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      ListingSearchState,
      {
        provide: ConsoleTraceSink,
        useValue: sink,
      },
    ],
  });

  return {
    state: TestBed.inject(ListingSearchState),
    http: TestBed.inject(HttpTestingController),
    sink,
  };
}

function expectSearchHttp(
  http: HttpTestingController,
  term: string,
) {
  return http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/listings' &&
    req.params.get('q') === term,
  );
}
~~~

`ConsoleTraceSink` được inject dưới class token, nên test có thể thay bằng một `MemoryTraceSink` cùng interface `record`. Nếu dự án muốn dependency injection sạch hơn, có thể dùng một `InjectionToken<TraceSink>` và cung cấp sink qua provider.

### 18.2. Test trạng thái ban đầu không tự gửi HTTP

~~~ts
it('idle ban đầu, chưa có HTTP hoặc trace search', () => {
  const { state, http, sink } = setupSearchTest();

  expect(state.view()).toEqual({
    query: '',
    listings: [],
    status: { kind: 'idle' },
  });

  http.expectNone(req => req.url === '/api/listings');
  expect(sink.records).toEqual([]);

  http.verify();
});
~~~

Đây là xác minh hữu ích khi tìm request thừa: nếu constructor vô tình gửi GET, test sẽ phát hiện trước khi user tương tác.

### 18.3. Test input gõ chỉ subscribe HTTP sau 200 ms

~~~ts
it('input form chờ timer rồi mới subscribe HTTP', fakeAsync(() => {
  const { state, http, sink } = setupSearchTest();

  state.search('  Studio  ', 'form');

  expect(state.view().query).toBe('studio');
  expect(state.status().kind).toBe('debouncing');

  tick(199);

  http.expectNone(req => req.url === '/api/listings');
  expect(sink.records.some(r =>
    r.event === 'observable.subscribe',
  )).toBeFalse();

  tick(1);

  expect(state.status().kind).toBe('loading');
  const request = expectSearchHttp(http, 'studio');

  request.flush([
    {
      id: 'p1',
      title: 'Căn hộ studio',
      monthlyRent: 8_500_000,
    },
  ]);

  expect(state.status().kind).toBe('ready');
  expect(state.resultCount()).toBe(1);

  const events = sink.records.map(r => r.event);

  expect(events).toContain('observable.subscribe');
  expect(events).toContain('observable.next');
  expect(events).toContain('search.state.committed');
  expect(events).toContain('observable.complete');

  const finalEvent = sink.records.find(r =>
    r.event === 'observable.finalize',
  );

  expect(finalEvent?.endReason).toBe('complete');

  http.verify();
}));
~~~

Đây không phải benchmark 200 ms thật của browser; `fakeAsync/tick` kiểm tra **chính sách timer**, không đo độ trễ network.

### 18.4. Test A bị unsubscribe khi B tới

~~~ts
it('B hủy A và log finalize của A là unsubscribe', fakeAsync(() => {
  const { state, http, sink } = setupSearchTest();

  // Refresh gửi GET A ngay.
  state.search('studio', 'refresh');
  const requestA = expectSearchHttp(http, 'studio');

  const starts = sink.records.filter(r =>
    r.event === 'observable.subscribe',
  );

  expect(starts.length).toBe(1);

  const requestIdA = starts[0].requestId;
  const traceIdA = starts[0].traceId;

  // B tới trước khi A hoàn tất.
  state.search('one bedroom', 'form');

  expect(requestA.cancelled).toBeTrue();
  expect(state.status().kind).toBe('debouncing');

  // Chưa chờ B đủ 200ms.
  http.expectNone(req => req.url === '/api/listings');

  const finalA = sink.records.find(r =>
    r.event === 'observable.finalize' &&
    r.requestId === requestIdA,
  );

  expect(finalA?.traceId).toBe(traceIdA);
  expect(finalA?.endReason).toBe('unsubscribe');

  tick(200);

  const requestB = expectSearchHttp(
    http,
    'one bedroom',
  );

  requestB.flush([
    {
      id: 'p2',
      title: 'Căn hộ một phòng ngủ',
      monthlyRent: 11_000_000,
    },
  ]);

  expect(state.view().query).toBe('one bedroom');
  expect(state.listings().map(item => item.id))
    .toEqual(['p2']);
  expect(state.status().kind).toBe('ready');

  // B có một lifetime riêng và hoàn thành bình thường.
  const httpStarts = sink.records.filter(r =>
    r.event === 'observable.subscribe',
  );

  expect(httpStarts.length).toBe(2);
  expect(httpStarts[1].traceId).not.toBe(traceIdA);

  const finalB = sink.records.find(r =>
    r.event === 'observable.finalize' &&
    r.requestId === httpStarts[1].requestId,
  );

  expect(finalB?.endReason).toBe('complete');

  http.verify({ ignoreCancelled: true });
}));
~~~

Test chứng minh **cancellation ở subscription HTTP client** và log có đúng correlation. Nó không chứng minh server hoàn toàn dừng xử lý GET A.

### 18.5. Test lỗi khác hủy

~~~ts
it('HTTP lỗi tạo error log và vẫn nhận lệnh mới', () => {
  const { state, http, sink } = setupSearchTest();

  state.search('studio', 'refresh');

  expectSearchHttp(http, 'studio').flush(
    { message: 'Unavailable' },
    {
      status: 503,
      statusText: 'Service Unavailable',
    },
  );

  expect(state.status().kind).toBe('error');

  const firstFinal = sink.records.find(r =>
    r.event === 'observable.finalize',
  );

  expect(firstFinal?.endReason).toBe('error');

  // Không tạo lại store: cùng stream vẫn nhận Refresh.
  state.search('studio', 'refresh');

  expectSearchHttp(http, 'studio').flush([]);

  expect(state.status().kind).toBe('ready');
  expect(state.listings()).toEqual([]);

  const allFinal = sink.records.filter(r =>
    r.event === 'observable.finalize',
  );

  expect(allFinal.map(r => r.endReason))
    .toEqual(['error', 'complete']);

  http.verify();
});
~~~

Nếu đặt `catchError` ở ngoài `switchMap` rồi trả `EMPTY`, outer pipeline có thể kết thúc sau lần lỗi đầu. Test này bảo vệ cả **tính tiếp tục của stream** lẫn nhãn error trong log.

### 18.6. Test hai lần kết nối source không tạo hai intents

~~~ts
it('connectTerms chỉ nối một lần', fakeAsync(() => {
  const { state, http, sink } = setupSearchTest();
  const formValues = new Subject<string>();

  state.connectTerms(formValues);
  state.connectTerms(formValues);

  formValues.next('studio');
  tick(200);

  expectSearchHttp(http, 'studio').flush([]);

  const intents = sink.records.filter(r =>
    r.event === 'search.intent.received',
  );

  expect(intents.length).toBe(1);
  expect(state.status().kind).toBe('ready');

  http.verify();
}));
~~~

Nếu `connectTerms` thiếu guard, `formValues.next` có thể được xử lý hai lần. Một `switchMap` có thể hủy timer/HTTP của lần đầu nhanh đến mức test state cuối vẫn pass; nhưng **đếm intent events** giúp phát hiện duplicate trigger.

## 19. Test teardown của component: phân biệt source connection và HTTP inner

Khi service được cung cấp trong component, Angular DestroyRef sẽ dọn đăng ký từ `takeUntilDestroyed`.

~~~ts
// listing-search.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import {
  ListingSearchComponent,
} from './listing-search.component';
import {
  ListingSearchState,
} from './listing-search.state';

it('destroy component hủy GET đang pending', () => {
  TestBed.configureTestingModule({
    imports: [ListingSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(
    ListingSearchComponent,
  );

  fixture.detectChanges();

  const state = fixture.debugElement.injector.get(
    ListingSearchState,
  );

  const http = TestBed.inject(HttpTestingController);

  state.search('studio', 'refresh');

  const pending = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/listings' &&
    req.params.get('q') === 'studio',
  );

  expect(pending.cancelled).toBeFalse();

  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
  http.verify({ ignoreCancelled: true });
});
~~~

### 19.1. Cùng source, khác owner

Một component được tạo hai lần có thể tạo hai instances `ListingSearchState` riêng, mỗi instance có `ownerId` khác. Nếu log gộp tất cả theo `stage='http.listings'` mà bỏ owner ID, dễ nhầm hai lần tìm kiếm ở hai màn hình thành duplicate subscription của một màn hình.

### 19.2. Đừng log “component destroyed” chỉ vì route URL đổi

Router có thể giữ lại component theo reuse strategy. Nên log lifecycle tại **đúng hook destroy/injector teardown**; không suy rằng một lần navigation luôn destroy instance.

### 19.3. Khi test chỉ dùng service root TestBed

`TestBed.inject(ListingSearchState)` nhận service từ testing root injector khi provider ở TestBed. Việc hủy một component khác không tự hủy service root. Muốn test component-scope teardown, lấy service qua `fixture.debugElement.injector.get(...)` như trên.

## 20. `shareReplay`: log downstream finalize không chứng minh upstream dừng

Một trong những ca chẩn đoán sai phổ biến:

~~~ts
const shared$ = http.get('/api/listings').pipe(
  shareReplay({
    bufferSize: 1,
    refCount: false,
  }),
);

const sub1 = shared$.subscribe();
const sub2 = shared$.subscribe();

sub1.unsubscribe();
sub2.unsubscribe();
~~~

Nếu HTTP đang pending, với `refCount:false`, downstream subscribers đều đã hủy nhưng **shared upstream subscription có thể vẫn tiếp tục** cho đến khi source complete/error. Đây là lựa chọn caching/lifecycle có hệ quả, không phải RxJS tự “rò rỉ” vô điều kiện.

### 20.1. Đặt trace trước và sau `shareReplay`

~~~ts
const shared$ = api.search('studio').pipe(
  traceObservable(
    'http.upstream',
    context,
    sink,
    clock,
  ),

  shareReplay({
    bufferSize: 1,
    refCount: false,
  }),
);

const a = shared$.pipe(
  traceObservable('view.a', context, sink, clock),
).subscribe();

const b = shared$.pipe(
  traceObservable('view.b', context, sink, clock),
).subscribe();
~~~

Nếu unsubscribe `a` và `b` khi HTTP chưa xong:

~~~text
view.a: observable.finalize reason=unsubscribe
view.b: observable.finalize reason=unsubscribe
http.upstream: chưa chắc đã finalize
~~~

Không nhìn vào hai log downstream rồi khẳng định HTTP đã bị abort.

### 20.2. `refCount:true` thay đổi quyền giữ upstream

~~~ts
const shared$ = api.search('studio').pipe(
  traceObservable('http.upstream', context, sink, clock),
  shareReplay({
    bufferSize: 1,
    refCount: true,
  }),
);
~~~

Khi số subscribers giảm về 0 **trước khi source hoàn tất**, `refCount:true` thường unsubscribe upstream, nên trace `http.upstream` mới có finalize với `unsubscribe`. Nhưng một source **đã complete và được cache** có thể vẫn replay giá trị cho subscriber mới theo cache semantics — không suy rằng `refCount:true` xóa toàn bộ cache trong mọi trường hợp.

### 20.3. Hai subscriptions không đồng nghĩa hai network requests sau chia sẻ

Đặt trace sau `shareReplay` sẽ thấy hai lần subscribe/next ở downstream, nhưng upstream chỉ có thể có một subscription. Nếu cần đo network request count, đặt trace **trước multicasting boundary** hoặc dùng Network/HttpTestingController.

### 20.4. Đừng thay `refCount` chỉ vì muốn log đẹp

`refCount:false` có thể hữu ích để cache kết quả HTTP hoàn thành dù UI tạm unsubscribe. `refCount:true` có thể tránh giữ upstream khi không ai dùng. Chọn theo **lifetime và cache policy**, không theo mong muốn một số dòng `finalize`.

### 20.5. Cách đọc log nhiều tầng

| Quan sát | Khả năng hợp lý | Việc cần kiểm tra tiếp |
| --- | --- | --- |
| Hai view.subscribe, một upstream.subscribe | Multicast/shared source | Operator share ở đúng vị trí? |
| Hai view.subscribe, hai upstream.subscribe | Chưa share hoặc share reset | Vị trí share, source instance |
| Hai view.finalize, upstream vẫn sống | RefCount false/owner khác | RefCount và cache lifecycle |
| Upstream.finalize sau subscriber cuối hủy | RefCount true hoặc owner teardown | Reason + timing |
| Upstream.next, hai view.next | Một emission được phát đến hai consumers | Không kết luận HTTP trả hai lần |

## 21. `finalize` ở những tầng khác nhau kể một câu chuyện khác

~~~ts
const result$ = source$.pipe(
  traceObservable('outer.input', context, sink, clock),
  switchMap(value =>
    api.get(value).pipe(
      traceObservable('inner.http', context, sink, clock),
    ),
  ),
  traceObservable('downstream.view', context, sink, clock),
);
~~~

Một lần user đổi input làm **inner cũ** finalize, nhưng không cần làm `outer.input` hoặc `downstream.view` finalize. Chúng vẫn đang subscribed để xử lý những input tiếp theo.

### 21.1. Log inner cancellation không phải lỗi outer

~~~text
outer.input subscribed (một lần)
inner.http A subscribed
inner.http A finalized: unsubscribe
inner.http B subscribed
inner.http B completed + finalized
outer.input vẫn alive
downstream.view vẫn alive
~~~

Nếu dashboard đếm mọi `finalize` như “stream ended”, nó có thể báo rằng toàn bộ feature đã kết thúc dù thực ra chỉ một inner HTTP bị thay.

### 21.2. `catchError` làm thay đổi reason ở vị trí log

~~~ts
api.get().pipe(
  traceObservable('raw.http', context, sink, clock),
  catchError(() => of([])),
  traceObservable('recovered.output', context, sink, clock),
);
~~~

Khi HTTP lỗi:

~~~text
raw.http: observable.error
raw.http: observable.finalize reason=error
recovered.output: observable.next ([])
recovered.output: observable.complete
recovered.output: observable.finalize reason=complete
~~~

Cả hai log đều đúng, vì chúng quan sát **hai Observable khác nhau**. Nếu chỉ log sau recovery, rất dễ nhầm HTTP đã trả mảng rỗng thành công. Muốn giữ semantics UI, model error state riêng thay vì luôn biến lỗi thành empty success.

### 21.3. `takeUntilDestroyed` là teardown boundary cuối cùng

Đặt `takeUntilDestroyed(destroyRef)` ở cuối pipeline ứng dụng giúp subscription bị hủy khi owner destroy. Nếu một operator có shared upstream/connection được tạo **ngoài** pipeline và giữ lifetime riêng, teardown downstream không tự bảo đảm mọi tài nguyên bên ngoài dừng.

## 22. Theo dõi Angular Signals mà không tạo vòng side effect

Signals mô tả **trạng thái hiện tại**, không nhất thiết biểu diễn mọi event. Khi `WritableSignal.set` nhận giá trị bằng cũ theo equality, downstream có thể không bị invalidated.

~~~ts
import { computed, signal } from '@angular/core';

const count = signal(0);
let derivationRuns = 0;

const double = computed(() => {
  derivationRuns++;
  return count() * 2;
});

expect(double()).toBe(0);
expect(derivationRuns).toBe(1);

count.set(0);
expect(double()).toBe(0);
expect(derivationRuns).toBe(1);

count.set(1);
expect(double()).toBe(2);
expect(derivationRuns).toBe(2);
~~~

Nếu user click nút “Refresh” hai lần nhưng cùng query Signal vẫn là `'studio'`, không nên dựa trên `query.set('studio')` để lưu log **hai command events**. Log sự kiện Refresh ở handler/command bus, còn state Signal đại diện giá trị hiện hành.

### 22.1. Log tại transition method thay vì bên trong mọi computed

~~~ts
private readonly _count = signal(0);
readonly count = this._count.asReadonly();

increment(): void {
  const before = this._count();

  this._count.update(value => value + 1);

  this.sink.record({
    ownerId: this.ownerId,
    traceId: this.ids.next('counter-command'),
    stage: 'counter.state',
    event: 'counter.state.committed',
    atMs: this.clock.nowMs(),
    metadata: {
      before,
      after: this._count(),
    },
  });
}
~~~

Snippet này minh họa **một method trong state owner có `sink`, `ids`, `ownerId`, `clock` tương tự service ở mục 15**; không phải mã class độc lập đã khai báo đủ fields. Với dữ liệu nhạy cảm, không log `before/after` raw; dùng loại transition hoặc giá trị tổng hợp được phép.

### 22.2. Không coi `computed` evaluation là mỗi lần render

~~~ts
const visibleCount = computed(() => {
  console.debug('computed recalculated');
  return listings().length;
});
~~~

`computed` lazy và memoized: nó có thể chưa chạy nếu không được đọc, hoặc chạy lại khi dependency thay đổi và được đọc. Số lần log trong projector **không phải số lần DOM render**. Để chẩn đoán rendering, dùng công cụ đo của Angular/browser phù hợp.

### 22.3. Angular `effect` có scheduling riêng

~~~ts
import { effect, untracked } from '@angular/core';

// Ví dụ trong injection context:
effect(() => {
  const status = viewState().status.kind;

  untracked(() => {
    sink.record({
      ownerId,
      traceId: currentTraceId,
      stage: 'signal.effect',
      event: 'signal.status.observed',
      atMs: clock.nowMs(),
      metadata: { status },
    });
  });
});
~~~

Đây là **minh họa** khi đã có `viewState`/`sink`/`ownerId`/`clock`/`currentTraceId` tại injection context. `untracked` tránh cho các Signal có thể bị đọc gián tiếp **trong logger** trở thành dependencies không chủ ý của Angular effect. Không dùng effect để tự động đẩy một writable state dẫn xuất sang writable state thứ hai nếu `computed` đủ.

### 22.4. Không giả định một `effect` chạy sau mỗi `set`

~~~ts
count.set(1);
count.set(2);
~~~

Angular có thể ổn định nhiều cập nhật trước khi effect chạy. Nếu cần đếm **hai user events**, instrument tại command/source, không chỉ quan sát effect sau batch. Để test Angular effect output, dùng lịch `TestBed`/`whenStable` tương ứng phiên bản.

### 22.5. Angular effect cleanup khác RxJS `finalize`

Angular `effect((onCleanup) => { ... })` cho phép đăng ký cleanup trước khi effect **chạy lại hoặc bị destroy**. RxJS `finalize` gắn với subscription complete/error/unsubscribe. Dù đều liên quan cleanup, chúng thuộc **hai hệ thống vòng đời**; log cần ghi rõ `signal.effect.cleanup` hay `observable.finalize`, không gom thành một “request cancelled” chung.


## 23. Log NgRx Actions, Effects và Reducers đúng ranh giới

Với NgRx Store, một tương tác có thể đi qua:

~~~mermaid
flowchart LR
  U[Component] -->|dispatch Request| A[Actions stream]
  A --> E[NgRx Effect]
  E --> H[HTTP]
  H --> E
  E -->|Success hoặc Failure| R[Reducer]
  R --> S[Store state]
  S --> Q[Selector / selectSignal]
  Q --> V[View]
~~~

Log `loadRequested` được dispatch **không** chứng minh HTTP đã bắt đầu. Log `loadSucceeded` **không** tự chứng minh reducer đã nhận kết quả: reducer có thể bỏ action outcome khi request ID lỗi thời.

### 23.1. Định nghĩa action với ngữ cảnh

~~~ts
// listing.actions.ts
import {
  createActionGroup,
  props,
} from '@ngrx/store';
import { Listing } from './listing-search.models';

export const ListingActions = createActionGroup({
  source: 'Listing Search',
  events: {
    'Load Requested': props<{
      term: string;
      traceId: string;
      ownerId: string;
      requestId: number;
    }>(),
    'Load Succeeded': props<{
      listings: readonly Listing[];
      traceId: string;
      ownerId: string;
      requestId: number;
    }>(),
    'Load Failed': props<{
      traceId: string;
      ownerId: string;
      requestId: number;
      category: 'network' | 'unknown';
    }>(),
  },
});
~~~

`term` ở đây là dữ liệu nghiệp vụ cần để tìm kiếm, nhưng **NgRx DevTools/action logging có thể ghi payload**. Hãy tránh PII trong actions, giới hạn logging và cấu hình sanitizer khi dùng DevTools; đừng coi action an toàn chỉ vì có `traceId`.

### 23.2. NgRx Effect với trace theo action

~~~ts
// listing.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import { HttpClient } from '@angular/common/http';
import {
  catchError,
  map,
  of,
  switchMap,
} from 'rxjs';

import { ListingActions } from './listing.actions';
import { Listing } from './listing-search.models';
import { ConsoleTraceSink } from './console-trace.sink';
import { traceObservable } from './trace-observable';
import { TRACE_CLOCK } from './trace-infrastructure';

@Injectable()
export class ListingEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);
  private readonly sink = inject(ConsoleTraceSink);
  private readonly clock = inject(TRACE_CLOCK);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ListingActions.loadRequested),
      switchMap(action =>
        this.http.get<readonly Listing[]>(
          '/api/listings',
          { params: { q: action.term } },
        ).pipe(
          traceObservable(
            'ngrx.effect.http',
            () => ({
              ownerId: action.ownerId,
              traceId: action.traceId,
              requestId: action.requestId,
            }),
            this.sink,
            this.clock,
          ),
          map(listings =>
            ListingActions.loadSucceeded({
              listings,
              ownerId: action.ownerId,
              traceId: action.traceId,
              requestId: action.requestId,
            }),
          ),
          catchError(() =>
            of(ListingActions.loadFailed({
              ownerId: action.ownerId,
              traceId: action.traceId,
              requestId: action.requestId,
              category: 'unknown',
            })),
          ),
        ),
      ),
    ),
  );
}
~~~

`createEffect` nghe Actions stream và phát action outcome mới. `traceObservable` cho biết lifetime của HTTP inner. **Reducer thuần** xử lý các outcomes và có thể dùng `requestId` để chặn response lỗi thời.

### 23.3. Không gửi log mạng ngay trong reducer

Reducer nên là hàm thuần `next=reducer(previous,action)`. Đưa telemetry, đồng hồ hay HTTP vào reducer sẽ gây side effect khi replay/devtools/test và khó chẩn đoán. Để quan sát:

- Log intent/type ở action boundary, không log raw payload nếu chưa được duyệt.
- Log HTTP subscribe/outcome ở Effect.
- Log state commit/skip ở instrumentation hoặc selector thích hợp với metadata đã sanitize.
- Dùng reducer unit tests riêng để kiểm tra state-before/action/state-after.

### 23.4. `ofType` không cho biết action ban đầu bị dispatch bao nhiêu lần

`ofType` chỉ lọc types. Muốn biết có hai clicks hoặc hai dispatches, instrument nguồn input/action dispatcher; đừng chỉ đếm HTTP `next` vì `switchMap` có thể hủy HTTP đầu trước khi có response.

### 23.5. Correlation context vẫn cần qua action outcome

Nếu action success không giữ `traceId`/`requestId`, bạn không thể chắc chắn nó thuộc HTTP nào khi nhiều tác vụ xen kẽ. Truyền context có chủ đích giúp nối pipeline nhưng không thay quyền xác thực của backend.

## 24. ComponentStore, SignalStore và `rxResource`: cùng ý tưởng, khác owner

| Công cụ | Nguồn trigger | Nơi lưu kết quả | Lifetime cần theo dõi |
| --- | --- | --- | --- |
| `Observable.subscribe` | Code gọi trực tiếp | Tùy callback | Subscription được trả |
| `AsyncPipe` | Template | View | Pipe/view instance |
| `toSignal(source$)` | Thiết lập conversion | Signal read | Injector/cleanup |
| `rxResource` | Params + Observable stream | Resource state | Resource/injector |
| `ComponentStore.effect` | Value hoặc Observable | ComponentStore | Store instance |
| `SignalStore.rxMethod` | Method hoặc Observable input | SignalStore | Injection/feature owner |
| NgRx `createEffect` | Actions stream | Reducer/Store | Effects provider |
| Angular `effect` | Signal dependencies | Side effect | Injection context/effect scheduler |

### 24.1. ComponentStore effect nhận command, không phải trả HTTP data

~~~ts
// Minh họa bên trong class extends ComponentStore<State>.
readonly load = this.effect<SearchCommand>(command$ =>
  command$.pipe(
    switchMap(command =>
      this.api.search(command.term).pipe(
        traceObservable(
          'component-store.http',
          () => ({
            ownerId: this.ownerId,
            traceId: command.traceId,
            requestId: command.requestId,
          }),
          this.sink,
          this.clock,
        ),
        tapResponse({
          next: items => this.setItems(items),
          error: () => this.setError(),
        }),
      ),
    ),
  ),
);
~~~

Snippet dùng `tapResponse` từ `@ngrx/operators` và type `SearchCommand` chứa `term/traceId/requestId`; `this.api`, `this.ownerId`, `this.sink`, `this.clock` và methods được giả định là members của store. Nó minh họa **capture command context ở inner**. Không lấy một biến global `currentTraceId` có thể bị thay trước khi request cũ hoàn tất.

### 24.2. SignalStore `rxMethod`

`rxMethod` nhận input reactive vào method của SignalStore. Log nên phân biệt **method invoked**, **inner HTTP subscribed**, **state patched** và **provider destroyed**. Dù method được gọi, `debounceTime`, `distinctUntilChanged` hoặc `exhaustMap` vẫn có thể ngăn HTTP thật sự được tạo.

### 24.3. `rxResource`

Khi resource params thay đổi, Observable cũ có thể bị unsubscribe. Log theo **params generation/request ID** và đặt trace trong `stream`. Không suy rằng `finalize` đồng nghĩa server đã dừng xử lý. API Resource có thể thay giữa các phiên bản Angular; kiểm tra đúng phiên bản dự án.

### 24.4. `toSignal`

`toSignal(source$)` thường subscribe khi tạo conversion trong injection context; đọc Signal nhiều lần không tự subscribe HTTP nhiều lần. **Tạo conversion nhiều lần** từ một cold Observable lại có thể tạo nhiều subscriptions. Trace tại source và conversion boundary giúp phân biệt.

### 24.5. Owner quan trọng hơn tên thư viện

`ComponentStore` được provide trong component có lifetime khác `SignalStore`/NgRx Effect root. Một log `http.finalize` thiếu owner ID dễ làm hai instances của cùng màn hình trông như một stream bị nhân đôi.

## 25. Side effect không đồng nghĩa state commit

Một lần lưu ghi chú có thể tạo chuỗi:

~~~text
note.save.clicked
note.save.command.accepted
http.patch.subscribe
http.patch.next
note.state.committed
http.patch.complete
http.patch.finalize
~~~

Nếu `http.patch.next` có nhưng `note.state.committed` không xuất hiện, có thể response bị bỏ theo operation ID, reducer không nhận outcome hoặc logic lỗi. Nếu state committed mà DOM chưa đổi, kiểm tra selector/change detection.

### 25.1. Không dùng `switchMap` cho mọi lệnh ghi

`switchMap` thường phù hợp GET tìm kiếm latest-only. Với POST/PATCH/DELETE, client unsubscribe không chắc server rollback. Chọn `exhaustMap`, `concatMap`, `mergeMap` với gate theo ID, hoặc version/idempotency theo contract.

### 25.2. Log theo operation ID nhưng không ghi nội dung

~~~ts
interface SaveNoteIntent {
  readonly noteId: string;
  readonly operationId: number;
  readonly traceId: string;
  readonly ownerId: string;
}
~~~

Log `note.save.started` và `note.save.confirmed` theo `operationId` cùng một owner. Nếu server trả 409, ghi category `conflict`, không ghi nội dung ghi chú, token hoặc toàn bộ lỗi thô.

### 25.3. Unsubscribe không phải “save failed”

Khi user chuyển route giữa một PATCH, `http.patch.finalize reason=unsubscribe` nghĩa client không còn nghe response. Server có thể đã commit. Khi quay lại, app cần revalidation/tracking nếu công việc lưu có ý nghĩa lâu dài.

### 25.4. Backend correlation

Dùng trace propagation chuẩn (như W3C Trace Context/OpenTelemetry) nếu tổ chức có cơ chế quan sát phân tán phù hợp, thay vì đưa trace ID tùy ý vào query string. Backend không dùng trace ID do client gửi để quyết định quyền user. Log không phải một đường xác thực.

## 26. Điều tra “API gọi hai lần” bằng ngữ cảnh

### 26.1. Hai subscribers trên một cold HTTP

~~~ts
const request$ = api.getListings();

request$.subscribe();
request$.subscribe();
~~~

Hai subscriptions có thể tạo hai HTTP; log cần hai `subscriptionId` khác nhau. Đối chiếu browser Network hoặc `HttpTestingController` để xác minh request count, không chỉ đếm số dòng `next`.

### 26.2. Nối FormControl nguồn hai lần

~~~ts
control.valueChanges.subscribe(v => load(v));
control.valueChanges.subscribe(v => load(v));
~~~

Một input event dẫn đến hai handler calls. Trace đặt tại **nguồn input** rồi tại **effect trigger** giúp phân biệt duplicate connection với duplicate user input.

### 26.3. `AsyncPipe` cộng `subscribe` thủ công cùng dùng cold stream

~~~ts
readonly listings$ = this.api.getListings();

// Template dùng listings$ | async.
// Component còn gọi listings$.subscribe(...).
~~~

Observable property không tự share HTTP. Nếu chỉ cần hiển thị, `AsyncPipe` có thể sở hữu subscription. Nếu nhiều consumers cần data, dùng multicasting/cache có refCount/TTL/invalidation được quyết định rõ.

### 26.4. Tạo `toSignal` trong getter

~~~ts
// Anti-pattern: nhiều lần tạo conversion.
get listingsSignal() {
  return toSignal(this.api.getListings());
}
~~~

Có thể tạo nhiều subscriptions nếu getter được gọi nhiều lần trong injection context hợp lệ; ngoài injection context, còn có thể lỗi API. Tạo conversion **một lần** trong field/constructor hoặc dùng resource/store rõ owner.

### 26.5. Retry hợp lệ vẫn tạo nhiều subscribe

~~~ts
api.getListings().pipe(
  retry({ count: 2 }),
);
~~~

Một user intent có thể có tối đa ba attempts vào nguồn lạnh (lần đầu + hai retry). Log chung `traceId` nhưng khác `attempt`/`subscriptionId` để phân biệt retry từ duplicate clicks.

### 26.6. Bảng xác định giả thuyết

| Quan sát | Hướng điều tra |
| --- | --- |
| 2 input intents, 2 HTTP subscriptions | Hai inputs/handlers hoặc form emit trùng |
| 1 intent, 2 HTTP subscriptions | Hai subscribers, retry hoặc resubscription |
| 1 upstream.subscribe, 2 downstream.next | Multicast/source chia sẻ |
| A finalize unsubscribe ngay khi B đến | Latest-only `switchMap` đang hoạt động |
| A và B cùng complete sau B input | `mergeMap` hoặc effects độc lập |
| Input B có nhưng không có HTTP B | Debounce, distinct, exhaust, validation hoặc stream đã lỗi |
| 1 HTTP complete nhưng DOM đổi hai lần | Derived state/view path, không chắc HTTP |
| Owner destroy nhưng không thấy finalize | Provider lifetime, shareReplay hoặc instrumentation placement |


## 27. Theo dõi subscription leak theo owner, không chỉ đếm dòng log

Một subscription còn sống lâu **không tự là memory leak**. Root NgRx Effect hoặc websocket app-wide có thể được thiết kế để sống trong suốt phiên ứng dụng. Vấn đề là subscription, timer, listener hay callback sống **lâu hơn owner được thiết kế**.

### 27.1. Phép đếm active subscription gần đúng

Nếu bạn instrument đầy đủ stage:

~~~text
active(owner, stage)
  = count(observable.subscribe)
  - count(observable.finalize)
~~~

Nhưng khi telemetry sampling, drop log hoặc restart, hiệu số này **không còn là con số tuyệt đối**. Nó là tín hiệu chẩn đoán; kết hợp browser memory profile, Angular DevTools hoặc test teardown để xác thực leak.

### 27.2. Các tài nguyên cần xem xét khi component destroy

~~~text
owner = listing-view-7
  FormControl connection       -> unsubscribe
  timer debounce (nếu pending)  -> teardown
  HTTP inner (nếu pending)      -> finalize unsubscribe
  DOM listener custom           -> removeEventListener
  SDK callback                  -> unregister callback
  interval/manual timer         -> clearInterval/clearTimeout
~~~

`takeUntilDestroyed` dọn những subscriptions **được đưa qua pipeline đó**. Nó không tự tìm và dọn một `window.addEventListener` hoặc `setInterval` được tạo ở chỗ khác.

### 27.3. Custom event listener cần teardown thực sự

~~~ts
import {
  fromEvent,
} from 'rxjs';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';

// Minh họa trong component/service có DestroyRef.
fromEvent(window, 'resize').pipe(
  takeUntilDestroyed(destroyRef),
).subscribe(() => {
  // ... UI resize handling ...
});
~~~

Code ví dụ giả định môi trường browser và `destroyRef` đã được inject; khi SSR, cần guard sự tồn tại của `window` hoặc dùng abstraction phù hợp. Đừng đặt `window` trực tiếp vào constructor chạy trên server.

### 27.4. Một Subject hot có thể sống lâu, consumer vẫn phải dọn

Nếu global event bus là singleton, bản thân bus còn sống là có thể đúng. Một component đã destroy nhưng callback của nó **vẫn nhận `next`** mới là dấu hiệu nguy hiểm. Trace theo `ownerId`, rồi test destroy component và phát event để xác minh callback không chạy.

### 27.5. Đừng kết luận leak chỉ vì chưa có `complete`

Một nguồn `interval` hoặc websocket hot có thể không bao giờ complete theo thiết kế. Điều cần kiểm tra là **unsubscribe/finalize khi owner kết thúc**, không yêu cầu mọi source phải complete.

## 28. Chi phí log và cách giảm overhead

Log cũng là side effect: serialize object, format string, ghi console, gửi network và lưu trữ đều tốn CPU/memory/I/O.

| Vấn đề muốn tìm | Log chủ đạo | Metric bổ sung |
| --- | --- | --- |
| HTTP thừa | subscription ID theo source/trace | Requests per input |
| Search chậm | start/finalize + duration | p50/p95 latency |
| Loading sai | state transitions + request ID | Pending count |
| Leak | subscribe/finalize theo owner | Active subscriptions |
| Error tăng | error category + stage | Error rate |
| UI giật | nguồn burst + render markers | Long tasks, frame time |
| Cancel không hiệu quả | inner unsubscribe + server trace | Server work after cancel |
| Retry quá nhiều | attempt ID và subscription ID | Attempts per command |

### 28.1. Sampling theo trace, không theo từng dòng rời

Nếu chọn ghi một trace, giữ các events trọng yếu trong trace đó để timeline còn nối được. Sampling mỗi dòng độc lập có thể giữ `finalize` nhưng mất `subscribe`, khiến dashboard kết luận nhầm leak.

### 28.2. Chỉ lấy metadata an toàn, không serialize payload

~~~ts
// Tránh:
console.debug(JSON.stringify(largeResponse));

// Ưu tiên:
sink.record({
  ownerId,
  traceId,
  stage: 'search.response',
  event: 'search.response.observed',
  atMs: clock.nowMs(),
  metadata: {
    resultCount: response.length,
  },
});
~~~

Snippet giả định có `ownerId`, `traceId`, `sink`, `clock` và `response` tại nơi đã được phép quan sát; không tự gắn vào mọi response. Với màn hình có hàng nghìn items, chính serialization/logging quá mức có thể gây jank.

### 28.3. Cấp độ log theo môi trường

- **Local dev:** trace đầy đủ theo một case, có thể bật console.debug.
- **Staging:** log metadata có sampling, phù hợp để kiểm thử flows.
- **Production:** mặc định chỉ metric/sự kiện chẩn đoán cần thiết, hạn chế log chi tiết; có cơ chế bật tạm theo quy trình được phép.
- **Incident:** điều tra có mục tiêu theo trace/owner, redaction và retention rõ.

Không ghi PII trong local debug chỉ vì “chưa deploy”: developer console, extension và crash report cũng có thể thu thập output.

### 28.4. Chọn profiler khi log không trả lời được câu hỏi

Nếu vấn đề là CPU time, layout thrashing, memory retention hoặc re-render storm, cần **Chrome Performance/Memory và Angular DevTools** thay vì tăng 1.000 lệnh `console.log`. Dùng log để biết **đường nào đáng đo**, rồi đo bằng công cụ phù hợp.

## 29. Bảo mật, quyền riêng tư và retention

### 29.1. Những dữ liệu không nên log mặc định

- Access/refresh token, cookie, session secret, mật khẩu, OTP.
- Email, số điện thoại, địa chỉ nhà chi tiết, thông tin người thuê/chủ nhà.
- Thông tin thanh toán, nội dung tin nhắn hoặc ghi chú riêng tư.
- Raw HTTP body/headers/query string có thể chứa thông tin nhạy cảm.
- User ID/tenant ID dạng thô khi chưa có cơ sở/quyền xử lý.
- Toàn bộ NgRx/SignalStore state hoặc `form.getRawValue()`.
- Error stack chứa URL/payload nhạy cảm mà chưa qua bước redaction.

### 29.2. Allowlist tốt hơn blacklist

Thay vì “log tất cả trừ password”, chỉ tạo metadata với fields được phép: `durationMs`, `resultCount`, `errorCategory`, `attempt`, `ownerId`, `requestId`. Khi schema dữ liệu nghiệp vụ thêm field nhạy cảm, logger không vô tình thu thập nó.

### 29.3. Access control và retention

Production telemetry cần quyền xem theo vai trò, retention đúng mục đích, cơ chế xóa/ẩn dữ liệu theo quy trình, sampling, giới hạn volume và khả năng tắt debug. `traceId` không phải bearer token và không thể dùng để mở log của người khác khi chưa xác thực.

### 29.4. SSR, đa tenant và nhiều tabs

SSR có thể xử lý nhiều request trên cùng server process. Một mutable module-level `currentUser` hoặc singleton log context không cô lập theo request có thể trộn logs. Dùng context theo request/owner, policy redaction và DI scope rõ ràng; không dùng global mutable context cho mọi HTTP.

### 29.5. Trace header không phải quyền thao tác

Nếu truyền trace qua `traceparent`/correlation header, backend dùng nó để nối spans; vẫn phải kiểm tra authentication/authorization độc lập. Không cho phép client tự đặt trace ID rồi xem log mà không có kiểm soát quyền.

## 30. Quy trình 8 bước chẩn đoán một luồng reactive

Khi được báo “kết quả tìm kiếm cũ thỉnh thoảng hiện lại” hoặc “API gọi đôi”, làm tuần tự:

1. **Chốt triệu chứng và reproduction.** Một component instance, user action, query rỗng hay không, route nào, đang có pending request nào.
2. **Vẽ pipeline thực tế.** Input source → operator (debounce/distinct/flattening) → HTTP → state commit → view.
3. **Chọn correlation context.** Owner ID, trace ID, request ID, subscription ID và tối thiểu vài fields metadata được phép.
4. **Đặt log ở ranh giới.** Trước/sau operator đáng ngờ, trước HTTP subscribe, HTTP finalizes, state accepted/discarded.
5. **Tạo timeline A→B.** Cố ý để A pending rồi phát B; quan sát A finalize reason và thời điểm B subscribe.
6. **Phân biệt ba khả năng.** Duplicate source events, multiple subscriptions hay stale result không được guard.
7. **Đo bằng công cụ đúng.** HttpTestingController/Network cho request; MemoryTraceSink cho log; Angular DevTools/Performance cho render/CPU.
8. **Viết regression test và giảm instrumentation.** Test exact behavior trước/sau fix; tắt trace nóng không cần thiết và giữ metric nhẹ.

### 30.1. Ví dụ worksheet khi có sự cố

| Câu hỏi | Dữ liệu cần thu | Kết luận được phép |
| --- | --- | --- |
| User đã thao tác mấy lần? | `search.intent.received` với owner | Số intents vào pipeline |
| HTTP tạo mấy lần? | HTTP subscribe / Network | Số registrations/requests |
| A có bị hủy? | Finalize A reason=unsubscribe + cancelled | Client đã unsubscribe |
| B có nhận response? | HTTP B next/complete | Response B đã tới observable |
| B có được ghi vào state? | `search.state.committed` B | State owner chấp nhận |
| DOM đã hiển thị B? | Test DOM/Angular rendering | Người dùng có thể nhìn B |
| Server A có ngừng? | Backend trace/metrics | Server work có kết thúc/hủy không |

### 30.2. Khi log thiếu một bước

Không mặc định “không có log = không có hành động”. Có thể sink bị tắt, sampling/drop, code ném lỗi trước log, hoặc log đặt sau `filter`/`catchError`. Đối chiếu vị trí instrumentation, test reproductions và công cụ độc lập.

### 30.3. Khi không thể reproduce trên production

Thu thập metadata an toàn ở mức đủ để phân nhóm (phiên bản client, loại thiết bị, error category, request timing), nhưng tránh yêu cầu người dùng cung cấp token/PII hoặc bật debug raw payload. Một test deterministic với controlled HTTP có thể chứng minh race dù không cần thao tác lại trên account thật.


## 31. Checklist trước khi chấp nhận instrumentation reactive

### 31.1. Ngữ cảnh và độ tin cậy

1. **Log có định danh source và stage hay chỉ in value?**
2. **Trace ID có bắt nguồn từ input command tương ứng không?**
3. **Owner ID có phân biệt các component instances không?**
4. **Subscription ID có được cấp theo từng lần subscribe không?**
5. **Request/operation ID có đi xuyên qua HTTP outcome và state commit không?**
6. **Có tách intent, HTTP start, response, accepted/discarded, state commit và render không?**
7. **Có phân biệt raw input với input qua debounce/distinct không?**
8. **Log `next` đặt trước hay sau `catchError`/`shareReplay` đã được ghi rõ không?**
9. **Duration đo bằng clock phù hợp, không so thời gian lệch giữa client/server?**
10. **Khi log đến lệch thứ tự, có đủ correlation/sequence để tái dựng timeline không?**

### 31.2. Subscription và cancellation

11. **Có log `complete`, `error` và `finalize` riêng không?**
12. **Finalize có `endReason` thay vì tự coi là success không?**
13. **Một nguồn cold có bị subscribe nhiều lần không?**
14. **Nhiều subscribers có cùng upstream nhờ share/multicast không?**
15. **Có đo `refCount`/cache boundary đúng chỗ không?**
16. **`switchMap` có hủy inner HTTP A ngay khi B tới theo yêu cầu UX không?**
17. **Debounce đứng trước hay sau outer `switchMap`, hậu quả đã được kiểm tra chưa?**
18. **`takeUntilDestroyed`/`AsyncPipe` có đúng owner lifetime không?**
19. **Root provider có bị hiểu nhầm là component provider không?**
20. **Listener/timer/SDK callback nằm ngoài Observable có teardown riêng không?**
21. **Có test `TestRequest.cancelled`, không chỉ đọc một log “cancel”?**
22. **Có tránh khẳng định server rollback từ client unsubscribe không?**

### 31.3. State, Signals và NgRx

23. **State Signal/NgRx commit có guard correlation ID không?**
24. **Log response đã đến khác log state đã chấp nhận không?**
25. **Refresh command có bị bỏ vì Signal value không đổi không?**
26. **Angular `effect` được dùng để quan sát hay vô tình copy writable state?**
27. **Log trong `computed` có bị hiểu nhầm thành số lần render không?**
28. **NgRx reducer có giữ tính thuần, không gửi telemetry trực tiếp không?**
29. **Outcome mới có thể bị GET snapshot cũ ghi lùi dù request ID hợp lệ không?**
30. **Bộ test có kiểm tra lỗi HTTP rồi request tiếp theo vẫn chạy không?**

### 31.4. Hiệu năng và quyền riêng tư

31. **Có redaction/allowlist trước khi log payload không?**
32. **Có tuyệt đối tránh token, địa chỉ chi tiết, email và raw form state không?**
33. **Log có sampling theo trace thay vì bỏ rời rạc các bước quan trọng không?**
34. **Có giới hạn volume, retention, quyền xem và cơ chế tắt debug không?**
35. **Đã đo log overhead trong hot path chưa?**
36. **Nếu cần CPU/render timings, có dùng profiler thay vì tăng log không?**
37. **Test dùng MemoryTraceSink và fake clock để deterministic không?**
38. **SSR/cross-session log context có được cô lập đúng scope không?**
39. **Trace header có bị dùng sai làm bằng chứng quyền truy cập không?**
40. **Sau fix có regression test và rollback bớt debug logs không cần thiết không?**

### 31.5. Ma trận quan sát tối thiểu

| Kịch bản | Log hoặc test kỳ vọng |
| --- | --- |
| Chỉ tạo cold Observable chưa subscribe | Chưa có `observable.subscribe` |
| Subscribe hai lần vào cold source | Hai subscription IDs |
| `of(1,2)` | Subscribe → next ×2 → complete → finalize(complete) |
| `throwError` | Subscribe → error → finalize(error) |
| `NEVER` bị unsubscribe | Subscribe → finalize(unsubscribe) |
| Typed A rồi B trong debounce | Không có HTTP cho A |
| GET A pending, B raw input | Finalize A(unsubscribe) **trước timer B** |
| HTTP B trả 0 kết quả | Next → state committed(resultCount=0) → complete |
| HTTP lỗi rồi Refresh lại | Finalize(error), sau đó request mới thành công |
| Nối FormControl hai lần do bug | Một input có hai intent events |
| `shareReplay(refCount:false)` | Downstream có thể finalize, upstream còn sống |
| Owner component destroy | Inner pending finalize unsubscribe |
| `signal.set(sameValue)` | Command có thể xảy ra, computed không nhất thiết invalidated |
| NgRx stale success action | Action có thể dispatch nhưng reducer bỏ commit |
| Client hủy PATCH | Không tự khẳng định server rollback |

## 32. Bài tập tự luyện

**Bài 1 — Thiết kế context.** Một page có hai hộp tìm kiếm độc lập, cùng gọi API. Chọn các fields để phân biệt source, component owner, request và subscription.

**Bài 2 — Cold Observable.** Giải thích vì sao hai lần subscribe vào `http.get` có thể tạo hai requests dù chỉ có một biến `request$`.

**Bài 3 — Hot Subject.** Subject phát A trước khi có subscriber, B sau khi subscribe. Log chỉ thấy B. Làm sao chứng minh A thực sự đã phát?

**Bài 4 — `tap` placement.** Một stream có bốn raw inputs nhưng một output sau debounce. Đặt ít nhất ba điểm log để xác định giá trị bị bỏ ở đâu.

**Bài 5 — Finalize.** Cho `NEVER.pipe(finalize(...))` rồi unsubscribe. Có `complete` không? End reason nào đúng?

**Bài 6 — Error vs recovery.** HTTP error được `catchError(() => of([]))`. Trace trước catch và sau catch có thể cho những end reasons nào? UI có nên coi `[]` đó là “không có kết quả” không?

**Bài 7 — Subscription ID.** Một operator được tạo một lần rồi có ba subscribers. Counter cấp ID nên nằm ngoài hay trong `defer`, và vì sao?

**Bài 8 — Trace ID của input.** FormControl phát A rồi B khi GET A chưa hoàn tất. Vì sao biến global `currentTraceId` có thể khiến response A mang ID B?

**Bài 9 — Debounce và hủy.** Viết pipeline để input B hủy GET A ngay lập tức nhưng chỉ bắt đầu GET B sau 200 ms yên tĩnh.

**Bài 10 — Refresh.** User click Refresh hai lần với cùng query. Vì sao chỉ quan sát Signal `query()` có thể không ghi đủ hai commands?

**Bài 11 — HTTP test.** Dùng `HttpTestingController` chứng minh request A bị cancel sau khi input B đến. Assert gì trên `requestA.cancelled` và log A?

**Bài 12 — Duplicate request.** Một ý định duy nhất nhưng có hai `http.subscribe`. Liệt kê ba nguyên nhân hợp lý và cách phân biệt.

**Bài 13 — Multicast.** Một `shareReplay({bufferSize:1,refCount:false})` có hai subscribers rồi cả hai unsubscribe khi HTTP pending. Có thể khẳng định upstream đã dừng không?

**Bài 14 — RefCount.** Với `refCount:true`, việc subscriber cuối unsubscribe trước khi HTTP complete thường ảnh hưởng upstream như thế nào? Log nên đặt ở đâu?

**Bài 15 — Angular OnPush.** Log `state.committed` có đủ khẳng định DOM đã hiển thị số kết quả mới chưa? Nêu test/công cụ bổ sung.

**Bài 16 — Angular effect.** `count.set(1); count.set(2);`. Vì sao không nên kỳ vọng Angular effect chạy đúng hai lần để ghi từng event?

**Bài 17 — NgRx reducer.** Vì sao không gọi telemetry API ngay trong `on(Action, reducer)`? Bạn sẽ log những ranh giới nào thay thế?

**Bài 18 — ComponentStore/SignalStore.** Một store provided root nhưng view rời route. Vì sao HTTP có thể còn sống và cần sửa owner/cancellation policy thế nào?

**Bài 19 — Side effect ghi.** PATCH đã gửi rồi client unsubscribe do route change. Có thể kết luận PATCH không được server commit không? Cần nguồn chứng minh nào?

**Bài 20 — Leak.** Một hot Subject singleton vẫn sống nhưng component callback tiếp tục nhận next sau destroy. Phải log/test điều gì để khẳng định leak consumer?

**Bài 21 — Logger overhead.** Một slider phát 800 events/s, pipeline có 8 chỗ `tap(console.log)`. Ước lượng số dòng log/s và đề xuất giảm tác động.

**Bài 22 — Sampling.** Vì sao chỉ sampling từng dòng event độc lập có thể khiến dashboard thấy `finalize` mà không thấy `subscribe`? Nêu giải pháp.

**Bài 23 — An toàn dữ liệu.** Developer log `form.getRawValue()` từ form thuê nhà. Liệt kê dữ liệu có rủi ro và đề xuất metadata allowlist.

**Bài 24 — Stale GET vs PATCH.** Một GET snapshot cũ được trả sau PATCH title mới. GET có requestId hợp lệ. Log requestId đã đủ tránh ghi lùi chưa? Gợi ý thêm trường/policy nào?

**Bài 25 — Diễn giải timeline.** Log có `inner.http A finalize(unsubscribe)`, `inner.http B complete`, nhưng `outer.input` không finalize. Đây là leak hay hành vi hợp lệ của `switchMap`?

**Bài 26 — Viết test logger.** Dùng `MemoryTraceSink`, `FakeClock`, `of`, `throwError`, `NEVER` để assert sự khác biệt giữa complete/error/unsubscribe và duration.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Ít nhất `ownerId`, `source`, `traceId`, `requestId`, `subscriptionId`, `stage` và `event`.
2. HttpClient Observable điển hình là cold; mỗi subscribe có thể kích hoạt request riêng. Chia sẻ upstream cần policy.
3. Instrument tại chỗ gọi `Subject.next`, không chỉ nơi subscriber nhận.
4. Log `raw.next` trước map, `normalized.next` sau map, `debounced.next` sau debounce, `distinct.next` sau distinct.
5. Không có complete; finalize reason là unsubscribe.
6. Trước catch: error/finalize(error); sau catch: next([])/complete/finalize(complete). UI nên có error state riêng.
7. Lượt cấp ID phải xảy ra trong `defer` tại mỗi subscribe; counter được giữ ở operator instance hoặc ID factory.
8. Khi B thay biến global, callback A có thể đọc ID mới; closure phải capture context của A.
9. `input$.pipe(switchMap(term => timer(200).pipe(switchMap(() => api.search(term)))))`.
10. Signal là state hiện hành; set cùng value có thể no-op. Log mỗi click/command trước dedupe.
11. Sau B: `requestA.cancelled===true` và log A `finalize(endReason='unsubscribe')`; test B subscribe sau timer/flush.
12. Hai subscribers cùng cold source, retry/resubscribe, hai trigger paths nối từ một input. So intent count, attempt IDs và upstream subscription IDs.
13. Không. Downstream hủy nhưng shared upstream có thể tiếp tục với `refCount:false`.
14. Upstream thường unsubscribe nếu refCount về 0 trước completion; đặt trace **trước** `shareReplay` để thấy thực tế.
15. Chưa. Test Angular component DOM với `TestBed`/`whenStable` hoặc Angular DevTools/render instrumentation.
16. Angular effect được lên lịch/batch; chỉ quan sát state mới nhất, không bảo đảm bắt mọi intermediate user event.
17. Reducer phải thuần để replay/test. Log action intent, HTTP inner và state outcome qua instrumentation riêng.
18. Root owner sống lâu hơn view; provide tại component/feature hoặc explicit teardown/cancel khi phiên chuyển.
19. Không. Cần backend trace/transaction status, query lại state hoặc idempotency/conditional update contract.
20. Log consumer owner/subscription ID và test destroy rồi phát Subject.next; callback cũ không được chạy.
21. 800 × 8 = **6.400 dòng/s** trước các nguồn phụ; giảm log hot path, sampling theo trace, dùng counters/profile.
22. Có thể mất start nhưng còn end, gây active count giả. Sampling theo nguyên trace hoặc đo metrics độc lập.
23. Có thể có địa chỉ, số điện thoại, tên, giá, tài chính. Chỉ lấy `eventType`, `fieldCount` (nếu được phép), `validationStatus`, elapsed/category.
24. Chưa. Cần entity revision/ETag/version, reconciliation hoặc invalidate/refetch policy.
25. Hợp lệ: chỉ inner A bị hủy; outer input tiếp tục nghe B và events tiếp theo.
26. `of`: complete; `throwError`: error; `NEVER` + unsubscribe: unsubscribe. FakeClock cho duration không phụ thuộc thời gian máy.

</details>

## 33. Tài liệu tham khảo và phạm vi áp dụng

- [RxJS API](https://rxjs.dev/api): `Observable`, `defer`, `tap`, `finalize`, `switchMap`, `shareReplay`, `Subject`, `retry`.
- [Angular RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `takeUntilDestroyed`, `toSignal` và scope injection.
- [Angular Signals guide](https://angular.dev/guide/signals): `signal`, `computed`, Angular `effect`, equality và dependencies.
- [Angular HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, request cancellation và assertions.
- [Angular DevTools](https://angular.dev/tools/devtools): quan sát component/rendering trong môi trường hỗ trợ.
- [NgRx Store Effects guide](https://ngrx.io/guide/effects): `Actions`, `ofType`, `createEffect` và operator concurrency.
- [NgRx ComponentStore](https://ngrx.io/guide/component-store): effect, owner/lifecycle và state.
- [NgRx SignalStore](https://ngrx.io/guide/signals/signal-store): state methods/`rxMethod` và Signals.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): cơ chế truyền trace context giữa các hệ thống.
- [OpenTelemetry Concepts](https://opentelemetry.io/docs/concepts/): traces, spans, metrics và context propagation.

Các snippets dùng API Angular/RxJS/NgRx hiện đại và có thể cần điều chỉnh theo phiên bản dự án. Dữ liệu căn hộ, thời điểm và endpoint `/api/listings` là dữ liệu **giả định**. Các thuật ngữ `traceId/requestId/ownerId` được đơn giản hóa để học nguyên lý; hệ thống production nên có policy distributed tracing và privacy của riêng tổ chức.

Bài này chỉ hoàn thành **bước viết nội dung Markdown**. Nó chưa chạy vòng kiểm tra chuyên môn, build ứng dụng hoặc benchmark hiệu năng trong repository; những bước đó phải đánh giá riêng với phiên bản và cấu hình thực tế.

## 34. Tổng kết

- **Nguồn phát và subscription là hai khái niệm khác nhau.** Một cold Observable có thể bị subscribe nhiều lần; một hot source có thể phát khi chưa có consumer.
- **Log phải có ngữ cảnh.** `ownerId`, `traceId`, `subscriptionId`, `requestId`, `stage` và `event` giúp phân biệt duplicate source với duplicate subscription.
- **Đặt log ở đúng ranh giới operator.** `tap` trước/sau debounce, distinct, shareReplay, catchError sẽ kể các phần khác nhau của pipeline.
- **`finalize` không phải success.** Nó chạy sau complete, error hoặc unsubscribe; ghi `endReason` rõ.
- **`switchMap` có thể unsubscribe inner cũ, không chứng minh backend đã rollback.** HTTP cancellation và server transaction là hai tầng.
- **Trace context phải đi theo mỗi command**, không đọc một biến global mutable bị thay khi requests chồng nhau.
- **Chia sẻ nguồn thay đổi lifecycle.** Với `shareReplay`, downstream finalize không nhất thiết là upstream finalize; `refCount` làm thay đổi policy.
- **State commit không đồng nghĩa UI render.** Với Signals/NgRx, log intent, outcome, commit và rendering ở đúng tầng cần quan sát.
- **Angular `effect` không bảo đảm chạy một lần cho mọi `set`.** Signal là state mới nhất, không phải event bus cho mọi click.
- **Log không thay profiler.** Dùng Network, HttpTestingController, Angular DevTools và Chrome Performance khi cần chứng minh request, CPU hoặc render.
- **Instrumentation phải an toàn và vừa đủ.** Redaction, allowlist, sampling theo trace, retention, owner scope và giới hạn volume là một phần của thiết kế.
- **Biến sự cố thành regression test.** Test điều kiện subscribe, cancel, complete/error và state outcome bằng controlled sources, không chỉ dựa vào console screenshots.

Một bộ log có ích không chỉ trả lời **“giá trị nào đã xuất hiện?”** mà còn giải thích **“nguồn nào phát, ai đang subscribe, công việc nào còn hiệu lực, side effect nào thực sự xảy ra, state nào đã được commit và tài nguyên được dọn lúc nào?”**. Khi ghi đúng những dấu mốc ấy, việc chẩn đoán Angular Signals, RxJS và NgRx có thể dựa trên timeline và bằng chứng kiểm thử, thay vì phỏng đoán từ những dòng console rời rạc.
