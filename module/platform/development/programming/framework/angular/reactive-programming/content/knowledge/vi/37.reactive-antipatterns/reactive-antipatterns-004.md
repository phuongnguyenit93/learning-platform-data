# Dùng mergeMap không giới hạn cho nguồn phát nhanh

Một màn hình Angular nhận sự kiện từ ô tìm kiếm, một form autosave, WebSocket, hoặc nút làm mới dữ liệu. Mỗi sự kiện kích hoạt một lời gọi HTTP. Nếu ta viết `events$.pipe(mergeMap(event => api.load(event)))`, mã chạy đúng với vài lượt thử thủ công. Nhưng khi nguồn phát **100 sự kiện mỗi giây** và mỗi request kéo dài vài giây, số inner subscriptions tăng nhanh, phản hồi về không theo thứ tự, tải backend tăng mạnh, và màn hình có thể hiển thị dữ liệu đã lỗi thời.

Đây là **anti-pattern “Dùng mergeMap không giới hạn cho nguồn phát nhanh”** thuộc chương **Mẫu và lỗi thường gặp** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mô-đun tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp xử lý đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Thông điệp trung tâm: **`mergeMap` không sai; việc dùng chính sách chạy đồng thời không giới hạn cho một nguồn có thể phát nhanh hoặc tồn tại lâu dài mà không có ràng buộc năng lực, vòng đời và nhất quán mới là sai.** Đổi sang `mergeMap(project, 3)` có thể hạn chế số inner active, nhưng **không tự hạn chế hàng đợi**. Một thiết kế an toàn phải xác định rõ liệu sự kiện được phép bỏ, thay thế, gộp, xếp hàng hữu hạn hay phải xử lý chính xác từng lần.

Sau bài học, bạn có thể:

- Giải thích vì sao `mergeMap` mặc định cho phép nhiều inner subscriptions cùng active và không bảo toàn thứ tự hoàn tất.
- Đo hoặc ước tính **lưu lượng vào**, **thời gian xử lý**, **số request đang chạy** và **hàng đợi chờ**.
- Phân biệt **giới hạn concurrency** với **giới hạn tổng số intents lưu trong bộ nhớ**.
- Chọn `switchMap`, `exhaustMap`, `concatMap`, `mergeMap(..., n)`, `debounceTime`, `auditTime`, batching hoặc server queue theo hợp đồng nghiệp vụ.
- Áp dụng chính sách rõ ràng cho HTTP GET, autosave, WebSocket, background sync và mutation không được phép mất.
- Quản lý `takeUntilDestroyed`, lỗi từng inner, timeout/retry và request identity để tránh stream chết hoặc state bị ghi đè.
- Kiểm thử bằng `TestScheduler.run`, `expectSubscriptions`, `HttpTestingController` và test teardown theo scope Angular.
- Nhận biết tình huống **server vẫn tiếp tục xử lý sau khi client unsubscribe**.
- Giải bài tập số liệu và xây dựng kế hoạch khắc phục khi request backlog tăng.

## 1. mergeMap thực sự làm gì?

`mergeMap(project)` nhận mỗi giá trị từ **outer Observable**, gọi hàm projection để tạo một **inner Observable**, subscribe vào inner và **gộp các giá trị inner** vào result stream.

~~~typescript
import { mergeMap } from 'rxjs';

const result$ = events$.pipe(
  mergeMap((event) => api.load(event))
);
~~~

Một phần quan trọng thường bị bỏ qua: nếu không truyền tham số concurrency, `mergeMap` mặc định cho phép **`concurrent = Infinity`** theo API operator. Điều đó có nghĩa **không đặt trần số inner active ở tầng RxJS**; nó **không** khẳng định trình duyệt, HTTP adapter, mạng hay server có tài nguyên vô hạn.

~~~text
Outer stream:    A──B──C──D──E─────────────────────
                  │  │  │  │  │
mergeMap:         ▼  ▼  ▼  ▼  ▼
Inner A:          ├─────────────────a────complete
Inner B:             ├──────b──complete
Inner C:                ├──────────────c─complete
Inner D:                   ├──d─complete
Inner E:                      ├───────────e─complete

Result:                     d/b có thể đến trước a/c.
Số inner active có thể chồng lấp ở nhiều thời điểm.
~~~

*Hình minh họa phi tỷ lệ: các chữ a/b/c/d/e chỉ kết quả riêng của từng yêu cầu, không phải thứ tự phát cố định.*

### 1.1. Những điều mergeMap **không** tự bảo đảm

- Không tự hủy inner cũ khi outer phát sự kiện mới.
- Không đảm bảo các kết quả HTTP được nhận theo thứ tự outer events.
- Không tự loại request trùng nội dung.
- Không tự debounce/throttle nguồn phát nhanh.
- Không mặc định giới hạn số request trong quá trình xử lý.
- Không bảo đảm backend xử lý mutation theo thứ tự người dùng đã click.
- Không tự kiểm tra dữ liệu phản hồi còn thuộc query, route, entity, tenant hoặc session hiện hành hay không.
- Không tự định nghĩa retry/backpressure/durable persistence.

`mergeMap` rất hữu ích khi **các công việc độc lập** và muốn xử lý đồng thời. Ví dụ tải ảnh đại diện cho những user khác nhau có thể chạy song song với concurrency phù hợp. Anti-pattern xuất hiện khi áp nguyên operator này cho mọi luồng chỉ vì nó “gửi được tất cả request”.

### 1.2. Một inner có thể tồn tại lâu dài

Inner của `mergeMap` không nhất thiết là HTTP một lần:

~~~typescript
const dashboard$ = roomIds$.pipe(
  mergeMap((roomId) => websocket.watchRoom(roomId))
);
~~~

Nếu `websocket.watchRoom(roomId)` là stream **không bao giờ complete**, mỗi ID mới có thể giữ thêm một subscription mãi đến khi consumer tự unsubscribe. Với nguồn Room IDs phát liên tục, đây có thể là **listener leak** dù số HTTP request không tăng. Không áp dụng mô hình “mỗi inner rồi cũng complete” cho WebSocket, event listener, interval hoặc `NEVER`.

## 2. Biểu hiện của anti-pattern trong Angular

Ví dụ một component dùng Reactive Forms:

~~~typescript
// PHẢN VÍ DỤ: tự động search trên mọi lần form đổi.
this.form.controls.keyword.valueChanges.pipe(
  mergeMap((keyword) =>
    this.http.get<SearchResult[]>('/api/search', {
      params: { q: keyword },
    })
  ),
  takeUntilDestroyed(this.destroyRef)
).subscribe((results) => {
  this.results.set(results);
});
~~~

Nếu người dùng gõ “a”, “an”, “ang”, “angu”, “angular”, code có thể gửi **năm GET** trong thời gian rất ngắn. Request “a” có thể phản hồi **sau** “angular”; vì mọi inner đều được subscribe và đều có quyền gọi `this.results.set`, kết quả của truy vấn cũ có thể ghi đè kết quả mới.

Các hậu quả quan sát được thường chia thành nhiều tầng:

| Tầng | Triệu chứng | Vì sao |
|---|---|---|
| Browser/network | Nhiều HTTP pending, connection contention | Inner mới được mở dù inner trước chưa xong |
| Memory | Subscription, response buffer, closure tăng | Nhiều inner giữ tài nguyên cùng lúc |
| Backend | API rate limit, 429, CPU/DB connection quá tải | Client tạo workload vượt capacity |
| UX | Spinner kéo dài, input lag | Nhiều callbacks/DOM updates và retry |
| Data consistency | Dữ liệu cũ ghi lên UI mới | Response về đảo thứ tự |
| Business | Hai mutation cùng entity tranh chấp | Không có serialize/version guard |
| Security | Response phiên A đi vào UI phiên B | Thiếu session/scope guard và cleanup |
| Observability | Log dày, khó nối request với intent | Không có correlation/request identity |

`takeUntilDestroyed` ở cuối pipeline giúp dọn subscription khi component bị hủy, nhưng **không giới hạn concurrency trong suốt thời gian component còn sống**. Một màn hình tồn tại cả ngày có thể tích lũy công việc rất lớn trước khi được destroy.

## 3. Tính nhanh áp lực bằng tốc độ vào và thời gian phục vụ

Với workload tương đối ổn định, số công việc đồng thời trung bình có thể được ước lượng theo quan hệ:

\[
L \approx \lambda \times W
\]

Trong đó:

- \(\lambda\): tốc độ đến, ví dụ requests/giây.
- \(W\): thời gian mỗi request còn pending trung bình, giây.
- \(L\): số requests đang active trung bình, **khi hệ thống ổn định và đo cùng quần thể công việc**.

Ví dụ giả định:

~~~text
Nguồn phát:        100 sự kiện/giây
Mỗi HTTP pending:  3 giây trung bình
mergeMap:          concurrency = Infinity

Số active ước tính nếu đủ năng lực thực thi:
L ≈ 100 × 3 = 300 requests đồng thời.
~~~

Nếu mỗi request trong quá trình xử lý có khoảng **50 KiB** bộ nhớ tạm do dữ liệu/buffer/overhead giả định, riêng phần đó đã vào khoảng:

\[
300 \times 50\ \text{KiB} = 15{,}000\ \text{KiB} \approx 14.65\ \text{MiB}.
\]

Đây là **số liệu minh họa**, không phải định mức bộ nhớ thực tế của Angular/HttpClient. Tổng chi phí có thể lớn hơn do response body, JSON parse, RxJS closures, UI state, browser networking và server.

### 3.1. Khi năng lực phục vụ không đáp ứng tốc độ vào

Giả sử API chỉ xử lý hiệu quả **20 requests/giây** trong khi client tạo **100 intents/giây**. Nếu hệ thống giữ lại mọi intent:

~~~text
Đến:             100 intents/giây
Xử lý hiệu quả:   20 intents/giây
Phần chưa xử lý:  +80 intents/giây

Sau 10 giây:      khoảng 800 intents tồn đọng
Sau 60 giây:      khoảng 4.800 intents tồn đọng
~~~

Đây là mô hình hàng đợi đơn giản khi tốc độ đến và throughput gần như không đổi; trong thực tế queue có thể phân bổ giữa client, browser, reverse proxy và server, đồng thời còn có timeout/retry/drop.

### 3.2. Trình duyệt có giới hạn kết nối nên có an toàn không?

Không. Việc browser hoặc giao thức mạng giới hạn số connections/streams không có nghĩa RxJS đã áp backpressure cho nguồn. Các Observable nội bộ vẫn có thể được subscribe, giữ trạng thái pending, làm tăng số yêu cầu chờ ở các tầng phía dưới. **Giới hạn kết nối là hành vi của transport, không phải chính sách nghiệp vụ và không bảo đảm queue memory được chặn.**

### 3.3. Một ngoại lệ cần hiểu đúng

Nếu từng inner xử lý gần như đồng bộ và complete ngay (ví dụ `of(value)`), có thể không thấy nhiều active subscriptions vì chúng kết thúc trước sự kiện sau. Dùng inner hoàn tất đồng bộ để “chứng minh mergeMap không nguy hiểm” là phép thử không đại diện cho HTTP chậm, WebSocket dài hạn hoặc API tải nặng.

## 4. Tái hiện lỗi mất thứ tự phản hồi

Một unit test đơn giản có thể cho thấy `mergeMap` không giữ thứ tự kết quả:

~~~typescript
import { Subject, mergeMap } from 'rxjs';

const inputs$ = new Subject<'A' | 'B'>();

const output$ = inputs$.pipe(
  mergeMap((id) => api.request(id))
);
~~~

Giả sử A được subscribe trước B, nhưng B trả sau 200 ms và A trả sau 800 ms:

~~~text
t=0ms:     outer phát A  -> request A bắt đầu
t=20ms:    outer phát B  -> request B bắt đầu
t=220ms:   B trả         -> result B
t=800ms:   A trả         -> result A (có thể ghi đè UI B)
~~~

Từ đó phân biệt ba vấn đề độc lập:

1. **Concurrency:** trong khoảng thời gian giao nhau có hai inner active.
2. **Ordering:** output theo thời điểm inner phát, không nhất thiết theo thứ tự event A/B.
3. **Freshness:** “response về cuối cùng” không đồng nghĩa “ý định mới nhất của người dùng”.

Với một danh sách entity độc lập, output đảo thứ tự có thể chấp nhận được nếu cập nhật theo `entityId`. Với ô tìm kiếm latest-only, việc response A ghi đè B thường là lỗi. Với thao tác ghi cùng entity, chạy song song còn có thể gây lost update nếu backend không dùng version/CAS.

## 5. Cách phát hiện bằng DevTools và logging

Trong Chrome/Edge DevTools Network, quan sát một chuỗi thao tác nhanh và ghi lại:

- Có bao nhiêu requests được tạo sau mỗi keystroke/click/message?
- Có nhiều request cùng endpoint/payload không?
- Bao nhiêu requests còn pending lúc người dùng dừng?
- Các responses có về đảo thứ tự không?
- Có 429/503/timeout/retry tăng đột biến không?
- Route/component đã đổi nhưng request cũ còn pending không?

Trong code, có thể đo số inner **đang active** bằng `defer` và `finalize`:

~~~typescript
import {
  defer,
  finalize,
  mergeMap,
} from 'rxjs';

let active = 0;
let peakActive = 0;

const instrumented$ = events$.pipe(
  mergeMap((event) =>
    defer(() => {
      active++;
      peakActive = Math.max(peakActive, active);

      return api.load(event).pipe(
        finalize(() => {
          active--;
        })
      );
    })
  )
);
~~~

`defer` làm bộ đếm tăng **lúc inner thực sự được subscribe**; nếu tăng trong `tap` của outer trước `mergeMap` thì số đó là **received intents**, không phải **in-flight**. `finalize` chạy khi inner complete, error hoặc unsubscribe, vì vậy phù hợp với bộ đếm active; nhưng **không** cho biết nguyên nhân kết thúc nếu không ghi thêm metadata riêng.

**Đừng dùng biến `let active` module-global để vận hành thực tế trong nhiều sessions.** Ví dụ chỉ minh họa cách đo trong một pipeline/test. Production nên gắn metrics với owner, feature, request type, session/scope và sử dụng telemetry có redaction; không log payload chứa PII, access token hoặc nội dung giao dịch nhạy cảm.

### 5.1. Hai counters vẫn chưa đủ để biết hàng đợi

- `active`: số inner subscriptions đang mở.
- `accepted/queued`: số intents được nhận nhưng chưa bắt đầu inner.
- `completed/failed/cancelled`: số work đã kết thúc và kết quả ra sao.
- `latency/p95`: thời gian từ enqueue đến bắt đầu và đến hoàn tất.
- `peakActive`: concurrent load cao nhất quan sát được.

Khi dùng `mergeMap(..., 3)`, `active` có thể luôn ≤3 nhưng **`queued` tăng mãi**. Chỉ nhìn active=3 sẽ che mất nguy cơ đợi lâu/đầy bộ nhớ.

## 6. Đặt câu hỏi nghiệp vụ trước khi chọn toán tử

Trước khi sửa một pipeline, hỏi:

| Câu hỏi | Ví dụ |
|---|---|
| Các events có **độc lập** không? | Ảnh A và ảnh B khác ID, hay cùng một bản ghi? |
| Có cần **mọi event** không được mất? | Audit command so với gõ search |
| Có cần **chỉ kết quả mới nhất**? | Autocomplete, filter route |
| Có được bỏ click khi đang xử lý không? | Submit chống double-click |
| Có cần giữ **thứ tự ghi** không? | A rồi B sửa cùng entity |
| Một inner có **hoàn tất** không? | HTTP GET vs WebSocket |
| Có trần **backend capacity** và quota không? | API 3 requests đồng thời cho một client |
| Nếu nguồn nhanh hơn năng lực xử lý, sẽ làm gì? | Drop, coalesce, reject, pause producer, durable queue |
| Scope của work là gì? | Component, tenant, entity, session |
| Request cũ có thể vẫn **commit** sau unsubscribe không? | PATCH/POST trên server |

**Không chọn operator chỉ theo tên “merge = gộp”, “switch = chuyển”.** Chọn theo yêu cầu dữ liệu và side effects, rồi viết test bảo vệ yêu cầu đó.

## 7. So sánh bốn higher-order operators

| Operator | Outer B đến khi A active | Số inner active | Có thể bỏ work? | Giữ thứ tự kết quả? | Trường hợp điển hình |
|---|---|---|---|---|---|
| `mergeMap(project)` | B subscribe ngay | Không giới hạn ở tầng operator | Không mặc định | **Không** | Công việc độc lập khi load thấp hoặc được kiểm soát ở nơi khác |
| `mergeMap(project, n)` | B subscribe nếu còn slot, nếu hết thì **chờ** | ≤n | Không mặc định | **Không** | Tải nhiều entity độc lập với concurrency budget |
| `concatMap` | B xếp chờ A | 1 | Không mặc định | Theo thứ tự inner hoàn tất nếu mỗi inner hữu hạn | Các lệnh cần serialize |
| `switchMap` | Hủy A, subscribe B | Thường chỉ inner mới nhất | **Có:** kết quả A có thể không được quan sát | Latest-only | GET theo query/route |
| `exhaustMap` | B bị bỏ khi A active | 1 | **Có:** bỏ B | Không phù hợp nếu B phải được giữ | Submit chống spam |

`concatMap` và `mergeMap(project, n)` đều có thể tích lũy **hàng đợi nội bộ không bị giới hạn bởi n** nếu outer nhanh vô hạn mà inner chậm. `switchMap` và `exhaustMap` giảm lượng inner nhưng **đánh đổi bằng việc bỏ lượt**; không thể tự ý dùng chúng cho lệnh cần xử lý đúng một lần.

~~~mermaid
flowchart TD
  A["Nguồn phát nhanh"] --> B{"Có phải giữ mọi intent?"}
  B -->|"Không, chỉ latest"| C["debounce/validate + switchMap"]
  B -->|"Không, bỏ khi đang bận"| D["exhaustMap và báo accepted/skipped"]
  B -->|"Có"| E{"Work có phụ thuộc thứ tự?"}
  E -->|"Có"| F["concatMap + giới hạn queue hoặc server queue"]
  E -->|"Không"| G["mergeMap(project, n) + bounded admission"]
  F --> H["Error, retry, lifetime, metrics"]
  G --> H
  C --> H
  D --> H
~~~

*Đây là sơ đồ chọn chính sách cấp cao. API mutations vẫn cần quyền, version/idempotency và xác nhận từ backend; RxJS operator không thay thế transaction.*

## 8. Giới hạn concurrency bằng mergeMap(project, n)

Đối với các công việc **độc lập và đều cần xử lý**, bước đầu tiên thường là chọn một **concurrency budget** hữu hạn:

~~~typescript
import { mergeMap } from 'rxjs';

const MAX_CONCURRENT = 3;

const results$ = taskIds$.pipe(
  mergeMap(
    (id) => api.loadTask(id),
    MAX_CONCURRENT
  )
);
~~~

Ở mỗi thời điểm, operator chỉ giữ tối đa **3 inner subscriptions active** đối với pipeline này. Các outer values khi đã đầy slot được giữ để xử lý khi một inner kết thúc.

~~~text
Outer phát:       A   B   C   D   E   F  ...
                  │   │   │   │   │   │
Slot #1:          A────────complete -> D──...
Slot #2:              B───────────complete -> E...
Slot #3:                  C────complete -> F...
Queue chờ:                 D   E   F  ...

Active inner <= 3.
Nhưng queue D/E/F... có thể tiếp tục dài ra.
~~~

**Cảnh báo:** `MAX_CONCURRENT=3` không phải cam kết chỉ lưu tối đa 3 requests/commands trong toàn pipeline. `mergeMap` có thể buffer các outer emissions đang chờ. Với nguồn phát vô hạn nhanh hơn throughput, backlog và độ trễ vẫn tăng.

### 8.1. Concurrency khác rate limit

- **Concurrency:** số inner đang active cùng lúc.
- **Rate:** số lượt work được bắt đầu trong một khoảng thời gian, ví dụ 10/s.
- **Throughput:** số lượt hoàn thành thực tế trong một khoảng thời gian.
- **Outstanding:** tổng công việc đã nhận nhưng chưa hoàn tất; bao gồm active và queued.
- **Queue limit:** số intents tối đa được phép chờ.
- **Timeout:** thời gian cho phép một inner chạy/đợi theo contract.
- **Cancellation:** ngừng subscription/công việc quan sát không còn cần thiết.

Ví dụ concurrency=3, mỗi API xử lý trung bình 2 giây. Trong điều kiện không có overhead và có đủ tài nguyên, throughput có thể gần:

\[
\mu \approx \frac{3}{2} = 1.5\ \text{requests/giây}.
\]

Nếu nguồn vẫn gửi 10 intents/giây và **không được phép bỏ intent**, hàng đợi sẽ tăng khoảng:

\[
10 - 1.5 = 8.5\ \text{intents/giây}.
\]

Sau 60 giây có thể khoảng 510 intents chờ theo mô hình đơn giản. Vì vậy **giới hạn active không tự làm workload ổn định** nếu không có admission/rate policy.

### 8.2. Một inner không complete giữ slot mãi

~~~typescript
const feed$ = roomIds$.pipe(
  mergeMap(
    (roomId) => websocket.watchRoom(roomId),
    3
  )
);
~~~

Nếu ba `watchRoom` đầu không complete, **room ID thứ tư không bao giờ được subscribe**. Không nên dùng bounded `mergeMap` với stream vô hạn nếu nghiệp vụ thật sự muốn liên tục chuyển rooms; lựa chọn phù hợp có thể là một stream latest-only với `switchMap`, hoặc một connection manager quản lý số phòng chủ động và cách unsubscribe.

### 8.3. Chọn n theo giới hạn thật, không phải con số trang trí

Tham số `n` nên bắt nguồn từ:
- Quota/rate/concurrency chính thức của API nếu có.
- Loại công việc: request nhẹ hay truy vấn DB tốn kém?
- Kết quả đo latency p50/p95 khi tăng concurrency.
- Giới hạn thiết bị/client và đường truyền.
- Số consumers chung backend, không chỉ một component.
- Mức độ ưu tiên và công bằng giữa users/features.

Không suy “`mergeMap(..., 100)` vẫn hữu hạn nên chắc an toàn”. Đối với backend chỉ chịu 3 requests/client, 100 vẫn có thể gây quá tải.

## 9. Giới hạn **tổng số outstanding** bằng chính sách nhận công việc

Khi nguồn có thể phát lâu dài, cần thêm lớp **admission control** trước khi đưa work vào RxJS queue. Một hợp đồng minh họa:

~~~text
MAX_ACTIVE      = 3
MAX_OUTSTANDING = 10 (gồm 3 active + tối đa 7 waiting)

Khi user gửi intent:
  - Nếu outstanding < 10:
      ACCEPT, tăng outstanding, đưa vào executor.
  - Nếu outstanding >= 10:
      REJECT hoặc COALESCE theo chính sách công bố.
  - Không báo "Đã nhận để xử lý" cho intent bị từ chối.

