# Thiết kế retry, timeout, backoff và giới hạn chạy đồng thời

## 1. Điều phối lỗi là một phần của thiết kế dữ liệu

Một tác vụ báo timeout có thể đã ghi dữ liệu thành công ở hệ đích. Một tác vụ retry quá nhanh có thể khiến API đang quá tải chậm thêm. Một DAG chỉ chạy bốn tasks đồng thời vẫn có thể mở hàng chục requests nếu mỗi task tự tạo nhiều threads.

Vì vậy không thiết kế retry, timeout, backoff và concurrency như bốn tham số độc lập:

```text
Retry: khi nào thử lại và tối đa bao nhiêu lần?
Timeout: một lần chờ/chạy được kéo dài tới đâu?
Backoff: chờ bao lâu trước lần thử tiếp theo?
Concurrency: bao nhiêu công việc được chiếm tài nguyên cùng lúc?
Deadline: toàn bộ công việc còn bao nhiêu thời gian hữu ích?
Idempotency: chạy lại có làm lặp tác động nghiệp vụ không?
```

Trong module **DATA_ENGINEERING**, các quyết định này xuất hiện ở mọi bước: lấy dữ liệu từ API, tải vào lakehouse, chạy Spark, biến đổi bằng dbt, kiểm tra chất lượng và công bố partition báo cáo. Scheduler chỉ quản lý trạng thái task; chất lượng dữ liệu và tác động từ xa vẫn cần contract riêng.

Mục tiêu là phục hồi trước lỗi có khả năng hết, bảo vệ hệ đích và giữ đầu ra đúng khi thử lại. Không lấy “task cuối cùng màu xanh” làm bằng chứng không ghi trùng hoặc không có external job còn chạy.

Các con số và ca thực hành trong bài là **giả lập cho mục đích học tập**, không là thông số đã đo của một hệ thống thực tế. Code mô phỏng và mẫu Airflow chưa được thực thi khi soạn tài liệu.

## 2. Phân biệt công việc logic và lần thử

### 2.1. Một task logic có nhiều attempts

Ví dụ công việc logic:

```text
dataset = orders
partition = P01
input_snapshot = snapshot_v7
output_generation = g3
```

Partition P01 là nhãn giả lập, không là ngày lịch. Mỗi attempt của công việc này vẫn xử lý cùng snapshot và cùng đích g3.

Nếu cho phép bốn retries:

```text
attempt 1: lần chạy đầu
attempt 2: retry 1
attempt 3: retry 2
attempt 4: retry 3
attempt 5: retry 4

max_attempts = max_retries + 1 = 5
```

Không dùng “retry 4 lần” để ngầm chỉ tổng cộng bốn attempts. Cần ghi rõ cách đếm khi chuyển sang API/library khác.

### 2.2. Identity nào ổn định, identity nào thay đổi?

| Identity | Có đổi giữa attempts? | Mục đích |
|---|---|---|
| Logical operation key | Không | Nhận diện cùng tác động cần đạt |
| Input snapshot/version | Không trong cùng logical run | Tái lập nội dung tính toán |
| Output generation | Không trong retry của cùng run | Cô lập đầu ra |
| Attempt ID | Có | Trace từng lần thực hiện |
| External job ID | Theo job đã submit/được nhận diện | Query, cancel hoặc reattach |
| Worker/process ID | Có thể đổi | Chẩn đoán hạ tầng |

Một idempotency key minh họa:

```text
orders|P01|snapshot_v7|g3
```

Không ghép attempt number vào key này nếu mọi attempts phải là cùng một thao tác. Nếu mỗi retry dùng key mới, hệ đích có thể hợp lệ tạo thêm một tác động mới.

Tạo một backfill generation g4 là một công việc khác có kiểm soát, không phải retry âm thầm đổi đích của g3.

### 2.3. Retry không tự tạo exactly-once

Một chuỗi sự kiện có thể là:

```text
worker gửi yêu cầu ghi partition
    → hệ đích commit thành công
    → phản hồi bị mất
    → worker timeout
    → scheduler chạy lại
```

Nếu retry append cùng dữ liệu, có thể ghi hai lần. Timeout chỉ cho biết caller chưa nhận kết quả trong thời hạn; nó không chứng minh hệ đích chưa commit.

Thiết kế cần một trong các protocol phù hợp: idempotency key được hệ đích thực thi, transaction với unique operation key, ghi staging rồi công bố nguyên tử, replacement có version hoặc bước tra cứu trạng thái trước khi gửi lại.

Chỉ thêm một string tên `idempotency_key` vào log không làm operation idempotent.

## 3. Lỗi nào nên retry?

### 3.1. Phân loại theo khả năng phục hồi và độ rõ của kết quả

| Loại lỗi | Ví dụ trong pipeline | Cách xử lý khởi đầu |
|---|---|---|
| Tạm thời, biết chưa có side effect hoặc replay an toàn | Kết nối thất bại trước gửi request, API có idempotency contract | Retry có giới hạn/backoff |
| Throttling/quá tải | API yêu cầu giảm tốc | Backoff, tôn trọng server hint, giảm áp lực |
| Lỗi dữ liệu/config xác định | Schema không đúng, thiếu field bắt buộc, SQL không hợp lệ | Fail/quarantine phù hợp; sửa nguyên nhân |
| Thiếu quyền/credential sai | Tài khoản không được phép ghi | Không lặp cùng request vô ích; xử lý quyền |
| Kết quả chưa rõ | Mất phản hồi sau submit/commit | Reconcile/lookup trước khi tạo tác động mới |
| Hết tài nguyên lặp lại | Cùng partition luôn OOM | Xem partitioning/memory/concurrency, không chỉ tăng retry |
| Không còn đủ deadline | Work không thể hoàn tất đúng ngân sách | Dừng/requeue theo policy rõ |

Đây là khung quyết định, không là quy tắc “mọi HTTP 5xx đều retry” hay “mọi 4xx đều vĩnh viễn”. Contract API và tính an toàn của operation mới quyết định. Một phản hồi chỉ cho biết status chưa chắc mô tả toàn bộ side effect.

Một lần refresh token có chủ đích có thể hợp lý; vòng lặp refresh/retry vô hạn với quyền sai thì không. Một deadlock có thể cần retry **cả transaction** từ đầu, không chỉ lệnh cuối đã lỗi.

### 3.2. Timeout có ba khả năng nghiệp vụ

Sau timeout:

1. Chưa thực hiện tác động.
2. Đang thực hiện tác động.
3. Đã thực hiện xong nhưng caller chưa biết.

Nếu không phân biệt được, trạng thái nên là “cần đối soát”, không tự coi là trường hợp 1.

Với Spark job từ xa, cần lưu correlation/submission key và external job ID nếu nhận được. Nếu submit bị mất phản hồi, tìm lại job theo identity được dịch vụ hỗ trợ. Một retry của task điều phối nên reattach khi thích hợp, thay vì tạo thêm một ứng dụng cùng xử lý partition.

### 3.3. Retry hữu ích khi điều kiện đã có cơ hội thay đổi

Retry cùng query sai cú pháp năm lần không tạo khả năng thành công mới. Retry một API đang throttling mà không chờ có thể làm tình trạng xấu thêm.

Có thể ghi reason code:

```text
TRANSIENT_SAFE
THROTTLED_SAFE
PERMANENT_INPUT
PERMANENT_CONFIG
AMBIGUOUS_REMOTE_OUTCOME
DEADLINE_EXHAUSTED
RETRY_BUDGET_EXHAUSTED
```

Tên code do hệ thống tự thiết kế. Cần lưu cả lỗi gốc, quyết định retry và căn cứ an toàn để điều tra; không chỉ log “attempt failed”.

