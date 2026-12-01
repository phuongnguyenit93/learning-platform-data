# Thiết lập thử lại, thời gian chờ và giãn khoảng cách có giới hạn

Trong **Internal Developer Platform (IDP)**, một developer có thể chọn template, bấm **Create service**, yêu cầu cấp database hoặc triển khai phiên bản mới mà không cần đội vận hành thực hiện thủ công. Những lộ trình tự phục vụ này đi qua nhiều hệ thống như service catalog, policy engine, Git provider, Kubernetes và cloud API. Mỗi hệ thống đều có lúc chậm, quá tải hoặc tạm thời không phản hồi.

Nếu worker dừng ngay khi gặp lỗi mạng ngắn, người dùng phải gửi lại nhiều yêu cầu. Nếu worker thử lại vô hạn, IDP có thể tốn tài nguyên, tăng áp lực lên hệ thống đích, giữ job ở trạng thái chạy mãi và thậm chí tạo tài nguyên trùng. Vì vậy **retry (thử lại), timeout (giới hạn thời gian chờ) và backoff (giãn khoảng cách giữa các lần thử)** phải được thiết kế cùng nhau, với những giới hạn có thể chứng minh và quan sát.

Bài học thuộc chương **Thực thi bất đồng bộ** của mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. Mục tiêu là thiết kế nền tảng như **một sản phẩm nội bộ**: developer được cung cấp lộ trình tự phục vụ ổn định, lỗi được giải thích rõ, quyền truy cập và chính sách bảo vệ không bị bỏ qua khi retry, đồng thời đội platform đo được thời gian chờ và tác động của chính sách thử lại lên trải nghiệm nhà phát triển.

## 1. Ba câu hỏi trước khi thêm retry

Giả sử developer yêu cầu deploy image mới cho `orders-api` lên môi trường `dev`. Worker có thể gọi registry để xác minh digest, cập nhật Deployment và theo dõi rollout. Khi API đích không phản hồi, phải trả lời:

1. **Có nên thực hiện lại không?** Lỗi có thể tự phục hồi hay cùng request sẽ thất bại như cũ? Thao tác đã tạo side effect chưa?
2. **Nếu có, thử lại khi nào?** Cần giãn thời gian để dependency phục hồi, tôn trọng `Retry-After`, giới hạn concurrency và tránh tất cả worker thử cùng lúc.
3. **Thử đến khi nào thì dừng?** Cần giới hạn thời gian cho mỗi attempt, số lần thử và deadline tổng; khi hết giới hạn phải ghi trạng thái và chỉ ra người chịu trách nhiệm tiếp theo.

Retry là một **quyết định vận hành có điều kiện**, không chỉ là vòng lặp `while True` trong mã nguồn.

### Những khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Attempt** | Một lần thử thực hiện bước cụ thể | Lần gọi Kubernetes API để patch image |
| **Attempt timeout** | Thời gian tối đa dành cho một lần thử | Tối đa 10 giây cho lần gọi API |
| **Backoff** | Khoảng nghỉ trước lần thử kế tiếp | 2 giây, rồi 4 giây, rồi 8 giây |
| **Jitter** | Thành phần ngẫu nhiên phân tán thời điểm retry | Chọn thời gian ngẫu nhiên trong một khoảng |
| **Max attempts** | Số lần thử tối đa, **tính cả lần đầu** nếu hợp đồng định nghĩa như vậy | `maxAttempts=5` = tối đa 1 lần đầu + 4 retry |
| **Step deadline** | Thời điểm bước phải kết thúc, kể cả các lần chờ retry | Bước xác minh image không vượt 60 giây |
| **Operation deadline** | Hạn tổng cho cả quy trình nghiệp vụ | Onboarding service không vượt 30 phút cho phần tự động |
| **Queue visibility timeout / job lease** | Khoảng worker giữ quyền xử lý message/job; điều phối việc giao lại | Worker phải gia hạn lease khi chạy lâu |
| **Circuit breaker** | Tạm ngừng gọi dependency đang lỗi nghiêm trọng | Ngừng gọi registry đang `503` hàng loạt |
| **Retry budget** | Giới hạn lượng retry trên một job, nhóm hoặc dependency | Tối đa một tỷ lệ retry được kiểm soát |

**Điểm quan trọng:** `request timeout`, `worker lease` và `operation deadline` là ba loại thời hạn khác nhau. Một request HTTP hết hạn không có nghĩa worker đã dừng; lease hết hạn không có nghĩa side effect bị hủy; operation deadline cũng không tự động rollback tài nguyên đã tạo.

## 2. Tại sao retry tức thì và retry vô hạn đều nguy hiểm?

Xét một registry đang quá tải. 200 job đồng thời nhận `503`. Nếu mỗi job lập tức gọi lại 5 lần, registry có thể nhận thêm 1.000 request trong thời gian rất ngắn, kéo dài sự cố. Hiện tượng này thường gọi là **retry storm**. Nếu nhiều client sử dụng chu kỳ chờ cố định giống nhau, chúng có thể đồng loạt đánh thức ở cùng một thời điểm (**thundering herd**).

~~~mermaid
flowchart TD
    A["200 worker cùng nhận lỗi 503"] --> B{"Chính sách retry"}
    B -->|Retry ngay, không giới hạn| C["Lượng gọi tăng đột biến"]
    C --> D["Dependency quá tải lâu hơn"]
    D --> C
    B -->|Giới hạn + backoff + jitter| E["Các lần gọi được dàn theo thời gian"]
    E --> F{"Dependency phục hồi trước deadline?"}
    F -->|Có| G["Worker thử lại và xác minh kết quả"]
    F -->|Không| H["Dừng tự động, lưu lỗi và cảnh báo phù hợp"]
~~~

Retry quá nhiều còn gây vấn đề khác:

- **Chiếm worker:** giữ thread hoặc connection trong lúc chờ thay vì trả tài nguyên cho hệ thống điều phối.
- **Trải nghiệm không rõ ràng:** portal hiển thị `RUNNING` suốt nhiều giờ dù hệ thống không còn khả năng tự phục hồi.
- **Vượt hạn mức:** các thao tác bị rate limit càng bị gọi lại càng dễ chạm giới hạn, có thể ảnh hưởng tenant khác.
- **Khuếch đại lỗi:** một yêu cầu có nhiều bước và nhiều SDK cùng tự retry có thể nhân số lần gọi lên rất nhiều.
- **Lặp side effect:** nếu request ghi đã thành công nhưng response mất, retry mù có thể tạo database, repository hoặc môi trường trùng.

Mục tiêu không phải tối đa hóa số lần thử, mà là **tăng xác suất khôi phục trong ngân sách thời gian và tài nguyên đã định**.

## 3. Chỉ retry lỗi có khả năng phục hồi và an toàn để lặp

Một chính sách retry cần hai điều kiện đồng thời:

