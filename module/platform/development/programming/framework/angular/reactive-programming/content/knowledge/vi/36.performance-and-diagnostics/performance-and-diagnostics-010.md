# Tối ưu dựa trên phép đo mà vẫn giữ luồng dễ hiểu

Một trang tìm kiếm sản phẩm được viết bằng Angular, RxJS và NgRx có thể “chậm” vì nhiều nguyên nhân rất khác nhau: server trả kết quả mất 800 ms, một click tạo hai HTTP requests, component tính lại danh sách 5.000 phần tử quá nhiều lần, hoặc việc cuộn danh sách tạo quá nhiều DOM nodes. Nếu lập trình viên đoán nguyên nhân rồi áp `shareReplay`, `debounceTime` hay thêm cache trước khi đo, trang có thể trông nhanh hơn trong một tình huống nhưng phát sinh dữ liệu cũ, yêu cầu không được hủy hoặc một luồng khó debug.

**Nguyên tắc xuyên suốt:** tối ưu là một **thí nghiệm có giả thuyết, chỉ số, phép đo trước–sau và kiểm tra tính đúng đắn**. Một thay đổi chỉ có giá trị khi nó giải quyết chi phí đáng kể **mà vẫn giữ nguyên ngữ nghĩa nghiệp vụ**: dữ liệu nào là nguồn sự thật, response nào được phép cập nhật state, request nào phải bị hủy, lỗi ở đâu được xử lý và ai sở hữu subscription.

Bài **“Tối ưu dựa trên phép đo mà vẫn giữ luồng dễ hiểu”** thuộc chương **Hiệu năng và chẩn đoán** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Mục tiêu module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Chúng ta sẽ sử dụng trang tìm kiếm sản phẩm như một tình huống xuyên suốt; số liệu ví dụ đều là **giả lập để học cách phân tích**, không phải kết quả benchmark của một ứng dụng thực tế.

## 1. Sau bài học, bạn làm được gì?

- Xác định **đường tương tác quan trọng** thay vì chỉ nhìn tổng thời gian load trang.
- Chọn KPI phù hợp: độ trễ tới kết quả hợp lệ, p50/p95, số HTTP requests, số upstream subscriptions, render cost, memory và tỷ lệ lỗi/hủy.
- Thu thập baseline trong điều kiện có thể so sánh; phân biệt **mạng, backend, RxJS, Signals, NgRx và DOM**.
- Lập sơ đồ sự kiện → async work → state → UI để tìm chỗ làm thừa và chọn tối ưu ít làm tăng độ phức tạp nhất.
- Đo lifecycle của một Observable bằng `defer`, `tap`, `finalize` mà không nhầm unsubscribe với thành công.
- Tối ưu `computed`, selectors, OnPush, `@for track` và cấu trúc state một cách có cơ sở.
- Chọn `distinctUntilChanged`, `debounceTime`, `switchMap`, `shareReplay` và cache theo đúng ngữ nghĩa; không “tối ưu” bằng cách bỏ mất yêu cầu người dùng.
- Viết regression tests cho cancellation, loading/error, dữ liệu lỗi thời, deduplication và cleanup.
- Ghi kết quả thử nghiệm, quyết định giữ/rollback thay đổi và biết khi nào **không nên tối ưu**.

## 2. Định nghĩa hiệu năng bằng hành vi người dùng

“Ứng dụng nhanh hơn” không nên là một nhận xét dựa trên cảm giác hoặc ảnh GIF. Hãy mô tả **tương tác** và **kết quả mà user chờ đợi**.

Ví dụ trang tìm kiếm:

```text
User nhập từ khóa
      |
Nguồn input thay đổi
      |
Chính sách chờ/lọc/cancel
      |
HTTP query được gửi
      |
Server trả kết quả
      |
Store/Signal commit state hợp lệ
      |
Angular render danh sách
      |
Người dùng nhìn thấy kết quả mới
```

Chúng ta có thể đo nhiều thời điểm:

- **Input-to-feedback:** từ lúc nhập/bấm tới khi có tín hiệu “đang tìm”.
- **Input-to-valid-result:** tới khi nội dung hiển thị thuộc **query mới nhất**, không phải query cũ.
- **HTTP elapsed:** từ khi yêu cầu được subscribe/gửi tới khi response hoàn tất; cần tách phần chờ chủ động như debounce.
- **State transition time:** công việc reducer, selector/computed hoặc mapper để chuẩn hóa response.
- **Render duration:** cập nhật view/DOM và vẽ lên màn hình.
- **Resource cost:** số request, số subscription, memory giữ lại, main-thread CPU, số DOM nodes.

Một cải tiến giảm HTTP từ 200 ms xuống 120 ms có thể gần như không ảnh hưởng trải nghiệm nếu UI vẫn mất 900 ms để render danh sách. Ngược lại, giảm số DOM nodes không giúp nhiều nếu backend mất 3 giây.

### 2.1. Đặt chuẩn đúng theo loại thao tác

| Hành vi | Chỉ số phù hợp | Dấu hiệu cần điều tra |
|---|---|---|
| Gõ từ khóa và nhìn thấy loading | Độ trễ phản hồi UI | Loading chỉ hiện sau khi mạng trả |
| Tìm kiếm sau khi dừng gõ | Input-to-valid-result p50/p95 | Một vài lượt nhanh nhưng đuôi chậm |
| Đổi ID detail từ A sang B | Request A cancelled, B được commit | A xuất hiện thoáng qua sau khi đã chọn B |
| Mở một danh sách lớn | Render/calculate duration, số DOM nodes | Main thread bị block khi list xuất hiện |
| Chuyển tab rồi quay lại | Số GET, staleness, memory | Request lặp vô ích hoặc cache quá cũ |
| Rời route | Upstream active/subscriptions còn lại | Polling/HTTP còn chạy không có owner |
| Chọn bộ lọc | Số lần selector/computed recompute | Chạy lại dù input không đổi |

**Tất cả các chỉ số phải đi cùng độ đúng.** Một UI trả cache cũ trong 10 ms chưa chắc “tốt hơn” nếu người dùng không biết dữ liệu bị stale hoặc bị trộn giữa hai tenant.

## 3. KPI, phân phối độ trễ và ý nghĩa của p95

Cùng một tính năng có thể cho hai trải nghiệm rất khác dù thời gian trung bình gần nhau:

- 90 lượt mất 150 ms, 10 lượt mất 2.000 ms.
- 100 lượt đều mất khoảng 340 ms.

Giá trị trung bình của hai tập có thể khiến ta đánh giá sai **đuôi độ trễ**. Khi tối ưu thao tác tương tác, hãy xem **median (p50)** và **p95** hoặc phân vị tương đương cùng kích thước mẫu.

### 3.1. Một bảng giả lập để suy luận

| Chỉ số | Trước tối ưu (giả lập) | Sau tối ưu (giả lập) | Diễn giải cần kiểm |
|---|---:|---:|---|
| Input → kết quả đúng, p50 | 620 ms | 440 ms | Người dùng phổ biến nhận sớm hơn |
| Input → kết quả đúng, p95 | 2.100 ms | 1.850 ms | Trường hợp chậm nhất vẫn đáng chú ý |
| HTTP GET / một lượt tìm kiếm | 3,2 | 1,1 | Có thể đã bớt duplicate requests |
| Số lần tính derived list / lượt | 18 | 4 | Ít recomputations hơn |
| DOM nodes tối đa | 4.500 | 400 | Có thể đã phân trang/virtualize |
| Lỗi hiển thị sai query | 2/1.000 | 0/1.000 | Tính đúng được cải thiện |
| Memory sau 20 lần mở/đóng view | 90 MB | 89 MB | Cần kiểm có giữ subscriptions không |

**Các con số trong bảng là minh họa hoàn toàn giả định.** Trong dự án thật, phải ghi phương pháp đo, số mẫu, browser/device, build, network và số phiên; không lấy bảng làm benchmark Angular.

### 3.2. Đừng nhầm chỉ số với nhau

- `performance.now()` là timestamp độ phân giải cao của môi trường đo, không phải “độ trễ mạng” nếu đo trọn UI.
- `HttpClient` elapsed bao gồm nhiều phần HTTP/transport, nhưng không chứng minh CPU reducer tốn bao nhiêu.
- **INP** là chỉ số phản hồi tương tác web trong bối cảnh web-vitals; nó không thay thế business metric “từ khóa B đã được hiển thị đúng”.
- **Long tasks**/main-thread blocking cho biết nguyên nhân UI giật, không tự chỉ ra source NgRx hay Signals nào chịu trách nhiệm.
- **Angular DevTools profiler** giúp nhận diện công việc change detection, nhưng chỉ là một phần trong đường chi phí.
- Một thời gian đo được trên dev build với source maps và checks không được mặc nhiên coi là mức production.

### 3.3. Lỗi sample selection

Nếu chỉ đo query đã được cache, bạn không có baseline cho **cold path**. Nếu chỉ đo phiên đầu chưa có cache, bạn không đánh giá được **warm path**. Tách cohort và công bố rõ:

```text
Case COLD: mở trang lần đầu, chưa có response/cache.
Case WARM: cùng query vừa được tải và cache còn hiệu lực.
Case CHANGE: user đổi A sang B trong lúc A pending.
Case ERROR: server trả 503 rồi user retry.
Case LEAVE: rời view khi request hoặc polling còn chạy.
```

## 4. Quy trình tối ưu có thể lặp lại

```mermaid
flowchart TD
  A["Mô tả thao tác và invariant"] --> B["Đặt KPI / budget"]
  B --> C["Đo baseline nhiều lần"]
  C --> D["Tách network / async / state / render"]
  D --> E["Nêu giả thuyết có thể bị bác bỏ"]
  E --> F["Thay đổi tối thiểu"]
  F --> G["Kiểm regression semantics"]
  G --> H["Đo lại cùng điều kiện"]
  H --> I{"Giảm chi phí đáng kể?"}
  I -->|Có, không đổi nghĩa| J["Giữ thay đổi + ghi trade-off"]
  I -->|Không / rủi ro cao| K["Rollback hoặc tìm bottleneck khác"]
```

Một ví dụ giả thuyết đúng cách:

> “Gõ một từ khóa tạo trung bình ba GET vì component và service subscribe riêng vào cùng Observable cold. Nếu share một upstream trong cùng phạm vi view, GET mỗi lượt còn một và response A/B vẫn giữ chính sách latest-wins.”

Giả thuyết có thể kiểm bằng **số HTTP requests** và **A→B cancellation**. Nó rõ hơn “dùng `shareReplay` để nhanh hơn”.

### 4.1. Chỉ thay một biến quan trọng mỗi lượt

Nếu cùng lúc bật OnPush, thay store, thêm cache và chuyển backend API, không thể quy công cho một tác nhân. Thực tế có thể phải thực hiện nhiều thay đổi để triển khai, nhưng nên chia thành **những lần đo có thể cô lập** và duy trì khả năng rollback.

### 4.2. Cân nhắc chi phí thiết kế

Lợi ích thực tế còn phải cân với:

- Độ phức tạp của invalidation cache.
- Khả năng debug và replay của actions.
- Số nguồn sự thật cùng giữ một dữ liệu.
- Khả năng test race/cancel.
- Memory retention và DI scope.
- Tác động đến accessibility và phản hồi lỗi.

Tối ưu giảm 2 ms nhưng tạo một cache toàn cục không rõ TTL thường là giao dịch tệ.

## 5. Vẽ đúng luồng trước khi đo

Ở ứng dụng Angular reactive, bottleneck thường nằm tại **ranh giới giữa các luồng**, không chỉ trong một hàm.

```text
FormControl.valueChanges (user events)
        |
normalize query
        |
debounce / distinct / cancel policy
        |
switchMap HTTP (cold request per query)
        |
result DTO / error
        |
NgRx Effect dispatch outcome + requestId
        |
Reducer accepts / ignores stale action
        |
selector hoặc selectSignal
        |
computed: lọc/sắp xếp hiển thị
        |
OnPush template, @for track id
```