AWS mô tả retry có thể khuếch đại tải và timeout không chứng minh side effect chưa xảy ra; idempotency cần được thiết kế cho operation có tác động. [Timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

## 4. Timeout và deadline không cùng phạm vi

### 4.1. Các đồng hồ thường gặp

| Giới hạn | Bắt đầu/kết thúc ở đâu? | Bảo vệ điều gì? |
|---|---|---|
| Connection timeout | Lập kết nối theo semantics client | Tránh chờ kết nối quá lâu |
| Request/operation timeout | Một request hoặc operation | Giới hạn chờ một lần gọi |
| Attempt execution timeout | Một lần chạy task | Worker/task không chiếm mãi tài nguyên |
| Queue/admission deadline | Chờ được chạy | Tránh công việc quá cũ vẫn bắt đầu |
| Logical task deadline | Từ eligible tới kết thúc mọi attempts | Ngân sách end-to-end |
| Pipeline/data deadline | Toàn chuỗi tới công bố dữ liệu | Tính kịp thời của sản phẩm dữ liệu |
| Cleanup/reconcile budget | Dừng/kiểm tra tác động còn lại | Không bỏ tài nguyên hoặc kết quả mơ hồ |

Cần đọc semantics client: read timeout có thể giới hạn khoảng chờ một lần đọc, không phải tổng thời gian tải mọi bytes. Connection timeout cũng chưa chắc bao gồm mọi bước DNS/TLS theo cách giống nhau ở mọi client.

Thiết kế nên có operation deadline xuyên suốt, không suy nó từ tên tham số `timeout`.

### 4.2. Ngân sách giả lập cho một logical partition task

Bài dùng policy P cho **một** công việc orders/P01:

| Tham số | Giá trị học tập |
|---|---:|
| Deadline từ lúc task đủ điều kiện chạy | 300 giây |
| Queue/admission budget ban đầu | 20 giây |
| Mỗi attempt tối đa | 30 giây |
| Số retries tối đa | 4 |
| Số attempts tối đa | 5 |
| Full-jitter backoff base | 2 giây |
| Hệ số nhân | 2 |
| Backoff cap | 16 giây |
| Cleanup/finalization reserve | 10 giây |

300 giây là deadline của **một logical task**, không tự là deadline toàn batch nhiều partitions.

Một cấu hình client minh họa có thể là connection timeout 2 giây và tổng operation timeout 20 giây, nằm trong attempt 30 giây. Các phần parse/checkpoint/commit của attempt cũng phải có ngân sách; không để mỗi substep tự dùng đủ 30 giây rồi cộng lại vượt attempt.

Các giá trị này cần thay bằng số đo và yêu cầu của hệ thật; không là khuyến nghị mặc định cho mọi Spark/dbt/API task.

### 4.3. Tính upper envelope

Với năm attempts và bốn khoảng chờ có caps 2, 4, 8, 16 giây:

```text
attempt runtime tối đa = 5 × 30 = 150 giây
backoff tối đa         = 2 + 4 + 8 + 16 = 30 giây
queue budget           = 20 giây
cleanup reserve        = 10 giây

envelope = 20 + 150 + 30 + 10 = 210 giây
deadline = 300 giây
phần còn lại = 90 giây
```

Đây là envelope của mô hình khi các giả định được giữ. Scheduler delays giữa retries, Retry-After dài hơn cap, chờ pool lần sau, retry của SDK, startup và cleanup thực tế có thể làm ngân sách tăng.

Nếu queue budget không được enforce, không được tuyên bố 210 giây là cam kết wall time. Có thể viết đầy đủ:

```text
T_end_to_end =
    tổng thời gian queue/admission
  + tổng runtime các attempts
  + tổng backoff
  + startup/dispatch overhead chưa nằm trong runtime
  + cleanup/reconcile/finalization
```

Không cộng một khoảng overhead hai lần nếu nó đã được tính trong attempt runtime.

### 4.4. Deadline phải sống qua retry

Mỗi attempt không được tạo mới deadline 300 giây rồi quên thời gian đã dùng. Deadline logic cần lưu bền vững theo operation key.

Trong cùng process, đo thời gian trôi bằng monotonic clock. Khi chuyển worker/restart, cần persisted deadline/budget theo contract phù hợp; giá trị monotonic cục bộ không được đem so trực tiếp giữa hai máy.

Trước mỗi attempt hoặc request:

```text
remaining = logical_deadline − now
usable = remaining − cleanup_reserve
attempt_timeout = min(configured_attempt_timeout, usable)
```

Nếu usable không đủ cho một lần thử có ích, dừng theo policy. Request timeout bên trong cũng cần giảm theo phần còn lại, thay vì luôn reset về 20 giây.

Khi deadline thuộc toàn pipeline, cần chừa thời gian cho quality checks và publish downstream. Một extraction thành công ở giây 299 không cứu được pipeline nếu còn transform mất nhiều phút.


## 5. Backoff có cap, jitter và ngân sách retry

### 5.1. Công thức không mơ hồ về chỉ số

Gọi j = 1 là khoảng chờ trước retry đầu tiên:

```text
cap_j = min(max_delay, base_delay × multiplier^(j − 1))
```

Với policy P:

| Retry chuẩn bị chạy | Cap không jitter |
|---|---:|
| Retry 1, trước attempt 2 | 2 giây |
| Retry 2, trước attempt 3 | 4 giây |
| Retry 3, trước attempt 4 | 8 giây |
| Retry 4, trước attempt 5 | 16 giây |

Exponential backoff giảm tần suất gọi lại sau chuỗi lỗi. Cap tránh thời gian chờ tăng vô hạn; số retries và deadline vẫn cần giới hạn riêng.

Một cap 16 giây không có nghĩa “sẽ luôn thử lại mãi mỗi 16 giây”.

### 5.2. Full jitter của policy P

Policy P chọn:

```text
delay_j ~ Uniform(0, cap_j)
```

Ví dụ lấy u = 0,5 trong test để dễ tính:

```text
delay_j = u × cap_j
→ 1, 2, 4, 8 giây
```

Đây là một lựa chọn sample để kiểm thử, không là full jitter ngẫu nhiên thật ở mọi lần chạy. Kỳ vọng tổng bốn khoảng chờ khi tất cả retries được dùng là:

```text
(2 + 4 + 8 + 16) / 2 = 15 giây
```

15 giây là **giá trị kỳ vọng**, không là upper bound. Dự toán deadline cần dùng bound phù hợp hoặc kiểm tra remaining budget ở runtime.

Jitter giúp các callers không đồng loạt retry theo cùng nhịp. Các biến thể full/equal/decorrelated jitter có phân bố khác nhau; không chỉ bật một cờ có tên “exponential” rồi mặc nhiên coi là full jitter. [Các biến thể exponential backoff và jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/).

Trong test có thể dùng seed/sample cố định để tái lập. Trong production không khởi tạo mọi worker bằng cùng seed rồi vô tình làm chúng retry đồng bộ. Retry due time đã chọn cần được lưu/tuân thủ nhất quán nếu scheduler đánh giá lại cùng một retry intent.

### 5.3. Tôn trọng Retry-After mà không phá deadline

HTTP Retry-After có thể là số giây hoặc HTTP-date. [RFC 9110, Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3).

Với server hint hợp lệ, policy bài chọn:

```text
client_delay = full-jitter sample
actual_delay = max(client_delay, server_requested_delay)
```

Ví dụ cap của retry thứ hai là 4 giây, sample bằng 2 giây nhưng server yêu cầu chờ 5 giây: chờ ít nhất 5 giây theo policy này.

Không áp cap client 16 giây để cắt server hint 60 giây xuống 16. Nếu 60 giây không vừa remaining deadline, dừng hoặc chuyển lịch theo cơ chế đã định; không reset deadline âm thầm để tiếp tục.

Với HTTP-date cần xử lý UTC/clock skew và thời điểm nhận. Header sai hoặc thiếu phải có fallback/log rõ, không giả mọi lần đều là 0 giây. Code mô phỏng phía sau chỉ nhận hint đã chuẩn hóa thành giây, không là HTTP header parser.

### 5.4. Retry ở nhiều tầng làm nhân số calls

Giả sử:

```text
orchestrator: 4 retries → 5 attempts
SDK bên trong mỗi attempt: 2 retries → 3 calls tối đa
```

Khi mọi lần đều lỗi:

```text
5 × 3 = 15 calls tới hệ đích
```

Nếu chỉ nhìn `retries=4` ở scheduler, ta đã đánh giá thiếu tải và thời gian.

Lập bảng ownership:

| Tầng | Phạm vi retry | Điều cần biết |
|---|---|---|
| SDK/client | Một request | Đếm calls, timeout, backoff và idempotency |
| Task/operator | Một unit công việc | Phần nào được làm lại? Có checkpoint không? |
| DAG/workflow | Một chuỗi tasks | Có lặp các side effects đã hoàn tất không? |
| Người vận hành/backfill | Một input interval/generation | Identity và scope đầu ra có thay đổi không? |

Có thể giao retry cho một tầng chính và tắt/giảm ở tầng khác. Nếu vẫn có nhiều tầng, đưa toàn bộ vào budget và quan sát. Không có một giá trị retries phù hợp cho mọi lỗi ở mọi tầng.

### 5.5. Retry budget toàn dịch vụ

Giới hạn attempts của từng task chưa bảo vệ dependency khi hàng nghìn tasks cùng lỗi.

Một lớp bảo vệ có thể cấp ngân sách retry theo dependency/account, ví dụ token budget hoặc tỷ lệ retry tối đa theo lưu lượng đã đo. Khi cạn, fail/requeue có kiểm soát thay vì mọi task tiếp tục dùng hết local attempts.

Budget retry khác rate limit tổng:

- Rate limit tính cả requests đầu và retries.
- Retry budget giới hạn phần tải phát sinh vì thử lại.
- Concurrency giới hạn số đang in-flight.
- Deadline giới hạn thời gian một công việc còn hữu ích.

Các cơ chế phải phối hợp; jitter một mình không sửa được giới hạn tài nguyên đặt quá cao.

## 6. Timeout phải gắn với dừng và đối soát

### 6.1. Caller ngừng chờ chưa chắc server ngừng chạy

Một task có execution timeout 30 giây có thể bị đánh dấu lỗi, nhưng external Spark job vẫn chiếm executors. Nếu task retry submit thêm job, tải thật có thể vượt xa task concurrency mà scheduler nhìn thấy.

Tương tự, hủy một future/thread wrapper không bảo đảm lời gọi blocking bên trong đã dừng. Cần hiểu cancellation semantics của client, process và remote service được dùng.

Protocol phù hợp thường gồm:

```text
timeout/cancel
    → gửi yêu cầu dừng nếu được hỗ trợ
    → lưu external identity và trạng thái chưa rõ
    → kiểm tra đã dừng/đã commit/còn chạy
    → reattach, reconcile hoặc cho retry an toàn
```

Không đánh dấu “đã dọn sạch” chỉ vì đã gửi một cancel request.

### 6.2. Một state machine cho logical operation

```text
READY
  → ADMITTED
  → RUNNING
      → SUCCESS
      → PERMANENT_FAILURE
      → SAFE_TRANSIENT_FAILURE
          → RELEASE_ATTEMPT_RESOURCES
          → BACKOFF
          → CHECK_DEADLINE_AND_ADMISSION
          → RUNNING lần tiếp theo
      → AMBIGUOUS_OUTCOME
          → RECONCILE
              → đã commit: xác nhận kết quả
              → còn chạy: reattach/poll/cancel theo policy
              → chắc chưa thực hiện và còn budget: retry
              → chưa xác định được: giữ trạng thái cần xử lý
```

Reconcile không là một retry ghi dữ liệu mù. Nó là bước xác định trạng thái của cùng operation.

Nếu còn remote job in-flight, resource accounting cần tiếp tục phản ánh nó. Không chỉ release pool slot rồi quên job; có thể cần remote-job lease/limiter do hệ đích hoặc lớp admission quản lý.

### 6.3. Cleanup có thời hạn và bằng chứng

Cleanup có thể gồm đóng connection, abort transaction, hủy job, xóa staging của attempt chưa công bố hoặc giải phóng permit.

Không xóa dữ liệu đã commit chỉ vì caller timeout. Muốn xóa staging phải xác định ownership bằng operation/attempt ID và biết nó chưa được publish.

Nếu cleanup cũng timeout, lưu trạng thái và identity để reconciler tiếp tục. Khoản reserve 10 giây của policy P là giả định mô hình, không bảo đảm mọi hệ từ xa chấp hành lệnh dừng trong 10 giây.

### 6.4. Lease, lock và fencing giải quyết vấn đề khác idempotency

- Idempotency ngăn lặp cùng tác động.
- Lock/lease ngăn hai writers cùng chiếm quyền trên một partition.
- Fencing token/version giúp hệ đích từ chối writer cũ khi lease đã hết và writer mới được cấp quyền.

Một worker bị treo có thể tiếp tục ghi sau khi scheduler cho attempt mới chạy. Chỉ có lease timeout mà không kiểm tra fencing ở nơi commit có thể chưa đủ chống stale writer.

Không dùng `max_active_runs=1` của một DAG như lock toàn hệ thống cho cùng partition; một DAG khác hoặc manual job vẫn có thể ghi đích đó.

## 7. Giới hạn chạy đồng thời theo tài nguyên thật

### 7.1. Concurrency khác throughput và rate

Concurrency C là số operations đang hoạt động cùng lúc. Rate là số starts/requests theo thời gian.

Ví dụ giả lập, nếu bốn requests đồng thời đều mất trung bình 0,1 giây, chúng có thể tạo khoảng:

```text
4 / 0,1 = 40 requests/giây
```

Con số chỉ minh họa ở trạng thái ổn định với giả định đơn giản, không là benchmark. Nó cho thấy concurrency 4 không tự đáp ứng một ngân sách tốc độ 5 requests/giây.

Nếu dependency có cả in-flight cap và rate quota, cần cả semaphore/permit lẫn rate limiter. Token-bucket burst policy, fixed-window và sliding-window quota không hoàn toàn giống nhau; chọn theo contract của dịch vụ.

### 7.2. Task concurrency chưa là request concurrency

Giả sử scheduler chạy tối đa bốn tasks, mỗi task mở ba requests song song:

```text
4 tasks × 3 requests/task = 12 requests in-flight
```

Nếu API chỉ cho bốn in-flight operations, task cap 4 chưa đủ. Cần giới hạn client hoặc shared limiter để **mọi** request trong nhóm đều đi qua cùng admission contract.

Một semaphore local trong mỗi process không là semaphore global. Bốn workers, mỗi worker có semaphore 4, có thể cho tới 16 operations nếu không có giới hạn chung khác.

Phạm vi limiter nên theo tài nguyên bị bảo vệ: API account, endpoint quota, database/warehouse, Spark cluster hoặc partition writer.

### 7.3. Pool có trọng số

Giả sử warehouse pool có 8 slots:

```text
light task: 1 slot
heavy task: 2 slots
```

Các tổ hợp hợp lệ về slot:

```text
4 heavy                       = 8 slots
3 heavy + 2 light              = 8 slots
2 heavy + 4 light              = 8 slots
```

Không suy task heavy thật sự dùng đúng gấp đôi CPU của light. Weight là quy ước admission cần hiệu chỉnh bằng đo đạc.

Điều kiện tổng quát:

```text
sum(weight của tasks đang được phép chạy) <= pool_capacity
```

Task xin nhiều slots hơn cả pool có thể không bao giờ được admit. Cấu hình phải phát hiện điều đó, không để nó chờ mãi rồi bị hiểu là thiếu worker.

### 7.4. Nhiều giới hạn cùng áp dụng

Một task chỉ được chạy khi mọi giới hạn liên quan đều cho phép:

```text
executor/worker capacity
AND DAG/task concurrency
AND dependency pool/permit
AND rate limit
AND partition ownership nếu cần
AND remaining deadline
```

Giới hạn chặt nhất có thể là bottleneck, nhưng không cộng hoặc nhân các caps tùy ý. Một DAG có cap 6 không có nghĩa mỗi loại task đều được chạy 6, và một pool dùng chung có thể còn bị DAG khác chiếm.

Nếu một task phải giữ nhiều tài nguyên, tránh chuỗi acquire gây deadlock: task A giữ warehouse chờ API trong khi task B giữ API chờ warehouse. Có thể tách phases, dùng admission nguyên tử cho nhiều resource hoặc thống nhất thứ tự acquire cùng timeout/release policy.

### 7.5. Backfill và lịch định kỳ cần chia sẻ công bằng

Backfill có thể tạo hàng nghìn runnable tasks. Nếu chỉ tăng max_active_runs, nó có thể chiếm hết API/warehouse capacity và làm báo cáo định kỳ trễ.

Thiết kế cần quota/priority/fair scheduling rõ cho workload thường và backfill, cùng tổng giới hạn dependency không đổi. Tăng worker không tăng quota của API.

Queue length, oldest queue age và deadline còn lại giúp quyết định có admit thêm hay cần giảm batch size. Một hàng đợi không giới hạn chỉ chuyển quá tải từ server sang dữ liệu bị trễ.


## 8. Lab mô phỏng retry budget không gọi mạng

### 8.1. Phạm vi mô phỏng

Code Python thuần dưới đây dùng đồng hồ giả lập và outcomes do test cung cấp. Không sleep, không gửi request và không ghi file.

Mô hình kiểm tra:

- Năm attempts tối đa từ bốn retries.
- Full jitter qua các sample được truyền vào.
- Retry-After đã chuẩn hóa.
- Fail nhanh với lỗi permanent.
- Không retry mù khi kết quả mơ hồ hoặc attempt timeout.
- Deadline và reserve trước khi thử tiếp.

Đây không là implementation cancellation, rate limiter, distributed lock hoặc idempotency store production. Mô phỏng chỉ có queue wait ban đầu; scheduling/pool wait giữa retries của hệ thật cần cộng riêng.

### 8.2. Code tự chứa

```python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Policy:
    deadline: float = 300.0
    initial_queue_wait: float = 20.0
    attempt_timeout: float = 30.0
    max_retries: int = 4
    base_delay: float = 2.0
    multiplier: float = 2.0
    max_delay: float = 16.0
    cleanup_reserve: float = 10.0
    minimum_useful_attempt: float = 5.0


@dataclass(frozen=True)
class Outcome:
    kind: str
    duration: float
    retry_after: float = 0.0


def backoff_cap(policy, retry_index):
    assert retry_index >= 1
    return min(
        policy.max_delay,
        policy.base_delay
        * policy.multiplier ** (retry_index - 1),
    )


def simulate(outcomes, policy=Policy(), jitter_samples=(0.5,)):
    assert policy.max_retries >= 0
    assert policy.attempt_timeout > 0
    assert policy.minimum_useful_attempt > 0
    assert policy.cleanup_reserve >= 0
    assert (
        policy.initial_queue_wait + policy.cleanup_reserve
        <= policy.deadline
    )
    assert jitter_samples
    assert all(0.0 <= value <= 1.0 for value in jitter_samples)

    now = policy.initial_queue_wait
    attempts = 0
    trace = [("QUEUE_FINISHED", now)]
    max_attempts = policy.max_retries + 1

    def finish(status):
        # Mô hình giả định finalization dùng đúng reserve.
        # Hệ thật phải đo/giới hạn cleanup riêng.
        finished_at = now + policy.cleanup_reserve
        trace.append(("FINISH", status, finished_at))
        return {
            "status": status,
            "attempts": attempts,
            "finished_at": finished_at,
            "trace": trace,
        }

    for outcome in outcomes:
        if attempts >= max_attempts:
            return finish("RETRY_BUDGET_EXHAUSTED")

        usable = policy.deadline - now - policy.cleanup_reserve
        if usable < policy.minimum_useful_attempt:
            return finish("DEADLINE_NO_ATTEMPT")

        attempt_limit = min(policy.attempt_timeout, usable)
        attempts += 1
        trace.append(
            ("START", attempts, now, "limit", attempt_limit)
        )

        assert outcome.duration >= 0
        assert outcome.retry_after >= 0
        now += min(outcome.duration, attempt_limit)

        if outcome.duration > attempt_limit:
            trace.append(("ATTEMPT_TIMEOUT", attempts, now))
            return finish("RECONCILE_REQUIRED")

        if outcome.kind == "success":
            return finish("SUCCESS")

        if outcome.kind == "permanent":
            return finish("PERMANENT_FAILURE")

        if outcome.kind == "ambiguous":
            return finish("RECONCILE_REQUIRED")

        if outcome.kind not in (
            "transient_safe",
            "throttled_safe",
        ):
            raise ValueError("Unknown outcome kind")

        trace.append(("SAFE_FAILURE", attempts, outcome.kind, now))

        if attempts == max_attempts:
            return finish("RETRY_BUDGET_EXHAUSTED")

        # Sau attempt 1, chuẩn bị retry_index 1.
        retry_index = attempts
        cap = backoff_cap(policy, retry_index)
        sample = jitter_samples[
            (retry_index - 1) % len(jitter_samples)
        ]
        client_delay = sample * cap
        delay = max(client_delay, outcome.retry_after)

        # Không cắt server hint để chen thêm một attempt.
        required = (
            delay
            + policy.minimum_useful_attempt
            + policy.cleanup_reserve
        )
        if now + required > policy.deadline:
            return finish("DEADLINE_NO_RETRY")

        trace.append(
            ("BACKOFF", retry_index, "seconds", delay,
             "next_eligible", now + delay)
        )
        now += delay

    return finish("SCRIPT_EXHAUSTED")


if __name__ == "__main__":
    policy = Policy()
    caps = [
        backoff_cap(policy, retry_index)
        for retry_index in range(1, policy.max_retries + 1)
    ]
    assert caps == [2.0, 4.0, 8.0, 16.0]

    envelope = (
        policy.initial_queue_wait
        + (policy.max_retries + 1) * policy.attempt_timeout
        + sum(caps)
        + policy.cleanup_reserve
    )
    assert envelope == 210.0
    assert envelope <= policy.deadline

    recovered = simulate([
        Outcome("transient_safe", duration=2),
        Outcome("throttled_safe", duration=1, retry_after=5),
        Outcome("success", duration=3),
    ])
    assert recovered["status"] == "SUCCESS"
    assert recovered["attempts"] == 3
    assert recovered["finished_at"] == 42.0

    permanent = simulate([
        Outcome("permanent", duration=1),
        Outcome("success", duration=1),
    ])
    assert permanent["status"] == "PERMANENT_FAILURE"
    assert permanent["attempts"] == 1

    ambiguous = simulate([
        Outcome("ambiguous", duration=2),
        Outcome("success", duration=1),
    ])
    assert ambiguous["status"] == "RECONCILE_REQUIRED"
    assert ambiguous["attempts"] == 1

    timed_out = simulate([
        Outcome("transient_safe", duration=45),
        Outcome("success", duration=1),
    ])
    assert timed_out["status"] == "RECONCILE_REQUIRED"
    assert timed_out["attempts"] == 1
    assert timed_out["finished_at"] == 60.0

    exhausted = simulate([
        Outcome("transient_safe", duration=1)
        for _ in range(5)
    ])
    assert exhausted["status"] == "RETRY_BUDGET_EXHAUSTED"
    assert exhausted["attempts"] == 5
    assert exhausted["finished_at"] == 50.0

    little_time = simulate(
        [Outcome("transient_safe", duration=29)],
        policy=replace(policy, deadline=60),
    )
    assert little_time["status"] == "DEADLINE_NO_RETRY"
    assert little_time["attempts"] == 1
    assert little_time["finished_at"] == 59.0

    long_hint = simulate([
        Outcome("throttled_safe", duration=1, retry_after=400),
    ])
    assert long_hint["status"] == "DEADLINE_NO_RETRY"
    assert long_hint["attempts"] == 1

    for label, result in [
        ("recovered", recovered),
        ("permanent", permanent),
        ("ambiguous", ambiguous),
        ("timed_out", timed_out),
        ("exhausted", exhausted),
        ("little_time", little_time),
        ("long_hint", long_hint),
    ]:
        print(label, result["status"], result["attempts"])
        print(result["trace"])
```

### 8.3. Giải thích case phục hồi

Timeline kỳ vọng:

```text
t=20: hết queue wait, bắt đầu attempt 1
t=22: lỗi transient_safe sau 2 giây
       cap2, sample0.5 → chờ1
t=23: bắt đầu attempt 2
t=24: throttled_safe sau 1 giây
       client delay2, server hint5 → chờ5
t=29: bắt đầu attempt 3
t=32: thành công sau 3 giây
t=42: hoàn tất finalization 10 giây của mô hình
```

Số 42 là kỳ vọng của đồng hồ giả lập, không là số đo latency thực.

Case `timed_out` cố tình ghi kind ban đầu là transient_safe nhưng duration vượt attempt limit. Caller đã mất kết quả khi hết hạn, nên model chuyển sang RECONCILE_REQUIRED thay vì tin một nhãn lỗi để retry ghi dữ liệu.

Case `little_time` đã dùng 20 + 29 = 49 giây trong deadline 60. Reserve cần 10 giây; không còn đủ chờ 1 giây rồi chạy tối thiểu 5 giây. Model dừng và finalization tới giây 59, không reset deadline.

### 8.4. Điều cần kiểm tra thêm khi triển khai thật

Để chuyển model thành code dự án cần thêm:

- Error classifier dựa trên contract và trạng thái side effect.
- Persisted logical key/deadline/retry budget.
- Client timeout/cancellation có semantics đã kiểm tra.
- Durable idempotency hoặc commit/reconcile protocol.
- Shared admission/rate limit theo dependency.
- Theo dõi external job vẫn chạy sau worker timeout.
- Instrumentation và failure injection trên runtime.

Assertions của model không chứng minh các phần đó đã tồn tại.

## 9. Ánh xạ vào Apache Airflow

### 9.1. Phạm vi phiên bản và các field

Ví dụ dùng phạm vi **Apache Airflow 2.10.5**. Đây là phiên bản cố định để giải thích API, không là tuyên bố phiên bản mới nhất.

`retries`, `retry_delay`, `retry_exponential_backoff`, `max_retry_delay`, `execution_timeout`, `pool`, `pool_slots` và `max_active_tis_per_dag` là các tham số của task/operator trong phạm vi này. [BaseOperator Airflow 2.10.5](https://raw.githubusercontent.com/apache/airflow/2.10.5/airflow/models/baseoperator.py).

Mẫu dưới gắn vào một DAG đã có trong dự án. `load_partition_once` là callable cần triển khai theo contract của hệ đích, không được định nghĩa trong đoạn cấu hình này; đây **không phải DAG chạy độc lập**.

```python
from datetime import timedelta
from airflow.operators.python import PythonOperator

load_partition = PythonOperator(
    task_id="load_partition",
    python_callable=load_partition_once,
    op_kwargs={
        "dataset": "orders",
        "partition": "P01",
        "snapshot": "snapshot_v7",
        "generation": "g3",
    },
    retries=4,
    retry_delay=timedelta(seconds=2),
    retry_exponential_backoff=True,
    max_retry_delay=timedelta(seconds=16),
    execution_timeout=timedelta(seconds=30),
    pool="orders_api",
    pool_slots=1,
    max_active_tis_per_dag=4,
)
```

Pool `orders_api` phải được tạo với capacity phù hợp, chẳng hạn 4 slots cho ca giả lập task gọi tối đa một remote operation đồng thời. Không có lời gọi tool nào trong tài liệu đã tạo pool hoặc triển khai DAG.

Nếu callable dùng SDK tự retry, phải tính thêm calls/budget của SDK hoặc chủ động cấu hình ownership. Nếu callable sleep trong khi retry nội bộ, worker và pool slot của task có thể vẫn bị giữ.

### 9.2. Execution timeout không là deadline logical task

Trong Airflow 2.10.5, `execution_timeout` giới hạn mỗi execution; vượt hạn phát sinh `AirflowTaskTimeout`. Nó không tự là deadline gồm mọi retries và mọi lần queue. [Timeouts của Airflow tasks](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/tasks.html#timeouts).

Với retries = 4, một task có thể có năm executions. Đặt execution_timeout 30 giây không làm toàn logical task giới hạn 30 giây.

Deadline 300 giây của policy P vẫn cần được kiểm tra bằng metadata/budget logic của dự án. Đặt lại deadline khi task được clear/requeue sẽ thay contract; nếu vẫn là cùng operation, phải xét thời gian và retry budget đã dùng.

Thông báo vi phạm thời gian hoàn thành và cơ chế dừng task là hai việc khác nhau. Không thay timeout bằng một cảnh báo rồi kỳ vọng runtime bị chặn.

### 9.3. Backoff Airflow không là full jitter của model

Airflow 2.10.5 tính retry due time với exponential backoff có thành phần hash theo task instance và cap. Nó không phải phép lấy Uniform(0, cap) ở policy P. [Hàm next_retry_datetime](https://airflow.apache.org/docs/apache-airflow/2.10.5/_modules/airflow/models/taskinstance.html#TaskInstance.next_retry_datetime).

Vì vậy mẫu Airflow không bảo đảm waits chính xác 1, 2, 4, 8 hoặc caps theo cùng cách model. `retry_delay` là cơ sở tính lịch retry, không là lời hứa task bắt đầu đúng sau từng ấy giây.

Một bound đơn giản, bảo thủ cho **phần delay đã cấu hình** khi tối đa bốn retries và cap 16 là:

```text
4 × 16 = 64 giây
```

Nếu dùng cùng runtime/queue/finalization giả lập:

```text
20 + 5 × 30 + 64 + 10 = 244 giây
```

244 không gồm mọi scheduler/pool delay giữa retries, startup hoặc server hints ngoài model. Nó cũng không là actual elapsed time. Cần kiểm tra deadline ở runtime và đo queue age, thay vì tuyên bố Airflow thực thi đúng envelope full-jitter 210.

`max_retry_delay` không tự đọc và xử lý Retry-After từ HTTP response. Callable/operator chuyên biệt cần áp contract đó; đừng giả một field backoff đã bao gồm server hint.

### 9.4. Các tầng concurrency trong Airflow

| Cấu hình | Phạm vi cần hiểu |
|---|---|
| DAG max_active_runs | Số active runs của DAG theo scheduler |
| DAG max_active_tasks | Task instances chạy đồng thời cộng trên các runs của DAG |
| Task max_active_tis_per_dag | Giới hạn instances của task đó qua các DAG runs |
| pool/pool_slots | Admission theo pool dùng chung giữa các tasks gắn pool |
| Executor/worker capacity | Năng lực chạy process/tasks của deployment |
| Client/shared limiter | Số requests/rate thực tới dependency |

`max_active_tasks` tính trên các DAG runs, không phải mỗi run được thêm một ngân sách riêng. [Configuration reference Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/configurations-ref.html#max-active-tasks-per-dag).

Pools cho phép gán tasks vào một nhóm slots và dùng `pool_slots` làm weight. Cấu hình pool còn quyết định có tính deferred tasks vào occupied slots hay không; cần kiểm tra khi một task nhường worker nhưng remote work vẫn tồn tại. [Pools Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/administration-and-deployment/pools.html).

Một task PythonOperator thông thường không tự biến thành distributed rate limiter. Pool cũng không khóa partition chống writer ngoài nhóm tasks đã gắn pool.

### 9.5. Fail nhanh và đối soát trong callable

Với lỗi đã biết không thể sửa bằng retry cùng input/config, Airflow có `AirflowFailException` để fail bỏ qua số retries còn lại. [Special exceptions của Airflow](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/tasks.html#special-exceptions).

Callable có thể phân chia trách nhiệm:

```text
permanent input/config:
    ghi reason/audit → fail không retry mù

safe transient:
    raise lỗi để cơ chế retry đã chọn xử lý

ambiguous remote outcome:
    lưu operation/external identity
    chuyển workflow sang reconcile
    ngăn automatic resubmit không an toàn
```

Reconcile có thể là task/process riêng có giới hạn đọc/poll/cancel. Nếu task điều phối được đánh dấu failed để chuyển xử lý, điều đó chưa chứng minh tác động nghiệp vụ ở hệ đích failed; audit phải giữ trạng thái “chưa rõ” cho tới khi xác minh.

Không catch mọi exception rồi return success chỉ để DAG xanh. Không để task downstream publish một partition chưa được xác nhận commit và kiểm tra chất lượng.


## 10. Idempotency cho các loại tác vụ dữ liệu

### 10.1. Thu thập từ API

Một GET phân trang không tự bảo đảm dataset lặp lại giống nhau nếu nguồn đang đổi. Ngoài retry an toàn cho request đọc, cần cursor/snapshot contract, watermark nguồn hoặc cách dedup dữ liệu thu được.

Nếu retry trang 3 nhưng ghi append lại cả trang 1–2, pipeline có thể trùng rows dù API chỉ được đọc. Tách identity của request với identity record đầu ra.

Lưu checkpoint sau khi đầu ra tương ứng đã commit theo protocol. Checkpoint trước commit có thể làm mất dữ liệu; commit trước checkpoint cần dedup/idempotent replay để tránh trùng.

### 10.2. Tải vào lakehouse/warehouse

Một protocol học tập:

```text
operation_key cố định
    → ghi staging riêng cho attempt
    → validate schema/count/checksum theo contract
    → commit/publish một version theo logical operation
    → xác nhận ledger đã commit
```

Các bước commit/ledger phải được thiết kế với tính nguyên tử hoặc cơ chế đối soát phù hợp hệ đích. Không mặc nhiên coi hai lệnh riêng “publish rồi ghi success” là transaction.

Nếu phản hồi publish bị mất, retry query version/operation đã công bố. Không xóa partition hiện hành rồi append lại mù.

Dọn staging chỉ khi xác định nó thuộc attempt chưa publish hoặc không còn được tham chiếu. Row count đúng một mình không chứng minh nội dung đúng; kiểm tra theo yêu cầu dữ liệu.

### 10.3. Chạy Spark job

Task điều phối nên giữ submission identity, external application/job ID và output generation. Retry reattach/poll job hiện có nếu nó vẫn chạy hoặc đã hoàn tất.

Đặt timeout ở wrapper mà không hủy/đối soát external job có thể tạo orphan jobs. Ngay cả khi pool task đã có chỗ trống, remote executors vẫn có thể bận.

Output overwrite/merge không tự an toàn trước hai writers đồng thời. Cần generation/version/ownership và commit contract của định dạng lưu trữ hoặc warehouse đang dùng.

### 10.4. Chạy dbt và kiểm tra chất lượng

Retry transform với cùng input snapshot có thể an toàn nếu model được thiết kế replacement/merge đúng khóa, nhưng không suy điều đó từ tên công cụ.

Một incremental model append rows mỗi lần chạy có thể trùng nếu operation không idempotent. Hook gọi side effects cũng cần xét riêng, kể cả transform SQL lặp lại được.

Quality check fail vì dữ liệu không đạt contract không nên bị coi mặc định là network transient. Nếu chất lượng chỉ đạt sau khi nguồn cập nhật, cần thể hiện việc chờ dữ liệu/phiên bản đầu vào mới, không lặp vô hạn cùng snapshot.

Publish chỉ dựa vào output đã xác nhận và checks yêu cầu. Retry toàn DAG không được gửi lại notification, export hoặc update bảng downstream một cách mù.

### 10.5. Retry unit càng nhỏ càng cần checkpoint đúng

Retry một request có thể ít tốn hơn retry toàn partition. Retry một partition ít tốn hơn retry toàn batch. Nhưng chia nhỏ mà checkpoint sai có thể tạo kết quả thiếu hoặc trùng.

Chọn retry unit theo ranh giới có thể xác nhận commit:

```text
request/page → chunk/file → partition → dataset generation
```

Mỗi ranh giới cần identity và trạng thái đủ để biết đã hoàn tất. Không lặp toàn pipeline chỉ vì một task cuối thất bại nếu upstream outputs đã được công nhận và có thể tái sử dụng an toàn.

## 11. Quan sát hệ thống theo đúng loại thời gian và tải

### 11.1. Các timestamps nên có

```text
logical_operation_created_at
eligible_at
queued_at
attempt_started_at
attempt_finished_at
retry_eligible_at
actual_next_attempt_started_at
logical_finished_at
publication_committed_at
```

Từ đó tách:

- Queue/admission wait.
- Runtime từng attempt.
- Backoff dự kiến.
- Chậm thêm do scheduler/pool sau khi đã đủ điều kiện retry.
- Cleanup/reconcile duration.
- Độ trễ tới dữ liệu được công bố và kiểm tra.

Chỉ đo runtime của attempt thành công cuối sẽ bỏ qua phần lớn thời gian của một logical task đã retry nhiều lần.

### 11.2. Metrics đủ để phát hiện retry storm

| Nhóm | Metrics gợi ý |
|---|---|
| Retry | Attempts/logical task, retry reason, exhausted count |
| Tải dependency | In-flight requests/jobs, request rate, throttle count |
| Thời gian | Queue age, attempt duration, logical elapsed, deadline remaining |
| State chưa rõ | Reconcile backlog, oldest ambiguous operation, orphan jobs |
| Đầu ra | Commits theo operation key, duplicate suppressions, conflicts |
| Chất lượng | Partitions publish hợp lệ, checks fail, freshness lag |
| Tài nguyên | Pool used/queued, worker utilization, remote capacity |

Tỷ lệ `attempts / logical_operations` phản ánh khuếch đại ở tầng task. Nếu SDK tự retry, cần metric request attempts riêng; hai tỷ lệ không cùng grain.

Các IDs có cardinality cao nên đặt trong logs/traces hoặc kho audit phù hợp. Không gắn mọi operation key thành label metric vô hạn rồi tạo thêm vấn đề vận hành.

### 11.3. Log một quyết định, không chỉ lỗi

Ví dụ log cấu trúc:

```json
{
  "dataset": "orders",
  "partition": "P01",
  "snapshot": "snapshot_v7",
  "generation": "g3",
  "attempt": 2,
  "failure_class": "THROTTLED_SAFE",
  "side_effect_state": "REPLAY_SAFE_BY_CONTRACT",
  "client_backoff_seconds": 2,
  "server_wait_seconds": 5,
  "chosen_delay_seconds": 5,
  "remaining_deadline_seconds": 276,
  "next_action": "RETRY_AFTER_ADMISSION"
}
```

Các số này khớp case mô phỏng ở giây 24. Delay 5 giây là điều kiện eligibility; khi tới giây 29 vẫn phải kiểm tra admission và deadline.

Không log credential, payload nhạy cảm hoặc token truy cập. Correlation key phục vụ lineage phải đủ truy vết nhưng không cần chứa toàn bộ dữ liệu nguồn.

### 11.4. Thành công sau retry có thể vẫn là tín hiệu xấu

Task success sau năm attempts có thể che API đang quá tải. Cần theo dõi tỷ lệ retry tăng, tail latency, queue age và external jobs còn chạy.

Nếu success rate cao nhưng deadline miss tăng, việc tăng retry có thể làm sản phẩm dữ liệu chậm hơn. Nếu throttling tăng theo concurrency, thêm workers có thể gây hại thay vì tăng throughput.

Cách phản ứng nên dựa vào nguyên nhân: giảm concurrency/rate, thay partitioning, sửa timeout quá ngắn, điều chỉnh nguồn hoặc sửa dữ liệu. Không mặc định tăng mọi giới hạn.

## 12. Kiểm thử policy bằng lỗi có chủ đích

### 12.1. Những điều cần chứng minh

| Tình huống đưa vào test | Kết quả cần quan sát |
|---|---|
| Lỗi transient an toàn rồi thành công | Đúng số attempts, delays và current output |
| Lỗi schema/config xác định | Fail nhanh, không dùng hết retries vô ích |
| Mất phản hồi sau commit | Reconcile tìm đúng kết quả; không tạo commit thứ hai |
| Remote job vẫn chạy khi wrapper timeout | Không submit job trùng; resource accounting còn đúng |
| Server hint lớn hơn cap client | Không retry sớm hơn hint; kiểm tra deadline |
| Deadline gần hết | Không reset budget hoặc bắt đầu work vô ích |
| Nhiều workers cùng lỗi | Jitter/rate/admission ngăn burst vượt contract |
| Hai attempts cùng logical key | Chỉ một tác động được công nhận; stale writer bị xử lý |
| Backfill chạy cùng lịch định kỳ | Không chiếm vượt tổng quota; queue/fairness quan sát được |
| Scheduler/worker restart | Logical key/deadline/remote identity không bị mất |

Test idempotency cần xem trạng thái thật ở hệ đích hoặc một fake có protocol tương đương; chỉ assert callable được gọi một lần không kiểm tra trường hợp phản hồi bị mất sau commit.

### 12.2. Fake clock và fake dependency giúp kiểm tra ngân sách

Dùng fake clock để kiểm tra chờ 1, 5 giây và deadline mà không bắt test sleep thật. Script outcomes như lab giúp tái lập error classification.

Với randomized jitter, kiểm tra bounds/distribution theo mục tiêu phù hợp; không assert một lịch ngẫu nhiên production phải giống sample cố định. Seed test chỉ phục vụ tái lập test.

Integration test vẫn cần xác nhận client timeout, cancellation, Airflow scheduling, pool admission và external status lookup. Mô phỏng không thể chứng minh mọi semantics runtime.

### 12.3. Ca batch để thấy queue budget khác attempt budget

Xét một **microcase giản lược riêng**:

```text
24 extraction tasks đều eligible tại t=0
mọi task thành công ngay lần đầu
mỗi task chiếm một permit đúng 30 giây
shared capacity = 4 permits
không overhead, không backoff, không giới hạn rate bổ sung
```

Nếu dispatch theo sáu đợt đủ bốn tasks:

```text
đợt 1: bắt đầu0,   kết thúc30
đợt 2: bắt đầu30,  kết thúc60
đợt 3: bắt đầu60,  kết thúc90
đợt 4: bắt đầu90,  kết thúc120
đợt 5: bắt đầu120, kết thúc150
đợt 6: bắt đầu150, kết thúc180
```

Batch hoàn tất trong 180 giây ở mô hình đơn giản. Nhưng bốn tasks cuối chờ tới 150 giây, vượt queue budget 20 giây của policy P nếu budget đó được áp cho mọi task từ t=0.

Không thể cùng tuyên bố “tất cả 24 tasks có queue wait dưới 20 giây” chỉ vì mỗi attempt mất tối đa 30 giây. Cần thay cách admission/eligibility, batch size, deadline hoặc capacity theo ràng buộc hệ đích.

Đây không là lời khuyên tăng quota lên 24. Hệ thật có thể giữ công việc ở backlog có quản lý rồi chỉ tạo eligible units theo năng lực, miễn end-to-end freshness vẫn được đo từ lúc nhu cầu dữ liệu phát sinh. Không đổi định nghĩa eligible để giấu dữ liệu trễ.

### 12.4. Những thay đổi cần kiểm tra lại

Đổi retries, timeout hoặc concurrency có thể tác động lẫn nhau:

```text
timeout ngắn hơn
    → nhiều timeout giả hơn
    → nhiều retries hơn
    → tải tăng
    → latency tăng
    → thêm timeout

concurrency cao hơn
    → nhiều in-flight hơn
    → dependency chậm/throttle
    → retries nhiều hơn
    → queue/backlog tăng
```

Đây là vòng phản hồi cần đo, không phải kết quả chắc chắn ở mọi workload. Thay từng nhóm tham số có chủ đích, quan sát request amplification, tail latency, throughput và chất lượng đầu ra trước khi mở rộng.


## 13. Bài tập tự làm

Dùng các giả định học tập trong bài. Không coi chúng là số đo hoặc cấu hình tối ưu của một hệ thống thật.

### Bài 1 — Đếm attempts và calls

Một task có 4 retries ở orchestrator. Mỗi execution dùng SDK có 2 retries cho cùng một request. Khi tất cả calls đều thất bại:

1. Tối đa có bao nhiêu task attempts?
2. Tối đa có bao nhiêu request calls ở SDK?
3. Vì sao chỉ ghi `retries=4` chưa đủ mô tả ngân sách?
4. Nếu mọi attempts cùng operation key, attempt number có nên nằm trong idempotency key không?

### Bài 2 — Tính budget và backoff

Với policy P: deadline 300, queue 20, attempt timeout 30, 4 retries, full-jitter base 2, multiplier 2, cap 16, cleanup reserve 10:

1. Liệt kê bốn backoff caps.
2. Tính tổng backoff upper bound và expected sum.
3. Tính envelope mô hình.
4. Với sample u=0,5, hai lỗi đầu có durations2 và1; lỗi thứ hai yêu cầu Retry-After5; attempt3 thành công sau3. Tính thời điểm bắt đầu/kết thúc mỗi attempt và logical finish theo mô hình.

### Bài 3 — Deadline gần hết

Vẫn policy P nhưng deadline 60. Sau queue 20, attempt1 lỗi transient_safe sau 29 giây. Jitter delay dự kiến 1 và minimum useful attempt 5.

Có nên bắt đầu retry không nếu cleanup reserve 10? Nếu có server hint 400 thì sao? Giải thích vì sao không cắt hint cho vừa deadline.

### Bài 4 — Timeout và remote outcome

Task submit Spark job, hệ từ xa nhận job nhưng phản hồi tới worker bị mất. Task timeout 30 giây rồi scheduler chuẩn bị retry.

Nêu dữ liệu cần lưu/tra cứu và hành động tiếp theo. Tại sao `execution_timeout=30` cùng pool 4 không đủ chứng minh có tối đa bốn remote jobs? Vì sao không thể xóa output chỉ từ lỗi timeout?

### Bài 5 — Concurrency, rate và pool weight

1. Bốn tasks, mỗi task mở ba requests song song: tối đa bao nhiêu in-flight requests theo giả định đơn giản?
2. Nếu dependency chỉ cho bốn in-flight, cần điều chỉnh ở đâu?
3. Pool 8, heavy weight 2, light weight 1: ba heavy cộng hai light có vừa không? Bốn heavy cộng một light thì sao?
4. Vì sao concurrency 4 chưa bảo đảm rate dưới 5 requests/giây?

### Bài 6 — Đọc cấu hình Airflow

Đọc mẫu Airflow mục 9 rồi xác định:

- Field nào giới hạn mỗi execution, field nào lên lịch thử lại?
- Task có thể có tối đa bao nhiêu executions?
- Vì sao không dùng lịch full-jitter 1,2,4,8 làm expected chính xác cho Airflow?
- Một upper bound đơn giản của bốn retry delays với cap 16 là bao nhiêu?
- Deadline300, queue 20 và server Retry-After đã được mẫu enforce đầy đủ chưa?
- Pool có tự khóa partition trước mọi writer ngoài DAG không?

### Bài 7 — Idempotency và commit bị mất phản hồi

Thiết kế ngắn cho logical operation `orders|P01|snapshot_v7|g3`:

- Attempt1 commit thành công nhưng mất response.
- Attempt2 được khởi động.
- Một writer cũ có thể tiếp tục sau khi lease hết.
- Một quality check phát hiện schema không đạt.

Nêu protocol nào tránh duplicate/stale publish, và trường hợp nào cần fail/reconcile thay vì retry mù.

### Bài 8 — Quan sát batch và điều chỉnh policy

Với microcase 24 tasks, 4 permits, mỗi task chiếm 30 giây và không overhead:

1. Có bao nhiêu đợt chạy, batch finish và queue wait của đợt cuối?
2. Có đáp ứng queue budget 20 cho mọi task từ t=0 không?
3. Nếu success cuối cùng vẫn đạt nhưng attempts/logical task và queue age tăng, cần xem những metrics nào trước khi tăng retries/concurrency?
4. Chọn ba failure-injection tests quan trọng nhất để chứng minh output vẫn đúng khi worker hoặc mạng lỗi.

## 14. Tự đối chiếu

### Đáp án 1

Orchestrator có tối đa 5 attempts. Mỗi attempt có tối đa 3 SDK calls, nên tối đa:

```text
5 × 3 = 15 calls
```

`retries=4` chưa mô tả số calls, SDK waits/timeouts, queue delays hoặc side effects được làm lại. Cần xác định tầng sở hữu retry và tính ngân sách xuyên tầng.

Attempt number không nên nằm trong idempotency key của cùng tác động logic. Key phải ổn định qua retry, còn attempt ID đổi để trace. Cùng key nhưng payload khác phải được phát hiện theo contract, không âm thầm nhận như cùng operation.

### Đáp án 2

Backoff caps: 2,4,8,16 giây. Upper bound tổng là 30 giây; full-jitter expected sum khi dùng đủ bốn khoảng là 15 giây.

Envelope của mô hình:

```text
20 + 5×30 + (2+4+8+16) + 10 = 210 giây
```

210 nhỏ hơn deadline 300 nhưng chưa gồm mọi scheduler/admission delay của hệ thật hoặc server hint vượt các caps. Deadline vẫn cần enforce ở runtime.

Timeline sample:

| Mốc | Thời điểm |
|---|---:|
| Hết queue, attempt1 bắt đầu | 20 |
| Attempt1 lỗi | 22 |
| Chờ sample 1 giây, attempt2 bắt đầu | 23 |
| Attempt2 lỗi | 24 |
| Client sample 2 nhưng server hint 5, attempt3 bắt đầu | 29 |
| Attempt3 thành công | 32 |
| Hoàn tất finalization 10 của model | 42 |

Không lấy42 làm latency thực. Thay u/sample hoặc server hint sẽ đổi timeline.

### Đáp án 3

Sau attempt1, now = 20+29 =49. Deadline60 còn11 giây. Reserve10 làm phần usable chỉ còn1.

Một retry cần delay 1 + minimum work 5 + reserve 10 =16 giây, vượt 11. Dừng với DEADLINE_NO_RETRY; finalization 10 kết thúc ở 59 trong model.

Server hint 400 càng không vừa. Policy không retry sớm hơn hint chỉ để dùng hết attempts; cần dừng hoặc chuyển lịch theo contract rõ, không reset deadline.

### Đáp án 4

Cần logical submission key, payload/input snapshot/output generation, external job identity nếu có và cách query theo correlation/idempotency key mà dịch vụ hỗ trợ.

Sau mất response, tra cứu cùng operation: job còn chạy thì reattach/poll hoặc cancel có xác nhận; job đã hoàn tất thì kiểm tra output/commit; chỉ submit lại khi biết an toàn theo contract.

Execution timeout giới hạn task caller, không tự bảo đảm remote job đã dừng. Khi pool slot được giải phóng mà job cũ vẫn chạy, retry có thể thêm remote job ngoài số task scheduler đang tính.

Timeout không chứng minh output chưa commit hoặc phải bị xóa. Xóa mù có thể phá kết quả thành công. Reconcile dựa vào identity/version/commit evidence trước khi sửa dữ liệu.

### Đáp án 5

Bốn tasks nhân ba requests là 12 in-flight trong giả định đơn giản. Nếu cap dependency là4, cần giới hạn client fan-out hoặc shared admission ở request level, áp cho mọi workers/tasks dùng dependency đó.

Pool 8:

```text
3 heavy + 2 light = 3×2 + 2×1 = 8 → vừa
4 heavy + 1 light = 4×2 + 1×1 = 9 → không vừa
```

Concurrency khác rate. Nếu requests ngắn, cùng bốn slots có thể được tái sử dụng nhiều lần trong một giây; ví dụ duration 0,1 giây cho khoảng 40 requests/giây ở mô hình đơn giản.

Cần rate limiter theo quota semantics ngoài in-flight cap. Semaphore local mỗi worker không tự là limiter global.

### Đáp án 6

`execution_timeout` giới hạn mỗi execution. `retries`, `retry_delay`, `retry_exponential_backoff`, `max_retry_delay` định số/lịch thử lại. Với retries 4 có tối đa5 executions, chưa tính hành động rerun/clear ngoài policy nếu được thực hiện.

Airflow 2.10.5 dùng thuật toán backoff/hash/cap của nó; không lấy Uniform(0, cap) của model làm expected native chính xác. Bốn waits đều không quá configured cap 16 cho phần thuật toán đã nêu, nên bound đơn giản là 64 giây.

Mẫu chưa enforce toàn bộ deadline 300 hoặc queue budget 20. Nó cũng không tự xử lý Retry-After từ response; callable/operator và hệ admission cần làm phần đó. Thời gian scheduler/pool có thể kéo dài elapsed.

Pool giới hạn nhóm tasks đã tham gia pool theo semantics scheduler. Nó không là partition lock toàn hệ thống, không tự chặn manual writer/DAG khác không tuân thủ ownership.

### Đáp án 7

Dùng operation key ổn định cùng payload/input snapshot/generation. Hệ đích cần enforce dedup/unique operation hoặc commit protocol có thể tra cứu bền vững. Attempt2 query operation đã commit và xác nhận kết quả thay vì append lại.

Staging của từng attempt có thể tách riêng, nhưng publication cuối phải được kiểm soát theo logical operation/version. Nếu writer cũ còn hoạt động sau lease expiry, commit cần kiểm tra fencing token/version hoặc cơ chế ownership tương đương; lease timeout đơn lẻ chưa đủ.

Mất response sau commit cần reconcile. Schema không đạt với cùng snapshot/config là lỗi dữ liệu xác định: fail/quarantine theo contract, không retry mù cùng input để tìm một kết quả xanh.

Idempotency không thay quality check; một output sai nhưng chỉ ghi đúng một lần vẫn sai.

### Đáp án 8

Có6 đợt, mỗi đợt4 tasks. Batch finish 180 giây trong microcase. Đợt cuối bắt đầu 150 nên queue wait 150 giây nếu tất cả eligible tại 0.

Không đáp ứng queue budget 20 cho mọi task. Per-attempt timeout 30 không ràng buộc thời gian chờ task được admit. Cần xem admission/backlog/eligibility/batch scope trong quan hệ với freshness, không chỉ runtime.

Trước khi tăng retry/concurrency, xem:

- Request/task amplification, transient/throttle/permanent reason mix.
- In-flight dependency, request rate, server latency và throttling.
- Queue age, logical elapsed, deadline remaining và freshness lag.
- Orphan jobs/reconcile backlog, duplicate suppressions và commit conflicts.
- Pool/worker/remote utilization cùng chất lượng output.

Ba tests có thể ưu tiên:

1. Commit thành công rồi mất phản hồi: retry/reconcile không tạo commit thứ hai.
2. Remote job tiếp tục sau wrapper timeout/worker chết: job không bị submit trùng, identity/resource accounting còn đúng.
3. Hai attempts cùng partition hoặc stale writer quay lại: ownership/fencing/version chặn stale publish và current output không lùi.

Thêm test transient rồi success và deadline/server hint để kiểm tra budget, nhưng không coi chúng thay thế các test tác động dữ liệu.