\[
\operatorname{retryAllowed}
=
\operatorname{transientOrRecoverable}
\land
\operatorname{sideEffectSafe}
\land
\operatorname{budgetRemaining}
\land
\operatorname{policyStillAllows}
\]

Trong đó `sideEffectSafe` có thể nghĩa là hoạt động chỉ đọc, thao tác idempotent, hoặc đã xác minh side effect cũ không xảy ra. Đây là **mô hình quyết định**, chưa đủ thay thế việc phân loại chi tiết theo dependency.

| Lỗi/sự kiện | Retry tự động? | Lý do và bước xử lý |
| --- | --- | --- |
| `429 Too Many Requests` từ API đích | **Thường có** | Tôn trọng giới hạn tốc độ và `Retry-After`; giảm concurrency |
| `502/503` hoặc mất kết nối ngắn khi gọi API chỉ đọc | **Thường có** | Backoff + jitter, số attempt và deadline hữu hạn |
| Kubernetes API tạm gián đoạn khi đọc trạng thái Deployment | **Thường có** | Đọc lại sau khi dependency phục hồi |
| `400/422` do input sai | **Không** | Người dùng sửa schema/giá trị; chạy lại cùng payload không ích gì |
| Image digest không tồn tại ở registry đã kiểm chứng | **Không**, trừ khi có độ trễ đồng bộ được tài liệu hóa | Yêu cầu chọn/push artifact hợp lệ |
| `403` do chính sách cấm deploy production | **Không** | Dừng hoặc chờ phê duyệt mới hợp lệ |
| `403` do RBAC worker thiếu quyền được thiết kế phải có | **Không retry liên tục** | Đội platform sửa cấu hình worker/Role |
| Timeout sau thao tác tạo database | **Chưa thể kết luận** | Đưa vào `VERIFYING`, kiểm tra kết quả thực tế trước khi thử |
| Kubernetes rollout chưa Ready nhưng patch image đã thành công | **Không patch mù** | Tiếp tục quan sát rollout trong deadline riêng |
| Dependency lỗi kéo dài sau khi hết ngân sách | **Không** | Kết thúc tự động, ghi mã lỗi và chuyển triage |

HTTP status chỉ là một tín hiệu. Cùng mã `403` có thể là policy nghiệp vụ đúng hoặc lỗi RBAC trong execution plane. Cùng `404` có thể là artifact thực sự không có hoặc dữ liệu đọc chưa đồng bộ. IDP nên phân loại theo **loại thao tác, nguồn lỗi, ngữ cảnh quyền, contract của provider và sự chắc chắn về side effect**.

Worker phải kiểm tra lại policy và phê duyệt trước mỗi lần thực hiện side effect đặc quyền khi yêu cầu có thể chờ lâu. Việc request đã được tiếp nhận không có nghĩa quyền người dùng được giữ nguyên vĩnh viễn.

## 4. Thiết kế các lớp timeout từ ngoài vào trong

Một chuỗi tự phục vụ có nhiều lớp thời gian chờ. Nếu không hiểu ranh giới, đội platform có thể cấu hình mỗi lớp 2 phút rồi nhận một job kéo dài 20 phút vì nhiều SDK và bước đều retry độc lập.

~~~mermaid
flowchart LR
    A["Developer / CLI"] --> B["API tiếp nhận"]
    B --> C["Job store + queue"]
    C --> D["Worker"]
    D --> E["Kubernetes / Cloud API"]
    D --> F["Chờ rollout hoặc điều kiện Ready"]
    G["Operation deadline"] -. bao toàn bộ .-> B
    G -. bao toàn bộ .-> C
    G -. bao toàn bộ .-> D
    H["Step deadline"] -. ràng buộc .-> D
    I["Attempt timeout"] -. ràng buộc một lần gọi .-> E
~~~

| Lớp | Quy tắc cấu hình | Ý nghĩa khi hết hạn |
| --- | --- | --- |
| **HTTP API tiếp nhận** | Ngắn, đủ xác thực, validate và commit job | Client nhận lỗi/timeout; phải tra cứu bằng idempotency key nếu không rõ đã tiếp nhận chưa |
| **Queue wait budget** | Giới hạn thời gian chờ trước khi có worker | Có thể đánh dấu `EXPIRED` hoặc ưu tiên lại, theo loại job |
| **Step deadline** | Bao gồm attempt và backoff cho một bước | Dừng tự retry bước, giữ kết quả đã hoàn thành |
| **Attempt timeout** | Giới hạn thời gian một lần gọi SDK/HTTP hoặc activity | Cancel local wait nếu hỗ trợ; phải xác minh side effect có thể vẫn đang chạy |
| **Worker lease / broker visibility** | Đủ để claim, gia hạn phù hợp; có recovery khi lease mất | Worker khác có thể nhận việc; yêu cầu fencing/idempotency |
| **Operation deadline** | Bao toàn bộ lộ trình có ý nghĩa với developer | Đưa operation vào trạng thái timeout/failure hoặc cần can thiệp; không tự đảm bảo rollback |
| **External readiness deadline** | Giới hạn chờ tài nguyên đạt điều kiện `Ready` | Báo `NOT_READY` với bằng chứng; side effect tạo tài nguyên có thể vẫn tồn tại |

**Ví dụ thời gian:** API trả `202 Accepted` sau khi commit job, thay vì đợi một Deployment sẵn sàng. Job có thể chờ queue 5 giây, worker patch image trong 3 giây rồi chờ rollout tối đa 10 phút. Thời hạn HTTP tiếp nhận không nên bị biến thành thời hạn rollout.

### Giới hạn phải nhất quán

Một attempt nên nhận thời gian cho phép nhỏ hơn hoặc bằng **thời gian còn lại của bước và operation**. Nếu chỉ còn 4 giây trước deadline tổng, bắt đầu một attempt có timeout 30 giây sẽ phá hợp đồng thời gian.

Ví dụ tính ngân sách:

~~~text
operation_deadline_at = 09:15:00
step_deadline_at      = 09:12:00
now                   = 09:11:57

remaining_operation   = 183 giây
remaining_step        = 3 giây
configured_attempt    = 10 giây

attempt_timeout       <= min(183, 3, 10) = 3 giây
~~~

Trong triển khai production, nên chừa khoảng đệm hợp lý để commit trạng thái và xử lý cancellation; không khởi động attempt mới nếu thời gian còn lại không đủ để thực hiện an toàn. Các timeout cục bộ nên dựa trên đồng hồ **monotonic** trong một tiến trình; thời hạn bền vững lưu dạng UTC và cần tính đến đồng bộ đồng hồ giữa các máy/DB.

### Timeout không phải bảo đảm dừng side effect

Khi client hủy chờ ở mốc 10 giây, cloud provider vẫn có thể tiếp tục tạo database trong 30 giây. Vì vậy một bước **ghi** hết timeout cần điều kiện đặc biệt: trạng thái `UNKNOWN_OUTCOME` hoặc `VERIFYING`, tra cứu theo operation key/resource ID, chỉ retry khi chắc chắn an toàn.