Khi inner complete/error/cancel:
  - giảm outstanding đúng một lần cho intent đã nhận.
  - executor có thể chạy intent chờ tiếp theo.
~~~

Không tự dùng `mergeMap(project, 3)` như một queue admission API, bởi operator không expose một public signal “còn bao nhiêu queued” theo cách mặc định. Phải quản lý accepted/outstanding ở nơi **sở hữu lệnh**, hoặc dùng bounded external queue.

### 9.1. Ví dụ Angular component có bounded admission

Ví dụ sau dành cho các lần **GET refresh độc lập theo task ID**, nơi có thể từ chối refresh mới khi hệ thống đã bận. Nó không áp dụng nguyên xi cho lệnh thanh toán hoặc intent bắt buộc phải ghi bền.

~~~typescript
// bounded-refresh.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  defer,
  finalize,
  map,
  mergeMap,
  of,
} from 'rxjs';

interface Task {
  readonly id: string;
  readonly title: string;
}

type RefreshResult =
  | { readonly kind: 'ok'; readonly id: string; readonly task: Task }
  | { readonly kind: 'error'; readonly id: string };

@Component({
  selector: 'app-bounded-refresh',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="refresh('t-1')">
      Làm mới t-1
    </button>
    <p data-testid="outstanding">Đã nhận, chưa xong: {{ outstanding() }}</p>
    <p data-testid="rejected">Từ chối: {{ rejected() }}</p>
    @if (tasks()['t-1']; as task) {
      <p data-testid="task-title">{{ task.title }}</p>
    }
  `,
})
export class BoundedRefreshComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly refreshIntent$ = new Subject<string>();

  private readonly MAX_ACTIVE = 3;
  private readonly MAX_OUTSTANDING = 10;

  readonly tasks = signal<Record<string, Task>>({});
  readonly outstanding = signal(0);
  readonly active = signal(0);
  readonly rejected = signal(0);
  readonly failed = signal<string[]>([]);

  constructor() {
    this.refreshIntent$.pipe(
      mergeMap(
        (id) => defer(() => {
          // Chỉ tăng active lúc inner được SUBSCRIBE,
          // không phải lúc user click.
          this.active.update((count) => count + 1);

          return this.http.get<Task>(
            '/api/tasks/' + encodeURIComponent(id)
          ).pipe(
            map((task): RefreshResult => {
              if (task.id !== id) {
                throw new Error('Response có sai task ID.');
              }
              return { kind: 'ok', id, task };
            }),

            catchError(() =>
              of({ kind: 'error', id } as const)
            ),

            finalize(() => {
              // Một accepted intent đã hoàn tất hoặc bị cancel.
              this.active.update((n) => Math.max(0, n - 1));
              this.outstanding.update((n) => Math.max(0, n - 1));
            })
          );
        }),
        this.MAX_ACTIVE
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe((result) => {
      if (result.kind === 'ok') {
        // Không ghi đè toàn bộ danh sách: cập nhật theo ID.
        this.tasks.update((current) => ({
          ...current,
          [result.id]: result.task,
        }));
      } else {
        this.failed.update((errors) => [...errors, result.id]);
      }
    });

    this.destroyRef.onDestroy(() => {
      // Những intents đã ACCEPT nhưng còn chờ trong queue
      // không vào defer/finalize. Owner phải reset counter.
      this.outstanding.set(0);
      this.active.set(0);
      this.refreshIntent$.complete();
    });
  }

  refresh(id: string): boolean {
    if (this.destroyRef.destroyed) return false;

    if (this.outstanding() >= this.MAX_OUTSTANDING) {
      this.rejected.update((n) => n + 1);
      return false;
    }

    // Count accepted intent TRƯỚC khi đẩy vào Subject.
    this.outstanding.update((n) => n + 1);
    this.refreshIntent$.next(id);
    return true;
  }
}
~~~

**Ý nghĩa từng counter:**

- `outstanding` tăng mỗi khi `refresh` **chấp nhận** một intent và giảm khi inner xử lý xong; gồm những intents còn chờ trong `mergeMap`.
- `active` chỉ tăng trong `defer`, lúc inner thực sự bắt đầu; không vượt `MAX_ACTIVE=3` trong pipeline.
- `rejected` tăng khi đạt trần tổng cộng 10; UI có thể hiển thị “đang bận, thử lại” hoặc chọn coalescing.
- `failed` ghi những task IDs bị lỗi; lỗi của một inner đã được catch nên không chấm dứt executor outer.
- Khi owner destroy, `takeUntilDestroyed` unsubscribe active inners; các queued intents không được subscribe nên không có `finalize` riêng, vì vậy ví dụ chủ động reset counters.

### 9.2. Ranh giới của ví dụ

Đây là mô hình **một producer đồng bộ trong một component**, constructor đã subscribe trước khi người dùng gọi `refresh`. Nếu nhiều producers chia sẻ queue, cần bảo vệ **admission atomic** trong cùng owner. Nếu muốn persist accepted commands qua reload/offline, phải dùng một queue bền với acknowledgements, idempotency keys và quyền truy cập; không dựa vào `Subject` trong bộ nhớ.

Ngoài ra, code trên cho phép **hai refresh cùng task ID** trong khi request cũ còn pending. Nếu chúng trả response đảo thứ tự, object cũ có thể ghi đè mới. Khi cần freshness **theo cùng task ID**, hãy thêm chính sách coalesce by ID, version guard hoặc single-flight per key; giới hạn tổng outstanding không thay thế guard dữ liệu.

### 9.3. Một lỗi admission thường thấy

~~~typescript
// SAI nếu count này được dùng như số request đang active:
userClicks$.pipe(
  tap(() => active++),
  mergeMap((id) => api.load(id), 3)
);
~~~

`tap` ở ngoài `mergeMap` chạy khi outer emit, nên counter này bao gồm cả events sẽ bị **queue**. Nếu gọi nó là `active` và dùng để đo concurrency, dashboard sẽ sai. Hãy phân biệt `accepted` (trước queue) với `active` (lúc subscribe inner), và bảo đảm mọi đường error/complete/cancel cập nhật counter đúng.

## 10. Điều tiết nguồn trước mergeMap

Nếu nghiệp vụ cho phép giảm số events, kiểm soát **lưu lượng đầu vào** thường hiệu quả hơn chỉ tăng concurrency. Các toán tử sau làm các đánh đổi khác nhau:

| Kỹ thuật | Hành vi khi nguồn phát nhanh | Nguy cơ cần chấp nhận |
|---|---|---|
| `debounceTime(300)` | Chỉ lấy giá trị sau khi ngừng phát một khoảng | Với luồng liên tục không nghỉ, có thể không emit lâu |
| `distinctUntilChanged()` | Bỏ hai giá trị liên tiếp được coi bằng nhau | Với object, `===` chỉ so reference nếu không cung cấp comparator |
| `auditTime(250)` | Phát giá trị mới nhất tại cuối mỗi cửa sổ audit | Bỏ các giá trị trung gian |
| `throttleTime(250)` | Giới hạn một số emissions theo cửa sổ throttle | Bỏ hoặc chọn leading/trailing tùy cấu hình |
| `sampleTime(250)` | Lấy snapshot mới nhất theo nhịp lấy mẫu | Có thể bỏ mọi bước trung gian |
| `bufferTime(500)` | Gom emissions vào một batch theo thời gian | Batch cũng cần giới hạn kích thước, upstream quá nhanh vẫn có thể nhiều data |
| Coalesce by key | Nhiều refresh cùng ID thành một intent mới nhất | Cần hợp đồng xác định event nào được gộp |
| Producer pause/ACK | Nguồn chỉ gửi khi còn capacity | Không phải nguồn nào cũng có thể pause |
| Durable server queue | Backend nhận commands có xác nhận và persistence | Cần idempotency, retry, quota, monitoring |

### 10.1. Search: debounce + distinct + switchMap

~~~typescript
import {
  debounceTime,
  distinctUntilChanged,
  map,
  switchMap,
} from 'rxjs';

const search$ = form.controls.keyword.valueChanges.pipe(
  map((raw) => raw.trim()),
  debounceTime(300),
  distinctUntilChanged(),

  switchMap((keyword) =>
    http.get<SearchResult[]>('/api/search', {
      params: { q: keyword },
    })
  ),

  takeUntilDestroyed(destroyRef)
);
~~~

**Hai cơ chế khác nhau:**

- `debounceTime` giảm số query khi user gõ liên tục.
- `switchMap` unsubscribe inner query cũ khi **query mới đã đi qua debounce**.

Khi raw input mới vừa đổi, request cũ có thể **vẫn active trong 300 ms debounce**. Nếu UI yêu cầu ẩn response cũ ngay khi raw value khác, có thể dùng Signal riêng cho raw query hoặc đặt invalidation/cancellation sớm ở tầng query command. Không tuyên bố `debounceTime+switchMap` “hủy request ngay trên mỗi phím” nếu thực tế không vậy.

### 10.2. Event telemetry: audit/throttle thay vì “gửi tất cả”

~~~typescript
const resizeSnapshot$ = resizeEvents$.pipe(
  auditTime(250),
  map(() => getViewportSize()),
  mergeMap((size) => metricsApi.sendViewport(size), 2)
);
~~~

Ví dụ phù hợp **chỉ nếu** việc bỏ các kích thước trung gian là chấp nhận được; việc lấy mẫu không được áp cho event có ý nghĩa ghi nhận từng giao dịch. Nếu telemetry gửi bằng HTTP chậm hơn tốc độ audit, queue vẫn có thể tăng; dùng bounded admission, batching thực sự có quota hoặc API chấp nhận drop.

## 11. Batching không tự giải quyết mọi backpressure

Nếu backend hỗ trợ gửi nhiều IDs một lần, có thể gom nhóm:

~~~typescript
import {
  bufferTime,
  filter,
  mergeMap,
} from 'rxjs';

const batched$ = ids$.pipe(
  bufferTime(500),
  filter((batch) => batch.length > 0),
  mergeMap(
    (batch) => api.loadMany(batch),
    2
  )
);
~~~

Nhưng `bufferTime(500)` **không đặt trần số items trong một batch** theo code này. Nếu mỗi 500 ms có hàng chục nghìn events, batch có thể rất lớn. Dùng tính năng hỗ trợ giới hạn `maxBufferSize` hoặc một admission/batch manager có quota và timeout rõ ràng; đồng thời kiểm tra kích thước payload backend cho phép.

### 11.1. Batch hữu hạn và lỗi từng phần

- Nếu request batch gồm A, B, C mà B lỗi, server có trả partial successes không?
- Retry batch có vô tình xử lý lại A/C đã thành công không?
- Có cần idempotency key cho từng command thay vì cho cả batch?
- Thứ tự xử lý bên trong batch có quan trọng không?
- Khi app logout, batch còn chứa dữ liệu tenant trước không?

Khi xử lý những commands không thể bỏ qua, batching phải có **ack/replay/error policy**. Việc “gom cho bớt HTTP” chưa bảo đảm toàn vẹn dữ liệu.

## 12. Chọn chiến lược theo các loại công việc thường gặp

### 12.1. Autocomplete hoặc filter theo route

- **Ưu tiên:** trim/debounce/distinct + `switchMap`; invalidation raw-query nếu cần.
- **Không dùng:** `mergeMap` trống guard rồi để response cũ cập nhật kết quả mới.
- **Test cần có:** query B được nhận, request A hủy hoặc không được commit; response cũ không vào UI B.

### 12.2. Submit form: không tạo hai thao tác do double-click

~~~typescript
submitClicks$.pipe(
  exhaustMap(() =>
    api.submit(form.getRawValue())
  )
);
~~~

`exhaustMap` bỏ clicks khi inner đang active. Điều này **chỉ đúng** nếu yêu cầu là “một submit tại một thời điểm và các clicks trong lúc chờ không được nhận”. Với những commands mà từng click là một intent hợp lệ, bỏ B có thể làm mất dữ liệu nghiệp vụ. Đừng tăng UI `pending` cho click đã bị operator bỏ.

### 12.3. Hai writes cùng thực thể

~~~typescript
saveIntents$.pipe(
  concatMap((intent) =>
    api.patchTask(
      intent.taskId,
      intent.changes,
      getLatestConfirmedVersion(intent.taskId)
    )
  )
);
~~~

`concatMap` chỉ cho B bắt đầu sau A complete (với **một executor chung**). Phải lấy confirmed version **lúc B bắt đầu**, không chụp expectedVersion ngay khi B click. Và backend vẫn phải xử lý cập nhật nguyên tử theo version/ETag: client queue không thể ngăn tab khác ghi cạnh tranh. Queue cũng cần giới hạn, chính sách conflict và cleanup khi logout.

### 12.4. Nhiều GET của các entity độc lập

~~~typescript
taskIds$.pipe(
  mergeMap(
    (taskId) => api.loadTask(taskId),
    3
  )
);
~~~

Đây là trường hợp `mergeMap` có giới hạn rất phù hợp: không cần giữ global order, mỗi kết quả cập nhật vào entity tương ứng. Cần có **bounded admission**, retries có giới hạn và kiểm tra nếu cùng entity ID được yêu cầu nhiều lượt khác version.

### 12.5. Long-lived WebSocket room feed

~~~typescript
selectedRoomId$.pipe(
  distinctUntilChanged(),
  switchMap((roomId) => websocket.watchRoom(roomId)),
  takeUntilDestroyed(destroyRef)
);
~~~

Nếu chỉ theo dõi **một phòng đang chọn**, `switchMap` tránh tích lũy subscriptions room cũ. Nếu theo dõi nhiều rooms đồng thời, dùng explicit resource manager có giới hạn, unsubscribe khi bỏ room, kiểm tra số group/listeners; không cứ mỗi room event lại `mergeMap` tới một stream vô hạn.

## 13. Per-entity concurrency: song song các khóa độc lập, không tranh chấp cùng khóa

Nhiều hệ thống có **100 entity IDs** và người dùng tạo intents cho các IDs khác nhau. Serialize toàn bộ bằng `concatMap` làm một entity chậm chặn mọi entity khác. Cho mọi yêu cầu cùng một `mergeMap` vô hạn lại có thể khiến **hai lần ghi cùng entity** chồng lấp.

Một thiết kế thường là:

~~~text
Global budget:
  Tối đa 8 HTTP mutations active cho toàn feature.

Per-entity:
  Mỗi taskId chỉ có 1 mutation active.
  Task A: A1 -> A2 tuần tự.
  Task B: B1 -> B2 tuần tự.
  A và B có thể chạy đồng thời nếu còn global slot.

Admission:
  Tổng accepted intents có trần.
  Nếu đầy: reject/pause/persist chứ không buffer mãi.

Server:
  Conditional write theo version/ETag và authorization.
~~~

Có thể thấy giải pháp không chỉ là một lời gọi `mergeMap(project, 8)`: cần thêm **partition theo entity** và một cơ chế chia sẻ budget. Lỗi hay gặp là:

~~~typescript
// PHẢN VÍ DỤ: nhóm theo key rồi giữ mọi group mãi:
commands$.pipe(
  groupBy((command) => command.taskId),
  mergeMap((group$) =>
    group$.pipe(
      concatMap((command) => api.save(command))
    )
  )
);
~~~

`groupBy` có thể tạo số group tăng theo số IDs từng thấy; nếu source không complete, mỗi group/subscription có thể tồn tại lâu. `mergeMap` ở ngoài cũng không tự hạn chế số group active. **Không sao chép thẳng snippet này vào production** nếu chưa thiết kế lifetime/eviction cho group, quota và retry. Có thể dùng per-key actors có TTL, `groupBy` với duration selector được kiểm thử, hoặc một queue manager rõ ràng theo owner.

### 13.1. Write đúng thứ tự chưa chắc đúng version

Giả sử A1 rồi A2 đều có `expectedVersion=7` được chụp lúc click. Dù A2 bắt đầu sau A1 hoàn tất, A1 có thể đã tăng server version thành 8 nên A2 bị 409. Ở thao tác ghi, executor cần lấy **version confirmed mới nhất lúc inner bắt đầu**, xử lý conflict, và server phải thực thi compare-and-swap nguyên tử. Hàng đợi client chỉ là một tầng điều phối, không thay transaction.

### 13.2. Key cần bao gồm tenant/session khi có dữ liệu riêng tư

`taskId='42'` có thể xuất hiện ở hai tenants. Queue/cache theo mỗi `taskId` không đủ để phân biệt. Thông thường cần khóa scope như `tenantId/userId/sessionEpoch/taskId` (tùy phân quyền) và invalidate các nhóm/cache cũ khi logout. Không để request từ phiên A mở một stream trong phiên B chỉ vì ID trùng.

## 14. Bảo toàn freshness khi vẫn cho phép nhiều GET chạy đồng thời

Có những tác vụ song song là hợp lệ nhưng **chỉ response mới nhất trên mỗi entity mới được ghi**. Ví dụ user nhấn “refresh task 42” ba lần trong khi màn hình vẫn nhận các task khác. Nếu không thể coalesce vì mỗi lượt mang các tham số khác nhau, dùng request generation hoặc version.

### 14.1. Guard theo request ID tại data boundary

~~~typescript
import { signal } from '@angular/core';

interface TaskDetail {
  readonly id: string;
  readonly version: number;
  readonly title: string;
}

function createTaskView() {
  const latestRequestId = new Map<string, number>();
  const entities = signal<Record<string, TaskDetail>>({});
  let nextRequestId = 0;

  function beginRequest(id: string): number {
    const token = ++nextRequestId;
    latestRequestId.set(id, token);
    return token;
  }

  function acceptResponse(
    id: string,
    requestId: number,
    task: TaskDetail,
  ): boolean {
    // Response thuộc lượt đã bị thay không được commit.
    if (latestRequestId.get(id) !== requestId) return false;
    if (task.id !== id) return false;

    const previous = entities()[id];

    // Nếu backend cấp version monotonic, không hạ version.
    if (previous && task.version < previous.version) return false;

    entities.update((current) => ({
      ...current,
      [id]: task,
    }));

    return true;
  }

  return {
    entities: entities.asReadonly(),
    beginRequest,
    acceptResponse,
  };
}
~~~

Test có thể cố tình hoàn tất B rồi A:

~~~typescript
const view = createTaskView();

const requestA = view.beginRequest('task-42');
const requestB = view.beginRequest('task-42');

expect(view.acceptResponse(
  'task-42',
  requestB,
  { id: 'task-42', version: 8, title: 'B mới' }
)).toBeTrue();

expect(view.acceptResponse(
  'task-42',
  requestA,
  { id: 'task-42', version: 7, title: 'A cũ' }
)).toBeFalse();

expect(view.entities()['task-42'].title).toBe('B mới');
~~~

**Giới hạn của request ID:** một response B thuộc request mới hơn **không nhất thiết có dữ liệu server mới nhất** nếu backend cache/replica chậm. Server version, ETag và consistency contract vẫn cần được xem xét. Nếu dùng `requestId` không bao gồm session scope, callback cũ có thể ghi sang phiên mới; cần reset/invalidate generation khi auth/route thay đổi.

### 14.2. Khi nào nên dùng switchMap thay vì guard?

Nếu feature chỉ quan tâm một request **latest-only** (search/filter), `switchMap` thường rõ ràng hơn `mergeMap` + request ID guard; guard có thể vẫn hữu ích ở boundary khi nguồn bên ngoài không tôn trọng cancellation. Nếu phải tải nhiều entity độc lập cùng lúc, `mergeMap(..., n)` với mỗi entity guard là hợp lý.

## 15. Error handling: một inner lỗi không được vô tình giết cả pipeline

Một antipattern khác thường đi kèm unbounded `mergeMap` là catch error **ở ngoài**:

~~~typescript
// DỄ GÂY SAI: lỗi một request kết thúc toàn nguồn được subscribe.
const output$ = ids$.pipe(
  mergeMap((id) => api.loadTask(id)),
  catchError(() => of([]))
);
~~~

Một HTTP lỗi có thể khiến flattened stream lỗi, `catchError` outer chuyển sang Observable thay thế, và **đăng ký vào ids$ không còn tiếp tục nhận IDs mới**. Đồng thời các inner requests đang active khác có thể bị unsubscribe.

Nếu yêu cầu là “request B lỗi nhưng request C/D vẫn tiếp tục”, xử lý lỗi **bên trong inner**:

~~~typescript
import {
  EMPTY,
  catchError,
  mergeMap,
  tap,
} from 'rxjs';

const subscription = ids$.pipe(
  mergeMap(
    (id) => api.loadTask(id).pipe(
      tap((task) => cache.upsert(task)),
      catchError((error: unknown) => {
        reporter.report(id, error);
        // Lỗi riêng id, giải phóng slot cho request kế.
        return EMPTY;
      })
    ),
    3
  ),
  takeUntilDestroyed(destroyRef)
).subscribe();
~~~

Mục đích của `EMPTY` là inner complete không phát giá trị sau khi báo lỗi. Trong ứng dụng cần hiển thị lỗi, thay `reporter.report` bằng state/action có contract cụ thể để người dùng biết **id nào đã thất bại**. Không tự nuốt lỗi HTTP 401/403 rồi giữ trạng thái “đã hoàn thành”.

### 15.1. Error vẫn có thể gây overload nếu retry vô hạn

Nếu mỗi inner retry liên tục, slot concurrency có thể bị chiếm mãi, và nguồn vẫn phát thêm intents vào hàng đợi. Đặc biệt `retry()` không giới hạn hoặc retry nhanh không backoff có thể tạo **retry storm**.

### 15.2. Một bảng policy lỗi đơn giản

| Kết quả | Hành vi thường hợp lý | Điều cần test |
|---|---|---|
| HTTP 200 + payload hợp lệ | Update canonical/cache đúng ID | Response thuộc scope/phiên đúng |
| HTTP 429 | Thực hiện rate-limit/backoff theo API | Không retry đồng loạt vô hạn |
| HTTP 503/timeout | Bounded retry hoặc báo failed | Sau giới hạn số lần vẫn giải phóng slot |
| HTTP 401/403 | Xử lý auth/permission, không retry mù | Không replay work user cũ sau logout |
| HTTP 409/412 cho mutation | Reconcile version/concurrency conflict | Không tự gửi write với base lỗi thời |
| Payload sai schema/ID | Từ chối commit, log redacted error | Không cập nhật nhầm entity |
| Consumer destroy | Unsubscribe active inners | Không tiếp tục phát vào state của owner đã hủy |

## 16. Timeout và retry có giới hạn

Nếu API có thể treo lâu, mỗi inner cần một hợp đồng timeout phù hợp. Ví dụ **GET idempotent** (không phải POST/PATCH tùy ý) có thể retry có giới hạn:

~~~typescript
import {
  catchError,
  mergeMap,
  of,
  retry,
  timeout,
} from 'rxjs';

const result$ = taskIds$.pipe(
  mergeMap((id) =>
    api.getTask(id).pipe(
      timeout({ first: 5000 }),
      retry({
        count: 2,
        delay: (_error, retryCount) =>
          timer(Math.min(1000 * 2 ** (retryCount - 1), 5000))
      }),
      catchError(() => of({
        kind: 'error' as const,
        id,
      }))
    ),
    3
  )
);
~~~

`timer` cần import từ `rxjs` trong file thực thi. Ở đây `count:2` nghĩa là **tối đa hai lượt thử thêm** sau lượt đầu; thời gian chờ tăng theo lần retry. Cần đánh giá `Retry-After`, jitter và global concurrency budget nếu server trả 429; snippet không phải bộ rate-limit đầy đủ.

**Lưu ý:** `retry` nằm **trong inner**, mỗi retry giữ logical slot của `mergeMap(...,3)` cho cùng ID trong thời gian thử; nó có thể kéo dài thời gian chờ của các IDs khác. Không tăng retry count tùy tiện để “khắc phục” overload chính do client tạo.

### 16.1. Timeout không có nghĩa backend đã ngừng xử lý

`timeout` unsubscribe upstream khi quá hạn (tùy Observable/adapter), nhưng request đã tới backend có thể vẫn commit. Đối với mutation, kết quả sau timeout là **unknown outcome** nếu không có xác nhận server; cần operation status/GET/reconcile và idempotency key, không tự kết luận “thất bại nên gửi lại an toàn”.

### 16.2. Retry có thể nhân tốc độ request thực tế

Một intent có 1 lượt đầu + 2 retries có thể tạo **3 network attempts**. Nếu 100 intents/giây và nhiều lỗi, số attempts thực tế có thể cao hơn nhiều so với tốc độ outer. Thêm retry vào `mergeMap` vô hạn có thể làm backend đang quá tải **càng bị quá tải hơn**.

## 17. Vòng đời: hạn chế concurrency không thay cleanup

Ngay cả `mergeMap(project, 2)` có thể giữ active inner và queue khi component bị hủy. Với Angular, đặt `takeUntilDestroyed(destroyRef)` ở **sau higher-order operator** khi muốn dọn cả active inners và outer:

~~~typescript
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

this.events$.pipe(
  mergeMap((event) => this.api.load(event), 2),
  takeUntilDestroyed(this.destroyRef)
).subscribe((result) => {
  this.results.update((list) => [...list, result]);
});
~~~

Nếu đặt `takeUntilDestroyed` trước `mergeMap`:

~~~typescript
// DỄ SAI nếu active inner vẫn phải ngừng khi destroy:
this.events$.pipe(
  takeUntilDestroyed(this.destroyRef),
  mergeMap((event) => this.api.load(event), 2)
).subscribe();
~~~

Notifier làm **outer complete**, nhưng `mergeMap` có thể **tiếp tục chờ các inner active/queued hoàn tất** trước khi complete result. Vì vậy đặt notifier trước flattening **không tương đương** unsubscribe toàn subscription tree. Đây là lỗi rõ rệt với inner vô hạn (WebSocket) và inner HTTP chậm.

### 17.1. Sau destroy: queue được xử lý thế nào?

Với `takeUntilDestroyed` ở cuối, subscription của toàn flattened result bị hủy, active inner bị unsubscribe và các queued outer values nội bộ không được thực thi tiếp. Nếu component có **counters/admission state riêng**, phải reset accepted/queued như ở mục 9; các intents đã queue nhưng chưa bắt đầu inner **không có inner-finalize** để giảm counter.

### 17.2. Root service không tự destroy khi component đóng

Nếu pipeline được subscribe trong service root, `DestroyRef` của service thuộc root scope. Hủy component consumer không nhất thiết hủy pipeline. Test đúng scope phải tạo/destroy component owner hoặc gọi explicit `disconnect`, không suy từ `takeUntilDestroyed` xuất hiện trong code rằng cleanup xảy ra khi mọi consumer đóng.

### 17.3. Hủy GET khác hủy mutation

Unsubscribe `HttpClient.get` pending có thể abort transport; không có bảo đảm server không từng xử lý request. Với `POST/PATCH`, đặc biệt không dùng cancellation làm tín hiệu rollback. Đặt đúng chính sách write, backend version, idempotency và reconcile theo yêu cầu.

## 18. NgRx SignalStore: giới hạn concurrency trong rxMethod

`rxMethod` của `@ngrx/signals/rxjs-interop` giúp một SignalStore nhận inputs dạng value/Signal/Observable và xử lý qua RxJS pipeline. Nó **không tự chọn concurrency budget cho bạn**. Nếu trong `rxMethod` dùng `mergeMap` không giới hạn, anti-pattern vẫn xuất hiện.

### 18.1. Ví dụ mini store: tải tasks độc lập, concurrency=2

~~~typescript
// task-catalog.store.ts
import { inject } from '@angular/core';
import { Observable } from 'rxjs';
import {
  EMPTY,
  catchError,
  mergeMap,
  tap,
} from 'rxjs';
import {
  patchState,
  signalStore,
  withMethods,
  withState,
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';

export interface Task {
  readonly id: string;
  readonly version: number;
  readonly title: string;
}

// DI token/contract mẫu; production thay bằng HttpClient service.
export abstract class TaskApi {
  abstract getTask(id: string): Observable<Task>;
}

interface CatalogState {
  readonly entities: Record<string, Task>;
  readonly failedIds: readonly string[];
}

export const TaskCatalogStore = signalStore(
  withState<CatalogState>({
    entities: {},
    failedIds: [],
  }),

  withMethods((store, api = inject(TaskApi)) => ({
    loadById: rxMethod<string>((id$) =>
      id$.pipe(
        mergeMap((id) =>
          api.getTask(id).pipe(
            tap((task) => {
              if (task.id !== id) {
                throw new Error('Server trả sai task ID.');
              }

              patchState(store, (state) => {
                const current = state.entities[task.id];

                // Nếu backend cấp version tăng, không hạ version.
                if (current && task.version < current.version) {
                  return {};
                }

                return {
                  entities: {
                    ...state.entities,
                    [task.id]: task,
                  },
                };
              });
            }),

            catchError((_error: unknown) => {
              patchState(store, (state) => ({
                failedIds: [...state.failedIds, id],
              }));

              return EMPTY;
            })
          ),
          2
        )
      )
    ),
  }))
);
~~~

**Chú ý:** `mergeMap(..., 2)` ở đây giới hạn **2 inner requests active trong một instance của store**. Hai component-provided SignalStores khác nhau có thể mỗi bên có hai inner active, nên **tổng trên một browser chưa chắc chỉ có 2**. Muốn budget chung cho toàn feature, đặt executor/admission ở parent/feature/root owner đúng phạm vi.

### 18.2. Tại sao lưu entity theo ID?

Khi A/B HTTP trả đảo thứ tự, update `entities[task.id]` bảo toàn các entities khác. Nhưng nếu **hai lượt GET cùng ID** về đảo thứ tự, cần version/request ID guard để không ghi dữ liệu cũ đè mới. Ví dụ minh họa chỉ dùng `version` do backend cấp để không **giảm** version; nếu backend không có version đáng tin, cần request generation.

### 18.3. Có giới hạn active nhưng vẫn có internal queue

`rxMethod` không tự biến các lượt input đang chờ `mergeMap` thành **durable commands**. Nếu component gọi `store.loadById(id)` mỗi tick WebSocket, queue có thể vẫn tăng. Phải đặt rate/admission ở nơi phát input hoặc thiết kế queue manager có giới hạn theo đúng nhu cầu. Provider lifecycle của store cũng quyết định các subscriptions tồn tại đến khi nào.

### 18.4. Unit test store khác với test concurrency

Một unit test gọi `store.loadById('A')` và assert `entities()['A']` sau flush **chưa chứng minh concurrency=2**. Cần phát A/B/C trước khi flush, assert chỉ A/B có HTTP, C chưa bắt đầu, rồi flush A để xem C mới được tạo. Xem mục 21.

## 19. ComponentStore effect cũng có thể gặp cùng anti-pattern

~~~typescript
// Minh họa trong một class extends ComponentStore<State>.
readonly loadTasks = this.effect<string>((ids$) =>
  ids$.pipe(
    mergeMap((id) =>
      this.api.getTask(id).pipe(
        tap((task) => this.upsertTask(task)),
        catchError((error) => {
          this.markError(id, error);
          return EMPTY;
        })
      ),
      2
    )
  )
);
~~~

Ở đây `this.api`, `this.upsertTask` và `this.markError` là các dependency/methods giả định của một ComponentStore được định nghĩa ở ứng dụng; snippet chỉ minh họa vị trí `mergeMap(...,2)` trong `effect`.

- Với `ComponentStore.effect`, subscriptions của effect gắn với lifecycle của ComponentStore instance.
- Nếu ComponentStore được provide tại component (dùng `provideComponentStore` khi cần NgRx lifecycle hooks), hủy component sẽ teardown effects thuộc store.
- Nếu ComponentStore được provide ở root, hủy một child consumer **không** tự destroy root effect.
- Nếu gọi method mở listener ngoài effect, vẫn cần cleanup chủ động.
- Một mutation cùng entity không được xử lý bằng `mergeMap(...,2)` chỉ vì code có vẻ “giới hạn”: hai writes cùng entity vẫn có thể cùng active.

### 19.1. Tránh nhân nhiều executors do sai provider scope

Nếu mỗi item row trong một danh sách 100 rows đều provide một SignalStore có `mergeMap(..., 3)`, app có thể có **tới 300 inner active** nếu mọi row phát events. Con số “3” là **per store instance**, không phải budget toàn app. Test phải xác định đúng owner/injector và đếm trên tổng resource ở gateway/API boundary.

## 20. Marble tests: chứng minh số inner active và thời điểm subscribe

Với `TestScheduler.run`, ta không cần chờ HTTP thật hoặc `setTimeout`. Mỗi dấu `-` trong marble ở run mode biểu diễn một frame ảo. `expectObservable` kiểm tra notification; `expectSubscriptions` kiểm tra **thời điểm subscribe/unsubscribe** vào inner. Đó là assertion quan trọng để phân biệt concurrency vô hạn và concurrency=2.

### 20.1. Unbounded mergeMap: bốn inner được subscribe ngay

Bài test dùng một outer hot phát A@1, B@2, C@3, D@4. Mỗi inner cold phát một giá trị x **4 frames sau khi subscribe** và complete **6 frames sau khi subscribe**.

~~~typescript
// merge-map-concurrency.spec.ts
import { mergeMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('mergeMap mặc định có bốn inner chồng lấp', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const outer$ = hot('-abcd-----|');
    const inner$ = cold('----x-|');

    const result$ = outer$.pipe(
      mergeMap(() => inner$)
    );

    expectObservable(result$).toBe('-----xxxx-|');

    expectSubscriptions(inner$.subscriptions).toBe([
      '-^-----!',    // A @1 -> @7; x @5.
      '--^-----!',   // B @2 -> @8; x @6.
      '---^-----!',  // C @3 -> @9; x @7.
      '----^-----!', // D @4 -> @10; x @8.
    ]);

    expectSubscriptions(outer$.subscriptions).toBe(
      '^---------!' // Outer complete @10.
    );
  });
});
~~~

| Inner | Outer đến | Bắt đầu | x được phát | Hoàn tất |
|---|---:|---:|---:|---:|
| A | 1 | 1 | 5 | 7 |
| B | 2 | 2 | 6 | 8 |
| C | 3 | 3 | 7 | 9 |
| D | 4 | 4 | 8 | 10 |

Ở frame 4, A/B/C/D đều **đã được subscribe** và chưa inner nào complete. Tối đa có **4 active** trong bài test. Với 10.000 outer emissions và inners chậm, operator mặc định **không ngăn** số active tăng tương ứng.

### 20.2. Bounded mergeMap: C/D phải đợi slot

Giữ nguyên outer và inner, chỉ đặt `concurrency=2`:

~~~typescript
it('mergeMap(..., 2) không subscribe C/D khi hai slots còn bận', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const outer$ = hot('-abcd-----|');
    const inner$ = cold('----x-|');

    const result$ = outer$.pipe(
      mergeMap(() => inner$, 2)
    );

    expectObservable(result$).toBe('-----xx----xx-|');

    expectSubscriptions(inner$.subscriptions).toBe([
      '-^-----!',        // A @1 -> @7.
      '--^-----!',       // B @2 -> @8.
      '-------^-----!',  // C: đến @3, subscribe @7 -> @13.
      '--------^-----!', // D: đến @4, subscribe @8 -> @14.
    ]);

    expectSubscriptions(outer$.subscriptions).toBe(
      '^---------!' // Outer @0 -> @10.
    );
  });
});
~~~

| Inner | Outer đến | Bắt đầu | x được phát | Hoàn tất |
|---|---:|---:|---:|---:|
| A | 1 | 1 | 5 | 7 |
| B | 2 | 2 | 6 | 8 |
| C | 3 | **7** | 11 | 13 |
| D | 4 | **8** | 12 | 14 |

Lưu ý:
- C đã được outer phát ở frame 3 nhưng **chưa có inner subscription** đến frame 7.
- D đến frame 4 nhưng chưa subscribe đến frame 8.
- Vì outer complete ở frame 10 nhưng C/D còn active, **flattened result đợi đến frame 14**.
- Output đảo thứ tự theo thời điểm phát vẫn được phép; concurrency=2 **không hứa giữ outer order** khi các inners có thời gian xử lý khác nhau.

### 20.3. Hủy consumer khi còn inner và queue

~~~typescript
import { mergeMap, takeUntil } from 'rxjs';

it('destroy @9 dọn cả active inners và bỏ queued work', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const outer$ = hot('-abcd-----|');
    const inner$ = cold('----x-|');
    const destroy$ = hot('---------s');

    const result$ = outer$.pipe(
      mergeMap(() => inner$, 2),
      takeUntil(destroy$)
    );

    expectObservable(result$).toBe('-----xx--|');

    expectSubscriptions(outer$.subscriptions).toBe(
      '^--------!' // Outer bị unsubscribe @9.
    );

    expectSubscriptions(inner$.subscriptions).toBe([
      '-^-----!',  // A hoàn tất tự nhiên @7.
      '--^-----!', // B hoàn tất tự nhiên @8.
      '-------^-!', // C subscribe @7, bị hủy @9.
      '--------^!',  // D subscribe @8, bị hủy @9.
    ]);
  });
});
~~~

C/D đã được subscribe nhưng chưa kịp phát x (đáng lẽ @11/@12); notifier @9 ngắt cả inner C/D và outer. Test này kiểm tra **teardown trước khi complete tự nhiên**. Nếu kiểm tra cancellation với `of(value)` complete đồng bộ, có thể không còn active inner nào để hủy và test vô tình không bảo vệ vòng đời.

### 20.4. Test trần **queue** là một assertion riêng

`expectSubscriptions` chứng minh concurrency ≤2, **chưa** chứng minh queue memory có trần. Để kiểm tra `MAX_OUTSTANDING=10` của component mục 9, cần phát 11 intents trước khi flush:

~~~text
Accept #1..#10  -> true
Accept #11      -> false
Outstanding     -> 10
Active          -> 3
Waiting         -> 7

Sau một inner complete:
Outstanding     -> 9 (nếu chưa nhận intent mới)
Active          -> 3 (worker tiếp theo lấy slot)
Waiting         -> 6
~~~

Nếu test chỉ xác nhận “`active <= 3`” mà không assert intent 11 bị từ chối, implementation có thể tiếp tục buffer hàng triệu outer values và vẫn PASS test concurrency.

## 21. HttpTestingController: đo request thật sự được tạo

Với `HttpTestingController`, subscription vào `HttpClient.get` tạo một `TestRequest`, và `flush` điều khiển thời điểm request complete. Vì vậy test có thể chứng minh C **chưa có HTTP request** khi A/B đang pending.

### 21.1. Bounded mergeMap hai slots

~~~typescript
// bounded-http.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  HttpClient,
  provideHttpClient,
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { Subject, mergeMap } from 'rxjs';

interface Task {
  readonly id: string;
  readonly title: string;
}

describe('mergeMap concurrency với HttpClient', () => {
  let http: HttpTestingController;
  let client: HttpClient;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    http = TestBed.inject(HttpTestingController);
    client = TestBed.inject(HttpClient);
  });

  afterEach(() => http.verify());

  it('chỉ A/B có HTTP khi C/D đang xếp chờ', () => {
    const ids$ = new Subject<string>();
    const results: string[] = [];

    const sub = ids$.pipe(
      mergeMap(
        (id) => client.get<Task>('/api/tasks/' + id),
        2
      )
    ).subscribe((task) => results.push(task.id));

    ids$.next('A');
    ids$.next('B');
    ids$.next('C');
    ids$.next('D');

    const reqA = http.expectOne('/api/tasks/A');
    const reqB = http.expectOne('/api/tasks/B');

    http.expectNone('/api/tasks/C');
    http.expectNone('/api/tasks/D');

    // B complete trước A: C là queued value kế tiếp.
    reqB.flush({ id: 'B', title: 'Task B' });
    const reqC = http.expectOne('/api/tasks/C');

    // A complete: D mới subscribe.
    reqA.flush({ id: 'A', title: 'Task A' });
    const reqD = http.expectOne('/api/tasks/D');

    // Kết quả không phải outer A B C D order.
    reqD.flush({ id: 'D', title: 'Task D' });
    reqC.flush({ id: 'C', title: 'Task C' });

    expect(results).toEqual(['B', 'A', 'D', 'C']);

    sub.unsubscribe();
  });
});
~~~

`http.expectNone('/api/tasks/C')` chính là assertion chống anti-pattern: nó chứng minh outer C đã được phát nhưng **inner HTTP C chưa subscribe**. Bài test sẽ fail khi ai đó xóa tham số `,2` của `mergeMap`.

### 21.2. Lỗi A không được làm hỏng cả executor

~~~typescript
import { EMPTY, catchError, mergeMap, Subject } from 'rxjs';

it('lỗi một inner giải phóng slot và B/C tiếp tục', () => {
  const ids$ = new Subject<string>();
  const completed: string[] = [];
  const failed: string[] = [];

  const sub = ids$.pipe(
    mergeMap(
      (id) => client.get<Task>('/api/tasks/' + id).pipe(
        catchError(() => {
          failed.push(id);
          return EMPTY;
        })
      ),
      2
    )
  ).subscribe((task) => completed.push(task.id));

  ids$.next('A');
  ids$.next('B');
  ids$.next('C');

  const a = http.expectOne('/api/tasks/A');
  const b = http.expectOne('/api/tasks/B');
  http.expectNone('/api/tasks/C');

  a.flush(
    { code: 'TEMP_UNAVAILABLE' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  const c = http.expectOne('/api/tasks/C');
  b.flush({ id: 'B', title: 'Task B' });
  c.flush({ id: 'C', title: 'Task C' });

  expect(failed).toEqual(['A']);
  expect(completed).toEqual(['B', 'C']);

  sub.unsubscribe();
});
~~~

Với `catchError` **trong inner**, 503 của A không giết subscription vào `ids$` và C vẫn có cơ hội chạy. Không nên tự `retry()` vô hạn với A vì nó có thể chiếm slot lâu và dồn các IDs khác chờ mãi.

### 21.3. Test bounded admission và destroy của component thực

~~~typescript
import { TestBed } from '@angular/core/testing';
import {
  provideHttpClient,
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

it('chỉ nhận 10 intents, mở 3 GET, destroy hủy tất cả', () => {
  TestBed.configureTestingModule({
    imports: [BoundedRefreshComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(BoundedRefreshComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  for (let i = 1; i <= 10; i++) {
    expect(component.refresh('t-' + i)).toBeTrue();
  }

  expect(component.refresh('t-11')).toBeFalse();

  expect(component.outstanding()).toBe(10);
  expect(component.active()).toBe(3);
  expect(component.rejected()).toBe(1);

  // match() nhận và lấy ra toàn bộ TestRequests đang mở.
  const opened = http.match((request) =>
    request.url.startsWith('/api/tasks/')
  );

  expect(opened.length).toBe(3);
  expect(opened.map((r) => r.request.url)).toEqual([
    '/api/tasks/t-1',
    '/api/tasks/t-2',
    '/api/tasks/t-3',
  ]);

  // Chưa có HTTP t-4; nó nằm trong mergeMap queue.
  http.expectNone('/api/tasks/t-4');

  fixture.destroy();

  expect(opened.every((r) => r.cancelled)).toBeTrue();
  expect(component.outstanding()).toBe(0);
  expect(component.active()).toBe(0);

  http.verify({ ignoreCancelled: true });
});
~~~

**Test này chứng minh giới hạn trong đúng một component instance**: A/B/C active, 7 intents waiting, intent thứ 11 bị từ chối, destroy cleanup các request đang chạy. Nó không chứng minh một app với 20 components cùng loại chỉ có 3 requests tổng cộng; nếu cần global budget, cần một owner chung và test tổng resource.

### 21.4. Test không thể khẳng định server rollback chỉ vì req.cancelled

`TestRequest.cancelled===true` xác nhận Angular testing transport không còn consumer. Nếu một POST/PATCH thực đã tới backend trước unsubscribe, mutation vẫn có thể hoàn tất. Test đồng bộ client cần thêm backend integration tests theo version/transaction/idempotency cho dữ liệu ghi.

## 22. Đo throughput, queue delay và rollback trong production

Một giải pháp chỉ có ý nghĩa nếu có thể **quan sát** tình trạng overload và kiểm tra sau khi triển khai.

### 22.1. Các metrics nên thu thập

| Metric | Cách định nghĩa | Dấu hiệu bất thường |
|---|---|---|
| Outer arrival rate | Intents/giây trước admission | Tăng vọt do polling/click/spam |
| Accepted rate | Intents/giây được executor nhận | Bằng arrival dù capacity thấp |
| Rejected/coalesced | Số intents không nhận hoặc được gộp | Tăng mà UI không thông báo |
| Active requests | Inner subscriptions đang mở | Vượt concurrency budget mong đợi |
| Waiting queue length | Accepted chưa được subscribe | Tăng đều khi load kéo dài |
| Queue wait p95 | Thời gian accepted → inner subscribe | User chờ rất lâu trước khi request bắt đầu |
| Service latency p95 | Thời gian inner subscribe → settled | Backend/cache chậm |
| Timeouts/429/503 | Phân loại HTTP/network failures | Backend áp lực hoặc retry storm |
| Cancellations | Unsubscribe do query/owner/scope change | Dấu hiệu UX churn hoặc cleanup |
| Freshness rejects | Responses bị guard từ chối | Nhiều requests lỗi thời |
| Retry attempts | Attempts thực trên mỗi logical intent | Amplification vượt budget |

Đừng log PII, credentials, payload nhạy cảm hoặc thông tin private trong telemetry. Với tenant/user scopes, dùng pseudonymous/correlation IDs và chính sách lưu giữ phù hợp.

### 22.2. Quy tắc phục hồi khi queue dài

- **GET best-effort:** bỏ intents cũ, chỉ giữ latest; hoặc giảm nhịp sampling.
- **Autosave draft:** coalesce thay đổi chưa gửi, giữ revision rõ ràng.
- **Audit/transaction command:** không bỏ; dùng durable queue hoặc từ chối tường minh khi hết capacity.
- **API rate limited:** backoff theo server hints, giảm admission, không chỉ tăng concurrency.
- **Người dùng logout:** invalidate queue, tokens, caches, callbacks theo auth scope; không replay private work sang user mới.
- **Lỗi dài hạn:** mở trạng thái degraded/circuit breaker theo policy; đừng retry mù vô hạn.

### 22.3. Phân biệt hàng đợi trong bộ nhớ và hàng đợi bền

Một `Subject` hoặc queue nội bộ của `mergeMap` **mất khi tab reload/crash**, không phải durable job system. Nếu người dùng được báo “đã nhận để xử lý” cho một command quan trọng, cần contract rõ: backend đã nhận bền chưa, idempotency key là gì, người dùng xem trạng thái ở đâu, và khi thất bại sẽ xử lý thế nào. Đừng coi một click được đưa vào `mergeMap` queue là “đã lưu lên server”.

## 23. Bài thực hành: nguồn phát nhanh và giới hạn xử lý

Các ca sau **độc lập**; không cộng dồn số liệu hoặc frames giữa các ca.

### Ca A — Bốn events, một HTTP inner có thời gian cố định

Dữ liệu virtual time (một dấu gạch trong marble bằng một frame):

~~~typescript
const outer$ = hot('-abcd-----|'); // A@1, B@2, C@3, D@4; end@10.
const inner$ = cold('----x-|');   // Emit x sau 4, complete sau 6.
~~~

**A1:** dùng `mergeMap(() => inner$)` mặc định. Tính các frame subscribe/x/complete của A/B/C/D, peak concurrency và frame result complete.

**A2:** thay bằng `mergeMap(() => inner$, 2)`. Khi nào C và D được subscribe, dù outer phát chúng ở @3 và @4? Tính x/complete, viết `expectSubscriptions(inner$.subscriptions)`.

**A3:** thêm `takeUntil(destroy$)` sau `mergeMap`, `destroy$` phát next @9. C/D có kịp emit x không? Subscription nào bị hủy @9? Nếu đặt `takeUntil` trước `mergeMap` thì điều gì thay đổi?

### Ca B — Đầu vào 12 intents/giây, bốn slots

Giả định mỗi inner mất trung bình đúng **2 giây** trong mô hình lý tưởng, concurrency=4, throughput ổn định khi slots luôn bận, nguồn phát **12 intents/giây liên tục trong 30 giây**, không drop/retry và bỏ qua ramp-up/overhead.

1. Throughput tối đa gần bao nhiêu requests/giây?
2. Backlog tăng khoảng bao nhiêu intents/giây?
3. Sau 30 giây, có xấp xỉ bao nhiêu intents đang chờ?
4. Chỉ thêm `mergeMap(project,4)` có giúp queue tự hết khi nguồn tiếp tục phát đều không?
5. Nếu `MAX_OUTSTANDING=12` gồm bốn active và tám waiting, lượt thứ 13 đến khi chưa lượt nào complete phải xử lý thế nào theo policy reject?
6. Nếu đây là lệnh thanh toán bắt buộc, có được âm thầm bỏ lượt thứ 13 không?

### Ca C — Tìm kiếm theo đầu vào

Người dùng nhập lần lượt:

| Thời điểm | Keyword |
|---:|---|
| 0 ms | a |
| 50 ms | an |
| 100 ms | ang |
| 150 ms | angu |
| 200 ms | angular |

Nguồn **không complete** và không có input mới sau 200 ms. Pipeline là:

~~~typescript
keyword$.pipe(
  debounceTime(300),
  distinctUntilChanged(),
  switchMap((keyword) => api.search(keyword))
);
~~~

1. Keyword nào được phát ra, khoảng thời gian nào?
2. Nếu trước t=0 đã có một inner GET cho query cũ đang active, nó bị hủy ngay lúc raw input `angular` đến ở 200 ms hay khi `angular` qua debounce?
3. Nếu UI phải ẩn kết quả cũ ngay khi raw input đổi, cần thêm tín hiệu/guard nào?
4. Vì sao `mergeMap` raw có thể làm kết quả “a” ghi đè “angular”?

### Ca D — Room WebSocket không hoàn tất

~~~typescript
roomIds$.pipe(
  mergeMap(
    (roomId) => websocket.watchRoom(roomId),
    2
  )
);
~~~

Outer phát A, B, C; mỗi `watchRoom` là stream vô hạn, không error/complete và không có disconnect. Bao nhiêu inner được subscribe? C có được nhận events không? Nếu chỉ cần phòng đang chọn, nên đổi operator và cleanup ra sao? Nếu cần tối đa hai phòng đang chọn, có chấp nhận C nằm chờ mãi không? Cần resource manager gì?

### Ca E — Hai PATCH cùng task và một tab khác

Server có `task-42` version 7. Client A gửi A1 sửa title, rồi A2 sửa done; tab B cũng có thể ghi cùng entity. Giải thích:

1. Vì sao `mergeMap(...,2)` không đủ để bảo đảm A1→A2?
2. Với `concatMap`, A2 gửi expectedVersion=7 hay version mới được confirmed từ A1?
3. Hai tabs cùng gửi expectedVersion=7 cần cơ chế bảo vệ nào ở backend?
4. Nếu A1 timeout hoặc client cancel request, có chắc server chưa commit không?
5. Khi user logout, queued intents và callback theo phiên phải xử lý thế nào?

### Ca F — BoundedRefreshComponent ở mục 9

Trong `TestBed` với `HttpTestingController`, gọi `refresh('t-1')` đến `refresh('t-10')` mà **không flush**, rồi gọi `refresh('t-11')`. Hãy xác định giá trị trả về, `outstanding`, `active` và `rejected`. Những GET nào đã được tạo? Nếu flush GET t-2, request nào mới bắt đầu? Khi hủy fixture, các active requests/counters ở trạng thái gì?

**Mục tiêu kiểm thử:** nếu cố ý xóa `mergeMap(...,3)` concurrency limit hoặc bỏ `MAX_OUTSTANDING` guard, ít nhất một assertion phải FAIL. Không chỉ nhìn output cuối của một request.

## 24. Đáp án tự đối chiếu

### Ca A — Marble frames

**A1, mergeMap mặc định không giới hạn:**

| Inner | Subscribe | Phát x | Complete |
|---|---:|---:|---:|
| A | 1 | 5 | 7 |
| B | 2 | 6 | 8 |
| C | 3 | 7 | 9 |
| D | 4 | 8 | 10 |

Sau outer D@4, trước x(A)@5, có **4 active inners**. Vì outer và inner D cùng hoàn tất ở frame 10, flattened result cũng complete @10.

~~~typescript
expectObservable(result$).toBe('-----xxxx-|');

expectSubscriptions(inner$.subscriptions).toBe([
  '-^-----!',
  '--^-----!',
  '---^-----!',
  '----^-----!',
]);
~~~

**A2, mergeMap với concurrency=2:**

| Inner | Outer đến | Subscribe | Phát x | Complete |
|---|---:|---:|---:|---:|
| A | 1 | 1 | 5 | 7 |
| B | 2 | 2 | 6 | 8 |
| C | 3 | **7** | 11 | 13 |
| D | 4 | **8** | 12 | 14 |

Trong khoảng (4,7), A/B active còn C/D chỉ **queued**. Output và assertions:

~~~typescript
expectObservable(result$).toBe('-----xx----xx-|');

expectSubscriptions(inner$.subscriptions).toBe([
  '-^-----!',
  '--^-----!',
  '-------^-----!',
  '--------^-----!',
]);
~~~

Result complete **frame 14**, không phải frame 10 của outer, vì vẫn còn inner D.

**A3, destroy @9:** A/B đã complete tự nhiên @7/@8; C/D subscribe @7/@8 rồi bị unsubscribe @9 trước x@11/@12. Result chỉ phát x@5 và x@6, complete @9:

~~~typescript
expectObservable(result$).toBe('-----xx--|');

expectSubscriptions(inner$.subscriptions).toBe([
  '-^-----!',
  '--^-----!',
  '-------^-!',
  '--------^!',
]);
~~~

`takeUntil` **trước** `mergeMap` khiến outer complete khi notifier next; inner active vẫn có thể chạy, nên không thay thế `takeUntil` ở sau flattened result khi mục tiêu là teardown toàn cây subscription.

### Ca B — Backlog

Throughput lý tưởng gần **4 / 2 = 2 requests/giây**. Nguồn gửi 12/s nên backlog tăng **khoảng 10 intents/giây**; sau 30 giây khoảng **300 intents chờ** (đã bỏ qua ramp-up/overhead như đề). `mergeMap(...,4)` bảo đảm tối đa bốn inner active **trong một pipeline**, không đặt trần waiting queue, nên khi nguồn tiếp tục 12/s hàng đợi không tự hết. Với `MAX_OUTSTANDING=12` đã đầy, intent thứ 13 phải **bị từ chối minh bạch** hoặc áp một chính sách admission khác đã công bố. Không được âm thầm bỏ lệnh thanh toán bắt buộc; cần xác nhận server nhận bền hoặc báo từ chối với khả năng retry/idempotency.

### Ca C — Search

Burst kết thúc ở **t=200ms**, `debounceTime(300)` emit duy nhất **“angular” tại khoảng t=500ms** nếu nguồn không complete và không có input mới. Nếu một GET cũ đang active, `switchMap` đặt **sau debounce** chỉ unsubscribe nó khi nhận “angular” ở khoảng **500ms**, không phải ngay khi raw input đổi 200ms. Nếu cần ẩn ngay dữ liệu query trước, dùng Signal/flag phản ánh raw keyword, query identity hoặc invalidation độc lập. `mergeMap` raw gửi các GET chồng lấp nên response “a” về muộn có thể ghi đè “angular”.

### Ca D — Long-lived inners

Hai rooms đầu A/B active, **C không được subscribe** vì A/B không bao giờ complete và chiếm hai slots. Nếu chỉ theo dõi một room hiện hành, dùng `distinctUntilChanged + switchMap + takeUntilDestroyed`. Nếu cần tối đa hai rooms đang chọn, cần explicit room subscription manager với chính sách thêm/bỏ/evict và cleanup theo owner; không đặt C vào queue vô hạn. WebSocket multiplexing không tự sửa lỗi listener subscriptions ở client.

### Ca E — Mutation

`mergeMap(...,2)` cho phép A1 và A2 cùng active, nên response/commit có thể đảo thứ tự. `concatMap` giúp A2 **bắt đầu sau A1**, và A2 phải lấy version **đã được server xác nhận** (thường v8 nếu A1 tăng từ 7 lên 8). Với tab B độc lập, backend vẫn phải có atomic CAS/ETag If-Match hoặc transaction phù hợp. Timeout/cancel HTTP client không chứng minh server rollback; khi A1 ở trạng thái unknown outcome, không gửi mù A2 với version 7. Logout phải invalidate queue, cache và callbacks theo tenant/user/sessionEpoch.

### Ca F — Admission/HTTP

- Mười calls đầu `refresh('t-1')..refresh('t-10')` trả `true`.
- `refresh('t-11')` trả `false`, `rejected()===1`.
- `outstanding()===10` gồm **3 active + 7 waiting** trước khi flush.
- HTTP đã được mở: `/api/tasks/t-1`, `t-2`, `t-3`. Từ `t-4` đến `t-10` chưa có HTTP.
- Khi `flush` GET t-2, một slot được giải phóng và **GET t-4** mở ngay. Nếu không nhận intent mới, `outstanding()===9`; `active()` vẫn bằng 3 vì inner t-4 vừa subscribe.
- Khi `fixture.destroy()`, các GET active còn pending bị unsubscribe; test nên xác nhận `TestRequest.cancelled`, và counters cuối trở về 0 theo component cleanup.
- Nếu xóa concurrency limit, test số lượng active HTTP =3 phải FAIL. Nếu bỏ admission guard, test call thứ 11 trả false phải FAIL.

**Quan trọng:** đây là test client. Khi dùng `HttpTestingController`, `req.cancelled===true` không chứng minh server thực đã rollback một POST/PATCH.

## 25. Lỗi thường gặp và hướng sửa

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác nhận và sửa |
|---|---|---|
| Mỗi keystroke tạo một HTTP | Raw `mergeMap` trên `valueChanges` | Debounce/distinct và `switchMap` nếu latest-only |
| Kết quả query cũ hiển thị sau query mới | Responses về đảo thứ tự | Hủy inner cũ hoặc request identity guard |
| Network pending tăng dần | `mergeMap` mặc định `Infinity` | Đo active và giới hạn concurrency |
| Active luôn ≤3 nhưng RAM vẫn tăng | Queue nội bộ tiếp tục buffer | Đo outstanding/queue wait, chặn admission |
| Backend trả 429 thường xuyên | Input + retry vượt quota | Rate policy, bounded backoff, giảm accepted rate |
| Một lỗi HTTP làm mọi events mới mất tác dụng | `catchError` đặt ngoài flattening | Catch mỗi inner, báo lỗi theo ID |
| Retry làm slot bị chiếm mãi | Retry vô hạn hoặc timeout không được đặt | Retry hữu hạn và deadline cho logical work |
| Browser đã cancel mà server vẫn xử lý | Nhầm client teardown với rollback | Version/idempotency/reconcile ở server |
| Hai writes cùng entity tranh chấp | `mergeMap` cho writes chồng lấp | Per-entity serialize + backend CAS |
| `concatMap` khiến Task B bị Task A chặn | Một queue toàn cục cho jobs độc lập | Per-entity executor và global bounded concurrency |
| `exhaustMap` làm mất Save B | B bị bỏ khi A active | Dùng queue nếu B là intent bắt buộc |
| `switchMap` làm mất lượt mutation quan trọng | Dùng latest-only sai semantics | Dùng write workflow có ack/unknown outcome |
| `groupBy` giữ quá nhiều groups | Không có duration/eviction | Scope group lifecycle, TTL/quota |
| Room C không bao giờ được subscribe | A/B là long-lived inner chiếm slots | Switching/explicit subscription manager |
| Destroy component còn inner active | `takeUntilDestroyed` trước flattening hoặc sai scope | Đặt cuối pipeline, test cleanup |
| Root service giữ requests sau logout | Root injector chưa destroy | Explicit reset/disconnect theo phiên |
| Queue của user A replay khi user B login | Không partition theo auth session | Scope/epoch guard, invalidate persisted work |
| 100 SignalStores mỗi store budget 3 | Budget đặt per instance, không toàn app | Shared executor đúng parent/feature/root |
| Counter active tăng ngay ở outer `tap` | Đếm accepted thay vì inner start | `defer` tại inner subscribe |
| Counter không về 0 sau destroy | Queued intents chưa có inner-finalize | Reset owner admission/counters |
| Marble test output PASS nhưng C subscribe quá sớm | Không kiểm tra inner subscription logs | `expectSubscriptions` và HTTP `expectNone(C)` |
| `bufferTime` batch quá lớn | Không đặt size/payload limit | Buffer size cap và bounded sender |
| Response version thấp ghi đè cao | Không validate version/ID | Monotonic version/generation guard |
| Test bỏ qua lỗi A làm C kẹt | Không có test 503/timeout/inner error | Flush lỗi và assert slot giải phóng |
| Spinner báo saved ngay sau click | Nhầm queued với server-confirmed | State queued/inFlight/confirmed riêng |
| CI test flaky | Dùng timer thật thay vì virtual time | TestScheduler / HttpTestingController |
| DevTools ít connection nhưng UI vẫn lag | Browser/proxy tự giữ transport queue | Đo accepted, queued, latency và retries |
| NgRx rxMethod không giảm request | Mỗi store có executor riêng | Kiểm tra provider scope và shared capacity |

**Quy trình gỡ lỗi:** bắt đầu từ **nguồn events** → **normalization/rate control** → **admission** → **active/queued subscription** → **HTTP/backend** → **state commit** → **owner teardown**. Nếu chỉ chỉnh timeout/concurrency cho demo có vẻ mượt, tình trạng backlog và sai lệch dữ liệu vẫn có thể tồn tại.

### 25.1. Test đủ mạnh phải thất bại khi cố tình đưa lỗi vào

Một bộ regression tests nên FAIL nếu:

- Xóa `,2` của `mergeMap(...,2)` trong marble hoặc HTTP test.
- Bỏ `MAX_OUTSTANDING` guard, khiến intent thứ 11 được nhận.
- Đưa `takeUntilDestroyed` lên trước `mergeMap` và destroy owner khi còn active inner.
- Chuyển `catchError` từ inner ra ngoài rồi thử gửi event sau lỗi.
- Cho response GET cũ commit sau khi request mới/scope mới được chọn.
- Chuyển executor shared sang 100 component providers mà vẫn mong tổng concurrency ≤3.
- Xem accepted intent là confirmed save trước khi server phản hồi.

Nếu mọi test vẫn xanh với những thay đổi sai đó, test đang xác nhận một kết quả quá hẹp, không bảo vệ hợp đồng concurrency và backpressure.

## 26. Checklist trước khi bàn giao

- [ ] Đã xác định tốc độ outer events trung bình, peak, burst và nguồn có tồn tại lâu dài không?
- [ ] Inner là HTTP hữu hạn, WebSocket dài hạn hay Promise không hỗ trợ cancellation?
- [ ] Có rõ events độc lập, cùng entity hay phụ thuộc thứ tự?
- [ ] Có phân biệt event **được bỏ**, **được gộp**, **chỉ latest** hay **phải giữ đủ**?
- [ ] Có hiểu `mergeMap` mặc định `concurrent=Infinity`?
- [ ] Khi dùng `mergeMap(..., n)`, có budget n được đo từ capacity thực tế?
- [ ] Có phân biệt giới hạn **active** với giới hạn **queued/outstanding**?
- [ ] Có kiểm tra throughput thực tế thấp hơn tốc độ nguồn không?
- [ ] Có một admission/backpressure policy minh bạch nếu nguồn nhanh hơn service?
- [ ] Hàng đợi có max capacity, reject/coalesce/pause/persist theo yêu cầu?
- [ ] UI có phân biệt accepted, queued, in-flight, confirmed, rejected, failed?
- [ ] Có tránh báo “đã lưu” chỉ vì một intent vào queue trong bộ nhớ?
- [ ] Với search/form, có normalize/debounce/distinct đúng semantics?
- [ ] Với latest-only GET, có `switchMap`/generation guard?
- [ ] Có nhớ debounce đặt trước switchMap trì hoãn cancellation tới lúc giá trị mới được emit?
- [ ] Với submit, `exhaustMap` chỉ dùng khi có quyền bỏ double-click?
- [ ] Với writes không được mất, có tránh dùng `switchMap/exhaustMap` tùy tiện?
- [ ] Same-entity writes có per-key serialization và backend CAS/version?
- [ ] Nếu có `groupBy`, có group eviction/duration/owner cleanup?
- [ ] Có guard response cùng ID nhưng thuộc request/tenant/session cũ?
- [ ] Entity cache có không hạ server version khi response đến đảo thứ tự?
- [ ] Có scope của concurrency budget: component, parent, feature hay toàn app?
- [ ] Nếu 20 instances cùng dùng API, có test tổng number active tại shared boundary?
- [ ] Có `catchError` trong inner để lỗi một job không kết thúc outer ngoài ý muốn?
- [ ] Có timeout, retry count, backoff và lỗi cuối có trạng thái quan sát được?
- [ ] Retry HTTP mutation có bảo vệ idempotency/reconcile, không dựa vào client cancel?
- [ ] Khi server 429, có giảm áp lực thay vì retry storm?
- [ ] Nếu batch, có giới hạn số items/payload và hợp đồng partial success?
- [ ] Long-lived inner có phương thức unsubscribe/remove rõ ràng?
- [ ] `takeUntilDestroyed` ở vị trí dọn cả outer và active inner?
- [ ] Root service/store có reset/disconnect khi logout, không đợi root destroy?
- [ ] Queue và caches private có partition/invalidate theo auth scope?
- [ ] Counters active được đo lúc inner subscribe, không phải lúc outer emit?
- [ ] Queued accepted intents chưa subscribe có được reset khi owner destroy?
- [ ] Có metrics arrival, accepted, rejected, active, queued, p95 wait, p95 service, retries, 429/503?
- [ ] Telemetry không log token hoặc payload riêng tư không cần thiết?
- [ ] TestScheduler kiểm tra `expectObservable` và `expectSubscriptions`?
- [ ] Test A/B active, C/D đợi đúng frames khi concurrency=2?
- [ ] Test HTTP `expectNone(C)` trước khi một slot giải phóng?
- [ ] Test lỗi 503 của A không chặn C nếu hợp đồng cho phép tiếp tục?
- [ ] Test component với 10 outstanding, intent 11 bị reject?
- [ ] Test `fixture.destroy()` hủy active HTTP và không chạy queued work?
- [ ] Test GET response cũ không ghi đè query mới hoặc state của user mới?
- [ ] Test phải FAIL nếu bỏ concurrency/admission/cancellation guard?
- [ ] Backend có integration tests riêng cho mutations cần atomicity và authorization?

**Kết luận:** `mergeMap` mạnh khi các công việc có thể chạy song song, nhưng với **nguồn phát nhanh** việc dùng mặc định không giới hạn có thể tạo hàng trăm HTTP requests/listeners còn sống, response về không theo thứ tự và workload vượt capacity. `mergeMap(project, n)` giới hạn inner đang active, **không tự giới hạn queue**. Một giải pháp đủ phải chọn đúng semantics (latest-only/drop/serialize/parallel), kiểm soát admission và hàng đợi, xử lý error/timeout/retry, teardown đúng Angular owner và guard response theo entity/session. Cuối cùng, hãy kiểm chứng bằng **subscription marbles, HTTP request tests và số liệu active/queued** chứ không chỉ nhìn kết quả cuối trên UI.

## 27. Tài liệu tham khảo

- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap)
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap)
- [RxJS — mergeAll](https://rxjs.dev/api/operators/mergeAll)
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime)
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged)
- [RxJS — auditTime](https://rxjs.dev/api/operators/auditTime)
- [RxJS — throttleTime](https://rxjs.dev/api/operators/throttleTime)
- [RxJS — sampleTime](https://rxjs.dev/api/operators/sampleTime)
- [RxJS — bufferTime](https://rxjs.dev/api/operators/bufferTime)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [RxJS — retry](https://rxjs.dev/api/operators/retry)
- [RxJS — timeout](https://rxjs.dev/api/operators/timeout)
- [RxJS — finalize](https://rxjs.dev/api/operators/finalize)
- [RxJS — defer](https://rxjs.dev/api/index/function/defer)
- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler)
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing)
- [RxJS — Subscription](https://rxjs.dev/guide/subscription)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed)
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef)
- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [NgRx — RxJS integration for SignalStore](https://ngrx.io/guide/signals/rxjs-integration)
- [NgRx — ComponentStore](https://ngrx.io/guide/component-store)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [MDN — HTTP 429 Too Many Requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/429)
- [MDN — HTTP 409 Conflict](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/409)
- [MDN — ETag](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/ETag)
- [MDN — If-Match](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/If-Match)
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)











