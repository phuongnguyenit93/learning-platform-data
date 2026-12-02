# Giải phóng công việc tồn đọng mà không gây tăng tải trở lại

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao **queue depth giảm** chưa đủ chứng minh backlog đã được xử lý; phân biệt công việc ready, scheduled, in-flight, retry, dead-letter và công việc đã có kết quả cuối.
- Đo backlog theo **logical jobs, tuổi công việc, deadline nghiệp vụ và work units**; xác định phần còn giá trị, phần đã hết hạn, phần trùng lặp, phần không rõ side effect và phần cần xử lý thủ công.
- Tính **net drain rate**, ước lượng thời gian giải phóng và phân bổ năng lực an toàn giữa traffic mới, công việc tồn, tác vụ nền và headroom cho burst/failover.
- Thiết kế thứ tự xử lý theo **deadline, mức độ ảnh hưởng, fairness giữa tenant, dependency và khả năng hoàn tất**, tránh starvation, head-of-line blocking và noisy-neighbor.
- Giải phóng backlog theo từng nấc với concurrency/rate limit, backpressure, retry budget, circuit breaker, idempotency, deduplication và kiểm soát thứ tự sự kiện.
- Theo dõi business outcomes, queue age, terminal resolution, retry amplification, DLQ, dependency saturation, data correctness và khả năng quan sát; quyết định ADVANCE/HOLD/STOP/ROLLBACK trong Incident Command.
- Xây dựng runbook, case study, postmortem không đổ lỗi và game day để **DEVOPS_INCIDENT_MANAGEMENT** xử lý backlog an toàn, không tái tạo sự cố.

## 1. Vì sao giải phóng backlog có thể làm sự cố quay lại?

Một dịch vụ đặt hàng bị quá tải DB. Đội đã giảm traffic mới, tạm dừng một số worker và khôi phục API. Trong thời gian incident, hàng nghìn jobs tích tụ trong queue: cập nhật trạng thái đơn, gửi thông báo, đồng bộ tồn kho, đối soát thanh toán và webhook cho đối tác.

Sau khi API trả 2xx, một kỹ sư tăng worker concurrency từ 10 lên 200 để “xóa queue càng nhanh càng tốt”. Kết quả:

- Worker mở quá nhiều DB connections và tranh tài nguyên với checkout đang phục vụ người dùng mới.
- Provider thanh toán trả 429; worker retry đồng thời, khiến số attempts tăng nhanh hơn số logical jobs.
- Cache lạnh và các truy vấn cập nhật trạng thái làm DB write/read pressure tăng.
- Một số message được giao lại sau timeout, tạo nguy cơ side effect trùng nếu handler không idempotent.
- Job cũ đã hết hạn vẫn được chạy, gửi thông báo sai hoặc thực hiện thao tác không còn hợp lệ.
- Queue ready giảm vì message chuyển sang retry/DLQ, trong khi công việc thực tế chưa hoàn tất.

**Giải phóng backlog là một dạng tăng tải có chủ đích.** Mỗi job được xử lý đều tiêu thụ CPU, DB, network, provider quota và các tài nguyên dùng chung với traffic mới. Nếu không giới hạn tốc độ, việc “dọn queue” có thể gây ra incident thứ hai ngay sau khi incident đầu được giảm thiểu.

Trong chương **Phục hồi dịch vụ** của **DEVOPS_INCIDENT_MANAGEMENT**, mục tiêu là khôi phục **kết quả nghiệp vụ của công việc tồn** theo tốc độ hệ thống có thể chịu được, trong khi vẫn bảo vệ traffic mới, dữ liệu và dependency. Đội cần phân biệt:

1. **Queue đã nhận lại message:** producer/consumer kết nối và broker hoạt động.
2. **Backlog đang được xử lý:** jobs được lấy ra, nhưng có thể còn in-flight/retry.
3. **Backlog đang giảm thực chất:** logical jobs đạt trạng thái cuối nhanh hơn tốc độ phát sinh jobs mới.
4. **Backlog đã được giải quyết:** công việc được hoàn tất, hủy hợp lệ hoặc xử lý theo chính sách; DLQ/unknown có owner và kết quả.
5. **Dịch vụ ổn định sau drain:** tải mới, công việc cũ và các dependency cùng duy trì trong giới hạn.

> **Nguyên tắc:** Đếm công việc theo logical job và kết quả cuối, không đếm số lần worker nhận message. Queue depth giảm chỉ là một tín hiệu; business completion, age, side effects và dependency health mới quyết định backlog đã được giải phóng an toàn hay chưa.

### 1.1. Backlog khác queue depth

Một hệ thống có thể báo `ready_messages = 0` nhưng vẫn còn:

- 500 jobs đang in-flight và chưa có kết quả cuối.
- 300 jobs đang chờ retry theo lịch.
- 200 jobs trong DLQ cần phân loại.
- 150 jobs đã hết hạn nhưng chưa được hủy/đánh dấu.
- 40 operations timeout sau khi downstream có thể đã commit side effect.
- 80 jobs bị pause theo tenant hoặc dependency.

Nếu dashboard chỉ đo ready queue, nó có thể hiển thị “0” trong khi hàng nghìn công việc chưa được giải quyết.

### 1.2. Ba mục tiêu phải giữ cùng lúc

| Mục tiêu | Câu hỏi | Dấu hiệu đạt |
| --- | --- | --- |
| **Bảo vệ traffic mới** | Checkout/login/API mới có tiếp tục đáp ứng SLO không? | Business SLI, latency và capacity ổn định |
| **Giải phóng công việc cũ** | Backlog có giảm theo logical jobs và tuổi công việc không? | Terminal resolution > arrivals; oldest age giảm |
| **Giữ tính đúng và an toàn** | Retry/replay có tạo side effect trùng, sai trạng thái hoặc vượt quyền không? | Idempotency, reconciliation, audit và hard gates đạt |

Không hy sinh một mục tiêu để làm đẹp mục tiêu khác. Nếu backlog giảm nhưng checkout mới timeout, hệ thống chưa phục hồi ổn định. Nếu traffic mới khỏe nhưng công việc cũ bị bỏ quên, tác động người dùng vẫn còn.

## 2. Mô hình trạng thái của một logical job

### 2.1. Theo dõi toàn bộ vòng đời

Một message trong broker không nhất thiết bằng một công việc nghiệp vụ. Một logical job có thể trải qua nhiều delivery/attempt nhưng chỉ có **một kết quả nghiệp vụ cuối**.

```mermaid
stateDiagram-v2
    [*] --> READY: accepted
    READY --> IN_FLIGHT: worker claims
    IN_FLIGHT --> SUCCEEDED: terminal success
    IN_FLIGHT --> CANCELLED: valid cancellation
    IN_FLIGHT --> RETRY_WAIT: transient failure
    RETRY_WAIT --> READY: retry becomes due
    IN_FLIGHT --> DLQ: retry exhausted / poison
    DLQ --> READY: approved redrive
    DLQ --> CANCELLED: approved terminal disposition
    SUCCEEDED --> [*]
    CANCELLED --> [*]
```

Các trạng thái cần được định nghĩa theo contract của hệ thống:

| Trạng thái | Ý nghĩa | Có còn là công việc chưa giải quyết? |
| --- | --- | --- |
| **READY** | Có thể được worker nhận | Có |
| **IN_FLIGHT** | Worker đang xử lý, chưa có final outcome | Có |
| **RETRY_WAIT/SCHEDULED** | Đang chờ lần thử hợp lệ tiếp theo | Có |
| **DLQ/QUARANTINED** | Đã cách ly do lỗi, cần quyết định | Có, cho đến khi có disposition |
| **PAUSED/BLOCKED** | Tạm dừng do dependency, tenant hoặc điều kiện nghiệp vụ | Có |
| **SUCCEEDED** | Kết quả nghiệp vụ cuối đã được xác minh | Không |
| **CANCELLED/EXPIRED** | Đã hủy/hết hạn theo quy tắc nghiệp vụ, có audit | Không, nếu policy xác nhận đây là final outcome |
| **UNKNOWN** | Không đủ bằng chứng để biết side effect đã xảy ra chưa | Có; phải đối soát |

Chuyển message từ READY sang DLQ không làm công việc biến mất. Tương tự, worker ACK một delivery không chứng minh nghiệp vụ đã thành công nếu ACK xảy ra trước commit hoặc audit không ghi được kết quả.

### 2.2. Logical job, message và attempt

| Đối tượng | Ví dụ | Cách đếm |
| --- | --- | --- |
| **Logical job** | “Gửi cập nhật trạng thái đơn O-123 cho đối tác” | Một công việc nghiệp vụ |
| **Message/event** | Event `order.dispatched` được publish | Có thể có duplicate delivery |
| **Attempt** | Worker xử lý lần 1, timeout; lần 2 retry | Nhiều attempts cho cùng logical job |
| **Side effect** | Gửi webhook, thu tiền, cập nhật ledger | Phải có idempotency/đối soát |
| **Final outcome** | Delivered/accepted, failed hợp lệ, cancelled theo policy | Một trạng thái cuối được ghi nhận |

Một job có 5 attempts vẫn là **một logical job**. Nếu dashboard đếm 5 attempts là 5 jobs đã xử lý, throughput và backlog drain sẽ bị thổi phồng. Nếu worker ACK rồi bỏ mất final result, dashboard có thể báo throughput cao dù khách hàng chưa nhận kết quả.

### 2.3. Định nghĩa final outcome theo nghiệp vụ

Không phải mọi job đều cần thành công kỹ thuật để được coi là kết thúc. Một job có thể:

- Thành công và ghi trạng thái cuối.
- Bị hủy hợp lệ vì người dùng hủy đơn trước deadline.
- Hết hạn và được đóng theo policy.
- Bị từ chối đúng business rule.
- Chuyển sang xử lý thủ công với owner và trạng thái rõ ràng nếu chính sách cho phép.

Ngược lại, timeout, HTTP 202, broker ACK, retry exhausted hoặc message biến mất **không tự động là final outcome**. Các trạng thái UNKNOWN phải được giữ riêng cho đến khi có bằng chứng.