Nếu bạn có thể chỉ ra mỗi mũi tên tương ứng **ai subscribe**, **ai nắm state** và **ai có quyền cập nhật**, việc tối ưu ít có khả năng thay đổi ngữ nghĩa.

### 5.1. Đánh dấu nơi có thể tạo công việc lặp

| Boundary | Một dạng làm thừa | Thước đo | Thay đổi có thể thử |
|---|---|---|---|
| Event → HTTP | Mỗi ký tự đều GET | Số GET/query | Debounce + cancellation |
| Cold Observable → nhiều consumers | Hai subscriber tạo hai GET | Subscription/API calls | Share trong owner phù hợp |
| Response → Store | Dispatch một action cho mỗi field | Transitions/cost | Gộp transition có nghĩa |
| Store → selectors | Tạo array mới dù input không đổi | Recompute count | Selector memoization + immutable input |
| Signal → computed | Tính lọc nặng trong template getter | CPU/profile | Một computed thuần |
| Template → DOM | Render lại hàng nghìn rows | Render time/nodes | Track ổn định, phân trang/virtualize |
| Navigation → teardown | Polling vẫn hoạt động | Active subscriptions | Owner/cancel rõ ràng |

### 5.2. Một luồng rõ ràng nên có hai đường

**Đường dữ liệu:** source → transform → state → render.

**Đường điều khiển:** intent, cancellation, error, retry, session reset, cache invalidation.

Chỉ vẽ đường dữ liệu mà không mô tả cancellation rất dễ dẫn đến tối ưu sai bằng `mergeMap`, `shareReplay` hoặc request coalescing.

## 6. Thu thập baseline có kiểm soát

Trước khi tối ưu, ghi lại tối thiểu:

- Môi trường: build dev/prod, browser/version, máy, viewport, chế độ throttling CPU/network, phiên Angular/RxJS/NgRx.
- Dữ liệu: query, số items, độ lớn payload, cold/warm cache, có pagination/virtualization không.
- Số lượt và phân phối: ví dụ 30–100 lượt trong điều kiện tương đương, tùy ngân sách; báo số mẫu thực, không mặc định kết quả ít mẫu đáng tin.
- Tính đúng: user có nhận response thuộc query hiện hành hay không, error có hiện, stale response có bị bỏ không.
- Memory/subscriptions: trước khi vào view, khi view active, sau nhiều vòng ra/vào.
- Điều gì **không** được đo: backend thật hay mock, render thật hay chỉ state, warm cache hay cold.

### 6.1. Warm-up và nhiễu

Các nguồn nhiễu phổ biến:

- JIT/dev checks, source maps, extension trình duyệt.
- Cache của browser, HTTP client/service, backend.
- GC pause và công việc nền.
- Thay đổi kích thước dữ liệu hoặc cấu hình mạng.
- Bật log ở `tap` quá nhiều làm thay đổi timing.
- Chạy nhiều tabs hoặc công việc CPU khác.

Tách một vài lượt warm-up khỏi mẫu phân tích nếu chúng không thuộc trải nghiệm cần đo. Với lần đầu mở app, chính cold-start lại là **mục tiêu**; không loại bỏ cold-start chỉ để số đẹp.

### 6.2. Perf budget là một quyết định theo UX

Ví dụ một budget tự đặt, **không phải chuẩn phổ quát**:

```text
- 95% click Search -> feedback "Đang tìm" < 100 ms.
- Cùng thiết bị/mạng giả lập: p95 query result < 1.200 ms.
- Một lượt search không tạo quá 1 GET không cần thiết.
- Khi B thay A, A không được ghi đè state B.
- Rời view: không còn polling thuộc view sau teardown.
```

Budget phải do sản phẩm và điều kiện vận hành quyết định. Một test thời gian chạy trên CI không ổn định không nên fail chỉ vì lệch vài milliseconds; dùng regression assertions theo **hành vi**, và dành performance benchmark cho môi trường kiểm soát.

## 7. Công cụ tìm bottleneck: đọc đúng chỉ số

### 7.1. Browser DevTools

- **Network:** đếm GET trùng, xem query params, transfer size, waterfall, cache hit/miss và thời điểm bị cancel. Một request “(canceled)” trong DevTools không chứng minh server ngừng xử lý.
- **Performance:** xem main-thread tasks, scripting, rendering, painting, long tasks, layout shifts và dấu thời gian tự tạo.
- **Memory:** heap snapshots/allocations, so sánh sau nhiều vòng mở–đóng view; không kết luận leak chỉ từ một snapshot đang có cache.
- **Performance marks/measures:** cắm vào các bước ứng dụng để liên hệ với waterfall.

### 7.2. Angular DevTools

Angular DevTools có công cụ chẩn đoán component/change-detection và profiling tùy phiên bản. Dùng để trả lời:

- Thành phần nào được kiểm tra/render quá nhiều?
- Tác vụ nào kéo dài?
- Component OnPush có nhận input/Signal update như mong muốn?
- Có danh sách nặng hoặc template computation gây thêm CPU?

Không sử dụng Angular DevTools như “bộ đo server latency”. Nếu Network cho thấy HTTP là nút thắt, hãy xử lý data/API boundary trước.

### 7.3. NgRx DevTools và action tracing

Khi có NgRx Store, action timeline giúp xác định:

```text
[Search Page] Requested(A, r1)
[Search Page] Requested(B, r2)
[Products API] Succeeded(B, r2)
[Products API] Succeeded(A, r1)  // bất thường nếu bị guard ở Effect
```

DevTools giúp thấy **thứ tự transitions**, nhưng không tự đo DOM paint duration và không được xem là **audit log đáng tin** của backend. Khi log actions, redact query nhạy cảm, token, personal data; tránh nhồi response payload lớn vào telemetry.

### 7.4. Phân biệt số lần selector chạy và số lần template render

Một selector/computed có thể được đọc nhiều lần nhưng **không tính lại projector** nhờ memoization. Ngược lại, view có thể render lại khi input khác đổi dù selector output giữ nguyên. Đo riêng:

- Số lần **function bị gọi**.
- Số lần **projector thực sự tính toán**.
- Số lần **view được kiểm tra**.
- Thời gian **DOM update/paint**.

Nếu chỉ thêm `console.log` vào một getter rồi đếm, bạn có thể đang đo getter access chứ không đo chi phí transform thật.

## 8. Instrument Observable đúng vòng đời

Một cách dễ kiểm là đóng gói việc đo thành một operator nhỏ đặt ở **source cần quan sát**, giữ nguyên notification contract.

### 8.1. `defer` đo theo từng subscription, `finalize` đo mọi kết thúc

```ts
// trace-observable.ts
import {
  MonoTypeOperatorFunction, Observable, defer, finalize,
  tap
} from 'rxjs';

export type EndReason = 'complete' | 'error' | 'unsubscribe';

export interface TraceRecord {
  readonly label: string;
  readonly elapsedMs: number;
  readonly reason: EndReason;
}

export function traceObservable<T>(
  label: string,
  clock: () => number,
  report: (record: TraceRecord) => void
): MonoTypeOperatorFunction<T> {
  return (source: Observable<T>) =>
    defer(() => {
      const start = clock();
      let reason: EndReason = 'unsubscribe';

      return source.pipe(
        tap({
          complete: () => { reason = 'complete'; },
          error: () => { reason = 'error'; }
        }),
        finalize(() => report({
          label,
          elapsedMs: clock() - start,
          reason
        }))
      );
    });
}
```

Ý nghĩa:

- `defer` chạy factory lúc **subscribe**, không phải lúc khai báo Observable.
- `tap({complete,error})` ghi nguyên nhân nếu source tự complete/error.
- `finalize` chạy cả khi subscriber **unsubscribe** do `switchMap` hoặc owner bị destroy.
- Nếu không có complete/error và subscription bị cancel, `reason='unsubscribe'`.
- Operator **không tự subscribe**, không `catchError`, không thay đổi giá trị của source.

### 8.2. Test operator không làm đổi data

```ts
import { Subject } from 'rxjs';

it('trace giữ values và phân biệt cancel', () => {
  const source = new Subject<number>();
  const reports: TraceRecord[] = [];
  const seen: number[] = [];
  let time = 0;

  const sub = source.pipe(
    traceObservable(
      'search',
      () => time,
      record => reports.push(record)
    )
  ).subscribe(value => seen.push(value));

  time = 5;
  source.next(1);
  time = 12;
  source.next(2);

  time = 20;
  sub.unsubscribe();

  expect(seen).toEqual([1, 2]);
  expect(reports).toEqual([{
    label: 'search',
    elapsedMs: 20,
    reason: 'unsubscribe'
  }]);
});
```

Một `finalize` chỉ ghi “request ended” mà không phân biệt completion/error/unsubscribe sẽ dễ khiến dashboard tính một request bị hủy thành “thành công”.

### 8.3. Giới hạn của thời gian đo

Nếu đặt `traceObservable` **sau `debounceTime`**, elapsed có thể bắt đầu muộn hơn thao tác người dùng. Nếu đặt nó **bao quanh cả stream** chờ input vô hạn, elapsed đo tuổi thọ subscription chứ không phải độ trễ từng request. Vì vậy phải đặt operator ở đúng ranh giới:

```ts
query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      traceObservable('HTTP:search', () => performance.now(), report)
    )
  )
);
```

Đo này tính từ **lúc subscription inner HTTP** tới complete/error/cancel, không tính thời gian user gõ hay debounce trước đó. Cần thêm một mốc **input received** để đo input-to-result.

### 8.4. Đừng đưa dữ liệu nhạy cảm vào label

Không dùng `label='GET /search?q=' + emailAddress`. Dùng tên thao tác chuẩn hóa, mã tương quan không định danh cá nhân, hoặc hash/sampling theo policy nội bộ. Nếu cần correlate nhiều bước, log `requestId` được phép, `phase` và numeric duration; tránh payload raw.

## 9. Đặt correlation ID đúng chỗ, không đưa đồng hồ vào reducer

Một thao tác Search có thể trải qua input, debounce, HTTP, reducer và render. Để liên hệ chúng, cần **một mã yêu cầu ổn định**.

```ts
interface SearchRequested {
  readonly query: string;
  readonly requestId: string;
}

interface SearchCompleted {
  readonly requestId: string;
  readonly count: number;
}

interface SearchFailed {
  readonly requestId: string;
  readonly reason: 'network' | 'server' | 'validation';
}
```

Trong NgRx, `requestId` nên được tạo **trước khi dispatch**, ở component/facade hoặc service xử lý ý định; không tạo bằng `Math.random()` trong reducer. Reducer vẫn thuần và có thể replay/test bằng cùng một action.

### 9.1. Tối thiểu cần những mốc nào?

```text
inputObserved (t0)
   |
queryAccepted (t1)
   |
httpSubscribed (t2)
   |
httpCompleted / httpError / httpCancelled (t3)
   |
stateCommitted (t4)
   |
viewRendered / userVisibleResult (t5)
```

- `t1-t0`: chính sách debounce, validation, rate limiting.
- `t3-t2`: lifetime của HTTP subscription.
- `t4-t3`: xử lý outcome đến commit (có thể quá nhỏ so với network).
- `t5-t4`: phản ánh thay đổi trong view/render; trong app thực có thể chịu tác động lịch scheduling và paint.
- `t5-t0`: tổng trải nghiệm user, cần đo bằng cơ chế đáng tin trên client và định nghĩa “đã hiển thị” thật sự.

Không đặt `performance.now()` vào NgRx reducer rồi lưu mỗi lần action chạy. Làm thế khiến reducer không còn thuần, state không tái lập chính xác khi replay, và action order khó debug.

### 9.2. Một telemetry event có cấu trúc

```ts
interface SearchTelemetry {
  readonly kind: 'search';
  readonly requestId: string;
  readonly milestone:
    | 'accepted'
    | 'http-finished'
    | 'http-cancelled'
    | 'state-committed';
  readonly elapsedMs?: number;
  readonly itemCount?: number;
}
```

Có thể dispatch action chuyên quan sát hoặc report qua service ở Effect/data adapter; không nhét telemetry side effects vào selector/reducer. Khi dùng browser `performance.mark`, giữ tên mark theo ID có scope và xóa entries sau khi tính để tránh giữ vô hạn trong performance timeline.