## 5. Exponential backoff: giãn khoảng cách có trần

Một công thức thường dùng cho lần **retry thứ `k`** sau khi một attempt thất bại là:

\[
b_k=\min\left(b_{\max},\, b_0\cdot 2^{k-1}\right),\qquad k=1,2,\ldots
\]

Trong đó:

- `b_0`: thời gian chờ cơ sở trước retry đầu tiên.
- `b_max`: mức trần, để khoảng chờ không tăng vô hạn.
- `k`: số thứ tự **retry**, không phải số thứ tự attempt từ 1 của toàn công việc.

Giả sử `b_0=2s`, `b_max=16s`, tối đa **5 attempts tính cả lần đầu**, tức có thể có 4 retry:

| Lần thử | Chờ trước lần thử (không jitter) | Tổng chờ tích lũy |
| --- | ---: | ---: |
| Attempt 1 | 0 giây | 0 giây |
| Attempt 2 | 2 giây | 2 giây |
| Attempt 3 | 4 giây | 6 giây |
| Attempt 4 | 8 giây | 14 giây |
| Attempt 5 | 16 giây | 30 giây |

Nếu mỗi attempt có timeout tối đa 10 giây, **giới hạn cộng các khoản theo cấu hình** là 50 giây xử lý + 30 giây chờ = **80 giây**, chưa tính thời gian chờ worker/queue hoặc commit. Nếu `stepDeadline=60s`, scheduler **phải dừng trước khi vượt deadline**; không được mặc định sẽ chạy đủ 5 attempts. Bảng số chỉ minh họa phép tính, không phải cấu hình khuyến nghị cho mọi dịch vụ.

### Backoff cố định, tuyến tính hay cấp số nhân?

| Chiến lược | Công thức gợi ý | Phù hợp với | Rủi ro |
| --- | --- | --- | --- |
| Không delay | 0 | Hầu như chỉ phù hợp với lỗi cực ngắn, được kiểm soát | Retry storm |
| Fixed interval | `b_k=b` | Poll nhẹ với tải dự đoán được | Các client dễ đồng bộ thời điểm |
| Linear | `b_k=min(cap, k×b)` | Tăng giãn vừa phải | Ít giảm tải khi dependency lỗi dài |
| **Exponential capped** | `min(cap,b×2^(k-1))` | Lỗi mạng, rate limit, dịch vụ quá tải | Cần jitter, deadline và cap |
| Server-directed | Dựa vào `Retry-After` hoặc cơ chế rate limit | Provider công bố thời điểm cho phép | Cần parse/kiểm tra hợp lệ, tránh vượt deadline |

Exponential backoff không thay thế giới hạn tổng số attempt. Nếu chỉ có `cap=16s` nhưng không có `maxAttempts` hoặc deadline, hệ thống vẫn có thể thử lại cứ 16 giây **mãi mãi**.

## 6. Jitter: tránh hàng nghìn worker thức dậy cùng lúc

Nếu 1.000 job thất bại ở `09:00:00` và cùng chờ chính xác 2 giây, chúng sẽ đồng loạt gọi lại lúc `09:00:02`. **Jitter** phân bố khoảng chờ, giúp dependency phục hồi ổn định hơn.

Một số lựa chọn:

| Kiểu | Cách chọn delay với giới hạn `b_k` | Đặc điểm |
| --- | --- | --- |
| Không jitter | `delay=b_k` | Đơn giản, dễ đồng bộ |
| **Full jitter** | `U(0,b_k)` | Phân tán mạnh, trung bình bằng `b_k/2` |
| Equal jitter | `b_k/2 + U(0,b_k/2)` | Tránh delay quá ngắn, ít phân tán hơn |
| Decorrelated jitter | Dựa trên delay lần trước và biến ngẫu nhiên, có cap | Có thể phù hợp khi retry nhiều lần; cần định nghĩa công thức cụ thể |

`U(a,b)` là giá trị ngẫu nhiên phân bố đều trong khoảng từ `a` đến `b`. Với full jitter và `b_k=8s`, mỗi worker có thể chọn thời điểm chờ khác nhau trong khoảng 0–8 giây. Đừng hiểu rằng full jitter **bảo đảm** không có hai worker cùng retry; nó chỉ giảm mức độ đồng bộ hóa.

### Kết hợp với Retry-After

HTTP `Retry-After` có thể là **số giây** hoặc **ngày/giờ HTTP**. Nếu server yêu cầu đợi ít nhất 20 giây, full jitter `U(0,8)` không được dùng để gọi trước mốc đó. Một chiến lược thực tế:

1. Parse và xác thực `Retry-After`; tính thời gian tối thiểu mà provider yêu cầu.
2. Tính backoff nội bộ có jitter.
3. Chọn thời điểm retry **không sớm hơn cả** giới hạn provider lẫn giới hạn nội bộ.
4. Kiểm tra quota, concurrency và deadline tổng trước khi lên lịch.
5. Nếu thời điểm sớm nhất hợp lệ vượt deadline, kết thúc tự retry và chuyển trạng thái theo chính sách.

Có thể thêm jitter **sau** thời điểm tối thiểu do provider chỉ định để tránh đồng loạt gọi lại đúng mốc mở khóa. Cần dùng cùng bộ giới hạn rate chung cho các worker chia sẻ một credential/token hoặc một tenant.

## 7. Cấu hình retry policy theo từng loại bước IDP

Không nên áp một policy duy nhất cho toàn bộ lộ trình tạo service. Bước đọc dữ liệu, bước tạo tài nguyên và bước đợi điều kiện có cách thất bại khác nhau.

~~~yaml
# Cấu hình minh họa, không phải cú pháp chuẩn của một workflow engine cụ thể.
workflow:
  operationDeadline: 30m
  maxConcurrentStepsPerTenant: 10

steps:
  - key: resolve_image
    operation: READ_IMAGE_METADATA
    attemptTimeout: 5s
    stepDeadline: 45s
    retry:
      maxAttempts: 5        # Bao gồm lần đầu
      baseDelay: 2s
      maxDelay: 12s
      jitter: full
      retryableCodes:
        - REGISTRY_RATE_LIMITED
        - REGISTRY_UNAVAILABLE

  - key: ensure_repository
    operation: ENSURE_REPOSITORY
    attemptTimeout: 15s
    stepDeadline: 2m
    retry:
      maxAttempts: 3
      baseDelay: 3s
      maxDelay: 15s
      jitter: full
      retryableCodes:
        - GIT_PROVIDER_TEMPORARY_FAILURE
    idempotencyKeySource: jobId_and_stepKey
    verifyOutcomeAfterTimeout: true

  - key: await_deployment_ready
    operation: OBSERVE_DEPLOYMENT
    stepDeadline: 10m
    pollInterval: 10s
    pollJitter: true
    readinessCondition: DeploymentReady