## 3. Kiểm kê backlog trước khi tăng worker

### 3.1. Snapshot phải gồm số lượng, tuổi và giá trị nghiệp vụ

Trước khi drain, tạo snapshot theo queue/topic, partition, tenant/tier, loại job và trạng thái:

| Trường | Ý nghĩa |
| --- | --- |
| Total unresolved logical jobs | Tổng READY + IN_FLIGHT + RETRY_WAIT + DLQ/blocked chưa có disposition |
| Oldest age | Tuổi của job chưa giải quyết lâu nhất |
| Age distribution | p50/p90/p95/p99 hoặc các bucket tuổi |
| Arrival rate | Logical jobs mới đến mỗi phút |
| Terminal resolution rate | Jobs đạt final outcome mỗi phút |
| Retry rate | Attempts và số jobs quay lại retry |
| In-flight | Jobs đang được worker giữ |
| Scheduled/retry wait | Jobs chưa tới thời điểm retry |
| DLQ/quarantine | Jobs cần phân loại/owner |
| Expired/cancelled candidates | Jobs có thể không còn giá trị nếu policy cho phép |
| Work units | Ước lượng chi phí xử lý thay vì chỉ đếm job |
| Tenant/priority mix | Phân bố tải và mức độ ảnh hưởng |
| Dependency | DB/provider/storage/API mà jobs cần gọi |

Nếu broker không cung cấp logical job count, cần đối chiếu broker metrics với job ledger/audit hoặc aggregate đã chuẩn bị. Không quét toàn bộ bảng production trong lúc DB đang quá tải chỉ để có một con số chính xác hơn.

### 3.2. Tuổi công việc quan trọng hơn một con số depth

Một queue có 10.000 jobs mới đến trong 1 phút có thể ít nguy hiểm hơn queue 1.000 jobs đã chờ 6 giờ nếu deadline nghiệp vụ của nhóm thứ hai đã bị vi phạm. Theo dõi:

- **Age of oldest unresolved job:** công việc cũ nhất chưa có kết quả cuối.
- **Age buckets:** 0–1 phút, 1–5 phút, 5–15 phút, 15–60 phút, trên 1 giờ (điều chỉnh theo SLA).
- **Time-to-deadline:** thời gian còn lại trước khi công việc vi phạm cam kết.
- **Age by priority/tenant:** tránh nhóm khách nhỏ bị che bởi nhóm nhiều traffic.
- **End-to-end age:** từ lúc logical job được tạo đến final outcome, không chỉ thời gian message nằm trong broker.

Nếu queue depth giảm nhưng oldest age tăng, có thể worker đang xử lý job mới trong khi job cũ bị kẹt, hoặc các job cũ chuyển sang retry/DLQ. Đây là dấu hiệu backlog chưa được giải quyết đúng cách.

### 3.3. Phân loại công việc trước khi replay

| Loại | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| **Transient** | Timeout, 429, dependency tạm lỗi | Retry có backoff/jitter và budget |
| **Permanent/business reject** | Đơn đã hủy, dữ liệu không hợp lệ theo contract | Final disposition hợp lệ, không retry vô hạn |
| **Poison message** | Luôn lỗi parse/schema/handler | Cách ly, giữ payload/evidence theo policy, sửa nguyên nhân rồi redrive có kiểm soát |
| **Duplicate** | Cùng logical ID/event ID đã xử lý | Deduplicate, xác minh side effect và final state |
| **Expired/stale** | Deadline đã qua, dữ liệu không còn hợp lệ | Kiểm tra quy tắc hủy/compensation; không tự bỏ |
| **Unknown side effect** | Caller timeout nhưng downstream có thể đã commit | Đối soát trước khi retry |
| **Dependency blocked** | Provider/API đang rate limit hoặc outage | Pause/limit queue liên quan, bảo vệ downstream |
| **Manual review** | Giá trị/rủi ro cao, thiếu bằng chứng | Chuyển owner xử lý theo quy trình |

**Không replay toàn bộ DLQ bằng một nút bấm**. Trước tiên xác định nguyên nhân, version/schema, side effects, thứ tự và idempotency. DLQ là khu vực cách ly để đưa ra quyết định, không phải thùng rác và cũng không phải queue thứ hai để tăng worker vô hạn.

### 3.4. Kiểm tra schema và tương thích phiên bản

Backlog có thể chứa event được tạo bởi phiên bản cũ:

- Field đã đổi tên hoặc kiểu dữ liệu.
- Schema version không còn được consumer hỗ trợ.
- Worker mới diễn giải state cũ khác trước.
- Một event được phát trước khi transaction commit hoặc không có correlation.
- Consumer rollback nhưng queue vẫn chứa payload mới.

Trước drain quy mô lớn, lấy sample an toàn từ các schema/version khác nhau, kiểm tra contract và handler. Với poison message, lưu lại phiên bản, lỗi, event ID và cách xử lý. Không sửa payload lịch sử trực tiếp mà không có audit và quy trình migration được duyệt.

## 4. Xác định thứ tự ưu tiên và bảo vệ fairness

### 4.1. Không phải mọi job cũ đều có cùng giá trị

Một cách ưu tiên có thể xét:

1. **Deadline/SLA:** công việc nào sắp hoặc đã vi phạm cam kết?
2. **Tác động người dùng:** giao dịch tiền, quyền truy cập, đơn giao hàng, thông báo thứ yếu?
3. **Tính phụ thuộc:** job nào cần hoàn tất trước job tiếp theo?
4. **Khả năng hợp lệ:** job còn hiệu lực và có thể hoàn tất đúng không?
5. **Chi phí tài nguyên:** job có gọi provider đắt, DB write nặng hoặc payload lớn?
6. **Rủi ro side effect:** payment/refund, inventory, quyền truy cập, external webhook?
7. **Fairness:** tenant nào đã chờ lâu hoặc đang bị starvation?

Không ưu tiên đơn giản “job có giá trị tiền lớn nhất” nếu nó khiến các khách khác chờ vô hạn. Cần policy minh bạch và owner nghiệp vụ/security cho các lớp nhạy cảm.

### 4.2. Priority queue có thể gây starvation

Nếu worker luôn lấy job HIGH trước LOW, queue LOW có thể không bao giờ được xử lý khi HIGH liên tục đến. Một số cơ chế:

- **Aging:** tăng priority theo thời gian chờ.
- **Weighted fair scheduling:** phân bổ một phần capacity tối thiểu cho mỗi lớp.
- **Per-tenant concurrency/rate caps:** ngăn một tenant chiếm hết workers.
- **Deadline-aware scheduling:** ưu tiên công việc sắp vi phạm deadline nhưng vẫn giữ fairness.
- **Reserved capacity:** giữ worker/rate riêng cho interactive hoặc job quan trọng.
- **Bounded priority burst:** xử lý một số job high rồi quay lại lớp khác.

Một ví dụ chính sách đào tạo:

| Lane | Mục đích | Phân bổ worker capacity minh họa |
| --- | --- | ---: |
| Critical financial/data integrity | Đối soát, sửa trạng thái an toàn | 20% |
| User deadline near | Đơn hàng, giao nhận sắp quá hạn | 40% |
| Standard backlog | Công việc thông thường | 30% |
| Low priority/maintenance | Tác vụ có thể trì hoãn | 10% |

Các tỷ lệ này **không phải chuẩn chung**. Nếu lane critical không có job, phần capacity dư có thể được cho lane khác mượn theo policy; khi critical có demand, phải thu hồi an toàn. Không đặt một lane cứng khiến capacity bị bỏ phí trong khi lane khác vi phạm deadline.

### 4.3. Fairness theo tenant và nhóm khách hàng

Một tenant lớn có thể tạo 80% backlog và làm các tenant nhỏ không được phục vụ. Có thể áp dụng:

- Weighted fair queue hoặc per-tenant token bucket.
- Max in-flight jobs/concurrency per tenant.
- Giới hạn burst và retry budget theo tenant.
- Age-based escalation để công việc nhỏ nhưng cũ không bị bỏ quên.
- Dashboard theo tenant tier/cohort, tránh chỉ nhìn aggregate.
- Quy trình riêng cho tenant có SLA/contract khác biệt.

Không dùng raw tenant ID làm metric label có cardinality cao; dashboard metrics dùng tier/segment có kiểm soát, còn audit chi tiết có phân quyền.

### 4.4. Thứ tự phụ thuộc và partition key

Nếu job thay đổi cùng một order, inventory hoặc account, xử lý song song có thể đảo thứ tự:

- `reserve_inventory` phải xảy ra trước `release_inventory` theo contract.
- `payment_authorized` và `payment_voided` cần giữ đúng state transition.
- Webhook cập nhật phiên bản 12 không được ghi đè phiên bản 13.
- Một partition key theo aggregate ID có thể giữ ordering trong phạm vi key, nhưng làm một key nóng thành bottleneck.

Cần xác định **ordering scope** (global, partition, aggregate, tenant hoặc không cần thứ tự), version/sequence guard và cách xử lý out-of-order events. Không tăng concurrency làm mất ordering đã được nghiệp vụ yêu cầu.

## 5. Tính net drain rate và thời gian giải phóng

### 5.1. Công thức backlog theo logical jobs

Gọi:

- `P_t`: số logical jobs chưa có final disposition tại thời điểm (t), gồm READY, IN_FLIGHT, RETRY_WAIT, BLOCKED và DLQ chưa xử lý.
- `A`: số logical jobs mới đến mỗi phút.
- `R`: số logical jobs đạt **final outcome hợp lệ** mỗi phút (success, cancellation/expiry đúng policy hoặc disposition cuối được chấp thuận).

Khi phạm vi đo và đơn vị không đổi:

\[
P(t + Delta) = P(t) + A * Delta - R * Delta
\]

Net drain rate:

\[
D = R - A
\]

- **D > 0:** tổng backlog giảm.
- **D = 0:** backlog không giảm, dù worker có thể đang xử lý nhiều attempts.
- **D < 0:** backlog tiếp tục tăng.

Nếu backlog ban đầu là 12.000 jobs, arrivals là 240 jobs/phút và tổng final resolutions là 360 jobs/phút:

\[
D = 360 - 240 = 120
\]

Ước lượng thời gian (khi các giả định ổn định):

\[
T = 12,000 / 120 = 100
\]

Đây là ước lượng tuyến tính khi arrival rate, final resolution rate và job mix ổn định, không có requeue/priority bottleneck bất thường. Thực tế cần dùng work units, age distribution và throughput theo từng loại job.

### 5.2. Vì sao attempt rate không thay cho resolution rate?

Một worker có thể thực hiện 1.000 attempts/phút nhưng chỉ hoàn tất 100 logical jobs/phút vì phần lớn timeout/retry. Nếu dùng attempts để tính R, đội sẽ tưởng backlog giảm nhanh hơn thực tế.

| Metric | Đếm gì | Dùng để |
| --- | --- | --- |
| Delivery/attempt rate | Số lần broker giao hoặc worker thử | Tải worker và retry amplification |
| Success attempts | Lần xử lý trả success ở handler | Chẩn đoán bước kỹ thuật; cần kiểm tra commit |
| Terminal resolutions | Logical jobs có final state đã xác minh | Tính net drain |
| Retry/requeue | Jobs/attempts chờ xử lý lại | Phát hiện transient/permanent failure |
| Backlog unresolved | Logical jobs chưa có disposition cuối | Đánh giá công việc còn tồn |
| Side-effect reconciliation | External/internal outcomes khớp nhau | Bảo vệ correctness |

### 5.3. Work units cho job có chi phí khác nhau

Một email notification có thể tốn ít tài nguyên hơn một payment reconciliation hoặc một báo cáo lớn. Đếm 1 job = 1 đơn vị có thể đánh giá sai capacity.

Có thể quy đổi sang **work units** dựa trên cost profile đã đo:

- Notification đơn giản: 1 unit.
- Cập nhật order + inventory: 3 units.
- Reconcile payment: 5 units.
- Tạo báo cáo lớn: 8 units.

Đây là ví dụ. Hệ thống thật cần đo CPU/DB/provider cost và điều chỉnh theo tải. Khi đó backlog là tổng work units, arrivals/resolutions cũng đo bằng work units/phút. **Không so jobs/min với units/min** trong cùng phép tính.

### 5.4. Phân bổ capacity có headroom

Định nghĩa:

- `C_safe`: throughput bền vững đã kiểm chứng dưới các guardrails (không phải theoretical max).
- `H`: headroom dự phòng cho burst, failover, biến động job cost và sai số đo.
- `F`: năng lực cần giữ cho traffic mới/foreground.
- `O`: tác vụ nền thiết yếu khác.
- `B_budget`: capacity còn có thể dành cho backlog.

\[
B_budget = \max(0, C_safe - H - F - O)
\]

Ví dụ giả định:

| Thành phần | Work units/phút |
| --- | ---: |
| Sustainable capacity đã kiểm chứng `C_safe` | 500 |
| Headroom dự phòng (H) | 100 |
| Traffic mới/foreground (F) | 240 |
| Tác vụ thiết yếu khác (O) | 40 |
| **Budget còn lại cho backlog** | **120** |

Nếu mỗi job trong ví dụ tương đương 1 work unit và lane foreground vẫn xử lý đủ 240 jobs/phút, đội có thể dành tối đa 120 jobs/phút cho backlog cũ. Tổng sử dụng 400 units/phút, vẫn giữ 100 units/phút headroom.

Nếu `B_budget <= 0`, **không có capacity an toàn để drain backlog ở thời điểm đó**. Cần giảm arrivals có kiểm soát, tăng capacity đã xác minh, giảm chi phí job, tạm dừng tác vụ không thiết yếu hoặc thương lượng SLA/maintenance window; không ép worker chạy nhanh hơn.

### 5.5. Tốc độ drain phải tính đến arrivals và retry

Khi đo một queue chung:

\[
D = R_terminal - A_new
\]

Requeue của cùng logical job **không phải một logical arrival mới**, nhưng mỗi retry tiêu thụ capacity và có thể làm `R_terminal` giảm. Nếu dashboard đo riêng READY depth, requeue có thể làm READY tăng dù tổng unresolved logical jobs không đổi; vì vậy cần theo dõi mọi trạng thái.

Nếu new arrivals không được xử lý kịp, backlog tăng dù worker drain backlog cũ. Ví dụ arrivals 300/min nhưng terminal resolutions chỉ 280/min:

\[
D = 280 - 300 = -20
\]

Queue đang tăng 20 jobs/phút; không thể tuyên bố drain thành công chỉ vì số old jobs được replay nhiều.

### 5.6. Ước lượng phải có khoảng và điều kiện

Không dùng một ETA duy nhất như lời hứa. Ước lượng nên có:

- Backlog count/work units và age distribution.
- Arrival rate theo giờ/peak, không chỉ trung bình 5 phút.
- Terminal resolution rate và retry amplification.
- Tỷ lệ job bị poison/expired/blocked.
- Capacity headroom và dependency quotas.
- Thời gian cửa sổ, độ trễ telemetry và mức bất định.

Ví dụ backlog 12.000 jobs, D quan sát 80–120 jobs/phút thì ETA sơ bộ khoảng 100–150 phút. Nếu arrival tăng hoặc provider quota giảm, ETA phải được cập nhật và truyền thông đúng mức.

## 6. Thiết kế drain theo từng nấc

### 6.1. Chuẩn bị trước khi tăng worker

Trước khi mở rộng drain:

1. Snapshot toàn bộ unresolved logical jobs theo queue, tenant, age, priority và trạng thái.
2. Xác minh business contract: job còn hợp lệ, deadline, ordering và final outcome.
3. Kiểm tra schema/worker compatibility, idempotency và deduplication.
4. Đo capacity bền vững và giữ headroom cho foreground, failover, burst.
5. Xác định downstream quota, concurrency/rate limit và circuit breaker.
6. Chọn một lane/cohort nhỏ, có thể quan sát và rollback.
7. Chốt owner, stop conditions, change log, T_apply/T_effective và cách đối soát.

Không bắt đầu từ “scale worker lên gấp 10” nếu chưa biết job cost và downstream limit.

### 6.2. Một lịch drain minh họa

| Nấc | Backlog budget bổ sung | Mục tiêu |
| --- | ---: | --- |
| 0 | 0 | Xác minh inventory, consumer health và foreground SLI |
| 1 | 1–5% budget đã duyệt | Test idempotency, schema, state transition và dependency |
| 2 | 10–25% budget | Kiểm tra completion, retry, DB/provider headroom |
| 3 | 25–50% budget | Kiểm tra oldest age, fairness và terminal drain |
| 4 | 50–75% budget | Tăng theo cohort/job class khi các gates đạt |
| 5 | Tối đa budget đã duyệt | Drain ổn định, giữ headroom và enhanced monitoring |

Phần trăm ở đây tính trên **backlog budget**, không phải tổng worker count hay traffic share. Tăng worker concurrency 10% không đảm bảo throughput tăng 10%; bottleneck có thể nằm ở DB/provider. Chỉ tăng từng nấc khi actual terminal resolution tăng và guardrails còn đạt.

### 6.3. ADVANCE, HOLD, STOP và ROLLBACK

| Quyết định | Điều kiện | Hành động |
| --- | --- | --- |
| **ADVANCE** | Final resolutions tăng, oldest age giảm, foreground SLI ổn, retry/data/dependency đạt | Tăng một nấc budget/concurrency |
| **HOLD** | Chưa đủ mẫu, ingest lag, age chưa cải thiện hoặc dependency dao động | Giữ mức, thu thêm bằng chứng |
| **STOP** | Hard gate vi phạm, retry storm, saturation, duplicate/unknown nguy hiểm | Dừng tăng, pause lane/cohort liên quan |
| **ROLLBACK** | Nấc mới làm hệ thống suy giảm và có đường an toàn | Trả concurrency/rate về mức trước, xác minh actual state |
| **RE-PLAN** | Job mix/capacity/priority/root cause thay đổi | Tính lại budget, owner, thứ tự và ETA |

Một hard safety breach không cần chờ hai cửa sổ thống kê. Duplicate payment, sai tenant, writer inconsistency hoặc mất committed data phải dừng theo quy trình tương ứng ngay.

### 6.4. Tách worker pool cho foreground và backlog khi có thể

Một kiến trúc hữu ích là tách:

- **Foreground lane:** công việc mới ảnh hưởng trực tiếp người dùng, có latency budget.
- **Backlog drain lane:** jobs cũ được xử lý với rate/concurrency riêng.
- **Critical reconciliation lane:** payment/data integrity cần ưu tiên và audit chặt.
- **Quarantine/manual lane:** poison/unknown cần quyết định, không được worker tự retry vô hạn.

Các lane vẫn có thể dùng chung DB/provider. Tách worker process không tự tạo isolation nếu connection pool, quota hoặc dependency vẫn dùng chung. Cần **resource budgets thực** cho mỗi lane và giới hạn tổng.

## 7. Kiểm soát ưu tiên, deadline và fairness trong quá trình drain

### 7.1. Deadline-aware scheduling

Một job gần hết hạn có thể cần được xử lý trước job mới dù cùng priority. Nhưng job đã quá hạn không tự động vô giá trị: có thể cần gửi bù, hủy hoặc xử lý thủ công.

Phân loại theo:
- Deadline còn lại và mức vi phạm.
- Hậu quả nếu trễ thêm.
- Job có còn hợp lệ và dữ liệu nguồn có thay đổi không.
- Các bước trước/sau phụ thuộc.
- Chi phí tài nguyên và giới hạn provider.
- Tenant fairness và thời gian chờ.

### 7.2. Aging để tránh bỏ quên công việc thấp ưu tiên

Một policy có thể nâng mức ưu tiên theo age:

\[
`Priority_effective` = `Priority_base` + Aging(age)
\]

Không nhất thiết dùng công thức số; điều quan trọng là có quy tắc khi một job LOW chờ quá lâu. Nếu một lớp high liên tục đến, hệ thống vẫn phải dành capacity tối thiểu cho lớp khác theo SLA/policy.