### 9.3. Đừng đồng nhất client request completed với server success

- `complete` của một `HttpClient.get` sau response 2xx phù hợp với success transport.
- HTTP 4xx/5xx thường đi vào error channel.
- `unsubscribe` do navigation/cancel là **client-side cancellation**, có thể server đã nhận request.
- POST/PUT với idempotency hoặc optimistic update cần **backend commit semantics** khác với một GET.

Vì vậy báo cáo performance có thể gồm cả `cancelledRequests`, nhưng không tự tính chúng là `failedWrites` hay `successfulWrites`.

## 10. Trước khi cache, hãy đếm số lần subscribe vào cold HTTP

Trong Angular, `HttpClient` Observables thường **cold**: mỗi subscription bắt đầu một request mới.

```ts
// products-api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface Product {
  id: string;
  name: string;
  category: string;
}

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>(
      '/api/products',
      { params: { q: query } }
    );
  }
}
```

Anti-pattern dễ gặp:

```ts
const search$ = api.search('angular');

// Consumer 1: để hiển thị list
search$.subscribe(items => show(items));

// Consumer 2: để hiển thị badge count
search$.subscribe(items => showCount(items.length));
```

Hai subscribers có thể tạo **hai GET giống nhau**. Cách sửa ưu tiên là **một data owner** rồi derive count từ kết quả, thay vì vội cache toàn app:

```ts
// Nếu service/component nắm một Signal state:
readonly items = toSignal(
  this.api.search('angular'),
  { initialValue: [] as readonly Product[] }
);

readonly count = computed(() => this.items().length);
```

Ví dụ field initializer này chạy trong Angular injection context, và cần import `toSignal`/`computed`. Trước khi áp vào product, xem `[]` có bị hiểu nhầm là **dữ liệu server đã tải rỗng** hay không. Với một UI cần loading/error, dùng discriminated union thay vì `initialValue: []`.

### 10.1. Cần chia sẻ một Observable vì nhiều người phải subscribe?

Lúc đó `shareReplay` có thể phù hợp:

```ts
import { shareReplay } from 'rxjs';

const shared$ = api.search('angular').pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true
  })
);
```

Điều này **chỉ** chia sẻ những subscribers dùng **đúng instance `shared$`**. Nếu code gọi factory hai lần:

```ts
const a$ = api.search('angular').pipe(shareReplay(1));
const b$ = api.search('angular').pipe(shareReplay(1));
```

thì chúng vẫn là hai Observable instances, mỗi instance có thể tạo một HTTP request. Muốn cache theo query key, phải có owner/cache rõ ràng và invalidation policy; không dựa vào một `shareReplay` tạo lại trong method mỗi lần.

### 10.2. Tối ưu này có thật sự giảm thời gian không?

Có thể chỉ giảm **network count**, không thay đổi p95 input-to-result nếu backend đã nhanh và render là bottleneck. Sau sửa, đo lại cả GET count, độ trễ, memory và sự đúng đắn khi query đổi.

## 11. `shareReplay` là quyết định caching/lifecycle, không chỉ “tăng tốc”

`shareReplay({bufferSize: 1, refCount: true})` thường được dùng để chia sẻ cold source và phát lại giá trị gần nhất cho người đến muộn. Nhưng nó cũng tạo những hành vi cần hiểu:

| Câu hỏi | Cần quyết định trước |
|---|---|
| Ai dùng chung request? | Chỉ một component, route, feature hay toàn app? |
| Người subscribe muộn có cần giá trị cũ? | State/cache cần replay; event click thì thường không |
| Khi người cuối rời trước completion? | `refCount:true` có thể unsubscribe upstream |
| Khi source đã complete thành công? | Replay cache có thể còn và phục vụ late subscriber |
| Data thay đổi ở backend? | Invalidate/reload theo mutation, tenant, TTL hoặc explicit refresh |
| Query A và B có được chia sẻ key? | Không: cache phân biệt query/tenant/filter/page |
| Có giữ vô hạn nhiều query keys? | Cần giới hạn size, eviction hoặc scope cleanup |
| Lỗi và retry? | Phải test theo semantics operator/cấu hình và source thực tế |

**RefCount không phải TTL.** Một HTTP source đã complete được shareReplay có thể tiếp tục phục vụ cached response cho subscriber muộn. `refCount:true` không tự xóa mọi dữ liệu sau thời gian tùy ý.

### 11.1. Một cache theo key có invalidation tường minh

```ts
// query-cache.service.ts
import { Injectable, inject } from '@angular/core';
import { Observable, shareReplay } from 'rxjs';
import { Product, ProductsApi } from './products-api';

@Injectable()
export class QueryCache {
  private readonly api = inject(ProductsApi);
  private readonly entries =
    new Map<string, Observable<readonly Product[]>>();

  search(query: string): Observable<readonly Product[]> {
    const key = query.trim().toLowerCase();

    const existing = this.entries.get(key);
    if (existing) return existing;

    const request$ = this.api.search(key).pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );

    this.entries.set(key, request$);
    return request$;
  }

  invalidate(query: string): void {
    this.entries.delete(query.trim().toLowerCase());
  }

  clear(): void {
    this.entries.clear();
  }
}
```

**Đây là mô hình cache giảng dạy, chưa phải production cache hoàn chỉnh.**

Nó có những giới hạn cần chủ động xử lý:

1. `entries` tăng theo số query phân biệt; cần giới hạn/dọn theo owner và thời gian.
2. Nếu xóa key **trong lúc request đang pending**, subscribers cũ vẫn có thể đang nghe Observable cũ; xóa Map không tự cancel source.
3. Lỗi request có thể dẫn đến hành vi retry/re-subscribe khác tùy cấu hình `shareReplay` và thời điểm subscribes; test chính xác với phiên bản RxJS của dự án.
4. Cache key thiếu tenant/user/filter/page sẽ trộn dữ liệu không cùng quyền/scope.
5. Khi server mutation thay đổi dữ liệu, cache có thể stale; invalidate đúng query hoặc toàn collection theo domain.
6. Một source giữ lại trong singleton service có thể sống lâu hơn page, dù kết quả đã hoàn tất.
7. Không tự thêm TTL “5 phút” nếu domain không cho phép stale dữ liệu trong khoảng đó.

**Nếu cache khiến luồng khó giải thích hoặc không có nhu cầu chia sẻ thật**, giữ một request owner và derived read model có thể đơn giản hơn, an toàn hơn.

### 11.2. Vì sao cache sai gây cảm giác “nhanh” giả?

Ví dụ user chuyển tenant A→B, cả hai search `'angular'`. Nếu key chỉ là query, cache A trả ngay cho B — p50 đẹp nhưng dữ liệu **sai quyền truy cập**. Kết luận: **cải thiện latency không được đổi lấy vi phạm data consistency**.

## 12. RxJS operators: tối ưu nhưng không đổi nghĩa của command

| Toán tử | Lợi ích | Hợp đồng bị thay đổi nếu dùng sai |
|---|---|---|
| `map` | Biến đổi dữ liệu theo pipeline | Mapper phức tạp có thể tốn CPU |
| `filter` | Bỏ sự kiện không hợp lệ | Bỏ cả sự kiện “clear” cần hủy request |
| `distinctUntilChanged` | Chặn giá trị lặp liền kề | Không còn retry cùng query nếu đó là explicit command |
| `debounceTime` | Trì hoãn tới khi ngừng phát | Request cũ có thể còn chạy trong cửa sổ debounce |
| `auditTime` | Phát giá trị mới nhất theo nhịp lấy mẫu | Không cùng UX với debounce hay throttle |
| `throttleTime` | Giới hạn tần suất phát | Có thể bỏ giá trị cuối nếu cấu hình không phù hợp |
| `switchMap` | Latest-wins, unsubscribe inner cũ | Không phù hợp cho mutation phải thực hiện mọi lệnh |
| `mergeMap` | Chạy inner đồng thời | Race nếu mọi inner ghi cùng một state slot |
| `concatMap` | Xếp hàng bảo toàn thứ tự | Độ trễ tăng nếu queue dài |
| `exhaustMap` | Bỏ trigger mới khi inner chưa xong | Mất ý định mới, không phù hợp latest search |
| `share` | Multicast upstream đang kết nối | Late subscriber không có replay |
| `shareReplay` | Multicast + replay | Stale cache/memory/owner nếu cấu hình sai |
| `takeUntil` | Dừng theo notifier | Đặt sai outer có thể giết cả pipeline |
| `catchError` | Fallback/biểu diễn error | Đặt sai tầng có thể kết thúc command stream |

### 12.1. Gõ search khác bấm Retry

- `FormControl.valueChanges` phản ánh **dữ liệu input**. `distinctUntilChanged` có thể hợp lý khi chuỗi mới bằng chuỗi cũ.
- `searchRequested` là **command**. User có thể bấm Retry với **cùng query**, và mỗi lần cần một operation mới.

Đặt `distinctUntilChanged` trên `searchRequested.query` rồi cho rằng “chống GET thừa” có thể chặn **retry hợp lệ**. Tách event **editing** và event **submit/refresh** nếu hai contract khác nhau.

### 12.2. Filter input rỗng trước `switchMap` có thể để request cũ chạy

Sai với yêu cầu “xóa input phải hủy GET”:

```ts
query$.pipe(
  filter(Boolean),
  switchMap(query => api.search(query))
);
```

Khi user xóa input, empty value bị bỏ **trước** `switchMap`; inner GET cũ vẫn pending. Đúng theo policy đó là cho `switchMap` nhìn thấy empty và trả trạng thái idle:

```ts
query$.pipe(
  switchMap(query =>
    query.trim()
      ? api.search(query.trim())
      : of([] as readonly Product[])
  )
);
```

Đoạn đúng về **hủy inner** nhưng `[]` có thể bị hiểu là server đã trả danh sách rỗng. Với UI thực, trả `{phase:'idle'}` để tránh lẫn trạng thái. Ví dụ đầy đủ ngay sau.

## 13. Ví dụ tìm kiếm: ưu tiên sự rõ ràng và cancellation tức thời

Giả sử backend chậm, user gõ nhanh. Ta cần:

- Input mới **lập tức** vô hiệu hóa/hủy inner cũ.
- Chỉ sau khi user tạm dừng 250 ms mới gọi API.
- Query rỗng trả UI về idle, không gửi GET.
- Mỗi GET thành công/thất bại được biểu diễn bằng state.
- Không tạo nhiều subscriptions cho cùng một view.
- Nếu user quay lại query cũ, vẫn được tìm lại theo nhu cầu, không ép cache vô hạn.

### 13.1. Vì sao vị trí debounce quan trọng?

Pipeline phổ biến:

```ts
query$.pipe(
  debounceTime(250),
  switchMap(query => api.search(query))
);
```

Ở đây `switchMap` **chỉ nhận input mới sau 250 ms**. Trong khoảng chờ đó, request cũ có thể trả kết quả lên UI dù user đã nhập query B. Có thể thêm guard query tại commit, nhưng cần giải thích rõ. Nếu UX muốn hủy A **ngay khi B được nhập**, đặt delay ở **inner**:

```text
Input B arrives
  -> switchMap cancels A immediately
  -> emits loading(B)
  -> waits 250 ms
  -> subscribes GET(B)
  -> emits ready(B) or error(B)
```

### 13.2. Full reactive flow bằng RxJS