~~~

Cấu hình trên nhấn mạnh ba điểm:

- **Đọc metadata image** là hoạt động dễ lặp lại; retry lỗi registry tạm thời trong thời hạn ngắn.
- **Đảm bảo repository tồn tại** có side effect; cần định danh ổn định, đối soát sau timeout và tránh gọi `create` mù.
- **Chờ Deployment Ready** là bài toán quan sát điều kiện theo thời gian, không phải liên tục patch image mỗi 10 giây. Có thể dùng watch/event thay cho polling khi phù hợp.

Với lộ trình production, một bước approval có thể chờ nhiều giờ hoặc vài ngày. Khi đó nên dùng **durable timer/signal** và deadline nghiệp vụ riêng; không giữ một worker ngủ suốt thời gian chờ, cũng không dùng retry tốc độ cao để “hỏi phê duyệt đã xong chưa”.

## 8. Scheduler lưu thời điểm retry bền vững

Trong hệ thống bất đồng bộ, việc đợi retry **không nên** được thực hiện chỉ bằng `sleep` trong một worker đang chiếm slot. Nếu tiến trình bị restart, đồng hồ trong RAM mất, worker không biết khi nào chạy tiếp. Hãy ghi `nextRunAt` vào job/step store.

~~~mermaid
sequenceDiagram
    participant Worker as Worker
    participant DB as Job/step store
    participant Scheduler as Scheduler
    participant Queue as Queue / broker
    participant Target as Hệ thống đích

    Queue->>Worker: StepReady(jobId, stepKey)
    Worker->>DB: Claim step bằng lease/fence
    Worker->>Target: Gọi thao tác với attempt timeout
    Target-->>Worker: 503 Service Unavailable
    Worker->>Worker: Phân loại lỗi + tính backoff
    Worker->>DB: Transaction: RETRY_WAIT + nextRunAt + outbox nếu cần
    Worker-->>Queue: Ack sau khi lưu bền vững
    Scheduler->>DB: Tìm bước RETRY_WAIT đã đến hạn
    Scheduler->>DB: Chuyển READY có điều kiện + outbox
    DB-->>Queue: Outbox relay phát StepReady
    Queue->>Worker: Có thể giao lại cả message trùng
    Worker->>DB: Claim có điều kiện từ READY
~~~

Trạng thái tối thiểu của mỗi bước nên lưu:

~~~json
{
  "jobId": "job_82e",
  "stepKey": "resolve_image",
  "status": "RETRY_WAIT",
  "attemptsStarted": 2,
  "maxAttempts": 5,
  "nextRunAt": "2026-12-01T09:03:12Z",
  "stepDeadlineAt": "2026-12-01T09:03:40Z",
  "lastError": {
    "code": "REGISTRY_UNAVAILABLE",
    "category": "TRANSIENT",
    "source": "artifact_registry"
  },
  "correlationId": "corr_14b"
}
~~~

Đây là ví dụ schema, không phải contract bắt buộc. Cần ghi cả thời điểm commit của trạng thái, policy và lịch sử attempt để phục vụ điều tra. Đến `nextRunAt`, scheduler thực hiện chuyển trạng thái có điều kiện sang `READY`. Tín hiệu queue có thể lặp lại hoặc mất; job store quyết định bước nào **thực sự** được phép claim.

Nếu broker hỗ trợ delayed message, có thể dùng nó để tối ưu thức dậy. Tuy vậy cần xem xét khả năng message bị mất/giao lặp và đối soát từ nguồn chân lý; không nên chỉ lưu lịch retry trong một message khi yêu cầu độ bền cao.

### Worker lease khác retry delay

Lease bảo vệ **quyền sở hữu một attempt**, còn backoff quy định **khi nào tạo attempt tiếp theo**. Khi một attempt đang chạy lâu, worker cần gia hạn lease hoặc chia bước thành các checkpoint. Khi chuyển `RETRY_WAIT`, worker phải nhả quyền claim; scheduler không được coi step đang nghỉ backoff là step vẫn cần lease.

Nếu worker chết sau side effect nhưng trước khi commit, lease sẽ hết hạn và có thể xảy ra giao lại. Dùng **fencing token** để ngăn worker cũ cập nhật job store; ở hệ thống đích vẫn cần idempotency hoặc kiểm soát phiên bản để tránh tác động trùng.

## 9. Thuật toán retry có ngân sách và kiểm tra quyền

Một quyết định retry cần đủ ngữ cảnh: trạng thái bước, số attempts đã bắt đầu, deadline, loại lỗi, giới hạn rate và bằng chứng side effect. Mã giả sau diễn đạt những điểm kiểm soát; các đối tượng như `store`, `policy`, `provider` là adapter minh họa:

~~~python
async def execute_step(message):
    claim = await store.claim_if_ready(message.job_id, message.step_key)
    if claim is None:
        return  # Message trùng hoặc job đã chuyển trạng thái.

    step = claim.step
    job = claim.job

    # Không dùng quyết định policy cũ như giấy phép vĩnh viễn.
    if not await policy.still_authorized(job, step):
        await store.fail_if_fenced(
            claim, code="POLICY_DENIED", action="REQUEST_ACCESS"
        )
        return

    remaining = min(
        seconds_until(step.deadline_at),
        seconds_until(job.operation_deadline_at),
    )
    if remaining <= MIN_SAFE_ATTEMPT_WINDOW:
        await store.expire_if_fenced(claim, code="DEADLINE_EXCEEDED")
        return

    attempt_timeout = min(step.configured_attempt_timeout, remaining)
    try:
        result = await provider.ensure_effect(
            step.intent,
            operation_key=f"{job.id}:{step.key}",
            timeout=attempt_timeout,
        )
        await store.succeed_if_fenced(claim, result)
        return

    except AmbiguousWriteTimeout:
        # Không xác định side effect đã xảy ra hay chưa.
        await store.mark_verifying_if_fenced(claim)
        return

    except DependencyError as exc:
        decision = classify_with_context(exc, step, job)

        if decision.kind != "TRANSIENT" or not step.retry_is_safe:
            await store.fail_if_fenced(claim, decision.safe_code)
            return

        if step.attempts_started >= step.max_attempts:
            await store.fail_if_fenced(
                claim, code="RETRY_ATTEMPTS_EXHAUSTED"
            )
            return

        delay = compute_capped_backoff_with_jitter(
            base=step.retry_base,
            cap=step.retry_cap,
            retry_index=step.attempts_started,
            retry_after=decision.retry_after,
        )
        if delay >= seconds_until(step.deadline_at):
            await store.expire_if_fenced(claim, code="RETRY_DEADLINE")
            return

        await store.schedule_retry_if_fenced(
            claim, next_run_at=utc_now() + delay,
            safe_code=decision.safe_code,
        )
~~~

**Các lưu ý khi hiện thực:**