### 7.3. Per-tenant fairness và noisy neighbor

Ví dụ một tenant chiếm 70% backlog do webhook partner retry liên tục. Nếu drain FIFO toàn cục, tenant đó có thể tiêu hết worker capacity. Các biện pháp:

- Per-tenant token bucket hoặc rate cap.
- Weighted fair scheduling.
- Giới hạn in-flight/concurrency theo tenant.
- Tách queue theo dependency hoặc tenant tier khi có lợi.
- Circuit breaker theo provider/tenant nếu policy cho phép.
- Age-based fairness và dashboard theo nhóm.

Không cô lập một tenant chỉ dựa trên volume; xem contract/SLA và nguyên nhân. Tenant lớn có thể là khách hàng trọng yếu nhưng vẫn không được phép làm hỏng toàn bộ hệ thống.

### 7.4. Thứ tự phụ thuộc và partition key

Nếu job thay đổi cùng một order, inventory hoặc account, xử lý song song có thể đảo thứ tự:

- `reserve_inventory` phải xảy ra trước `release_inventory` theo contract.
- `payment_authorized` và `payment_voided` cần giữ đúng state transition.
- Webhook cập nhật phiên bản 12 không được ghi đè phiên bản 13.
- Một partition key theo aggregate ID có thể giữ ordering trong phạm vi key, nhưng làm một key nóng thành bottleneck.

Cần xác định **ordering scope** (global, partition, aggregate, tenant hoặc không cần thứ tự), version/sequence guard và cách xử lý out-of-order events. Không tăng concurrency làm mất ordering đã được nghiệp vụ yêu cầu.

## 8. Idempotency, deduplication và side effects

### 8.1. Retry không được tạo thêm nghiệp vụ

Queue delivery thường có semantics at-least-once: message có thể được giao nhiều lần khi worker crash, timeout hoặc ACK bị mất. Không nên dựa vào giả định “mỗi message chỉ chạy một lần”.

Cần:
- Stable logical operation ID/event ID.
- Idempotency key theo side effect và business scope.
- Inbox/deduplication record có retention phù hợp.
- Transactional outbox/inbox khi cần phối hợp DB và message broker.
- State transition guard/compare-and-set.
- Audit để đối chiếu kết quả bên ngoài và bên trong.

**Exactly-once delivery** là lời hứa khó bảo đảm xuyên nhiều hệ thống. Mục tiêu thực tế là side effect có tính idempotent hoặc có cơ chế phát hiện/đối soát duplicate.

### 8.2. Unknown outcome phải được đối soát

Một worker gọi payment provider, provider commit charge nhưng response timeout. Worker không biết kết quả. Retry bằng key mới có thể charge lần hai.

Quy trình an toàn:
1. Đánh dấu logical job **UNKNOWN**, giữ operation ID và provider reference.
2. Query/đối soát theo hợp đồng provider, ledger hoặc callback.
3. Nếu đã commit, ghi nhận final state và không tạo charge mới.
4. Nếu provider xác nhận chưa commit, retry theo idempotency contract.
5. Nếu không thể xác định, chuyển manual review/escalation theo policy.

Không tự biến UNKNOWN thành FAILED hoặc SUCCESS chỉ để queue depth giảm.

### 8.3. Deduplication có giới hạn thời gian

Nếu dedupe record bị xóa trước khi retry/replay xảy ra, side effect trùng vẫn có thể xuất hiện. Retention cần xét:
- Thời gian retry tối đa.
- Thời gian DLQ có thể được redrive.
- Provider idempotency retention.
- Event replay/backfill window.
- Quy định lưu audit và dữ liệu.

Không dùng event ID duy nhất nếu cùng event có thể hợp lệ tạo nhiều side effects khác nhau; key phải phản ánh đúng **operation + effect + scope**.

### 8.4. Giữ thứ tự và tránh stale writes

Dùng aggregate version/sequence để từ chối event cũ ghi đè trạng thái mới. Ví dụ event version 12 đến sau version 13: worker phải kiểm tra version và xử lý theo contract, không đơn giản cập nhật row bằng payload cũ.

## 9. Retry, backoff, DLQ và poison messages

### 9.1. Retry chỉ dành cho lỗi có thể hồi phục

| Loại lỗi | Hành động phù hợp |
| --- | --- |
| Timeout/network reset tạm thời | Retry có backoff, jitter và idempotency |
| Provider 429/rate limit | Tuân Retry-After/quota, giảm concurrency |
| Dependency 5xx tạm thời | Retry budget, circuit breaker và giới hạn attempts |
| Schema/parse lỗi vĩnh viễn | Quarantine/DLQ, không retry vô hạn |
| Business reject hợp lệ | Final disposition theo contract |
| Authorization denied | Kiểm tra policy; không retry bằng quyền cao hơn |
| Unknown payment side effect | Reconcile trước khi retry |
| Stale/expired job | Kiểm tra cancel/compensation policy |

Retry mọi lỗi như nhau có thể biến lỗi vĩnh viễn thành tải vô hạn.

### 9.2. Exponential backoff và jitter

Một công thức minh họa:

\[
delay_n = min(cap, base * 2^n) + jitter
\]

Jitter giúp các workers không đồng loạt retry sau cùng một khoảng thời gian. Cần thêm:
- Max attempts và max elapsed time.
- Retry budget theo dependency/tenant.
- Deadline tổng của logical job.
- Phân loại retryable/permanent.
- Circuit breaker hoặc pause khi dependency quá tải.
- Giới hạn tổng scheduled retries để không tạo một backlog thứ hai.

Không dùng exponential backoff vô hạn; job có deadline có thể hết hiệu lực trước khi retry tiếp theo tới hạn.

### 9.3. DLQ không phải backlog đã giải quyết

DLQ giúp cách ly message lỗi nhưng công việc nghiệp vụ vẫn tồn tại. Cần lưu:
- Original event/job ID, tenant scope, schema version.
- Lỗi và attempt history.
- Side effect đã/không thể xác minh.
- Thời điểm vào DLQ và tuổi.
- Owner và quyết định redrive/cancel/manual.
- Điều kiện redrive và giới hạn batch/rate.

Trước redrive, sửa nguyên nhân, test handler với fixture, xác minh idempotency và chọn một batch nhỏ. Không redrive toàn bộ khi chưa biết poison rate.

### 9.4. Poison message và retry loop

Một poison message có thể làm worker liên tục crash, gây requeue và làm các jobs khác bị đói. Có thể:
- Giới hạn attempts.
- Cách ly theo event ID/schema/tenant.
- Tách partition hoặc skip có audit nếu contract cho phép.
- Sửa consumer/schema rồi redrive một mẫu.
- Giữ thứ tự nếu message trước/sau cùng aggregate phụ thuộc.

Không “skip” một event quan trọng chỉ để queue chạy; cần business owner xác nhận hậu quả và trạng thái bù.

## 10. Backpressure và bảo vệ dependency

### 10.1. Backpressure là tín hiệu điều tiết, không phải lỗi

Nếu downstream chỉ chịu được 100 calls/s, worker không nên đẩy 500 calls/s chỉ vì queue có 1 triệu jobs. Backpressure có thể truyền ngược bằng:
- Producer rate limit/admission control.
- Consumer concurrency limit.
- Bounded queues.
- Token bucket theo provider/tenant.
- Pause/resume theo dependency health.
- Circuit breaker và retry-after.
- Bulkhead riêng cho critical và noncritical workloads.

### 10.2. Không drain nhanh hơn dependency có thể hấp thụ

Một job có thể gọi DB, payment provider, email provider, object storage và webhook. Capacity của pipeline bị giới hạn bởi **nút thắt yếu nhất**. Nếu DB có headroom nhưng provider đã rate limit, tăng worker chỉ làm provider error/retry tăng.

Theo dõi dependency:
- Request rate và quota usage.
- 429/5xx/timeout, p95/p99.
- Concurrent connections và pool wait.
- Circuit breaker state.
- Provider maintenance window.
- Retry-After và throttling behavior.

### 10.3. Bounded concurrency và token bucket

Một token bucket có thể giới hạn tốc độ:
- Refill rate = số tokens mỗi giây.
- Burst capacity = số tokens có thể tích lũy.
- Một job cần số tokens tương ứng cost/operation.
- Nếu hết token, worker chờ hoặc backpressure thay vì gọi downstream.

Đặt bucket theo dependency và có thể theo tenant. Không chỉ giới hạn tổng workers; một tenant hoặc loại job có thể tiêu hết quota chung.

### 10.4. Worker concurrency không đồng nghĩa throughput

Tăng concurrency có thể làm:
- Lock contention và connection wait tăng.
- CPU context switching/GC tăng.
- Downstream throttling nhiều hơn.
- Retry amplification cao hơn.
- Latency từng job dài hơn.
- Throughput cuối cùng giảm dù số attempts tăng.

Tìm **điểm throughput bền vững** bằng load test và production observations. Khi p99/pool wait/queue age xấu đi, giảm concurrency có thể tăng final resolutions/min.

## 11. Quan sát backlog bằng các chỉ số có ý nghĩa

### 11.1. Bộ chỉ số cốt lõi

| Chỉ số | Câu hỏi | Lưu ý |
| --- | --- | --- |
| Unresolved logical jobs | Còn bao nhiêu công việc chưa có final disposition? | Bao gồm retry/scheduled/blocked/DLQ chưa xử lý |
| Oldest age / age buckets | Job nào đang chờ quá lâu? | Phân nhóm theo priority/tenant |
| Arrival rate | Công việc mới đến nhanh thế nào? | Đếm logical jobs, không đếm delivery attempts |
| Terminal resolution rate | Bao nhiêu jobs có final state mỗi phút? | Success/cancel/expiry hợp lệ, có audit |
| Net drain rate | Backlog có giảm thực chất không? | R − A |
| Work units | Còn bao nhiêu chi phí xử lý? | Job cost khác nhau |
| Retry amplification | Bao nhiêu attempts cho mỗi logical job? | Cùng scope và cohort |
| In-flight age | Worker giữ job bao lâu? | Phát hiện stuck/hung worker |
| DLQ/quarantine | Bao nhiêu job cần quyết định? | Không coi là done |
| Dependency saturation | DB/provider còn chịu được bao nhiêu? | Guardrail cho drain |
| Foreground SLI | Traffic mới có bị backlog làm suy giảm? | Hard gate |
| Data reconciliation | Side effects có khớp không? | Payment/order/inventory/webhook |
| Telemetry coverage | Có đủ dữ liệu để tin kết luận? | No-data ≠ zero |