```ts
// search-flow.ts
import {
  Observable, Subject, catchError, concat,
  distinctUntilChanged, map, of,
  startWith, switchMap, timer
} from 'rxjs';
import { ProductsApi, Product } from './products-api';

export type SearchView =
  | { readonly phase: 'idle' }
  | { readonly phase: 'loading'; readonly query: string }
  | {
      readonly phase: 'ready';
      readonly query: string;
      readonly items: readonly Product[];
    }
  | {
      readonly phase: 'error';
      readonly query: string;
      readonly message: string;
    };

export class SearchFlow {
  private readonly edits = new Subject<string>();

  readonly view$: Observable<SearchView>;

  constructor(private readonly api: ProductsApi) {
    this.view$ = this.edits.pipe(
      map(query => query.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (!query) {
          return of<SearchView>({ phase: 'idle' });
        }

        const loading: SearchView = {
          phase: 'loading',
          query
        };

        const request$ = timer(250).pipe(
          switchMap(() => this.api.search(query)),
          map((items): SearchView => ({
            phase: 'ready',
            query,
            items
          })),
          catchError(() => of<SearchView>({
            phase: 'error',
            query,
            message: 'Không thể tải kết quả.'
          }))
        );

        return concat(of(loading), request$);
      }),
      startWith({ phase: 'idle' } as SearchView)
    );
  }

  edit(query: string): void {
    this.edits.next(query);
  }
}
```

**Đọc luồng từ trên xuống:**

1. `edits` là hot source của input changes.
2. Normalize một lần bằng `trim`.
3. `distinctUntilChanged` bỏ những **edits liên tiếp** giống hệt nhau; method `edit` không phải một command Retry. Nếu UI cần Retry cùng query, thêm nguồn refresh riêng hoặc không distinct ở bước đó.
4. `switchMap` thấy mọi query mới đã normalize, hủy inner cũ.
5. Query rỗng phát `idle` và không gọi API.
6. Query có nội dung phát `loading` **ngay**, sau đó `timer(250)` mới bắt đầu HTTP.
7. `catchError` nằm **trong inner** để lỗi không làm chết outer edit stream.
8. `startWith` đảm bảo UI có trạng thái idle ban đầu ngay khi subscribe.
9. `SearchFlow` là một helper cho phần kiểm thử; trong Angular, cần quản lý owner subscription của `view$`.

### 13.3. Cancellation không tự biến thành “đã commit”

`timer(250)` và GET(B) thuộc cùng inner; nếu C đến trước timer hoặc trong lúc GET(B), `switchMap` unsubscribe inner B. Trong HTTP GET, đây là chính sách latest-wins hợp lý. Với lệnh **lưu dữ liệu**, unsubscribe không chứng minh server chưa commit; cần request ID, idempotency và reconciliation.

### 13.4. Một hạn chế về `distinctUntilChanged`

Nếu user nhập `'a'`, chuyển `'ab'` rồi quay lại `'a'`, giá trị `'a'` không bằng `'ab'` liền trước nên vẫn được phát. Nếu user nhấn nút “Làm mới” khi query vẫn là `'a'`, `distinctUntilChanged` sẽ bỏ nếu stream chỉ thấy cùng `'a'`. Vì vậy command Retry/Refresh nên có **định danh khác** với editing events.

## 14. Đừng lẫn source của UI và state của server

Một sơ đồ state rõ ràng cho search:

```mermaid
flowchart LR
  A["User edits"] --> B["SearchFlow: normalize/cancel"]
  B --> C["HTTP source"]
  C --> D["SearchView result"]
  D --> E["toSignal(view$)"]
  E --> F["OnPush template"]
  G["User clicks Refresh"] --> H["New explicit command"]
  H --> B
```

`SearchFlow` ở phần 13 là một lựa chọn **local reactive state**. Nếu app đã dùng NgRx Store để nắm toàn bộ search state, không nên vừa để `SearchFlow` giữ view state, vừa tạo một bản khác trong Store cho cùng một panel mà không xác định owner. Chọn một trong hai kiến trúc:

- **Local state:** một Observable pipeline → một `toSignal` → template. Phù hợp khi state không cần chia sẻ hoặc action tracing toàn app.
- **NgRx Store:** action editor/submit → Effect/API → success/failure → reducer → selector/`selectSignal` → template. Phù hợp khi cần chia sẻ, audit thao tác client, debug/replay và nhiều features phụ thuộc kết quả.

Tối ưu **có thể** chuyển từ global Store về local khi ownership rõ, nhưng không tự động coi “ít actions hơn” là nhanh hơn: cần đo, và phải bảo toàn khả năng debug của hệ thống.

## 15. Angular Signals: `computed` memoization chỉ hiệu quả nếu dependency đúng

`computed` trong Angular có tính chất **lazy, memoized và theo dõi dependencies động**. Nó phù hợp cho derived state thuần, nhưng không phải máy gia tốc cho bất kỳ phép tính nào.

### 15.1. Anti-pattern: tính lọc/sắp xếp trong getter của template

```ts
get visibleProducts(): Product[] {
  return this.products.filter(p =>
    p.name.toLowerCase().includes(this.keyword)
  );
}
```

Nếu template đọc `visibleProducts` nhiều lần, getter có thể chạy lặp và trả **array reference mới**. Với danh sách lớn, chi phí filter và DOM diff có thể đáng kể.

### 15.2. Một `computed` cho derived list

```ts
import { computed, signal } from '@angular/core';

type Product = {
  readonly id: string;
  readonly name: string;
};

const products = signal<readonly Product[]>([]);
const keyword = signal('');

const visibleProducts = computed(() => {
  const q = keyword().trim().toLowerCase();

  if (!q) return products();

  return products().filter(product =>
    product.name.toLowerCase().includes(q)
  );
});
```

`computed` chỉ tính lại khi dependencies được đọc bị invalidated và có consumer cần giá trị. Nó không nên phát HTTP, dispatch NgRx action hay sửa `products` trong lúc tính.

**Lưu ý:** `products` và `keyword` được khai báo bên ngoài component chỉ nhằm minh họa cú pháp. Trong app, đặt chúng vào đúng state owner/injection scope; không chia sẻ state tình cờ qua module-level variables.

### 15.3. Memoization không giải quyết mọi thứ

- Nếu upstream phát **array reference mới** dù dữ liệu giống hệt, `computed` có thể bị invalidated.
- Nếu mỗi lần edit đều thật sự thay query, phép lọc vẫn cần chạy khi được đọc.
- Nếu danh sách 100.000 items lớn, ngay cả một phép lọc mỗi lượt có thể quá nặng.
- Nếu component render 100.000 DOM nodes, giảm filter time chưa giải quyết chi phí DOM.
- Nếu app dùng NgRx selector đã memoize derived list, thêm một `computed` lọc lại có thể là bước thừa.

Tối ưu theo thứ tự: **loại bỏ tính toán lặp không cần thiết**, sau đó mới cân nhắc indexing, pagination, virtual scrolling hoặc backend search.

### 15.4. Test computed không chạy lại khi unrelated state đổi

```ts
import { computed, signal } from '@angular/core';

it('computed chỉ tính lại khi dependency thật đổi', () => {
  const products = signal([
    { id: 'P01', name: 'Angular' }
  ]);
  const query = signal('');
  const unrelated = signal(0);

  let calculations = 0;
  const visible = computed(() => {
    calculations += 1;
    const q = query().toLowerCase();
    return products().filter(p =>
      p.name.toLowerCase().includes(q)
    );
  });

  expect(visible().length).toBe(1);
  expect(calculations).toBe(1);

  unrelated.set(1);
  expect(visible().length).toBe(1);
  expect(calculations).toBe(1);

  query.set('rx');
  expect(visible().length).toBe(0);
  expect(calculations).toBe(2);
});
```

Test này chứng minh **dependency/memoization semantics**, không phải “tính toán mất 1 ms” trên mọi thiết bị.

## 16. OnPush, `@for track` và chi phí render

Một cải tiến nhẹ là bảo đảm template có **identity ổn định**:

```html
<ul>
  @for (product of visibleProducts(); track product.id) {
    <li>
      <span>{{ product.name }}</span>
    </li>
  }
</ul>
```

Khi ID ổn định, Angular có thể tái sử dụng DOM phù hợp thay vì coi mỗi item là hoàn toàn mới. `track product.id` phải dùng **ID thật và duy nhất** trong collection; tracking theo array index sẽ sai khi reorder/delete làm identity thay đổi.

### 16.1. Component OnPush và Signals

```ts
import {
  ChangeDetectionStrategy, Component, computed,
  signal
} from '@angular/core';

@Component({
  selector: 'app-product-list',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input aria-label="Lọc sản phẩm"
           [value]="query()"
           (input)="onInput($event)" />

    <ul>
      @for (p of visible(); track p.id) {
        <li>{{ p.name }}</li>
      }
    </ul>
  `
})
export class ProductListComponent {
  readonly products = signal<readonly Product[]>([]);
  readonly query = signal('');

  readonly visible = computed(() => {
    const q = this.query().trim().toLowerCase();
    return this.products().filter(p =>
      p.name.toLowerCase().includes(q)
    );
  });

  onInput(event: Event): void {
    const target = event.target as HTMLInputElement | null;
    this.query.set(target?.value ?? '');
  }
}
```

Đây là demo **lọc local**, không gọi HTTP. Nơi có server search, có thể chọn một nguồn read model khác (ngữ nghĩa phân trang/filter phải rõ) thay vì vừa lọc client vừa gọi server không nhất quán.

### 16.2. OnPush không thể cứu template tính nặng

Một getter hoặc method trực tiếp trong template có thể bị gọi mỗi lần view được kiểm tra. `OnPush` giảm một số lượt check không cần thiết trong điều kiện phù hợp, nhưng **không làm phép tính O(n²) trở thành O(1)**. Khi đo thấy bottleneck thuộc một hàm sắp xếp lớn, hãy tối ưu thuật toán hoặc chuyển trọng trách sang server/query layer.

### 16.3. Giảm DOM nodes khác với giảm dữ liệu

Với danh sách hàng chục nghìn item, cân nhắc pagination hoặc virtual scrolling. Chỉ render phần đang thấy có thể giảm CPU/memory, nhưng:

- Keyboard navigation và accessibility phải được kiểm.
- Vị trí scroll, selection và focus không được mất khi dữ liệu cập nhật.
- Cần bảo đảm phần tử không hiển thị vẫn có mô hình lựa chọn/đếm đúng.
- NgRx entity state có thể vẫn giữ dữ liệu canonical, còn view chỉ render một subset.

Virtualization là **thay đổi hành vi render**, không phải một operator RxJS. Phải đo với dữ liệu đủ lớn và kiểm UX trước/sau.

## 17. NgRx selectors: đo recomputation, không chỉ đếm lần đọc

NgRx `createSelector` memoize projection khi các input selectors trả giá trị **bằng theo cơ chế memoization mặc định** (thường dựa trên reference equality). Một selector có thể được component đọc nhiều lần nhưng không tính lại hàm projector nếu input reference không đổi.

### 17.1. Derived view model thuần

```ts
// products.selectors.ts
import { createSelector } from '@ngrx/store';

interface Product {
  readonly id: string;
  readonly name: string;
  readonly category: string;
}

interface ProductsState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, Product>>;
  readonly selectedCategory: string | null;
  readonly loading: boolean;
}

interface RootState {
  readonly products: ProductsState;
}

const selectProductsState = (state: RootState) => state.products;
const selectIds = createSelector(
  selectProductsState, state => state.ids
);
const selectEntities = createSelector(
  selectProductsState, state => state.entities
);
const selectCategory = createSelector(
  selectProductsState, state => state.selectedCategory
);

export const selectVisibleProducts = createSelector(
  selectIds,
  selectEntities,
  selectCategory,
  (ids, entities, category): Product[] =>
    ids
      .map(id => entities[id])
      .filter((item): item is Product => item !== undefined)
      .filter(item => !category || item.category === category)
);
```

Đây là ví dụ **minh họa selector theo normalized state**, không phải khai báo cho một ứng dụng đã có `createEntityAdapter`. Nếu dự án đã dùng NgRx Entity, hãy dùng adapter selectors để tránh lặp logic chuẩn hóa.

### 17.2. Anti-pattern: clone toàn feature state ở mọi action

```ts
// Sai về hiệu năng nếu action không liên quan tới products:
on(unrelatedAction, state => ({
  ...state,
  products: {
    ...state.products,
    ids: [...state.products.ids],
    entities: { ...state.products.entities }
  }
}))
```

Nếu không có gì liên quan đến products thay đổi, việc clone `ids/entities` khiến selector input references mới; projector tốn thêm CPU và có thể khiến downstream Signals/render chạy lại.

**Nguyên tắc:** reducer chỉ tạo reference mới cho **nhánh có thay đổi thực**, và trả state hiện hành nếu một action không làm gì. Đừng tạo wrapper mới chỉ để “đảm bảo OnPush nhận change”.

### 17.3. Test đúng bản chất memoization

```ts
import { createSelector } from '@ngrx/store';