- Mã giả giả định `attempts_started` đã được tăng **nguyên tử khi claim**; chỉ số retry đầu tiên bằng 1 sau lần attempt đầu tiên thất bại. Định nghĩa này cần nhất quán giữa mã nguồn, cấu hình và metric.
- `seconds_until` phải dùng đúng cách biểu diễn mốc thời gian bền vững và xử lý sai lệch đồng hồ; ngân sách còn lại nên tính lại sau khi attempt kết thúc, thay vì tái sử dụng giá trị ở trước lần gọi.
- Chính sách retry phải tính **cả deadline của operation**, thời gian bảo vệ cho commit/cleanup và tình trạng cancel; ví dụ rút gọn chỉ kiểm tra một phần ở nhánh lên lịch.
- `provider.ensure_effect` chỉ được coi là an toàn nếu thực sự có idempotency/đối soát phù hợp; tên hàm không tạo ra đảm bảo.
- Nếu `retry_after` yêu cầu chờ lâu hơn deadline, scheduler phải kết thúc hoặc chuyển sang trạng thái chờ theo hợp đồng, không âm thầm gọi sớm.
- Khi bước đã bị hủy, quyền đã bị thu hồi hoặc chính sách thay đổi, không thực hiện attempt mới dù đã đến thời điểm retry.

Đừng đưa quyết định `PolicyDenied` hoặc lỗi schema vào nhánh `DependencyError` chỉ để có cùng một vòng retry. Phân loại phải dựa trên ý nghĩa nghiệp vụ, nguồn lỗi và kết quả thực tế, sau đó mới áp ngân sách.

## 10. Retry theo tầng: tránh nhân số lần gọi vượt kiểm soát

Một hệ thống IDP có thể có nhiều điểm retry: CLI thử gửi lại `POST`, API gateway retry tới backend, queue giao lại message, worker retry activity, SDK HTTP tự retry, và cloud provider tự retry nội bộ. Nếu mỗi tầng cho phép 3 lần thực hiện độc lập, số lời gọi đích tiềm năng có thể tăng theo **tích số lần thử**, ví dụ ba tầng x 3 lần = 27 lần, nếu không có ranh giới và phối hợp.

~~~mermaid
flowchart LR
    A["Developer CLI"] --> B["API gateway"]
    B --> C["Job/API"]
    C --> D["Queue"]
    D --> E["Worker"]
    E --> F["SDK"]
    F --> G["Provider"]
    A -. retry POST .-> B
    B -. proxy retry .-> C
    D -. redelivery .-> E
    E -. step retry .-> F
    F -. SDK retry .-> G
~~~

Đề xuất các ranh giới:

| Tầng | Quy tắc phù hợp |
| --- | --- |
| **CLI / portal → API** | Dùng `Idempotency-Key` và tra cứu operation; client retry khi request thất lạc, không tạo công việc khác |
| **Gateway → API** | Giới hạn chặt retry, nhất là request có tác động; bảo toàn idempotency key |
| **API → database/outbox** | Commit trong một transaction; lỗi không rõ trạng thái commit phải tra cứu idempotency thay vì giả định chưa nhận |
| **Broker → worker** | Cho phép giao lại, worker claim có điều kiện; broker không bảo đảm side effect exactly-once |
| **Worker → dependency** | Một nơi sở hữu retry policy và end-to-end deadline; kiểm tra cấu hình retry mặc định của SDK |
| **Dependency/provider** | Tôn trọng hạn mức và dấu hiệu trả về; không giả định provider đã rollback khi HTTP timeout |

Nên **chọn tầng chịu trách nhiệm chính** cho retry nghiệp vụ, thường là job scheduler/workflow engine. SDK chỉ nên có retry rất ngắn và đã được tính vào ngân sách attempt, hoặc tắt retry tự động ở những thao tác ghi dễ trùng để worker chủ động đối soát.

## 11. Idempotency và timeout sau side effect: ranh giới bắt buộc

Giả sử IDP tạo một database `dev` cho `orders-api`:

1. Worker gửi `CreateDatabase`.
2. Cloud provider đã nhận yêu cầu và bắt đầu tạo database.
3. Kết nối bị timeout trước khi worker nhận `databaseId`.
4. Scheduler thấy timeout và chuẩn bị attempt tiếp theo.

Nếu retry bằng một tên tài nguyên mới, IDP có thể tạo hai database. **Timeout ở phía client không chứng minh thao tác ghi đã thất bại.** Với các bước tạo/sửa/xóa tài nguyên, cần có đường đối soát.

~~~mermaid
flowchart TD
    A["Gửi lệnh ghi tới provider"] --> B{"Đã có phản hồi chắc chắn?"}
    B -->|Thành công| S["Lưu resource ID, SUCCEEDED"]
    B -->|Lỗi dữ liệu/chính sách đã xác định| F["Dừng, ghi ACTION_REQUIRED/POLICY_DENIED"]
    B -->|Timeout hoặc mất phản hồi| U["UNKNOWN_OUTCOME"]
    U --> Q["Tra cứu theo operation key, resource ID và owner"]
    Q --> V{"Có bằng chứng về kết quả?"}
    V -->|Tài nguyên tồn tại đúng intent| S
    V -->|Chưa tồn tại và có thể thử lại an toàn| R["Retry có idempotency + budget"]
    V -->|Không chắc chắn, hết deadline| O["NEEDS_PLATFORM_ACTION"]
    R --> A
~~~

Phương pháp kiểm soát:

- **Operation key ổn định:** ví dụ `jobId:stepKey` cho cùng một ý định. Không thay key theo số attempt.
- **Provider idempotency key:** dùng API chống tạo trùng nếu được hỗ trợ; hiểu phạm vi, TTL và điều kiện payload phải giữ nguyên.
- **Tên định danh và lookup:** tài nguyên có tên/nhãn từ service ID; tra cứu để xác nhận owner, tenant và cấu hình đích.
- **Read-after-write và eventual consistency:** một lần đọc `404` ngay sau timeout chưa chắc chứng minh tài nguyên không tồn tại; cần cân nhắc contract nhà cung cấp.
- **Fencing/version:** worker cũ hết lease không được ghi đè kết quả mới; với Kubernetes có thể dùng `resourceVersion`/field ownership hoặc tuần tự hóa theo service/environment.
- **Human review khi không chắc chắn:** nếu không thể xác minh mà tác động có rủi ro cao, dừng tự động và yêu cầu operator xử lý theo runbook.

Riêng **retry một thao tác chỉ đọc** thường ít rủi ro side effect hơn, nhưng vẫn cần quota và giới hạn thời gian để không làm nghẽn dependency. Một số thao tác “GET” cũng có chi phí hoặc tạo truy vết ở hệ thống đích; đừng mặc định hoàn toàn miễn phí.

## 12. Polling, readiness và timeout cho trạng thái cuối