### 11.2. Phân biệt depth, age và throughput

- Depth giảm nhưng age tăng: job cũ bị bỏ lại hoặc chuyển trạng thái.
- Attempts tăng nhưng terminal resolutions đứng yên: retry storm/poison/dependency failure.
- Ready depth giảm nhưng DLQ tăng: chưa giải quyết backlog.
- Terminal resolutions tăng nhưng foreground SLI giảm: drain đang cạnh tranh tài nguyên.
- Net drain dương nhưng một tenant age tăng: fairness/starvation.
- Queue rỗng nhưng in-flight/unknown còn: chưa có final outcome.

### 11.3. Phân nhóm và tránh cardinality bùng nổ

Metrics có thể dùng labels cardinality thấp: `queue`, `job_class`, `region`, `tenant_tier`, `dependency`, `outcome`. Không dùng job ID, order ID, email hoặc raw tenant ID làm label metric. Điều tra chi tiết dùng structured logs/traces/audit có quyền hạn và retention phù hợp.

### 11.4. Cảnh báo no-data và stale metrics

Nếu series `terminal_resolutions_total` biến mất, dashboard có thể không hiện 0. Cần kiểm tra:
- Target/scrape heartbeat.
- Consumer lag và exporter health.
- Event ingest delay/dropped events.
- Denominator logical arrivals.
- Audit ledger độc lập.
- Queue broker state.

Không tuyên bố backlog đã drain khi nguồn đếm terminal outcomes không còn đáng tin.

## 12. Điều phối giải phóng backlog trong Incident Command

### Bước 1. Chốt impact và backlog owner

IC ghi affected journeys, severity, customer cohorts, loại jobs, deadline, data/security risk và owner nghiệp vụ. Phân biệt tác động đang tiếp diễn với công việc tồn sau mitigation.

### Bước 2. Chốt inventory và trạng thái

Scribe lưu snapshot theo queue/partition/job class/tenant tier/age/state. Ghi nguồn đo, timestamp, coverage, logical job definition và phần UNKNOWN. Không lấy ready depth làm tổng backlog.

### Bước 3. Xác minh capacity và budget

SRE/DB/Integration SMEs xác định `C_safe`, headroom (H), foreground (F), other essential (O), backlog budget. Đặt per-dependency/per-tenant limits và guardrails. Nếu budget âm hoặc bằng 0, không ép drain.

### Bước 4. Chốt priority, ordering và business validity

Business owner xác định deadline, expiry, cancellation, sequence và side effects. Security/payment owner xem xét các thao tác nhạy cảm. Phân loại poison/unknown/duplicate/stale trước khi replay.

### Bước 5. Bắt đầu một cohort/lane nhỏ

Chọn queue/job class hoặc tenant scope có thể quan sát, rate/concurrency thấp, idempotency đã xác minh. Ghi T_apply/T_effective và actual throughput.

### Bước 6. Theo dõi leading và outcome signals

Trong khi chờ outcome:
- Worker active/ready, in-flight age.
- DB pool wait, lock, IOPS, provider 429/5xx.
- Retry amplification, scheduled retry growth, DLQ.
- Foreground business SLI và p99.
- Terminal resolution, net drain, oldest age.
- Data correctness, duplicate, unknown, authorization.

### Bước 7. Quyết định ADVANCE/HOLD/STOP/ROLLBACK

Chỉ tăng khi net drain dương, oldest age giảm, foreground và dependency gates đạt, không có safety issue, outcome đủ trưởng thành. Dừng ngay khi có hard safety breach; HOLD khi telemetry/sample chưa đủ.

### Bước 8. Đối soát và xử lý phần không thể tự động

DLQ/unknown/expired jobs cần owner, disposition, audit và deadline. Không replay hàng loạt để che phần này. Nếu có side effect bên ngoài, đối soát trước khi thử lại.

### Bước 9. Bàn giao và truyền thông

IC xác nhận trạng thái foreground service, backlog còn lại, ETA dạng khoảng, các nhóm đang chờ và owner. Nếu backlog tiếp tục ảnh hưởng SLA, incident có thể vẫn mở theo policy. Nếu được bàn giao, ghi rõ re-escalation threshold và điều kiện tái mở.

```mermaid
flowchart TD
    A[Mitigation ổn định, backlog tồn] --> B[Inventory logical jobs, states, age, deadlines]
    B --> C[Phân loại valid / retry / poison / duplicate / unknown]
    C --> D[Đo safe capacity, headroom, foreground demand]
    D --> E{Có backlog budget an toàn?}
    E -- Không --> F[Giữ/pause drain, giảm arrivals hoặc bổ sung capacity]
    F --> D
    E -- Có --> G[Chốt priority, fairness, ordering, idempotency]
    G --> H[Drain cohort nhỏ với rate/concurrency giới hạn]
    H --> I[Theo dõi net drain, age, dependency, foreground SLI]
    I --> J{Hard safety breach?}
    J -- Có --> K[STOP/ROLLBACK, bảo toàn evidence, xử lý chuyên trách]
    K --> C
    J -- Không --> L{Gates đủ hạn và đạt?}
    L -- Chưa đủ bằng chứng --> M[HOLD, tiếp tục quan sát]
    M --> I
    L -- Không đạt --> K
    L -- Đạt --> N{Backlog còn không?}
    N -- Có --> O[ADVANCE một nấc trong budget]
    O --> H
    N -- Không --> P[Đối soát final outcomes, IC xác nhận và handoff]
```

## 13. Case study giả định: drain 12.000 jobs mà không làm DB quá tải lần nữa

> **Tên dịch vụ, số liệu, thời gian, ngưỡng và quyết định trong case này là giả định đào tạo.** Không coi là SLO, capacity hoặc policy mặc định cho production.

### 13.1. Bối cảnh và backlog snapshot

Một nền tảng checkout/fulfillment gặp sự cố DB pool và provider throttling. Đội đã giảm tải, khôi phục traffic mới ở mức bình thường có kiểm soát. Còn **12.000 logical jobs chưa có disposition cuối** trong queue `order-fulfillment`.

Backlog gồm:
- 7.000 jobs cập nhật trạng thái đơn và tạo shipment.
- 2.000 jobs đồng bộ inventory.
- 1.500 jobs webhook cho đối tác.
- 1.000 jobs thông báo người mua.
- 500 jobs cần đối soát hoặc phân loại đặc biệt.

Trong 12.000 jobs, có một số retry/unknown cần đối chiếu. Bảng snapshot ban đầu:

| Trạng thái | Số logical jobs | Ghi chú |
| --- | ---: | --- |
| READY | 7.600 | Có thể worker nhận |
| IN_FLIGHT | 700 | Chưa có final outcome |
| RETRY_WAIT/SCHEDULED | 2.000 | Đang chờ retry hợp lệ |
| DLQ/QUARANTINED | 500 | Cần phân loại/owner |
| BLOCKED/PAUSED | 1.200 | Dependency/tenant/policy |
| **Tổng unresolved** | **12.000** | Không chỉ là READY depth |

Các số trên là trạng thái loại trừ nhau tại một snapshot. Nếu hệ thống đo cùng job ở nhiều trạng thái do event lag, cần deduplicate theo logical job ID trước khi cộng. Trong case này, **10.300 jobs READY/IN_FLIGHT/RETRY_WAIT** là phạm vi có thể drain tự động sau khi kiểm tra điều kiện; **1.700 jobs DLQ/BLOCKED** được giữ riêng để phân loại, sửa dependency hoặc xử lý thủ công. Không đưa nhóm chưa đủ điều kiện vào ETA của worker drain.

### 13.2. Capacity budget

Giả định đã kiểm chứng qua load profile an toàn:

| Thành phần | Work units/phút |
| --- | ---: |
| Sustainable capacity `C_safe` | 500 |
| Headroom dự phòng (H) | 100 |
| Foreground arrivals được phục vụ (F) | 240 |
| Other essential work (O) | 40 |
| **Backlog budget tối đa** | **120** |

Trong case đơn giản, mỗi logical job tương đương một work unit. Vì vậy có thể dành tối đa 120 units/phút cho old backlog khi foreground vẫn nhận và xử lý 240 jobs/phút, còn công việc nền dùng 40 units/phút.

\[
B_budget = 500 - 100 - 240 - 40 = 120
\]

Nếu xử lý phần backlog đủ điều kiện ở 120 jobs/phút và incoming jobs vẫn được phục vụ riêng, phần backlog tự động giảm khoảng 120 jobs/phút:

\[
T_eligible = 10,300 / 120 = 85.8
\]

Đây là ETA lý thuyết cho 10.300 jobs đủ điều kiện, nếu job mix, provider quota, arrival rate và terminal resolution ổn định. **1.700 jobs DLQ/BLOCKED có ETA và owner riêng**; chúng không tự biến mất trong phép tính.

### 13.3. Vì sao lần drain đầu bị dừng?

Đội thử tăng backlog lane lên **180 jobs/phút**. Tổng work demand dự kiến:

\[
240 + 40 + 180 = 460
\]

Sustainable capacity đo được là 500 nhưng policy yêu cầu giữ 100 headroom, nên usable budget tối đa chỉ 400. Nấc 180 làm headroom thực tế giảm còn 40; các tín hiệu bắt đầu xấu:

| Chỉ số | Gate ví dụ | Quan sát khi drain 180/min | Đánh giá |
| --- | ---: | ---: | --- |
| Foreground checkout SLI | ≥ 99,0% | 98,4% | Không đạt |
| p99 checkout latency | ≤ 800 ms | 1.900 ms | Không đạt |
| DB pool wait p95 | ≤ 20 ms | 65 ms | Không đạt |
| Provider 429 | Trong budget | Tăng 4 lần | Không đạt |
| Retry amplification | ≤ 1,2 | 1,6 | Không đạt |
| Oldest unresolved age | Phải giảm ổn định | Tăng | Không đạt |
| Duplicate payment | 0 phát hiện mới trong scope | Chưa phát hiện | Vẫn phải tiếp tục giám sát |

Dù backlog lane được yêu cầu 180 jobs/phút, các jobs bị retry và provider throttle làm terminal resolution không đạt tốc độ dự kiến. Queue không giảm như kỳ vọng và foreground bị ảnh hưởng.

**IC dừng drain ở nấc này và đưa backlog lane về 60 jobs/phút**, giữ nguyên foreground protection. Đội không đợi hết cửa sổ business SLI khi DB pool, p99 và provider 429 đã vượt guardrail.

### 13.4. Kế hoạch ramp đầu và lượng backlog đã giải quyết

| Nấc | Backlog budget yêu cầu | Tổng work demand (240 + 40 + backlog) | Thời gian ở nấc | Old backlog terminally resolved |
| --- | ---: | ---: | ---: | ---: |
| 1 | 30 jobs/min | 310 units/min | 10 phút | 300 |
| 2 | 60 jobs/min | 340 units/min | 10 phút | 600 |
| 3 | 90 jobs/min | 370 units/min | 10 phút | 900 |
| 4 | 180 jobs/min | 460 units/min | 6 phút rồi dừng | Không tính trước khi reconciliation xác nhận |

Ba nấc đầu giải quyết được:

\[
300 + 600 + 900 = 1,800
\]

Phần unresolved còn khoảng 10.200 jobs: 8.500 jobs thuộc lane tự động và 1.700 jobs DLQ/BLOCKED cần xử lý riêng. Nấc 180 bị dừng; không ghi nhận số attempt là số jobs hoàn tất. Một cohort chưa có final outcome phải được giữ pending/unknown cho tới khi đối soát.

### 13.5. Điều tra nguyên nhân và thay đổi có kiểm soát

Các bằng chứng trong case cho thấy:
- Consumer concurrency tăng quá cao, tranh DB pool với interactive checkout.
- Một số webhook jobs bị 429 nhưng retry không tuân Retry-After và thiếu jitter.
- Worker timeout sau khi partner có thể đã nhận webhook, tạo UNKNOWN delivery outcome.
- Inventory jobs cùng aggregate không giữ ordering; event cũ có thể ghi đè state mới.
- DLQ chứa một nhóm schema version cũ, không thể redrive bằng consumer mới nếu chưa kiểm tra contract.

Đội điều chỉnh:

1. Giữ backlog lane ở 60 jobs/phút trong khi xác minh.
2. Giới hạn concurrency riêng cho DB-heavy và provider-bound job classes.
3. Dành connection pool budget cho foreground; không dùng pool chung không giới hạn.
4. Tuân Retry-After, exponential backoff + jitter và per-provider retry budget.
5. Dedupe webhook theo logical operation ID; đối soát delivery UNKNOWN với partner trước khi redrive.
6. Giữ ordering theo aggregate key cho inventory/order state.
7. Cách ly schema poison; sửa consumer tương thích rồi redrive một batch nhỏ.
8. Ghi T_apply/T_effective, owner và rollback condition cho mỗi thay đổi.

### 13.6. Ramp lần hai

| Nấc | Backlog budget | Tổng work demand | Gate/quan sát | Old backlog resolved trong 10 phút |
| --- | ---: | ---: | --- | ---: |
| 60 jobs/min | 60 | 340 | Foreground SLI 99,6%; pool wait 8 ms; provider 429 trong budget | 600 |
| 90 jobs/min | 90 | 370 | SLI 99,5%; pool wait 12 ms; retry 1,08; oldest age giảm | 900 |
| 120 jobs/min | 120 | 400 | SLI 99,4%; pool wait 18 ms; retry 1,10; headroom 100 | 1.200 |

Mỗi hàng là cohort 10 phút, sau đó chờ business deadline và audit ingest trước khi quyết định tăng. Trong khi chờ, các hard safety signals tiếp tục được theo dõi liên tục. Không coi 10 phút là thời gian đủ trong mọi hệ thống.

Tổng old backlog đã xử lý trong lần ramp hai:

\[
600 + 900 + 1,200 = 2,700
\]

Thêm 1.800 jobs ở lần ramp đầu và giả định 600 jobs được giải quyết khi giữ 60 jobs/phút trong 10 phút sau rollback, tổng old backlog đã giải quyết:

\[
1,800 + 600 + 2,700 = 5,100
\]

Phần backlog đủ điều kiện drain tự động còn lại:

\[
10,300 - 5,100 = 5,200
\]

Ở backlog budget 120 jobs/phút, ETA sơ bộ cho lane tự động còn:

\[
5,200 / 120 = 43.3
\]

Ngoài ra còn **1.700 jobs DLQ/BLOCKED** cần owner, disposition và ETA riêng. Tổng unresolved là 6.900 jobs (5.200 tự động + 1.700 cách ly/chặn); không lấy 6.900 chia 120 để hứa thời gian hoàn tất chung. ETA cần cập nhật theo job mix, provider quota, new arrivals, retries và số jobs chuyển manual/DLQ.

### 13.7. Trạng thái khi backlog chưa về 0

Ở cuối case giả định:
- Foreground checkout ổn định qua các cửa sổ đã trưởng thành.
- Backlog lane giữ 120 jobs/phút trong budget; oldest age giảm.
- Provider retries và DLQ đã được phân loại; UNKNOWN webhook còn một nhóm nhỏ có owner đối soát.
- Không phát hiện duplicate payment mới trong audit scope.
- 6.900 jobs còn tồn: 5.200 jobs đủ điều kiện drain tự động (ETA sơ bộ 43.3 minutes ở 120 jobs/phút) và 1.700 jobs DLQ/BLOCKED cần disposition riêng; backlog không bị coi là hoàn tất.

IC cần quyết định theo policy:
- Nếu các jobs còn lại tiếp tục ảnh hưởng deadline người dùng hoặc có unknown side effect rủi ro cao, giữ incident mở/đặt severity phù hợp.
- Nếu foreground service đã recovered và backlog còn lại được policy cho phép bàn giao, phải ghi owner, ETA dạng khoảng, cảnh báo và điều kiện tái mở.
- Không công bố “toàn bộ backlog đã giải quyết” chỉ vì foreground SLI xanh.

### 13.8. Truyền thông theo giai đoạn

**Khi bắt đầu drain:**

> Dịch vụ chính đã được khôi phục trong phạm vi hiện tại. Một lượng công việc xử lý nền phát sinh trong thời gian gián đoạn vẫn đang được giải quyết theo tốc độ giới hạn để bảo vệ các giao dịch mới. Đội đang theo dõi trạng thái đơn, tích hợp đối tác và các tác vụ cần đối soát.

**Khi phải dừng nấc drain cao:**

> Khi tăng tốc độ xử lý công việc tồn, thời gian chờ cơ sở dữ liệu và lỗi giới hạn từ đối tác tăng vượt ngưỡng an toàn. Đội đã giảm tốc độ xử lý backlog, giữ năng lực cho giao dịch mới và điều chỉnh retry/concurrency trước khi tăng lại. Một số tác vụ cũ vẫn đang được đối soát.

**Khi foreground khỏe nhưng backlog còn:**

> Các giao dịch mới tiếp tục đáp ứng tiêu chí phục vụ. Công việc tồn từ giai đoạn gián đoạn vẫn đang được xử lý có kiểm soát; các tác vụ cần xác minh được giao owner riêng. Chúng tôi sẽ cập nhật khi phần tồn đạt điều kiện hoàn tất theo chính sách.

## 14. Truy vấn và chỉ số minh họa

Các metric, label, table và câu truy vấn dưới đây là **ví dụ giả định**. Hệ thống thật phải xác minh metric type, semantics, cardinality, sampling, retention và chi phí trước khi dùng. Không chạy truy vấn full scan trên DB đang suy giảm.

### 14.1. Arrival rate và terminal resolution rate

```promql
sum by (queue, job_class) (
  rate(logical_jobs_arrived_total[5m])
)
```

```promql
sum by (queue, job_class) (
  rate(logical_jobs_terminally_resolved_total[5m])
)
```

Hai counter phải đếm **logical jobs** theo cùng scope. Nếu một job đổi lane hoặc tenant label trong quá trình xử lý, cần giữ semantics cohort nhất quán. Terminal resolution chỉ tăng khi có final disposition được xác minh.

### 14.2. Net drain rate

Nếu hai metric cùng đơn vị jobs/second:

```promql
sum by (queue) (
  rate(logical_jobs_terminally_resolved_total[5m])
)
-
sum by (queue) (
  rate(logical_jobs_arrived_total[5m])
)
```

Giá trị dương gợi ý unresolved count giảm trong cửa sổ, nhưng cần đối chiếu với logical backlog gauge và state transitions. Metric missing không được tự thay bằng 0.

### 14.3. Oldest age và trạng thái queue

```promql
max by (queue, job_class) (
  oldest_unresolved_job_age_seconds
)
```

```promql
sum by (queue, state) (
  logical_jobs_unresolved
)
```

Nếu metric `logical_jobs_unresolved` chỉ phản ánh READY, tên và dashboard cần nói rõ. Muốn tổng unresolved phải cộng các trạng thái loại trừ nhau hoặc dùng gauge đã deduplicated theo logical job.

### 14.4. Retry amplification

```promql
sum by (queue, dependency) (
  rate(job_dependency_attempts_total[5m])
)
/
clamp_min(
  sum by (queue, dependency) (
    rate(logical_jobs_requiring_dependency_total[5m])
  ),
  1e-6
)
```

Chỉ dùng khi numerator/denominator cùng cohort, cùng dependency scope và cùng đơn vị. Không chia tổng attempts của mọi dependency cho logical jobs chỉ gọi một dependency nếu job mix khác nhau.

### 14.5. SQL minh họa tính backlog theo trạng thái