it('projector không chạy lại khi input reference giữ nguyên', () => {
  const first = [{ id: 'P01', name: 'A' }];
  let calculations = 0;

  const selectItems = (s: {
    items: readonly { id: string; name: string }[];
  }) =>
    s.items;

  const selectNames = createSelector(
    selectItems,
    items => {
      calculations += 1;
      return items.map(item => item.name);
    }
  );

  const s1 = { items: first };
  expect(selectNames(s1)).toEqual(['A']);
  expect(calculations).toBe(1);

  // Wrapper state khác nhưng cùng input reference.
  const s2 = { items: first };
  expect(selectNames(s2)).toEqual(['A']);
  expect(calculations).toBe(1);

  // New array reference -> projector có thể chạy lại.
  const s3 = { items: [...first] };
  expect(selectNames(s3)).toEqual(['A']);
  expect(calculations).toBe(2);
});
```

Test này kiểm **semantics của cache selector**, không đưa ra kết luận rằng UI render bao nhiêu lần hoặc chi phí 1 lần projector là bao nhiêu milliseconds.

### 17.4. Không tạo selector factory trong getter template

```ts
// Tránh:
get visible() {
  return this.store.selectSignal(
    createSelector(selectItems, items => items.filter(...))
  );
}
```

Mỗi lượt đọc getter có thể tạo selector mới và cache memoization mới, làm mất lợi ích và khó kiểm lifecycle. Tạo selector cố định ở module/feature owner hoặc cache selector factory theo tham số cần thiết; với filter riêng của component, cân nhắc `computed` local.

### 17.5. Chỉ normalize state khi nó giải quyết công việc

NgRx Entity `ids/entities` hữu ích khi cập nhật một entity trong collection lớn, chia sẻ giữa features và cần lookup ổn định. Với một mảng 5 dòng không chỉnh từng entity, chuyển sang entity adapter chỉ để “nhanh hơn” có thể thêm mapping và complexity không đáng có. Đo số items, frequency update và selector cost trước khi đổi mô hình state.

## 18. Một luồng read model, một data owner

Một vấn đề hiệu năng thường bắt nguồn từ **hai nguồn state tương đương**:

```text
HTTP response
   ├── Component writable signal()
   ├── Service BehaviorSubject
   └── NgRx Store
         |
       Selector
```

Mỗi nơi có thể giữ mảng khác nhau; khi một nơi cập nhật, các nơi khác còn cũ. Để “đồng bộ”, code thêm `effect`/`subscribe` chuyển đổi qua lại, tạo vòng cập nhật và khiến trace khó đọc.

### 18.1. Ba kiến trúc hợp lý — chọn một ownership chính

**Phương án A — Local Signals:** component/service local nắm state nguồn, `computed` tạo derived state. Phù hợp form/filter UI hẹp và dữ liệu đồng bộ.

**Phương án B — RxJS async stream + one `toSignal`:** Observable quản lý HTTP/cancellation; `toSignal` cung cấp read model cho template; có thể `computed` dẫn xuất từ Signal đó. Phù hợp màn hình có async source nhưng không cần global action log.

**Phương án C — NgRx Store:** reducer nắm state, Effects làm I/O, selectors/`selectSignal` để đọc. Phù hợp shared state, traceability và nhiều UI consumers.

Không tự động chấm phương án C là chậm hơn A vì có actions: lợi ích debug, một nguồn sự thật và khả năng test có thể lớn hơn chút overhead. Điều quan trọng là **có ranh giới và phép đo**.

### 18.2. Không subscribe Observable trong `computed`

```ts
// Sai: mỗi lần computed chạy có thể mở một subscription.
const products = computed(() => {
  api.search(query()).subscribe(...);
  return placeholder;
});
```

`computed` phải thuần, chỉ đọc Signals và tính derived value. Với query thay đổi, dùng một đường async như `toObservable(query).pipe(switchMap(...))` hoặc NgRx Effect, rồi đưa kết quả về state. Quản lý cleanup/owner và error ở **đường async**.

### 18.3. Không copy NgRx selector vào writable signal nếu chỉ cần đọc

```ts
// Với NgRx Store đã có selector:
readonly products = this.store.selectSignal(selectProducts);
```

Dùng `selectSignal` trực tiếp thay vì thêm một `signal([])` khác rồi subscribe Store để copy vào. Nếu component thật sự cần **draft chỉnh sửa tạm**, đặt tên/owner rõ như `draftProducts` và có action commit riêng, không coi hai bản là một source of truth.

## 19. Memory và subscription lifecycle: tiết kiệm nhưng không leak

Hiệu năng không chỉ là “một thao tác nhanh”, mà còn là app còn chạy ổn sau nhiều lần mở/đóng view.

### 19.1. Các dấu hiệu leak cần phân biệt

- `interval` hoặc WebSocket tiếp tục hoạt động khi view đã rời.
- `shareReplay({bufferSize:1,refCount:false})` giữ source dài hạn dù không còn consumer (tùy source/cấu hình).
- Map cache singleton không giới hạn key hoặc giữ payload lớn.
- Manual `subscribe()` không có unsubscribe, `takeUntilDestroyed` hoặc owner teardown.
- DOM event listener custom không được dọn.
- Route-level injector sống lâu hơn giả định, nên Signal/service chưa destroy.
- `ReplaySubject` buffer lớn giữ những object không cần thiết.

Không kết luận mọi memory tăng là leak: JIT, browser cache, backend responses và GC timing cũng ảnh hưởng. Để kiểm, lặp lại lifecycle với cùng workload, bỏ tham chiếu cũ, đo khi runtime ổn định và so sánh active resources.

### 19.2. Component-owned stream với `toSignal`

```ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ProductsApi, Product } from './products-api';

@Component({
  selector: 'app-product-summary',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <ul>
      @for (p of products(); track p.id) {
        <li>{{ p.name }}</li>
      }
    </ul>
  `
})
export class ProductSummaryComponent {
  private readonly api = inject(ProductsApi);

  readonly products = toSignal(
    this.api.search('angular'),
    { initialValue: [] as readonly Product[] }
  );
}
```

Ở đây nguồn trả **mảng Product**, nên tên Signal là `products`, template duyệt từng phần tử và track bằng ID. Dùng nhầm `product()` rồi truy cập `p.name` trên cả một mảng là lỗi kiểu dữ liệu, không phải bài toán performance. Trong app có loading/error riêng, thay fallback `[]` bằng state union để không nhầm “chưa nhận response” với “server trả danh sách rỗng”.

### 19.3. Ownership khi `toSignal` được tạo ở root service

`toSignal` tự subscribe ngay khi tạo. Nếu root service giữ Signal, nó có thể còn tới khi app đóng, khác với component-scoped Signal được cleanup khi destroy. `shareReplay` cũng cần owner phù hợp. Nếu request chỉ có ý nghĩa khi view active, tạo trong component/route owner hoặc điều khiển activation rõ ràng.

### 19.4. Test teardown qua component owner thực

```ts
import { Component, InjectionToken, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';

const SOURCE = new InjectionToken<Observable<number>>('SOURCE');

@Component({
  selector: 'app-teardown-probe',
  standalone: true,
  template: '{{ value() }}'
})
class TeardownProbe {
  private readonly source$ = inject(SOURCE);
  readonly value = toSignal(this.source$, { initialValue: 0 });
}

it('destroy owner hủy đúng upstream subscription', () => {
  let active = 0;

  const observed$ = new Observable<number>(() => {
    active += 1;
    return () => {
      active -= 1;
    };
  });

  TestBed.configureTestingModule({
    imports: [TeardownProbe],
    providers: [{ provide: SOURCE, useValue: observed$ }]
  });

  const fixture = TestBed.createComponent(TeardownProbe);
  expect(active).toBe(1); // toSignal subscribe ngay.

  fixture.destroy();
  expect(active).toBe(0); // unsubscribe vì component destroy.
});
```

Test này giữ upstream **chưa complete** cho tới khi destroy; do đó `active` về 0 là bằng chứng teardown thuộc component owner. Không tự gọi `complete()` trước destroy, vì source complete cũng dọn subscription và che mục tiêu kiểm thử. Với owner root/route, cần test chính injector đó thay vì suy diễn từ một component child.

## 20. Testing “tối ưu” bằng invariants, không bằng sleep

Performance benchmark và correctness tests có hai nhiệm vụ khác nhau:

- **Correctness regression:** cùng input, đúng số request, đúng state, đúng cancellation, đúng error/cleanup. Nên chạy ổn định trên CI.
- **Performance benchmark:** thời gian/allocations/render trong môi trường có thể so sánh. Chạy nhiều samples, báo phân phối, tránh kết luận chỉ từ một lượt.

### 20.1. Không viết unit test kiểu `elapsedMs < 10` để đo CPU

```ts
const start = performance.now();
runSearch();
expect(performance.now() - start).toBeLessThan(10);
```

Test này phụ thuộc tải CPU, JIT, GC và thiết bị CI; nó có thể fail ngẫu nhiên hoặc pass nhưng không đo đúng đường người dùng. Dùng nó chỉ trong harness kiểm soát và đừng áp như functional unit assertion mặc định.

### 20.2. Chứng minh tránh API calls dư bằng fake API

```ts
// search-flow.spec.ts
import { fakeAsync, tick } from '@angular/core/testing';
import { Subject, finalize } from 'rxjs';
import { SearchFlow, SearchView } from './search-flow';
import { ProductsApi, Product } from './products-api';

it('B đến trong cửa sổ chờ, chỉ gọi API cho B', fakeAsync(() => {
  const replyB = new Subject<readonly Product[]>();

  const api = jasmine.createSpyObj<ProductsApi>(
    'ProductsApi', ['search']
  );
  api.search.and.returnValue(replyB.asObservable());

  const flow = new SearchFlow(api);
  const states: SearchView[] = [];
  const sub = flow.view$.subscribe(s => states.push(s));

  flow.edit('A');
  expect(states.at(-1)).toEqual({
    phase: 'loading', query: 'A'
  });

  tick(100);
  flow.edit('B');
  expect(states.at(-1)).toEqual({
    phase: 'loading', query: 'B'
  });

  tick(249);
  expect(api.search).not.toHaveBeenCalled();

  tick(1);
  expect(api.search).toHaveBeenCalledOnceWith('B');

  replyB.next([{ id: 'P02', name: 'B item', category: 'X' }]);
  replyB.complete();

  expect(states.at(-1)).toEqual({
    phase: 'ready', query: 'B',
    items: [{ id: 'P02', name: 'B item', category: 'X' }]
  });

  sub.unsubscribe();
}));
```

Ở đây `tick` chỉ điều khiển `timer(250)` của RxJS trong Angular test zone tương ứng, không cần network thật. Vì `A` bị hủy trước khi timer hết, API chưa được gọi cho A. Test không thể suy từ đây rằng backend nhanh hơn; nó chứng minh **không phát GET A thừa** theo chính sách.

### 20.3. Test A đã gửi HTTP rồi B đến

```ts
it('A đã pending thì B unsubscribe A ngay', fakeAsync(() => {
  const replyA = new Subject<readonly Product[]>();
  const replyB = new Subject<readonly Product[]>();
  let cancelsA = 0;

  const api = jasmine.createSpyObj<ProductsApi>(
    'ProductsApi', ['search']
  );
  api.search.and.callFake(query =>
    query === 'A'
      ? replyA.pipe(finalize(() => { cancelsA += 1; }))
      : replyB.asObservable()
  );

  const flow = new SearchFlow(api);
  const states: SearchView[] = [];
  const sub = flow.view$.subscribe(s => states.push(s));

  flow.edit('A');
  tick(250);
  expect(api.search).toHaveBeenCalledOnceWith('A');
  expect(cancelsA).toBe(0);

  flow.edit('B');
  expect(cancelsA).toBe(1); // Hủy ngay, chưa chờ debounce B.
  expect(states.at(-1)).toEqual({
    phase: 'loading', query: 'B'
  });

  // Một emission A sau khi unsubscribe không được update output.
  replyA.next([{ id: 'OLD', name: 'A', category: 'X' }]);
  expect(states.at(-1)).toEqual({
    phase: 'loading', query: 'B'
  });

  tick(250);
  expect(api.search).toHaveBeenCalledWith('B');

  replyB.next([{ id: 'NEW', name: 'B', category: 'X' }]);
  replyB.complete();
  expect(states.at(-1)?.phase).toBe('ready');

  sub.unsubscribe();
}));
```

Chính test này phân biệt:

- `debounceTime` trước `switchMap`: A có thể còn pending trong 250 ms sau khi B gõ.
- `switchMap` ngay + delay bên trong: A bị cancel ngay, rồi B mới đợi.

Hai pipeline **không tương đương** về cancellation. Chọn theo UX policy đã định và đo xem sự khác biệt có đáng giá.

### 20.4. Test source vẫn hoạt động sau error

```ts
it('HTTP error không giết stream chỉnh query tiếp theo',
   fakeAsync(() => {
  const a = new Subject<readonly Product[]>();
  const b = new Subject<readonly Product[]>();

  const api = jasmine.createSpyObj<ProductsApi>(
    'ProductsApi', ['search']
  );
  api.search.and.callFake(query =>
    query === 'A' ? a : b
  );

  const flow = new SearchFlow(api);
  const states: SearchView[] = [];
  const sub = flow.view$.subscribe(s => states.push(s));

  flow.edit('A');
  tick(250);
  a.error(new Error('503'));

  expect(states.at(-1)).toEqual({
    phase: 'error',
    query: 'A',
    message: 'Không thể tải kết quả.'
  });

  flow.edit('B');
  tick(250);
  b.next([{ id: 'B', name: 'B', category: 'Y' }]);
  b.complete();

  expect(states.at(-1)?.phase).toBe('ready');
  sub.unsubscribe();
}));
```

Nếu `catchError` đặt bên ngoài toàn bộ `edits.pipe(switchMap(...))` và trả một fallback hoàn tất, stream có thể dừng sau lỗi A. Test hai lượt phát hiện regression ấy.

### 20.5. Ghi rõ nguồn thời gian của test

Test trên dùng `fakeAsync/tick` để điều khiển RxJS timer trong một pipeline thuần. Nếu cần kiểm marble timing phức tạp, `TestScheduler.run` là lựa chọn khác. **Không trộn hai clock** trong cùng một test khi không có lý do và hiểu rõ cơ chế scheduler.

## 21. Component HTTP integration: test số GET, cancellation và view state

Một component dùng `SearchFlow` và `toSignal` có thể được kiểm bằng HTTP testing backend thật của Angular:

```ts
// search-page.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ProductsApi } from './products-api';
import { SearchFlow } from './search-flow';

@Component({
  selector: 'app-search-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input aria-label="Tìm sản phẩm"
           (input)="edit($event)" />

    @if (view(); as vm) {
      @switch (vm.phase) {
        @case ('idle') { <p>Nhập từ khóa</p> }
        @case ('loading') { <p role="status">Đang tìm...</p> }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
        @case ('ready') {
          <ul>
            @for (p of vm.items; track p.id) {
              <li>{{ p.name }}</li>
            }
          </ul>
        }
      }
    }
  `
})
export class SearchPageComponent {
  private readonly api = inject(ProductsApi);
  private readonly flow = new SearchFlow(this.api);