Không phải mọi “chưa xong” đều là lỗi. Khi IDP đã gửi cấu hình Deployment thành công nhưng Pod chưa `Ready`, lặp lại lệnh patch mỗi vài giây có thể tạo rollout không cần thiết. Cần tách:

- **Submit timeout:** thời hạn gửi thao tác cấu hình đến Kubernetes/cloud.
- **Reconciliation/readiness timeout:** thời hạn đợi hệ thống đích phản ánh trạng thái mong muốn.
- **Polling interval hoặc event subscription:** tần suất kiểm tra trạng thái; có jitter, rate limit và khả năng resume sau restart.

Ví dụ đọc điều kiện Kubernetes:

~~~python
async def wait_for_deployment_ready(
    deployment_ref, expected_generation, deadline_at
):
    while utc_now() < deadline_at:
        deployment = await kube.get_deployment(deployment_ref)

        observed = deployment.status.observed_generation
        ready = readiness_condition_is_true(deployment)
        if observed >= expected_generation and ready:
            return "READY"

        if condition_reports_permanent_failure(deployment):
            return "FAILED_WITH_REASON"

        await durable_scheduler.wait_or_reschedule(
            interval_seconds=10,
            jitter=True,
            deadline_at=deadline_at,
        )

    return "READINESS_DEADLINE_EXCEEDED"
~~~

Đây là **mã giả**: `durable_scheduler.wait_or_reschedule` đại diện cơ chế chờ có thể phục hồi, không nhất thiết là `await sleep` trong một tiến trình. Điều kiện `Ready` và `observedGeneration` phải gắn với bản cấu hình mong muốn và chính sách readiness của ứng dụng. Khi deadline hết, worker có thể báo `NOT_READY` hoặc `DEGRADED` với thông tin điều tra; Deployment có thể tiếp tục rollout về sau.

Nếu có watch/event đáng tin cậy, nền tảng có thể giảm polling; vẫn cần resync, timeout và cơ chế phục hồi khi bỏ lỡ sự kiện.

## 13. Retry budget, giới hạn đồng thời và công bằng giữa tenant

Một job có `maxAttempts=5` vẫn có thể gây tải lớn khi hàng chục nghìn job cùng thất bại. Cần giới hạn ở cấp **hệ thống**, không chỉ cấp job:

| Giới hạn | Mục đích | Ví dụ minh họa |
| --- | --- | --- |
| Per-job max attempts | Không retry vô tận một công việc | Tối đa 5 attempts cho bước xác minh image |
| Per-step deadline | Giữ thời gian xử lý bước có hạn | 45 giây cho bước đọc registry |
| Per-operation deadline | Tránh lộ trình onboarding kéo dài không giới hạn | 30 phút phần tự động |
| Per-tenant concurrency | Một nhóm không chiếm toàn bộ worker | Tối đa 10 bước cùng chạy/tenant |
| Per-provider request rate | Tôn trọng giới hạn API bên ngoài | Token bucket cho một cloud account |
| Retry budget theo nhóm lỗi | Không để retry chiếm phần lớn lưu lượng | Giới hạn retry theo tỷ lệ trên request gốc |
| Queue-age threshold | Phát hiện job chờ quá lâu | Cảnh báo khi p95 queue wait vượt SLO |
| Circuit breaker | Bảo vệ dependency đang lỗi đồng loạt | Tạm ngừng các attempt mới với registry |

Các con số chỉ để minh họa. Cần chọn từ năng lực provider, SLO, tải đo được và cam kết với developer; đừng copy cấu hình ví dụ vào production mà không đo thử.

### Circuit breaker và backpressure

Nếu registry lỗi `503` hàng loạt, circuit breaker có thể tạm thời chặn lời gọi mới. Ở trạng thái thử phục hồi (**half-open**), chỉ cho một lượng nhỏ request kiểm tra; khi ổn định mới mở lại. Cần phân biệt:

- **Job retry budget:** giới hạn số lần của một job.
- **Dependency rate limit/backpressure:** giới hạn tổng lưu lượng đến provider.
- **Circuit breaker:** ngăn khuếch đại sự cố, không đồng nghĩa mọi job đều thất bại ngay.

Trong IDP nhiều tenant, nên kết hợp phân bổ công bằng và mức ưu tiên có giải thích được. Ví dụ job deploy production khẩn cấp có thể được ưu tiên theo chính sách, nhưng không được bỏ qua quota hoặc quyền hạ tầng.

## 14. Trạng thái job và trải nghiệm developer khi có retry

Một UI có ích cần cho biết **job đang tự hồi phục, đang chờ thao tác từ người dùng hay đã dừng tự động**. Đừng đánh dấu operation `FAILED` mỗi khi một attempt thất bại mà vẫn còn đường retry hợp lệ.

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> RUNNING: Worker claim
    RUNNING --> SUCCEEDED: Kết quả đã xác minh
    RUNNING --> RETRY_WAIT: Lỗi tạm thời, còn budget
    RETRY_WAIT --> QUEUED: Đến nextRunAt và đủ quyền
    RUNNING --> VERIFYING: Timeout sau side effect
    VERIFYING --> SUCCEEDED: Tìm thấy kết quả đúng
    VERIFYING --> RETRY_WAIT: An toàn thử lại
    RUNNING --> ACTION_REQUIRED: Input sai
    RUNNING --> BLOCKED_POLICY: Không có quyền/approval
    RUNNING --> NEEDS_PLATFORM_ACTION: Hết retry hoặc lỗi platform
    RETRY_WAIT --> NEEDS_PLATFORM_ACTION: Hết deadline
    VERIFYING --> NEEDS_PLATFORM_ACTION: Không xác minh được
    ACTION_REQUIRED --> FAILED: Kết thúc revision
    BLOCKED_POLICY --> FAILED: Hết hạn hoặc bị từ chối cuối
    NEEDS_PLATFORM_ACTION --> FAILED: Đóng sau xử lý
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

Ví dụ API trả trạng thái:

~~~json
{
  "operationId": "op_583e",
  "service": "orders-api",
  "environment": "dev",
  "status": "RETRY_WAIT",
  "step": "resolve_image",
  "attemptsStarted": 2,
  "maxAttempts": 5,
  "nextRetryAt": "2026-12-01T09:03:12Z",
  "deadlineAt": "2026-12-01T09:03:40Z",
  "error": {
    "code": "REGISTRY_UNAVAILABLE",
    "category": "TRANSIENT",
    "message": "Registry đang gián đoạn. Nền tảng sẽ tự thử lại.",
    "userAction": "NONE"
  },
  "links": {
    "self": "/v1/operations/op_583e"
  }
}
~~~

Nếu đang `VERIFYING`, portal nên hiển thị “Đang xác minh kết quả để tránh cấp tài nguyên trùng”, hạn chế nút tạo thêm request giống hệt. Với lỗi dữ liệu, cung cấp link **Edit request**; với lỗi policy, hiển thị đường phê duyệt; với lỗi platform, cung cấp correlation ID và tiến độ điều tra.