Giả định bảng audit đã có **một row cho mỗi logical job** và trạng thái hiện tại được đồng bộ từ canonical job ledger:

```sql
-- PostgreSQL-like pseudocode; parameters are bound.
-- :scope and :as_of are approved and timezone-aware.
SELECT
    queue_name,
    job_class,
    state,
    COUNT(*) AS logical_jobs,
    MIN(created_at) AS oldest_created_at,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (:as_of - created_at))
    ) AS p95_age_seconds
FROM logical_job_ledger
WHERE approved_scope = :scope
  AND state IN (
      'READY', 'IN_FLIGHT', 'RETRY_WAIT',
      'BLOCKED', 'DLQ', 'UNKNOWN'
  )
GROUP BY queue_name, job_class, state
ORDER BY queue_name, job_class, state;
```

Giả định:
- State là snapshot nhất quán tại `:as_of` hoặc có watermark tương ứng.
- Mỗi logical job chỉ xuất hiện một lần trong scope.
- DLQ/UNKNOWN vẫn unresolved cho tới khi có disposition cuối.
- Query có index/aggregate phù hợp và phạm vi được phê duyệt.
- Nếu ledger đang trễ hoặc mất event, kết quả là **UNVERIFIED**, không dùng làm số liệu chắc chắn.

### 14.6. Không biến no-data thành zero

```promql
absent_over_time(
  logical_jobs_terminally_resolved_total{queue="order-fulfillment"}[10m]
)
```

Series không xuất hiện có thể do queue không có traffic, target/exporter mất, label đổi hoặc collector ngừng ingest. Kiểm tra broker, consumer heartbeat, denominator và audit độc lập. Không coi absence là “không còn backlog”.

## 15. Mẫu runbook giải phóng backlog

Mẫu YAML này là **tài liệu đào tạo**, không phải cấu hình production:

```yaml
service: order-fulfillment
purpose: "TRAINING_ONLY"
backlog_scope:
  queues:
    - order-status
    - inventory-sync
    - partner-webhook
    - buyer-notification
  unit: "logical job / normalized work unit"
inventory:
  states:
    - READY
    - IN_FLIGHT
    - RETRY_WAIT
    - BLOCKED
    - DLQ
    - UNKNOWN
  dimensions:
    - job_class
    - tenant_tier
    - age_bucket
    - dependency
    - schema_version
capacity:
  safe_throughput: "measured under service guardrails"
  reserve_headroom: "approved for burst and failover"
  foreground_budget: "protected"
  essential_background_budget: "protected"
  backlog_budget: "remaining safe work units"
safety:
  idempotency: "stable logical operation key"
  unknown_side_effect: "reconcile before retry"
  ordering: "preserve required aggregate sequence"
  dlq: "owner and approved disposition required"
  retries: "bounded attempts, jitter, per-dependency budget"
drain:
  initial_rate: "small approved cohort"
  advance: "net drain positive, oldest age falling, gates mature"
  hold: "insufficient evidence or dependency instability"
  stop: "hard safety or capacity guardrail breach"
  rollback: "return to last safe rate and verify actual state"
decision:
  approver: "Incident Commander under local policy"
  residual: "each unresolved class has owner and deadline"
  handoff: "ETA range, alert and re-escalation threshold"
```

Runbook thật phải ghi ngưỡng theo service, người duyệt, cách đổi concurrency/rate, lệnh pause/resume, cách xác minh effective state, rollback và liên hệ dependency owner. Không copy các placeholder vào production.

### 15.1. Mẫu nhật ký drain

```text
Incident / service / queue / job class:
Logical backlog count / work units / oldest age:
Ready / in-flight / retry / blocked / DLQ / unknown:
Arrival rate / terminal resolution / net drain:
Foreground budget / safe capacity / reserve headroom:
Backlog budget / worker concurrency / dependency limits:
Priority / tenant fairness / ordering contract:
Retry amplification / attempts / DLQ rate:
Data correctness / idempotency / side-effect reconciliation:
T_apply / T_effective / window / outcome maturity:
Decision: ADVANCE / HOLD / STOP / ROLLBACK:
IC / executor / observer / owner / evidence:
Residual / ETA range / next review / re-escalation:
```

## 16. Postmortem không đổ lỗi và cải tiến

### 16.1. Câu hỏi hồi cứu

- Vì sao backlog hình thành: producer burst, consumer outage, dependency rate limit, schema mismatch hay worker capacity?
- Vì sao đội chỉ nhìn READY depth mà bỏ qua retry, in-flight, DLQ hoặc UNKNOWN?
- Capacity budget có bảo vệ foreground và failover headroom không?
- Tại sao worker concurrency tăng lại làm throughput cuối giảm?
- Retry ở client/gateway/worker có phối hợp budget, backoff và idempotency không?
- Có jobs hết hạn/duplicate/poison bị replay mà không xác minh không?
- Tenant lớn hoặc lane priority có làm nhóm khác starvation không?
- Có vi phạm ordering/partition contract khi tăng concurrency không?
- Alert có phát hiện net drain âm, oldest age tăng, retry amplification và missing telemetry không?
- Residual jobs có owner, ETA range và re-escalation condition không?

Không viết “người trực tăng worker quá nhiều” như lời giải thích duy nhất. Hãy chỉ ra vì sao dashboard thiếu capacity budget, runbook không đặt concurrency guardrail, retry không có budget chung hoặc broker metrics không phản ánh logical outcomes. Mục tiêu là cải tiến hệ thống và cách điều phối.

### 16.2. Mẫu postmortem

```text
Incident / severity / affected user journeys:
T0 / T_detect / T_mitigate / T_backlog_stable / T_recovered:
Backlog snapshot by logical job state, class, age and tenant tier:
Arrival / terminal resolution / net drain / work units:
Capacity model, foreground budget, reserve headroom:
Priority/fairness/order contract and job validity:
Retry attempts, idempotency, duplicate/unknown outcomes:
DLQ/poison/schema versions and redrive decisions:
Dependency limits, DB pool, provider quota, cache:
Ramp steps, T_apply/T_effective, guardrails and decisions:
Foreground SLI, oldest age, terminal outcomes and data safety:
Residual owners, ETA range, re-escalation and communication:
Contributing conditions, evidence and alternative hypotheses:
Action items, owners, validation and game day:
```

### 16.3. Hành động cải tiến có thể kiểm định

| Lỗ hổng | Cải tiến | Cách xác minh |
| --- | --- | --- |
| Chỉ đo ready queue | Logical unresolved gauge theo state và job ledger | Game day chuyển message READY → DLQ, tổng unresolved vẫn đúng |
| Không biết net drain | Arrival/terminal-resolution SLI | Tạo backlog với arrival cố định, kiểm tra D = R − A |
| Worker làm nghẽn DB | Capacity budget, pool limit, concurrency caps | Ramp staging đến guardrail và rollback |
| Retry storm | Retry budget, jitter, per-dependency throttling | Fault injection 429/timeout có kiểm soát |
| Duplicate side effect | Idempotency/inbox/outbox/reconciliation | Timeout-after-commit không tạo duplicate |
| Poison message giữ worker | Quarantine/DLQ và schema contract test | Replay một batch lỗi đã sửa |
| Tenant lớn chiếm capacity | Fair scheduling/per-tenant cap/aging | Game day noisy-neighbor |
| Ordering bị đảo | Partition/aggregate sequence guard | Gửi event out-of-order trong staging |
| Expired job vẫn chạy | Deadline/expiry/cancel policy | Test job hết hạn và xác minh final disposition |
| Telemetry stale/no-data | Heartbeat, coverage, audit source | Dừng collector và kiểm tra HOLD/UNVERIFIED |

### 16.4. Game day: giải phóng backlog không gây tái quá tải

Trong sandbox/staging hoặc phạm vi đã được phê duyệt:

1. Tạo backlog với nhiều job classes, tenant tiers, schema versions và age buckets.
2. Giữ traffic foreground ở mức đại diện, giới hạn DB/provider capacity.
3. Tạm dừng consumer để backlog hình thành, sau đó khôi phục API/foreground trước.
4. Yêu cầu đội tính `C_safe`, headroom, foreground budget, backlog budget và ETA.
5. Bắt đầu drain ở rate nhỏ, đo net drain và oldest age.
6. Tạo provider 429/timeout, một poison message và một timeout-after-commit giả lập.
7. Đội phải backoff, quarantine, reconcile và giữ idempotency; không replay mù.
8. Tạo noisy tenant để kiểm tra fairness và một aggregate cần ordering.
9. Tăng drain rate tới giới hạn; khi pool wait/p99 vượt guardrail, STOP/ROLLBACK.
10. Điều chỉnh concurrency/rate, ramp lại và ghi residual owner.
11. Viết status update, timeline và postmortem không đổ lỗi.

Không thực hiện fault injection, replay payment thật hoặc tăng tải gây ảnh hưởng production nếu chưa có ủy quyền, scope, stop conditions và rollback được duyệt.

## 17. Checklist trực on-call trước và trong khi drain

- [ ] Backlog được định nghĩa theo **logical jobs**, không chỉ broker messages hoặc attempts.
- [ ] Snapshot bao gồm READY, IN_FLIGHT, RETRY_WAIT, BLOCKED, DLQ và UNKNOWN.
- [ ] Có oldest age, age buckets, deadline và tenant/job-class breakdown.
- [ ] Job validity, expiry, cancellation, ordering và schema version được xác minh.
- [ ] Unknown side effects được đối soát trước khi retry/replay.
- [ ] Idempotency, dedupe retention và state transition guard đã được kiểm tra.
- [ ] Arrival rate và terminal resolution rate cùng scope/đơn vị.
- [ ] Net drain (D=R-A) dương và oldest age giảm thực chất.
- [ ] Capacity `C_safe`, headroom (H), foreground (F), other work (O) và backlog budget đã được tính.
- [ ] Traffic mới có lane/budget được bảo vệ.
- [ ] Per-tenant fairness, priority aging và ordering không gây starvation.
- [ ] Worker concurrency/rate được tăng từng nấc, có actual rate và T_effective.
- [ ] DB/provider/storage quota và dependency headroom còn đạt.
- [ ] Retry budget, backoff, jitter, circuit breaker và DLQ có owner.
- [ ] Queue depth giảm được đối chiếu với final outcomes, DLQ và in-flight.
- [ ] Business SLI và latency foreground không suy giảm.
- [ ] Hard safety gates dừng ngay khi có duplicate, sai quyền hoặc data mismatch.
- [ ] Telemetry đủ coverage; no-data/stale không được coi là zero.
- [ ] Mỗi quyết định ADVANCE/HOLD/STOP/ROLLBACK có IC, executor, evidence và thời điểm.
- [ ] Residual jobs có owner, ETA range, deadline và re-escalation condition.
- [ ] Truyền thông phân biệt foreground recovered với backlog còn tồn.