  readonly view = toSignal(this.flow.view$, {
    initialValue: { phase: 'idle' as const }
  });

  edit(event: Event): void {
    const target = event.target as HTMLInputElement | null;
    this.flow.edit(target?.value ?? '');
  }
}
```

Nếu state đầy đủ có yêu cầu Retry/Refresh, bổ sung command riêng thay vì dùng `distinctUntilChanged` của edit stream để xử lý cả hai loại input.

### 21.1. HTTP test bắt vấn đề không nằm trong pure fake API

```ts
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';

it('A bị hủy khi B đến, chỉ B được render', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [SearchPageComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(SearchPageComponent);
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();
  const input = fixture.nativeElement.querySelector(
    'input'
  ) as HTMLInputElement;

  input.value = 'A';
  input.dispatchEvent(new Event('input'));
  tick(250);

  const reqA = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'A'
  );
  expect(reqA.request.method).toBe('GET');

  input.value = 'B';
  input.dispatchEvent(new Event('input'));
  expect(reqA.cancelled).toBeTrue();

  tick(250);
  const reqB = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'B'
  );

  reqB.flush([
    { id: 'P02', name: 'Current B', category: 'Y' }
  ]);

  fixture.detectChanges();
  expect(fixture.nativeElement.textContent)
    .toContain('Current B');
  expect(fixture.nativeElement.textContent)
    .not.toContain('Old A');

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
}));
```

**Ý nghĩa giới hạn:** test này chứng minh event input tới `SearchFlow`, RxJS timer chạy theo policy, HttpClient có đúng query, A bị cancel và DOM hiển thị B. Nó **không** đo p95 production và không kiểm backend thật. Ở runtime Angular có scheduling bất đồng bộ khi render Signals, dùng `fixture.whenStable()` trong test async phù hợp nếu môi trường đó yêu cầu, thay vì thêm sleep thật.

### 21.2. Kiểm lifecycle khi rời view

Một test riêng: tạo component, nhập A, `tick(250)` để GET A pending; `fixture.destroy()`; assert `reqA.cancelled===true`. Điều này dựa trên `toSignal` được tạo **trong component owner**; nếu `SearchFlow` và `toSignal` đặt ở root service, destroy component chưa chắc hủy subscription.

### 21.3. Khi dùng NgRx Store thay SearchFlow

Với NgRx, integration test tương ứng sẽ dùng:

```ts
providers: [
  provideStore(),
  provideState(productsFeature),
  provideEffects(ProductsEffects),
  provideHttpClient(),
  provideHttpClientTesting()
]
```

Dispatch action qua `Store` thật, assert loading trước `flush`, success/error sau `flush`, các selectors/`store.selectSignal` và A→B cancellation. Không dùng `MockStore` nếu mục đích là kiểm reducer/Effects thật. Những nguyên tắc hiệu năng **vẫn như nhau**: đo số requests, giữ data owner rõ, tránh stale outcome và đảm bảo Effect không chết sau lỗi.

## 22. Đo DOM/render đúng cách và kiểm chất lượng UX

Khi Network và RxJS đã tối ưu, kết quả vẫn có thể chậm vì DOM lớn. Hãy khảo sát:

1. **Số rows thực sự được render** so với số rows dữ liệu.
2. **Số lần derived list recompute** cho một tương tác.
3. **Time on main thread** do script, layout và paint.
4. **Khả năng thao tác trong khi render**: input có bị giật/đơ không?
5. **A11y và focus** khi pagination/virtualization/reorder.

### 22.1. Đừng dùng `console.time` trong template để đánh giá ổn định

`console.time` là công cụ quan sát nhanh, nhưng log trong template hoặc mỗi lượt change detection có thể thay đổi timing và tạo nhiễu. Đo bằng browser profiler trên **build tương đương production** và tập dữ liệu đủ lớn. Với derived function thuần, có thể benchmark riêng bằng harness có warm-up và nhiều samples.

### 22.2. Một benchmark function thuần (mang tính minh họa)

```ts
export function filterProducts(
  items: readonly Product[],
  keyword: string
): Product[] {
  const q = keyword.trim().toLowerCase();
  return items.filter(p =>
    p.name.toLowerCase().includes(q)
  );
}
```

Trong benchmark harness độc lập:

```ts
const started = performance.now();
const visible = filterProducts(items, 'angular');
const elapsedMs = performance.now() - started;

// Lưu số mẫu, dataset size, runtime và phân phối; không
// kết luận từ đúng một lượt hoặc từ console.log duy nhất.
```

`filterProducts` là O(n) theo số items và chi phí so chuỗi. Nếu n rất lớn, giảm số lần tính bằng `computed` giúp bớt lặp, nhưng không đổi độ phức tạp của **một lần lọc**. Nếu cần cải thiện n thật sự, xem pagination, indexes, search backend hoặc dữ liệu đã chuẩn hóa.

### 22.3. Paint không xảy ra ngay lập tức khi `store.dispatch`

`store.selectSignal(...)()` có thể phản ánh state mới đồng bộ, nhưng DOM update/paint chịu Angular scheduling và browser rendering. Đừng lấy thời gian tới reducer commit làm **input-to-visible-result** nếu user vẫn phải chờ layout/paint. Dùng browser Performance timeline, user timing marks và/hoặc test framework có cơ chế biết view ổn định.

## 23. Case study: tối ưu ba điểm, không viết lại kiến trúc

Giả sử một trang search ban đầu gặp ba vấn đề:

- Click/gõ một query tạo **hai GET** vì hai thành phần subscribe độc lập vào cold HTTP Observable.
- Kết quả A đôi lúc xuất hiện sau khi user đã nhập B vì request A chưa bị hủy trong cửa sổ debounce.
- DOM mất nhiều thời gian vì mỗi change-detection pass lại tính filter và render một list lớn.

**Baseline giả lập** (số liệu chỉ minh họa phương pháp):

| Chỉ số | Trước (giả lập) |
|---|---:|
| GET/query | 2,0 |
| Input-to-valid-result p50 | 730 ms |
| Input-to-valid-result p95 | 1.900 ms |
| Derived list projector/run | 16 lần |
| Số rows DOM | 3.000 |
| Sai query hiển thị / 1.000 thao tác | 4 |

### 23.1. Thay đổi số 1: một request owner

Không tạo hai `api.search(query)` riêng cho count/list. Đưa response vào một owner và derive count từ kết quả. Test đúng **một GET/query**, đọc danh sách và số lượng từ cùng state.

### 23.2. Thay đổi số 2: latest query hủy ngay

Dùng `switchMap` nhận query mới ngay, delay request trong inner nếu UX cần chờ gõ. Test A đang pending rồi B đến: `reqA.cancelled===true` **trước khi debounce B kết thúc**, Store/Signal không nhận response A cũ.

### 23.3. Thay đổi số 3: derived list và DOM identity ổn định

Đưa filter vào `computed` hoặc NgRx selector được memoize, dùng `@for (...; track item.id)`. Nếu browser profiler cho thấy 3.000 DOM nodes là bottleneck, cân nhắc phân trang/virtualize và kiểm focus/selection.

### 23.4. Đo lại, đánh giá cả đúng/sai

| Chỉ số | Trước | Sau (giả lập) | Kết luận tạm thời |
|---|---:|---:|---|
| GET/query | 2,0 | 1,0 | Giảm network duplication |
| p50 | 730 ms | 460 ms | Có ích ở cohort đã đo |
| p95 | 1.900 ms | 1.450 ms | Đuôi vẫn có thể do backend |
| Projector/run | 16 | 3 | Ít recomputation |
| Rows DOM | 3.000 | 300 | Giảm render workload |
| Sai query / 1.000 | 4 | 0 | Cancellation policy đúng hơn |

**Không lấy các con số giả lập để tuyên bố hiệu năng của Angular.** Cần đo trên app, thiết bị và dữ liệu thật, kèm thông tin cohort, sample và confidence. Nếu p95 vẫn cao, xem Network/backend thay vì tiếp tục thêm Signals/caching một cách mù quáng.

### 23.5. Bảo toàn khả năng giải thích

Sau tối ưu, sơ đồ vẫn đọc được:

```text
User edit(query)
 -> switchMap cancel prior query immediately
 -> local status loading(query)
 -> timer(250)
 -> HTTP GET(query) [single owner]
 -> ready(query, items) / error(query)
 -> Signal or NgRx selector
 -> computed / @for track id
 -> DOM