Một API chỉ nên trả `202 Accepted` sau khi công việc đã được ghi nhận bền vững theo hợp đồng. Nếu chính request `POST` mất phản hồi, developer nên có idempotency key để tra cứu/trả lại job cũ. API đọc operation phải kiểm tra quyền tenant và từng resource; biết `operationId` chưa đủ quyền xem thông tin nội bộ.

### Ngôn ngữ trạng thái rõ ràng

| Trạng thái | Nội dung developer cần thấy | Hành động |
| --- | --- | --- |
| `RUNNING` | Bước đang xử lý, mốc bắt đầu | Xem tiến trình |
| `RETRY_WAIT` | Lỗi tạm thời, lịch thử lại, lần thử và giới hạn | Theo dõi; không gửi lại request |
| `VERIFYING` | Đã gửi thao tác, kết quả chưa chắc chắn | Đợi kết quả đối soát, theo dõi mã công việc |
| `ACTION_REQUIRED` | Trường cấu hình sai và cách sửa | Chỉnh sửa, tạo revision mới có audit |
| `BLOCKED_POLICY` | Điều kiện quyền/phê duyệt chưa đạt | Chọn phạm vi hợp lệ hoặc yêu cầu phê duyệt |
| `NEEDS_PLATFORM_ACTION` | Đã hết ngân sách tự phục hồi hoặc lỗi nền tảng | Platform tiếp nhận điều tra theo runbook |
| `SUCCEEDED` | Kết quả đã xác minh, tài nguyên/URL liên quan | Sử dụng dịch vụ |

Không nên hiển thị phần trăm hoàn thành chỉ từ số lần retry đã chạy. “Attempt 4/5” không đồng nghĩa “80% triển khai đã hoàn tất”.

## 15. Logging, metrics và SLO để tinh chỉnh cấu hình

Cần quan sát retry dưới cả góc độ **năng lực hạ tầng** và **trải nghiệm developer**.

| Chỉ số | Câu hỏi trả lời | Điều cần chú ý |
| --- | --- | --- |
| `retry_attempts_total{dependency,reason}` | Mỗi hệ thống đang bị retry bao nhiêu? | Tăng đột biến có thể là retry storm |
| `retry_recovered_jobs_total` | Bao nhiêu job phục hồi thành công sau retry? | Đo hiệu quả retry thực tế |
| `retry_exhausted_total{operation}` | Bao nhiêu job phải dừng vì hết budget? | Phân tích cấu hình và độ ổn định dependency |
| `attempt_duration_seconds` | Một attempt có cần timeout khác không? | So p95/p99, tránh cắt quá ngắn |
| `backoff_wait_seconds` | User chờ bao lâu chỉ vì lịch retry? | Gắn với time-to-first-deploy |
| `queue_wait_seconds` | Có thiếu worker hoặc nghẽn scheduler? | Tách với thời gian thực thi |
| `deadline_exceeded_total{step}` | Bước nào thường hết hạn? | Xem critical path và giới hạn cấu hình |
| `ambiguous_outcome_jobs` | Bao nhiêu job chưa biết side effect đã xảy ra? | Đánh giá độ an toàn idempotency |
| `dependency_rate_limited_total` | Rate limit do đâu, tenant nào bị ảnh hưởng? | Cần quota/batching/backpressure |
| `time_to_ready_seconds` | Developer có dịch vụ dùng được trong bao lâu? | Chỉ số sản phẩm, không chỉ HTTP success |

Tránh đưa `jobId`, user ID hoặc giá trị có cardinality cao vào metric labels. Những định danh đó phù hợp hơn trong log/trace với quyền đọc phù hợp. Trace nên liên kết API tiếp nhận, job, attempt, queue, provider call và reconciliation bằng `correlationId`; không ghi token, kubeconfig hoặc dữ liệu nhạy cảm.

### Từ số liệu đến lựa chọn timeout

Nếu p99 một lời gọi chỉ đọc tới registry là 3 giây trong điều kiện bình thường, đặt timeout 500 ms có thể gây timeout giả và tạo thêm retry không cần thiết. Ngược lại, đặt timeout 5 phút cho một lời gọi ngắn có thể làm chậm phát hiện lỗi. Hãy chọn dựa trên **latency distribution, tỷ lệ lỗi chấp nhận được, tải theo môi trường và deadline cấp trên**, đồng thời đo tác động sau triển khai.

Đánh giá ít nhất ba góc:

1. **Reliability:** retry đã cứu được bao nhiêu job mà không gây thêm sự cố?
2. **Latency:** backoff, queue wait và timeout ảnh hưởng thời gian developer nhận kết quả ra sao?
3. **Safety/cost:** có phát sinh tài nguyên trùng, API call vô ích hoặc vượt quota do retry không?

SLO minh họa có thể là “95% yêu cầu deploy `dev` hợp lệ đạt `Ready` trong 5 phút khi dependency bình thường”. Đây không phải tiêu chuẩn mặc định; nền tảng phải chọn ngưỡng từ kỳ vọng sử dụng và dữ liệu thực tế.

## 16. Kịch bản kiểm chứng giới hạn retry và timeout

Các bài kiểm thử nên làm hỏng dependency **ở đúng ranh giới thời gian** và kiểm tra trạng thái bền vững. Chỉ kiểm thử “retry cuối cùng thành công” chưa đủ.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Registry trả `503` hai lần rồi thành công | Worker retry với backoff, không tạo operation mới, `SUCCEEDED` |
| 100 worker cùng nhận `429` | Jitter và giới hạn rate phân tán retry; không dồn toàn bộ request một lúc |
| Provider trả `Retry-After: 20` | Không gọi trước khoảng chờ tối thiểu, trừ khi deadline yêu cầu kết thúc |
| Input image sai định dạng | Không retry, hiển thị lỗi trường `image` |
| Policy production bị từ chối | Không retry để vượt quyền; hiển thị đường phê duyệt hợp lệ |
| API tạo DB timeout sau khi đã tạo | Đối soát trước retry; không tạo database thứ hai |
| Worker chết sau khi ghi `RETRY_WAIT` nhưng trước ack | Message giao lại không kích hoạt attempt mới trước `nextRunAt` |
| Worker chết sau side effect nhưng trước khi lưu `SUCCEEDED` | Attempt sau nhận diện side effect đúng và ghi kết quả |
| Worker mất lease, worker cũ ghi kết quả muộn | Fence chặn ghi trạng thái stale; kiểm soát side effect bên ngoài |
| Tổng deadline chỉ còn 2 giây nhưng attempt timeout cấu hình 30 giây | Không bắt đầu attempt không an toàn hoặc cắt timeout theo ngân sách |
| SDK tự retry 3 lần dưới mỗi attempt worker | Tổng request được đo/giới hạn; không vô ý nhân số lần |
| Queue mất delayed message | Scheduler khôi phục từ `nextRunAt` bền vững |
| Hết `maxAttempts` dù dependency vẫn `503` | Dừng, ghi `RETRY_EXHAUSTED`, gửi triage phù hợp |
| Retry đã đến giờ nhưng quyền vừa bị thu hồi | Worker recheck và từ chối, không gọi hệ thống đích |
| Cancel trong lúc chờ backoff | Không enqueue attempt mới; trạng thái hủy và resource còn tồn tại được phản ánh đúng |
| Provider liên tục lỗi, circuit breaker mở | Không có retry storm; job chuyển trạng thái chờ/dừng có deadline và cảnh báo |
| Replay/re-drive từ dead-letter | Kiểm tra lại input, policy, idempotency và deadline mới trước side effect |