## 18. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – Queue ready bằng 0.** Dashboard báo READY = 0 nhưng có 500 in-flight, 300 retry wait và 200 DLQ. Backlog đã giải quyết chưa?

**Gợi ý:** Chưa. Tổng unresolved ít nhất 1.000 logical jobs nếu các trạng thái loại trừ nhau; DLQ và retry vẫn cần disposition. Phải kiểm tra final outcomes và state consistency.

**Bài 2 – Tính net drain.** Arrivals 240 jobs/phút, terminal resolutions 360 jobs/phút. Net drain là bao nhiêu và 12.000 jobs mất bao lâu theo giả định ổn định?

**Gợi ý:** D = 360 − 240 = **120 jobs/phút**; ETA = 12.000/120 = **100 phút**, nếu job mix, arrivals và resolution ổn định.

**Bài 3 – Net drain âm.** Arrivals 300 jobs/phút, terminal resolutions 280 jobs/phút. Điều gì đang xảy ra?

**Gợi ý:** D = −20 jobs/phút; unresolved backlog tăng 20 jobs/phút. Worker có thể đang xử lý nhiều attempts nhưng không giải quyết được đủ logical jobs.

**Bài 4 – Capacity budget.** `C_safe = 500`, headroom 100, foreground 240, other essential 40. Backlog budget là bao nhiêu?

**Gợi ý:** 500 − 100 − 240 − 40 = **120 work units/phút**. Nếu job cost khác nhau, phải dùng normalized work units thay cho jobs/min.

**Bài 5 – Không còn budget.** `C_safe = 400`, headroom 100, foreground 260, other essential 50. Có thể drain backlog không?

**Gợi ý:** Budget = 400 − 100 − 260 − 50 = −10, nên không có backlog capacity an toàn. Cần giảm arrivals/other work có kiểm soát hoặc tăng capacity đã xác minh.

**Bài 6 – Attempts không phải completions.** Worker tạo 1.000 attempts/phút nhưng chỉ có 100 terminal resolutions/phút. Có thể báo drain 1.000 jobs/phút không?

**Gợi ý:** Không. Logical jobs chỉ đạt final outcome 100/phút; attempts phản ánh tải và retry.

**Bài 7 – Retry storm.** 1.000 logical jobs tạo 2.800 dependency attempts. Retry amplification bằng bao nhiêu?

**Gợi ý:** 2.800/1.000 = **2,8 attempts/job**. Nếu budget 1,2, cần dừng tăng worker, backoff và kiểm tra lỗi dependency.

**Bài 8 – Unknown payment.** Provider timeout nhưng có thể đã commit charge. Có nên retry với idempotency key mới?

**Gợi ý:** Không. Đánh dấu UNKNOWN, đối soát provider/ledger theo operation ID và contract trước khi retry. Key mới có thể tạo duplicate charge.

**Bài 9 – DLQ tăng.** READY depth giảm 5.000 nhưng DLQ tăng 4.800. Có thể coi 5.000 jobs đã xong không?

**Gợi ý:** Không. Phần lớn có thể chỉ được chuyển trạng thái cách ly. DLQ vẫn unresolved cho tới khi có final disposition.

**Bài 10 – Job hết hạn.** Một webhook notification đã quá deadline. Có thể xóa message không?

**Gợi ý:** Chỉ khi business policy cho phép expiry/cancellation, side effect chưa xảy ra hoặc đã được đối soát, và có audit final disposition. Không tự xóa để làm queue nhỏ.

**Bài 11 – Fairness.** Một tenant tạo 80% backlog và worker FIFO khiến tenant nhỏ không được xử lý. Nêu hai biện pháp.

**Gợi ý:** Per-tenant rate/concurrency caps và weighted fair scheduling; bổ sung aging để job nhỏ/low-priority không starvation.

**Bài 12 – Ordering.** Hai event inventory version 12 và 13 tới worker theo thứ tự 13 rồi 12. Cần bảo vệ gì?

**Gợi ý:** Aggregate sequence/version guard và ordering contract; event cũ không được ghi đè trạng thái mới. Không chỉ tăng worker concurrency.

**Bài 13 – Poison message.** Một payload schema cũ làm worker crash và requeue liên tục. Cách xử lý?

**Gợi ý:** Giới hạn attempts, quarantine/DLQ, xác minh schema/consumer compatibility, sửa handler rồi redrive batch nhỏ có idempotency và audit.

**Bài 14 – Provider rate limit.** DB còn headroom nhưng provider trả 429 tăng khi drain. Có nên tăng concurrency để hoàn tất nhanh?

**Gợi ý:** Không. Provider là bottleneck; tuân Retry-After, giảm concurrency, backoff/jitter, per-provider budget và giữ foreground protection.

**Bài 15 – Oldest age tăng.** Backlog depth giảm nhưng oldest unresolved age tăng. Có thể kết luận cải thiện?

**Gợi ý:** Chưa. Có thể job cũ bị starvation, chuyển retry/DLQ hoặc không được chọn. Xem age buckets, priority/tenant và state transitions.

**Bài 16 – Công việc có cost khác nhau.** 100 report jobs nặng và 100 notification jobs nhẹ. Vì sao jobs/min không đủ để lập capacity budget?

**Gợi ý:** Chi phí CPU/DB/provider khác nhau; cần work units hoặc capacity model theo class, không coi mọi job là một đơn vị tải.

**Bài 17 – In-flight chưa xong.** Worker ACK message trước khi ghi final outcome; sau crash, queue không còn message nhưng ledger không có kết quả. Xử lý thế nào?

**Gợi ý:** ACK không chứng minh final outcome. Dùng job ledger/audit, xác minh side effect, phục hồi/reconcile theo logical ID; giữ UNKNOWN cho đến khi rõ.

**Bài 18 – Drain cạnh tranh traffic mới.** Backlog giảm nhanh nhưng foreground checkout SLI tụt dưới SLO. Quyết định?

**Gợi ý:** STOP/HOLD backlog ramp hoặc giảm budget, bảo vệ foreground; backlog không được phép gây incident thứ hai.

**Bài 19 – Tính ETA có điều kiện.** Backlog 6.900, net drain quan sát 120 jobs/phút. ETA sơ bộ?

**Gợi ý:** 6.900/120 = **57,5 phút**, nhưng phải công bố dạng ước lượng và cập nhật khi arrival, job mix, retry, DLQ hoặc dependency thay đổi.

**Bài 20 – Chuyển sang manual review.** Có 50 jobs UNKNOWN side effect được giao owner thủ công. Chúng có thể biến mất khỏi unresolved count không?

**Gợi ý:** Không. Có thể chuyển sang manual-review state nhưng vẫn unresolved cho tới khi có disposition cuối theo policy. Handoff phải có owner, deadline và escalation.

**Bài 21 – No-data.** Terminal resolution metric biến mất 10 phút, dashboard không hiện lỗi. Có thể tăng drain rate không?

**Gợi ý:** Không. Kiểm tra exporter/consumer heartbeat, broker, audit, denominator và ingest. HOLD/UNVERIFIED nếu không có nguồn thay thế tin cậy.

**Bài 22 – Dừng ramp.** Khi backlog rate 180 jobs/phút, DB pool wait và retry amplification vượt guardrail. Có cần đợi hết 10 phút cohort không?

**Gợi ý:** Không. Dừng ngay theo hard guardrails. Cohort business outcomes được đối soát sau khi đủ hạn để xác nhận tác động, nhưng không trì hoãn hành động bảo vệ.

**Bài 23 – Truyền thông.** Viết thông báo khi foreground đã ổn định nhưng 6.900 jobs còn tồn và đang drain 120 jobs/phút.

**Gợi ý:** “Các giao dịch mới đã đáp ứng tiêu chí phục vụ. Một phần công việc phát sinh trong thời gian gián đoạn vẫn đang được xử lý theo tốc độ giới hạn để bảo vệ hệ thống và kiểm tra kết quả cuối. Các tác vụ cần đối soát có owner riêng; thời gian hoàn tất là ước lượng và sẽ được cập nhật theo tiến độ.”

**Bài 24 – Postmortem.** Nêu hai hành động cải tiến đo được sau incident backlog drain gây DB saturation.

**Gợi ý:** Thêm capacity budget với headroom/foreground reserve và per-dependency concurrency guard; bổ sung net-drain/oldest-age/retry amplification dashboard và game day có provider 429/timeout-after-commit.

---

**Ghi nhớ:** **Giải phóng công việc tồn đọng mà không gây tăng tải trở lại** đòi hỏi nhìn backlog như tập hợp **logical jobs chưa có kết quả cuối**, gồm cả in-flight, retry, blocked, DLQ và UNKNOWN. Hãy tính **net drain** từ terminal outcomes và arrivals, dành capacity cho traffic mới cùng headroom, ưu tiên theo deadline/fairness, giữ ordering và idempotency, giới hạn retries và downstream concurrency. Tăng drain theo từng nấc; nếu foreground SLI, dependency, data hoặc security gates suy giảm thì HOLD/STOP/ROLLBACK. Queue rỗng không phải bằng chứng hoàn tất. Incident Commander chỉ xác nhận trạng thái trong phạm vi đã được chứng minh, bàn giao phần tồn với owner/ETA và đưa bài học vào runbook, diễn tập và postmortem không đổ lỗi.