```

Không xuất hiện một Map cache vô hạn, nhiều writable copies của results, hoặc một `effect` ghi ngược vào Store chỉ để cập nhật view. Đây là tiêu chí **“tối ưu mà vẫn giữ luồng dễ hiểu”**.

## 24. Những tối ưu “trông nhanh” nhưng làm sai luồng

| Biểu hiện | Vì sao dễ bị hiểu nhầm | Phép đo/test cần thêm | Cách sửa ít phức tạp |
|---|---|---|---|
| Giảm HTTP bằng cache toàn app | GET ít nhưng trả dữ liệu phiên/tenant cũ | Test đổi tenant/query/mutation | Scope/invalidation đúng, hoặc bỏ cache |
| `shareReplay(1)` ở mọi service method | Mỗi call tạo shared Observable mới, vẫn duplicate GET | `HttpTestingController.match`, đếm requests | Tạo một owner/instance hoặc cache theo key |
| `shareReplay` giữ polling mãi | View rời nhưng upstream còn active | `finalize`/subscription logs sau destroy | `refCount` và owner thích hợp |
| `distinctUntilChanged` trên Save/Retry | Bỏ command hợp lệ cùng payload | Test retry cùng query/ID | Phân biệt edit event và operation intent |
| `filter(Boolean)` trước `switchMap` | Input rỗng không hủy request trước | Test clear trong lúc GET pending | Nhánh idle **bên trong** `switchMap` |
| `debounceTime` trước `switchMap` | A chưa bị hủy cho đến khi B qua debounce | Test A cancelled ngay khi input B đến | Chuyển delay vào inner nếu UX cần |
| `switchMap` cho lệnh ghi bắt buộc thực thi | Client hủy quan sát nhưng server có thể commit | Contract idempotency + reconcile | Chọn concurrency theo nghiệp vụ |
| `mergeMap` cho một search slot | B trả trước A, A ghi đè B | Test A/B đảo thứ tự | `switchMap` hoặc reducer request ID guard |
| `catchError(() => EMPTY)` | Không crash nhưng UI kẹt loading | Test 503 → error state | Map lỗi thành state, catch inner |
| Clone state ở mọi action | NgRx selector/computed recompute dư | Projector counts, profiler | Preserve references cho nhánh không đổi |
| Mutate array rồi `detectChanges()` | Che lỗi identity, memoization sai | Assert immutable snapshots | Immutable update đúng field |
| Dùng `computed` cho API side effect | Dễ tạo subscription lặp, mất owner | Spy số subscriptions | Side effect ở Observable/Effect, computed thuần |
| Tách cả read model vào nhiều writable Signals | Mất single source of truth | So actions/state sau 2 consumers | Derived `computed`/`selectSignal` |
| Chỉ bật OnPush là đủ | Logic O(n²) vẫn nặng | CPU profile theo function | Đổi thuật toán/data size |
| Track theo array index khi reorder | DOM identity sai, focus/selection có thể lệch | Reorder/delete DOM test | `track product.id` ổn định |
| Virtualize mà không kiểm accessibility | Nhanh hơn nhưng tab/focus sai | Keyboard/accessibility tests | Thiết kế focus/selection đúng |
| Dùng một lần `performance.now()` làm KPI | JIT, GC, network gây nhiễu | Nhiều mẫu, p50/p95 | Benchmark có kiểm soát |
| Chỉ nhìn Network waterfall | Không biết reducer/render tốn bao nhiêu | Performance/Angular profiler | Tách network/state/DOM |
| Đếm `console.log` getter | Số lần đọc không phải recomputation cost | Projector counters/profiler | Đo đúng boundary |
| Dùng HTTP mock `of(...)` cho test loading | Source sync làm mất pending window | Subject/HttpTestingController | Giữ request pending có kiểm soát |
| Test chỉ happy path | Race A→B, cancel, error, retry chưa được chứng minh | Regression test theo state machine | Thêm test theo invariants |
| Dùng hủy HTTP làm bằng chứng rollback server | Chỉ chứng minh client unsubscribe | Backend integration contract | Operation ID/version/reconcile |
| Log query/payload để phân tích | Dữ liệu nhạy cảm bị lộ | Kiểm privacy/logging policy | Correlation ID + metadata tối thiểu |
| Gộp mười tối ưu cùng lúc | Không biết thay đổi nào có ích | A/B experiment cô lập | Một thay đổi, đo lại, giữ/rollback |

### 24.1. Trường hợp nào **không cần tối ưu**?

Không bắt buộc phải thay code nếu:

- Baseline thực nằm trong budget UX, workload hợp lý và không có rủi ro tài nguyên dài hạn.
- Số lần projector chạy có vẻ nhiều nhưng tổng CPU cost rất nhỏ.
- Network thật là nút thắt và phương án cache có thể làm dữ liệu nhạy cảm bị stale.
- Một phương án nhanh hơn chút nhưng làm cancellation/error/ownership khó giải thích.
- Dữ liệu không đủ ổn định để kết luận rằng khác biệt là do code.

**Không tối ưu** sau khi đo là một quyết định kỹ thuật hợp lệ nếu bạn ghi rõ bằng chứng và ngưỡng phải quay lại kiểm.

## 25. Bài tập thực hành

Các bài tập đều là **tình huống độc lập**. Không cộng dồn dữ liệu giữa các bài, không coi những con số giả định là đo hiệu năng Angular thực tế.

### Bài A — Đọc phép đo và chọn bottleneck

Một nhóm đo **40 lượt tìm kiếm cùng cohort** trước và sau khi sửa hai subscriptions trùng của một HTTP cold Observable:

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Số GET toàn bộ 40 lượt | 120 | 40 |
| Input-to-result p50 | 580 ms | 520 ms |
| Input-to-result p95 | 1.900 ms | 1.750 ms |
| Render duration p95 | 800 ms | 795 ms |
| Tỷ lệ stale result | 0/40 | 0/40 |

Yêu cầu:

1. Tính phần trăm giảm GET.
2. Tính mức cải thiện tuyệt đối của p50 và p95; giải thích có nên tuyên bố “trang nhanh gấp ba” không.
3. Nếu profiling cho thấy render p95 vẫn xấp xỉ 800 ms, thử giả thuyết tiếp theo nào?
4. Hãy nêu hai kiểm thử correctness cần giữ sau khi thay subscriptions bằng một owner/shared stream.
5. Cần ghi thêm điều kiện đo nào trước khi đưa kết quả cho nhóm sản phẩm?

<details>
<summary>Đáp án bài A</summary>

1. GET giảm từ 120 xuống 40, tức **80 GET**. Tỷ lệ giảm là `(120 - 40) / 120 = 66,7%`. Số GET/lượt giảm trung bình từ 3 xuống 1.
2. p50 giảm **60 ms** (`580 → 520`), p95 giảm **150 ms** (`1.900 → 1.750`). Không được nói trang **“nhanh gấp ba”**: ba là tỷ lệ giảm số GET/lượt, **không phải tỷ lệ tăng tốc input-to-result**. p95 chỉ cải thiện xấp xỉ **7,9%** (`150/1.900`).
3. Render p95 gần như không đổi: thử đo **số DOM nodes**, số lần derived list projector chạy, expensive template functions, layout/paint và dữ liệu quá lớn. Nếu chi phí thuộc tạo hàng nghìn rows, thử `track id`, pagination hoặc virtual scrolling trong một thí nghiệm riêng.
4. Hai kiểm thử tiêu biểu: **một search tạo một GET** và **A đang pending bị hủy/không ghi đè B khi user đổi query**. Nếu thêm cache, kiểm late subscriber, invalidation và user/tenant scope.
5. Ghi browser/build, device, network throttle, server/data payload, cold/warm cache, query complexity, số samples, benchmark procedure, số lần warm-up và error/cancel rate. Không coi 40 lượt của một máy là kết luận đại diện toàn bộ người dùng.

Một bảng kết luận phù hợp:

```text
Hypothesis:
  Duplicate cold subscriptions làm thừa network work.

Result:
  GET giảm 66,7% trong cohort đo.
  p50 giảm 60ms, p95 giảm 150ms.
  Render p95 gần như không đổi.

Decision:
  Giữ thay đổi vì giảm tài nguyên và không đổi semantics.
  Tiếp tục profiling render; chưa tuyên bố UX nhanh gấp 3.
```

</details>

### Bài B — Debounce và cancel có đúng thời điểm?

Có luồng input A→B:

```text
t=0 ms: user nhập "A"
t=300 ms: GET A bắt đầu, đang pending
t=340 ms: user nhập "B"
t=590 ms: B hết debounce và bắt đầu GET B
t=400 ms: GET A có thể trả nếu chưa bị hủy
```

Đoạn code hiện hành:

```ts
query$.pipe(
  debounceTime(250),
  switchMap(query => api.search(query))
);
```

Yêu cầu:

1. Sau khi B xuất hiện ở `t=340 ms`, request A có bị hủy **ngay lúc đó** không?
2. Vì sao A có thể trả ở `t=400 ms` và dẫn tới kết quả sai query?
3. Viết pipeline đổi sang **latest-wins cancel ngay, delay GET mới 250 ms** có trạng thái idle/loading/ready/error.
4. Nêu ba assertions để test đúng policy bằng source có thể điều khiển.
5. Vì sao không đặt `filter(Boolean)` trước `switchMap` nếu empty input có nghĩa phải hủy A?

<details>
<summary>Đáp án bài B</summary>

1. Không. Với pipeline cũ, `switchMap` chưa nhận B cho tới `t=590 ms`; A vẫn còn subscription trong khoảng `340–590 ms`.
2. Nếu A trả ở `t=400 ms`, output của `switchMap` có thể phát kết quả A ngay cả khi input hiện tại đã là B. Đây là một vấn đề **stale data**/cancellation policy, dù số GET không tăng.
3. Một biến thể có state rõ ràng:

```ts
import {
  catchError, concat, map, of,
  startWith, switchMap, timer
} from 'rxjs';

type View =
  | { phase: 'idle' }
  | { phase: 'loading'; query: string }
  | { phase: 'ready'; query: string; items: readonly Product[] }
  | { phase: 'error'; query: string; message: string };

const view$ = query$.pipe(
  map(query => query.trim()),
  switchMap(query => {
    if (!query) return of<View>({ phase: 'idle' });

    return concat(
      of<View>({ phase: 'loading', query }),
      timer(250).pipe(
        switchMap(() => api.search(query)),
        map((items): View => ({
          phase: 'ready', query, items
        })),
        catchError(() => of<View>({
          phase: 'error',
          query,
          message: 'Không thể tải.'
        }))
      )
    );
  }),
  startWith({ phase: 'idle' } as View)
);
```

4. Test assertions: `(a)` A bị unsubscribe **ngay lúc input B đến**, `(b)` API B chưa được gọi trước 250 ms và gọi **một lần** khi hết thời gian, `(c)` response A lỗi thời không làm thay đổi `view` đang loading/ready B. Bổ sung test B lỗi rồi query C vẫn hoạt động.
5. Nếu `filter(Boolean)` bỏ empty input **trước** switchMap, inner A không bị thay thế/hủy. Với nhánh `if(!query) return of({phase:'idle'})` **bên trong** `switchMap`, input rỗng vẫn kích hoạt unsubscribe A và update UI.

**Ghi chú:** pipeline này xử lý các **edits**, không mặc nhiên xử lý explicit Retry cùng query; nếu cần Retry, dùng command riêng hoặc bỏ dedup trên command stream.

</details>

### Bài C — Cache giảm GET nhưng sai tenant

Một service singleton có:

```ts
private cache = new Map<
  string, Observable<readonly Product[]>
>();