### Bài tập tính toán

Một bước có cấu hình:

~~~yaml
attemptTimeout: 8s
maxAttempts: 4
retry:
  baseDelay: 3s
  multiplier: 2
  maxDelay: 12s
  jitter: none
stepDeadline: 35s
~~~

Giả sử **mọi attempt đều sử dụng hết 8 giây** và không có overhead. Nếu không xét deadline, kế hoạch sẽ là: attempt 1 (8s) → chờ 3s → attempt 2 (8s) → chờ 6s → attempt 3 (8s) → chờ 12s → attempt 4 (8s). Tổng `8×4+3+6+12=53s`.

Tuy nhiên **deadline 35 giây** buộc scheduler dừng sớm. Sau attempt 3 đã dùng `8+3+8+6+8=33s`; chỉ còn 2 giây, không đủ để chờ 12 giây rồi bắt đầu attempt 4. Kết quả đúng là **không lên lịch retry thứ ba** (attempt 4), chuyển sang trạng thái hết thời hạn/không thể thử lại trong ngân sách. Nếu dùng jitter, các mốc cụ thể có thể thay đổi, nhưng không attempt nào được phép phá deadline.

## 17. Checklist trước khi đưa vào IDP thực tế

1. **Định nghĩa chính xác attempts:** `maxAttempts` có bao gồm lần đầu? Số đếm được tăng khi claim hay khi hoàn tất?
2. **Xếp timeout theo thứ bậc:** HTTP acceptance, queue wait, attempt, step, readiness và operation; tránh tầng trong vượt giới hạn tầng ngoài.
3. **Chỉ retry lỗi hợp lệ:** phân loại theo dependency, operation và quyền; không retry lỗi schema hoặc policy cố định.
4. **Đặt backoff có cap và jitter:** kiểm tra `Retry-After`, rate limit và deadline trước khi lên lịch.
5. **Lưu `nextRunAt` bền vững:** scheduler phục hồi sau crash, message trùng không phá thời điểm retry.
6. **Chống side effect trùng:** stable operation key, provider idempotency, lookup/reconciliation, lease và fencing.
7. **Giới hạn ở cấp hệ thống:** retry budget, per-tenant concurrency, provider rate limit và circuit breaker.
8. **Kiểm tra policy lại trước attempt:** quyền hoặc approval có thể thay đổi trong lúc queue/backoff.
9. **Định nghĩa trạng thái và UX:** phân biệt `RETRY_WAIT`, `VERIFYING`, `ACTION_REQUIRED`, `BLOCKED_POLICY` và `NEEDS_PLATFORM_ACTION`.
10. **Có owner cho thất bại cuối:** DLQ/runbook, alert hợp lý, quy tắc re-drive không bỏ qua validation.
11. **Theo dõi metric và trace:** thời gian chờ, tỷ lệ retry hồi phục, deadline exceeded, unknown outcome và tác động lên time-to-ready.
12. **Thử nghiệm sự cố thật:** 429/503, lỗi mạng sau side effect, lost ack, worker restart, revoked policy, queue delay và duplicate delivery.

## Tự đánh giá

**Câu hỏi 1.** Với `maxAttempts=5` (tính cả lần đầu), worker được tự retry tối đa bao nhiêu lần sau lần thử đầu?  
**Đáp án:** Bốn lần retry. Việc có chạy đủ bốn lần hay không còn phụ thuộc deadline, cancellation, quyền và điều kiện an toàn.

**Câu hỏi 2.** Tại sao exponential backoff có trần `16s` vẫn chưa đủ bảo vệ hệ thống?  
**Đáp án:** Nếu không giới hạn số attempts hoặc deadline, job có thể tiếp tục thử mỗi 16 giây vô thời hạn. Cũng cần jitter, quota, rate limit và khả năng dừng đúng lỗi.

**Câu hỏi 3.** Worker gọi `CreateDatabase` bị timeout sau khi gửi lệnh. Có được retry ngay vì HTTP call không thành công?  
**Đáp án:** Chưa. Side effect có thể đã xảy ra. Cần `VERIFYING`, tra cứu bằng key/owner ổn định và chỉ thử lại khi có đảm bảo idempotency hoặc bằng chứng an toàn.

**Câu hỏi 4.** Một provider trả `Retry-After: 30` nhưng step deadline chỉ còn 12 giây. Nên làm gì?  
**Đáp án:** Không gọi lại trước mốc provider cho phép. Vì mốc đó vượt deadline, phải dừng tự retry hoặc chuyển trạng thái theo hợp đồng nghiệp vụ, lưu lý do và hành động tiếp theo.

**Câu hỏi 5.** Developer nhìn thấy `RETRY_WAIT` và bấm `Deploy` lần nữa vì tưởng job đã thất bại. IDP nên thiết kế gì?  
**Đáp án:** Portal cần hiện lịch retry và operation ID rõ ràng; request lặp cần `Idempotency-Key` theo phạm vi người gọi/payload, trả lại operation đã tiếp nhận, tránh tạo thêm triển khai ngoài ý định.

**Câu hỏi 6.** Vì sao retry do SDK và retry do worker có thể nguy hiểm khi cùng bật mặc định?  
**Đáp án:** Mỗi tầng có thể nhân số lần gọi. Cần một retry budget tổng và chủ sở hữu retry nghiệp vụ rõ ràng, kiểm soát SDK retry và khả năng idempotency của thao tác.

## Ghi nhớ

Một lộ trình self-service đáng tin cậy không phải lộ trình **“retry đến khi thành công”**. Thiết kế đúng là: **chỉ retry lỗi có thể phục hồi và đủ an toàn, giãn khoảng cách có jitter, tôn trọng hạn mức của hệ thống đích, tính mọi attempt vào ngân sách hữu hạn, và dừng với trạng thái có ý nghĩa khi hết giới hạn**. Với thao tác ghi chưa rõ kết quả, hãy đối soát trước khi lặp. Với quyền hoặc chính sách thay đổi, phải kiểm tra lại trước thực thi. Khi các quy tắc này được lưu bền vững và trình bày rõ trên portal, IDP vừa bảo vệ hạ tầng vừa tạo trải nghiệm tự phục vụ có thể dự đoán cho developer.