search(query: string): Observable<readonly Product[]> {
  const key = query.trim().toLowerCase();

  let cached = this.cache.get(key);
  if (!cached) {
    cached = this.api.search(query).pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );
    this.cache.set(key, cached);
  }

  return cached;
}
```

Tenant A tìm `"angular"` rồi logout. Tenant B login và cũng tìm `"angular"`, nhận ngay dữ liệu từ cache A.

Yêu cầu:

1. Giải thích vì sao p50 thấp hơn **không phải cải thiện đúng**.
2. Cache key cần chứa gì và khi nào phải clear?
3. Có cần version/TTL/invalidation sau mutation không?
4. Vì sao `refCount:true` không tự sửa lỗi stale cache sau source complete?
5. Viết hai test ngăn regression quan trọng.

<details>
<summary>Đáp án bài C</summary>

1. Cached response thuộc **tenant A** có thể bị dùng trong phiên B, vi phạm data ownership và authorization boundary. Dù trả gần như tức thời, kết quả **sai** nên không thể tính là cải thiện performance hợp lệ.
2. Key phải biểu diễn **phạm vi dữ liệu** (tenant/user/session khi cần, query chuẩn hóa, filter/page/sort/locale tùy API). Khi logout/đổi tenant, clear hoặc thay cache owner; backend vẫn phải kiểm quyền với mọi request. Không dùng một key có thể dự đoán như ID thay thế cho authorization.
3. Nếu dữ liệu đổi, cần invalidate hoặc version-aware refresh theo domain; TTL chỉ là một chính sách stale chấp nhận được khi được sản phẩm xác định. Với dữ liệu cần độ mới ngay, có thể chọn không cache.
4. Một `shareReplay` sau khi nguồn HTTP complete có thể giữ buffered response cho late subscribers. `refCount:true` **không đồng nghĩa xóa cache Map khi complete**, và không bảo đảm TTL. Service vẫn giữ reference tới Observable cache.
5. Hai test:

```text
Test 1: Tenant A, query angular:
  GET A -> response products A.
  Tenant B login, query angular:
  Must NOT reuse products A.
  Must send GET B or use cache riêng của B.

Test 2: Same tenant, query angular:
  GET -> cache.
  Mutation thay product có liên quan.
  invalidate('angular').
  Next search must fetch fresh canonical data.
```

Bổ sung test memory/eviction khi có 1.000 query keys, kiểm không giữ mãi payload cũ. Mọi cache nên có **owner, key, lifetime và invalidation** dễ giải thích bằng một vài câu.

</details>

### Bài D — NgRx selectors, OnPush và tối ưu không làm tăng recomputation

Một dashboard có `products` chứa 5.000 items. Mỗi lần một action “Toggle Sidebar” không liên quan tới products, code tạo mảng mới:

```ts
on(sidebarToggled, state => ({
  ...state,
  products: [...state.products],
  sidebarOpen: !state.sidebarOpen
}));
```

Component OnPush có selector:

```ts
const selectVisible = createSelector(
  selectProducts,
  selectKeyword,
  (products, keyword) =>
    products.filter(p => p.name.includes(keyword))
);
```

Yêu cầu:

1. Vì sao projector có thể tính lại khi toggle Sidebar?
2. Cách sửa reducer để bảo toàn reference nào?
3. Có nên thay selector bằng `computed` dù vẫn giữ mảng copy?
4. Viết test chứng minh action không liên quan **không khiến projector chạy lại**.
5. Nếu đã sửa recomputation nhưng DOM vẫn giật khi render 5.000 items, bước tiếp theo là gì?

<details>
<summary>Đáp án bài D</summary>

1. Reducer tạo `products` array reference mới dù nội dung không đổi. Input selector `selectProducts` thấy reference mới, làm memoized projector `selectVisible` có thể chạy lại.
2. Giữ nguyên `state.products`:

```ts
on(sidebarToggled, state => ({
  ...state,
  sidebarOpen: !state.sidebarOpen
  // Không clone products khi products không đổi.
}));
```

3. Chuyển sang `computed` không giải quyết việc source liên tục phát references mới. Trước tiên sửa **data ownership và immutable update đúng nhánh**. Sau đó đo selector/computed thực tế; đừng thêm hai tầng cache không cần.
4. Ví dụ test thuần:

```ts
import { createSelector } from '@ngrx/store';

it('unrelated action không phải input của expensive projector', () => {
  type Product = { id: string; name: string };
  type State = {
    products: readonly Product[];
    keyword: string;
    sidebarOpen: boolean;
  };

  const selectProducts = (s: State) => s.products;
  const selectKeyword = (s: State) => s.keyword;

  let runs = 0;
  const selectVisible = createSelector(
    selectProducts,
    selectKeyword,
    (products, keyword) => {
      runs += 1;
      return products.filter(p => p.name.includes(keyword));
    }
  );

  const products = [{ id: 'P01', name: 'Angular' }];
  const before: State = {
    products,
    keyword: 'Ang',
    sidebarOpen: false
  };
  const after: State = {
    ...before,
    sidebarOpen: true
    // products giữ nguyên reference.
  };

  expect(selectVisible(before)).toEqual(products);
  expect(runs).toBe(1);

  expect(selectVisible(after)).toEqual(products);
  expect(runs).toBe(1);
});
```

5. Kiểm **DOM nodes**, `@for track` theo stable ID, expensive template functions, layout/paint. Nếu thực sự render 5.000 rows là bottleneck, thử pagination/virtual scrolling và kiểm focus/keyboard accessibility. Đo lại p50/p95 và giữ test state/selection/reorder.

Kết luận quan trọng: **bớt recompute** không tự đồng nghĩa **bớt render**, và không có tối ưu nào được phép làm dữ liệu sidebar/products mất đồng bộ.

</details>

## 26. Checklist tối ưu theo phép đo và giữ luồng dễ hiểu

**Xác định mục tiêu**

- [ ] Đã mô tả chính xác tương tác và outcome mà user chờ?
- [ ] Có các invariants về correct query, error, cancellation, session ownership?
- [ ] Chỉ số được chọn phản ánh UX thật (input→visible-result, p95, error rate)?
- [ ] Số request/subscriptions và render cost được đo riêng khi cần?
- [ ] Có budget cụ thể hoặc ngưỡng can thiệp do sản phẩm quyết định?

**Đo baseline**

- [ ] Ghi build, browser, device, network/CPU throttle và data size?
- [ ] Tách cold-start, warm cache, query change, error/retry?
- [ ] Có nhiều samples và báo phân phối, không chỉ một trung bình?
- [ ] Biết logs/profiling có thể gây thêm overhead?
- [ ] Phân biệt HTTP lifetime, state commit và DOM paint?
- [ ] Không suy backend duration từ duy nhất một client timestamp?
- [ ] Có kiểm tỷ lệ lỗi và stale result cùng với latency?

**Luồng dữ liệu và ownership**

- [ ] Biết ai sở hữu source, subscription và state?
- [ ] Có một nguồn sự thật cho cùng một read model?
- [ ] Không dùng writable Signal song song với Store khi chỉ cần derived read?
- [ ] `computed` và selector projector thuần, không gọi HTTP/dispatch?
- [ ] Reducer chỉ sửa nhánh cần sửa, giữ reference khi no-op?
- [ ] Data contract có phân biệt loading, ready, empty, error?
- [ ] Không đặt clock/random/telemetry side effects vào reducer?

**RxJS và HTTP**

- [ ] Có đếm GET duplicate trước khi thêm cache?
- [ ] Có phân biệt cold request, hot event và replay state?
- [ ] Chọn `switchMap/mergeMap/concatMap/exhaustMap` theo nghiệp vụ?
- [ ] Nếu cần cancel ngay khi query mới, đã xem xét thứ tự debounce và switchMap?
- [ ] Clear/null query có thực sự hủy request cũ?
- [ ] `distinctUntilChanged` không chặn Retry/Refresh cùng query?
- [ ] `catchError` đặt đúng inner để outer stream tiếp tục?
- [ ] `shareReplay` có owner, refCount, key, invalidation/TTL rõ?
- [ ] Cache key có đủ tenant/user/filter/page theo scope?
- [ ] Không coi client unsubscribe là server rollback?

**Signals, NgRx và render**

- [ ] `computed` chỉ đọc dependencies thật và được kiểm lazy/memoized?
- [ ] NgRx selector projector không chạy lại vì clone state không liên quan?
- [ ] Có dùng `selectSignal` khi đã có NgRx read Signal API?
- [ ] OnPush template đọc đúng state owner?
- [ ] `@for` track theo ID ổn định khi reorder/delete?
- [ ] Có đo render/DOM nodes thay vì quy hết lỗi cho RxJS?
- [ ] Nếu virtualization, đã kiểm focus, selection và accessibility?
- [ ] Không tạo `toSignal` mới trong template/getter lặp?

**Vòng đời và chẩn đoán**

- [ ] Instrument đo mỗi subscription bằng `defer` và `finalize` khi phù hợp?
- [ ] Có phân biệt complete/error/unsubscribe trong telemetry?
- [ ] Có requestId/correlation ID đủ scope cho client operations?
- [ ] Logs không chứa raw query/PII/credentials/response payload nhạy cảm?
- [ ] Rời view không để polling/HTTP subscriptions thuộc view hoạt động vô ý?
- [ ] Có đo memory sau nhiều chu kỳ mở/đóng, không suy leak từ một snapshot?
- [ ] Route/root provider lifetime được hiểu đúng?

**Thí nghiệm và regression**

- [ ] Chỉ thay một bottleneck quan trọng mỗi lần?
- [ ] Có test đúng số requests và cancellation A→B?
- [ ] Có test empty query, network error, retry và stale response?
- [ ] Có test request/session owner khi logout/đổi tenant?
- [ ] Có test projector recomputation và immutable references?
- [ ] Có test teardown owner với fixture hoặc Observable lifecycle?
- [ ] Performance benchmark không phụ thuộc một mốc 10 ms ngẫu nhiên trên CI?
- [ ] Đã đo lại trong điều kiện gần baseline, kèm số mẫu?
- [ ] Nếu không cải thiện đủ hoặc tăng rủi ro, có rollback/ghi quyết định?
- [ ] Sau tối ưu, luồng vẫn giải thích được bằng source → transform → state → view và error/cancel paths?

**Tổng kết:** Tối ưu Angular reactive không bắt đầu bằng “chọn toán tử nhanh nhất” mà bằng **đo đúng đường người dùng**, nhận diện bottleneck, đặt một giả thuyết có thể kiểm và thay đổi nhỏ nhất giải quyết nó. Signals và NgRx giúp quản lý read model có thể memoize; RxJS giúp biểu diễn async/cancellation; HTTP và DOM profiler giúp đo các chi phí mà state libraries không tự giải quyết. Hãy luôn đặt **correctness, data ownership, teardown và khả năng debug** cạnh chỉ số performance: một pipeline khó đọc, trả cache sai tenant hoặc hủy nhầm mutation không phải một cải tiến chỉ vì p50 thấp hơn.

---

## 27. Tài liệu tham khảo

- [Angular — Performance](https://angular.dev/best-practices/runtime-performance): thực hành hiệu năng cho ứng dụng Angular.
- [Angular — DevTools](https://angular.dev/tools/devtools): profiling và chẩn đoán Angular component.
- [Angular — Signals](https://angular.dev/guide/signals): `computed`, memoization và Signals với OnPush.
- [Angular — Control flow](https://angular.dev/guide/templates/control-flow): `@for` và `track` theo identity.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable` và cleanup.
- [Angular — HttpClient](https://angular.dev/guide/http): tính cold của HTTP Observable và request lifecycle.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `flush`, `expectOne`, cancellation.
- [NgRx — Store selectors](https://ngrx.io/guide/store/selectors): `createSelector`, projector memoization và read models.
- [NgRx — Entity Adapter](https://ngrx.io/guide/entity/adapter): normalized entity updates và selector helpers.
- [NgRx — Effects](https://ngrx.io/guide/effects): RxJS Effects, I/O boundaries, xử lý lỗi.
- [RxJS — Observable](https://rxjs.dev/guide/observable): cold producer, subscription và teardown.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `debounceTime`, `distinctUntilChanged`, `shareReplay`, `finalize`.
- [MDN — Performance API](https://developer.mozilla.org/en-US/docs/Web/API/Performance_API): browser performance timing và đo ứng dụng.
- [web.dev — Interaction to Next Paint (INP)](https://web.dev/articles/inp): ngữ cảnh web-vitals cho độ phản hồi tương tác.



