# Đặt tiêu chí nghiệm thu kiểm chứng được cho hành động khắc phục

Sau một sự cố thanh toán, đội kỹ thuật tạo action: “Sửa retry để tránh giao dịch trùng”. Ticket được giao, code được merge, unit tests pass và trạng thái chuyển Done. Nhưng khi provider trả timeout sau khi đã capture tiền, service vẫn không biết giao dịch thành công hay thất bại. Client retry bằng request mới, tạo một payment effect thứ hai. Nhóm đã hoàn thành phần code được mô tả, nhưng **rủi ro mà action được tạo ra để xử lý vẫn còn**.

Vấn đề nằm ở tiêu chí nghiệm thu. “Sửa retry” không định nghĩa trạng thái nào phải được bảo vệ, điều kiện lỗi nào cần thử, side effect nào không được phép xảy ra và bằng chứng nào chứng minh hành vi đúng. Một action chỉ có thể được nghiệm thu đáng tin cậy khi tiêu chí trả lời được:

1. **Hành vi hoặc trạng thái nào phải đúng sau thay đổi?**
2. **Trong điều kiện nào và trên phạm vi nào?**
3. **Ngưỡng, deadline hoặc invariant nào phải được giữ?**
4. **Điều gì tuyệt đối không được xảy ra?**
5. **Bằng chứng nào chứng minh điều đó?**
6. **Ai xác nhận và phần rủi ro nào còn lại?**

Tiêu chí nghiệm thu tốt biến một đề xuất khắc phục thành một **hợp đồng có thể kiểm tra giữa người thực hiện, người dùng hệ thống và người xác nhận**. Nó giúp tránh tình trạng code đã merge nhưng user journey vẫn lỗi, dashboard xanh vì không có dữ liệu, hoặc một mitigation làm giảm tải nhưng phá tính đúng của giao dịch.

Bài học thuộc chương **Cải tiến phòng ngừa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

- Chuyển risk statement thành outcome, invariant và acceptance criteria.
- Viết tiêu chí có trigger, scope, điều kiện, ngưỡng và kết quả quan sát được.
- Phân biệt implementation checklist, functional acceptance và effectiveness evidence.
- Thiết kế test matrix gồm happy path, negative path, boundary, concurrency và partial failure.
- Chọn metric, denominator, cohort, time window và no-data behavior phù hợp.
- Nghiệm thu thay đổi về correctness, performance, security, operations và rollout.
- Thu thập evidence, ghi residual risk và quyết định Done/Not Done minh bạch.

## 1. Nghiệm thu action là kiểm tra outcome, không kiểm tra số bước đã làm

Một action có thể gồm nhiều deliverables: code, config, dashboard, alert, runbook và training. Các deliverables cho biết nhóm đã tạo ra gì; acceptance criteria xác định **những deliverables đó có đạt mục tiêu khắc phục hay không**.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Task/checklist** | Nhóm đã thực hiện bước nào? | Thêm metric, viết alert rule, merge PR. |
| **Implementation complete** | Thay đổi đã được triển khai ở đâu? | Alert được deploy ở region A/B. |
| **Acceptance criteria** | Hành vi/kết quả cần đúng là gì? | Alert phát khi logical payment vượt deadline và không phát khi chỉ có request retry nhưng operation vẫn hoàn tất đúng hạn. |
| **Effectiveness evidence** | Rủi ro thực tế đã giảm chưa? | Game day timeout-after-capture không tạo duplicate effect; overdue unknown được phát hiện trong mục tiêu. |
| **Residual risk** | Điều gì vẫn có thể xảy ra? | Provider outage kéo dài có thể giữ operation pending, cần reconciliation. |

### 1.1. Ví dụ: “thêm alert” chưa phải acceptance

Checklist:

- [ ] Tạo Prometheus rule.
- [ ] Thêm dashboard.
- [ ] Gửi thông báo tới on-call.

Acceptance:

- Khi một logical operation ở trạng thái pending vượt deadline nghiệp vụ đã định nghĩa, alert phát trong ngưỡng phát hiện đã duyệt.
- Alert có service, provider, region, operation class và runbook link; không chứa dữ liệu nhạy cảm.
- Khi operation đã hoàn tất đúng hạn, alert không phát.
- Khi telemetry không có sample, hệ thống báo no-data/coverage gap thay vì coi là healthy.
- Alert test xác nhận routing tới đúng rotation và người trực có thể tìm được evidence.

### 1.2. Tiêu chí phải gắn với risk được xử lý

Nếu risk là duplicate payment, acceptance cần kiểm tra **side effect duy nhất** qua retries, timeout và duplicate callbacks. Chỉ kiểm tra HTTP response 200 là không đủ. Nếu risk là tenant starvation, acceptance phải đo fairness theo tenant; tổng queue throughput tăng không chứng minh starvation đã hết.

## 2. Bắt đầu từ risk statement và outcome

Trước khi viết tiêu chí, đọc lại risk statement:

> Khi **[trigger]**, do **[weakness]**, hệ thống có thể **[failure/propagation]**, dẫn đến **[user/business impact]** trên **[scope]**.

Sau đó chuyển thành outcome:

> Sau thay đổi, khi **[điều kiện liên quan]**, hệ thống phải **[hành vi an toàn mong muốn]** trong **[scope/giới hạn]**, giữ **[invariant]**, và cung cấp **[evidence]** để xác nhận.

### 2.1. Ví dụ chuyển risk thành outcome

**Risk:** Khi provider timeout sau capture, payment service có thể không biết trạng thái cuối và người dùng có thể retry, gây duplicate charge.

**Outcome mong muốn:**

- Mỗi logical payment operation có stable reference xuyên suốt retries.
- Timeout sau submit không bị coi là thất bại chắc chắn.
- Operation chuyển sang pending/unknown và được reconciliation.
- Một logical operation không tạo quá một payment effect.
- Người dùng nhìn thấy trạng thái phù hợp, không bị hướng dẫn submit lại khi outcome chưa rõ.

### 2.2. Outcome phải quan sát được

Tránh các outcome:

- “Hệ thống ổn định hơn.”
- “Retry an toàn.”
- “Monitoring đầy đủ.”
- “Runbook tốt hơn.”

Thay bằng điều quan sát được:

- Attempts trên mỗi logical operation không vượt budget.
- Duplicate payment effects bằng 0 trong test scenarios đã định nghĩa.
- Pending operations vượt deadline được phát hiện và có reconciliation owner.
- Alert route đúng rotation trong thời gian mục tiêu.
- Người trực hoàn thành các bước runbook trong game day và không thực hiện hành động nguy hiểm.

## 3. Phân biệt acceptance criteria và effectiveness measures

Hai lớp tiêu chí bổ sung nhau:

| | Acceptance criteria | Effectiveness measure |
|---|---|---|
| **Mục tiêu** | Xác nhận thay đổi đáp ứng yêu cầu đã định nghĩa. | Xác nhận control làm giảm risk trong điều kiện thực tế/đại diện. |
| **Thời điểm** | Trước/đến lúc release và nghiệm thu. | Sau rollout, game day và trong thời gian vận hành. |
| **Ví dụ** | Retry policy tuân thủ deadline và idempotency. | Provider latency tăng nhưng duplicate effect không xuất hiện, checkout giữ SLO. |
| **Bằng chứng** | Unit/integration/contract test, review, deployment. | Game day, production metrics, audit, recurrence/impact trends. |

### 3.1. Acceptance có thể pass nhưng effectiveness vẫn cần theo dõi

Integration test có thể chứng minh một code path không tạo duplicate. Nhưng traffic thực tế có client version cũ, nhiều region và provider behavior khác nhau. Vì vậy:

- Acceptance xác nhận scope test đã định nghĩa.
- Rollout validation xác nhận deployment đúng scope.
- Effectiveness review xác nhận control tiếp tục hoạt động trong workload thật.

Không kéo dài ticket vô hạn để đợi một incident hiếm tái diễn. Dùng test/leading indicators để nghiệm thu, rồi theo dõi lagging outcomes theo chu kỳ.

### 3.2. Không đánh tráo acceptance sau khi test fail

Nếu tiêu chí ban đầu không thể đáp ứng, dừng và ghi decision:

- Điều kiện nào không đạt?
- Risk statement có cần cập nhật?
- Giải pháp hiện tại có giới hạn gì?
- Có cần đổi scope/approach?
- Ai có thẩm quyền duyệt thay đổi?
- Residual risk được quản lý thế nào?

Không giảm ngưỡng hoặc xóa negative test chỉ để đóng ticket.

## 4. Anatomy của một acceptance criterion tốt

Một tiêu chí có thể kiểm tra thường gồm:

1. **Trigger/precondition:** điều kiện bắt đầu.
2. **Scope:** service, route, tenant, region, version hoặc cohort.
3. **Action/behavior:** hệ thống/người vận hành phải làm gì.
4. **Expected result:** trạng thái hoặc outcome cần đạt.
5. **Threshold/time bound:** ngưỡng, deadline, latency hoặc thời gian phát hiện.
6. **Guardrail/invariant:** điều không được vi phạm.
7. **Evidence method:** test/metric/log/audit/exercise.
8. **Pass/fail rule:** điều kiện rõ để verifier quyết định.

### 4.1. Mẫu câu

> **Khi** [trigger] trên [scope], hệ thống phải [behavior] trong [time/threshold], đồng thời giữ [invariant/guardrail]. Tiêu chí đạt khi [measurable result] được xác nhận bằng [evidence] trong [environment/window].

### 4.2. Ví dụ cụ thể

> Khi provider trả 429 hoặc timeout cho payment request, service chỉ retry các lỗi được phân loại transient, không vượt retry budget của logical operation và giữ nguyên idempotency reference. Khi provider có thể đã capture nhưng response timeout, operation chuyển pending/unknown và được reconciliation; test phải chứng minh một logical operation không tạo duplicate effect.

### 4.3. Một criterion không nên gộp nhiều pass/fail độc lập

Nếu một câu chứa retry budget, dashboard, alert, runbook, training và rollback, verifier khó chỉ ra phần nào fail. Chia thành criteria riêng theo outcome, nhưng giữ chung action nếu chúng là các điều kiện cần thiết cho một deliverable.

## 5. Viết Given–When–Then để giảm mơ hồ

Given–When–Then giúp mô tả behavior theo ngữ cảnh:

- **Given:** trạng thái ban đầu và preconditions.
- **When:** event/trigger xảy ra.
- **Then:** outcome quan sát được.

Ví dụ:

~~~gherkin
Feature: Idempotent payment submission

Scenario: Provider captures payment but response times out
  Given a logical payment operation has a stable idempotency key
  And the provider may have committed the capture
  When the response times out before the service receives confirmation
  Then the operation is recorded as pending or unknown
  And the service does not create a new logical payment operation
  And reconciliation can query the final provider outcome
  And no second payment effect is created for the same operation
~~~

### 5.1. Viết scenario theo điều kiện, không theo implementation

Scenario không nên buộc phải dùng một class, method hoặc database table cụ thể nếu đó không phải contract cần bảo vệ. Acceptance nên nói về behavior có ý nghĩa với người dùng/hệ thống. Design review và implementation tests kiểm tra chi tiết nội bộ.

### 5.2. Mỗi Then cần evidence

| Then | Evidence gợi ý |
|---|---|
| Operation recorded as pending/unknown | Integration test + durable state query. |
| No new logical operation | Trace/reference assertion. |
| Reconciliation can query outcome | Provider sandbox contract test. |
| No second payment effect | Provider ledger/mock ledger + idempotency assertion. |

### 5.3. Scenario Outline cho nhiều biến thể

~~~gherkin
Scenario Outline: Retry policy respects provider response
  Given a payment operation has a stable reference
  When the provider returns <response>
  Then retry behavior is <behavior>
  And the operation state is <state>

Examples:
  | response        | behavior              | state       |
  | HTTP 429        | respect Retry-After   | retryable   |
  | connect timeout | bounded retry         | unknown     |
  | validation 400  | do not retry          | rejected    |
  | HTTP 503        | bounded backoff       | retryable   |
~~~

Các giá trị và mapping trong ví dụ phải theo provider contract thực tế. Không mặc định mọi 503 đều an toàn để retry hoặc mọi timeout đều có nghĩa request chưa được commit.

## 6. Định nghĩa scope và cohort trước khi chọn ngưỡng

Một ngưỡng không có scope sẽ dễ bị diễn giải sai. Ghi rõ:

- Service/API/route hoặc user journey.
- Region/zone.
- Tenant tier hoặc customer cohort.
- Client/app version.
- Dependency/provider.
- Environment (unit, staging, sandbox, canary, production).
- Workload mix và traffic level.
- Data state/transaction type.

### 6.1. Ví dụ

Không đủ:

> Payment success rate phải trên 99%.

Rõ hơn:

> Với logical payment operations thuộc checkout journey, phân đoạn theo provider và region, tỷ lệ operation đạt final successful outcome trong deadline nghiệp vụ phải đáp ứng SLO đã duyệt trong cửa sổ đo có sample coverage tối thiểu. Pending/unknown không được tính là success; no-data phải được báo riêng.

### 6.2. Không để aggregate che cohort lỗi

Nếu 99% traffic ở region A khỏe và 1% ở region B lỗi hoàn toàn, aggregate success vẫn có thể gần 99%. Acceptance cần kiểm tra những cohort mà risk statement nhắm tới.

### 6.3. Cohort phải đủ sample

Với tenant ít traffic, một lỗi đơn lẻ có thể làm tỷ lệ dao động mạnh. Ghi:

- Minimum sample count.
- Minimum observation window.
- Confidence interval hoặc cách xử lý low-volume.
- Fallback từ tỷ lệ sang count/oldest age khi sample thấp.
- No-data state.

Không kết luận “100% success” từ một sample.

## 7. Chọn metric và denominator đúng

Metric phải phản ánh đối tượng rủi ro. Với các workflow nghiệp vụ, thường cần phân biệt **request, attempt và logical operation**.

### 7.1. Request success khác logical operation success

Một logical payment operation có thể có ba HTTP attempts. Hai attempts timeout, attempt thứ ba trả response thành công. Request-level error rate là 2/3; logical operation cuối cùng có thể thành công đúng hạn. Ngược lại, HTTP 200 có thể chỉ xác nhận request được nhận, chưa chứng minh payment đã capture.

### 7.2. Denominator phải cùng đơn vị với numerator

Ví dụ:

\[
\text{Logical success ratio}=
\frac{\text{Logical operations đạt final success trong deadline}}
{\text{Logical operations đủ điều kiện trong cohort}}
\]

Không chia successful attempts cho logical operations. Không đếm một operation nhiều lần vì retries.

### 7.3. Pending/unknown không phải success

Định nghĩa rõ trạng thái:

- Accepted/received.
- In progress.
- Pending/unknown.
- Final success.
- Final failure.
- Rejected before processing.
- Cancelled/expired.

Đối với metric user outcome, pending/unknown phải được xử lý theo contract: có thể là not-yet-final, overdue failure hoặc một bucket riêng. Không tự coi HTTP 202/accepted là business success.

### 7.4. Denominator exclusions

Ghi rõ:

- Requests/operations bị loại do invalid input?
- Internal health checks có tính không?
- Synthetic probes có nằm chung production user metric?
- Cancelled operations do user có loại không?
- Duplicate events được deduplicate bằng key nào?
- Late-arriving outcomes cập nhật cửa sổ đo ra sao?

Mọi exclusion phải có lý do, không thay đổi tùy tiện để làm tỷ lệ đẹp hơn.

## 8. Chọn threshold và time window có căn cứ

Một criterion như “latency dưới 500 ms” cần có cơ sở: SLO, business deadline, baseline, capacity test hoặc contract. Ngưỡng không nên được chọn chỉ vì dễ pass.

### 8.1. Nguồn xác định threshold

- SLO/SLI đã được service owner và business thống nhất.
- Contract/SLA với khách hàng hoặc provider.
- Deadline nghiệp vụ (payment, order, settlement, notification).
- Capacity/load test trên workload đại diện.
- Baseline production và mức biến động bình thường.
- Security/privacy/data integrity policy.
- Recovery time/data objectives đã được phê duyệt.

### 8.2. Percentile và aggregate

Với latency, p95/p99 thường cho thấy tail behavior tốt hơn mean. Nhưng percentile cần đủ sample và cùng cohort/time window. Nếu sample quá thấp, báo count/range/no-data; không diễn giải p99 từ vài request.

### 8.3. Time window

Chọn cửa sổ phù hợp với failure mode:

| Failure mode | Window/observation phù hợp |
|---|---|
| Burst/queue spike | Seconds/minutes, oldest age và rate of growth. |
| Payment/order deadline | Theo business deadline và logical operation lifecycle. |
| Memory leak | Nhiều giờ/ngày, có workload ổn định và peak cycle. |
| Cache stampede | TTL expiry/burst window, origin requests và cache state. |
| Data reconciliation | Settlement/business cycle, late-arriving records. |
| Failover | Time to detect/switch, stabilization và data consistency window. |

### 8.4. Không lấy time window quá ngắn để che regression

Một test 30 giây có thể pass trước khi memory leak hoặc backlog accumulation xuất hiện. Dùng soak/load test hoặc repeated cycles nếu risk tích lũy theo thời gian.

### 8.5. Hysteresis và alert recovery

Nếu acceptance có alert threshold, định nghĩa cả:

- Trigger threshold.
- Evaluation window.
- Persistence/for duration.
- Clear/recovery threshold.
- Cooldown/suppression.
- Behavior khi no-data.

Không chỉ kiểm tra alert firing; cần kiểm tra alert clear đúng và không flap liên tục.

## 9. No-data, telemetry coverage và unknown states

Không có dữ liệu không đồng nghĩa hệ thống khỏe. Một metric có thể biến mất vì service ngừng phát, collector lỗi hoặc label thay đổi.

### 9.1. Acceptance cho telemetry

- Metric có sample khi expected workload tồn tại.
- Label dimensions ổn định và không làm cardinality tăng không kiểm soát.
- Collector/exporter failure có signal riêng.
- No-data được biểu diễn là unknown/coverage gap.
- Dashboard hiển thị sample count và last-seen time.
- Alert test bao gồm cả metric absent/stale.

### 9.2. Ví dụ

Không đủ:

> Alert nếu payment failure rate lớn hơn 2%.

Rõ hơn:

> Trong cohort provider/region có đủ sample, nếu logical payment failure/overdue ratio vượt threshold đã duyệt trong evaluation window, alert phải phát. Nếu sample count thấp hoặc metric không được cập nhật trong freshness window, hệ thống phát coverage/no-data warning; không hiển thị success 100%.

### 9.3. Unknown không được ép thành fail hoặc success tùy tiện

Unknown là một trạng thái có ý nghĩa. Với payment, order hoặc data pipeline, cần quy định:

- Ai sở hữu unknown state?
- Bao lâu thì overdue?
- Cơ chế reconciliation/query là gì?
- Khi nào chuyển sang final failure/success?
- Có cần manual review không?
- Người dùng nhìn thấy thông tin nào?

Acceptance cần kiểm tra state transitions và audit trail, không chỉ tổng số lỗi.

## 10. Test matrix: happy path, negative path và failure boundaries

Một test duy nhất thường không đủ để chứng minh action khắc phục. Dùng test matrix để bao phủ điều kiện tạo ra incident và các biến thể có thể làm control thất bại.

### 10.1. Các nhóm test

| Nhóm | Mục đích | Ví dụ |
|---|---|---|
| **Happy path** | Hành vi bình thường vẫn đúng. | Payment success một lần. |
| **Negative path** | Từ chối input/behavior không hợp lệ. | Invalid payment request không retry. |
| **Boundary** | Kiểm tra giới hạn. | Attempts đúng bằng budget, deadline sát ngưỡng. |
| **Concurrency** | Kiểm tra tranh chấp/đồng thời. | Hai requests cùng idempotency key. |
| **Retry/replay** | Kiểm tra lặp và delivery semantics. | Duplicate callback, retry sau timeout. |
| **Partial failure** | Một phần hệ thống thành công, phần khác không. | Provider capture nhưng response mất. |
| **Dependency failure** | Thành phần ngoài lỗi/slow/unavailable. | 429, 503, connection reset, DNS failure. |
| **Recovery** | Khôi phục và reconcile. | Provider phục hồi, pending operation được giải quyết. |
| **Regression** | Hành vi cũ không bị phá. | Checkout latency và other providers giữ SLO. |
| **No-data/observability** | Kiểm tra telemetry gap. | Metric stale, exporter down. |

### 10.2. Ma trận phải bắt nguồn từ failure timeline

Lấy các bước của incident:

1. Client gửi payment request.
2. Gateway forward request.
3. Provider nhận và capture.
4. Response bị timeout.
5. Client/gateway retry.
6. Service ghi state không chắc chắn.
7. Callback hoặc status inquiry đến muộn.
8. Reconciliation cập nhật final state.

Với từng bước, hỏi: điều gì có thể fail trước/sau commit? Request có bị gửi lại? Side effect có lặp? State có durable? Evidence có đủ để xác nhận?

### 10.3. Đừng chỉ test lỗi giống hệt incident

Incident có thể được kích hoạt bởi provider timeout, nhưng action sửa retry policy cần test cả 429, 503, connection reset, slow response, duplicate callback và partial commit. Test đúng một symptom có thể bỏ sót failure mechanism.

## 11. Acceptance cho prevention actions

Prevention actions làm giảm likelihood hoặc loại bỏ weakness. Acceptance phải chứng minh trigger/vulnerability đã được xử lý trong scope.

| Action | Acceptance gợi ý |
|---|---|
| Retry budget | Attempts/logical operation không vượt budget trong mọi test response classes; deadline propagation giữ nguyên. |
| Idempotency | Same logical key qua retries/duplicates tạo tối đa một side effect; replay không làm sai state. |
| Config validation | Cấu hình ngoài policy bị chặn trước deploy; lỗi có message và owner rõ. |
| Schema compatibility | Old/new clients chạy trong rollout window mà không mất field/state. |
| Query/index fix | Execution plan và latency trên workload/data volume đại diện đạt guard; correctness không đổi. |
| Bounded queue | Producer không thể tạo backlog vượt bound; admission response có semantics rõ. |
| Tenant fairness | Một tenant burst không làm tenant khác vượt fairness/deadline criteria. |

### 11.1. Test invariants, không chỉ test implementation

Ví dụ invariant:

- Một logical payment operation không tạo hai capture effects.
- Một order chỉ có một final state hợp lệ.
- Tenant A không thể chiếm worker capacity dành cho tenant B.
- Một event replay không làm tăng số lần side effect.
- Config production luôn nằm trong policy đã duyệt.

Invariant nên được kiểm tra ở nhiều lớp: unit, integration, contract, concurrency, migration và end-to-end.

### 11.2. Prevention có thể cần rollout guard

Acceptance trước deploy có thể pass, nhưng rollout vẫn có thể làm phát sinh regression. Thêm:

- Canary scope và sample requirement.
- Stop/rollback threshold.
- Compatibility checks.
- Config snapshot và rollback procedure.
- Owner trực trong rollout.

## 12. Acceptance cho mitigation và containment actions

Mitigation giảm blast radius hoặc hậu quả khi lỗi xảy ra. Tiêu chí phải chứng minh **failure vẫn có thể xảy ra nhưng được giới hạn**.

| Action | Acceptance gợi ý |
|---|---|
| Bulkhead | Dependency A saturation không chiếm pool/worker budget của dependency B. |
| Circuit breaker | Sau điều kiện trip, calls bị giới hạn; half-open probe an toàn; recovery không gây thundering herd. |
| Rate/concurrency limit | Tải vượt budget bị reject/defer theo policy; accepted core workload vẫn đạt SLO. |
| Bounded queue | Queue size/age không vượt bound; backpressure và DLQ behavior rõ. |
| Graceful degradation | Feature phụ bị giảm; core journey và data correctness giữ invariant. |
| Failover | Traffic chuyển trong ngưỡng; target có capacity; dữ liệu nhất quán theo RPO/RTO đã duyệt. |
| Rollback | Version/config cũ được khôi phục; schema/data compatibility không gây mất dữ liệu. |

### 12.1. Đo cả phần bị từ chối/deferred

Một rate limiter có thể làm accepted requests latency đẹp hơn bằng cách từ chối nhiều requests. Acceptance phải xem:

- Goodput.
- Rejected/deferred demand.
- Queue age.
- User journey outcome.
- Fairness theo tenant/priority.
- Data correctness.

### 12.2. Mitigation không được phá core invariant

Ví dụ stale cache có thể giảm latency nhưng không được phục vụ trạng thái payment/order cũ nếu contract yêu cầu freshness. Degraded mode phải có policy rõ cho từng data class.

## 13. Acceptance cho detection và alerting actions

Detection actions cần kiểm tra cả **signal correctness và operational actionability**.

### 13.1. Signal correctness

- Metric đo đúng entity (request/attempt/logical operation).
- Numerator/denominator cùng scope.
- Label theo service, region, provider, tenant class phù hợp.
- Late/duplicate events không làm double count.
- Threshold có nguồn và time window.
- No-data/stale samples được phát hiện.

### 13.2. Alert actionability

- Có severity và owner/rotation.
- Có context đủ để triage.
- Có runbook link và first checks.
- Không chứa PII/secrets.
- Có deduplication/grouping hợp lý.
- Có clear condition và recovery behavior.
- Alert test chứng minh notification route.

### 13.3. Precision và coverage

Một alert có thể quá nhạy, gây false positives; hoặc quá lỏng, bỏ lỡ impact. Acceptance nên có:

- Test positive cases phải phát.
- Test negative cases không phát.
- Test no-data/stale.
- Sample coverage.
- Paging policy/notification target.
- Tuning/rollback plan.

Không hứa một tỷ lệ false positive tuyệt đối nếu chưa có dữ liệu; có thể định nghĩa target trong time window và cách review.

## 14. Acceptance cho recovery và data correctness

Recovery actions cần chứng minh trạng thái cuối đúng, không chỉ service đã trả lời request.

### 14.1. Data invariants

Ví dụ:

- Không duplicate transaction/charge.
- Không mất accepted operation.
- Order state transition hợp lệ.
- Ledger và provider record reconcile được.
- Tenant isolation không bị vi phạm.
- Replay/reprocess không tạo side effect trùng.

### 14.2. Reconciliation acceptance

- Mỗi unknown operation có stable reference.
- Query/status lookup có timeout/retry budget.
- Final state cập nhật idempotently.
- Mismatch được quarantine/escalate.
- Audit trail giữ source, timestamp và decision.
- Backlog có oldest age/owner.
- Manual intervention có approval và evidence.

### 14.3. Recovery completion khác service health

Database CPU trở lại bình thường không chứng minh mọi order/payment đã được giải quyết. Acceptance cần kiểm tra:

- User-facing journey.
- Logical operations còn pending/unknown.
- Data reconciliation.
- Backlog/queue drain.
- Cohort/region/version coverage.
- Side effects và downstream consistency.

## 15. Acceptance cho runbook, training và operational readiness

Một runbook có thể tồn tại nhưng người trực không tìm thấy hoặc không thực hiện an toàn. Một buổi training có thể diễn ra nhưng chưa chứng minh năng lực.

### 15.1. Runbook acceptance

- Trigger và scope rõ.
- Preconditions/permissions được liệt kê.
- Lệnh có expected output và side effects.
- Có abort/rollback conditions.
- Có escalation owner.
- Có bước xác minh user/data recovery.
- Links tới dashboard/alerts còn hoạt động.
- Người trực thực hiện được trong exercise.

### 15.2. Training/exercise acceptance

- Scenario mô phỏng failure mechanism có liên quan.
- Người tham gia có role và decision authority rõ.
- Rubric chấm được triage, communication, containment và verification.
- Các bước nguy hiểm được thực hiện trong sandbox/safe environment.
- Gaps tạo thành actions mới có owner.
- Retest xác nhận năng lực cải thiện.

### 15.3. Không nghiệm thu bằng attendance

Số người tham dự là output, không phải bằng chứng competence. Cần quan sát:

- Người trực nhận biết impact.
- Chọn đúng escalation/IC.
- Không retry/rollback mù.
- Giữ data invariants.
- Xác nhận recovery.
- Ghi timeline và communicate theo policy.

## 16. Acceptance cho rollout, canary và rollback

Một action có thể pass test nhưng thất bại khi triển khai do config drift, traffic mix, data volume hoặc client version khác môi trường test.

### 16.1. Rollout acceptance

- Canary scope được xác định theo region/tenant/percentage.
- Sample size đủ để đánh giá.
- User/business SLI được quan sát cùng dependency/resource signals.
- Stop conditions và rollback threshold rõ.
- Có người trực/decision owner trong rollout.
- Không mở rộng khi telemetry coverage không đủ.
- Có kế hoạch rollback và kiểm tra data/schema compatibility.

### 16.2. Stop/rollback conditions

Ví dụ:

| Signal | Hành động |
|---|---|
| Logical success SLI vượt error budget guard | Dừng rollout, đánh giá rollback. |
| Duplicate effect hoặc data invariant violation | Dừng ngay, kích hoạt incident/data safety procedure. |
| Pool saturation hoặc queue oldest age tăng vượt guard | Không mở rộng cohort; kiểm tra capacity/mitigation. |
| Canary telemetry no-data | Dừng mở rộng vì không đủ bằng chứng. |
| Error/latency tăng nhưng sample thấp | Giữ canary, thu thập thêm evidence theo policy. |

Ngưỡng phải được service/business owner duyệt theo SLO và risk. Ví dụ trên không phải con số mặc định.

### 16.3. Rollback acceptance

Không chỉ kiểm tra nút rollback:

- Version/config trước đó còn deployable?
- Schema có tương thích ngược?
- Event/message đã ghi có đọc được bởi version cũ?
- In-flight operations được xử lý ra sao?
- Feature flag có thể disable đúng scope?
- Rollback có tạo data loss hoặc duplicate?
- Sau rollback, user journey và data state được xác minh?

### 16.4. Khi rollback không an toàn

Nếu migration irreversible hoặc data format không tương thích, acceptance phải định nghĩa forward-fix, restore/reconcile và decision authority. Không ghi “rollback supported” nếu chưa có test.

## 17. Acceptance cho security, privacy và access control

Action khắc phục có thể làm thay đổi telemetry, log, runbook, automation hoặc quyền vận hành. Acceptance cần kiểm tra rủi ro mới.

### 17.1. Security acceptance

- Chỉ service/role được phép mới truy cập dữ liệu và thao tác.
- Least privilege được giữ.
- Secret/token không xuất hiện trong logs, metrics labels, traces hoặc ticket.
- Audit events ghi actor, action, timestamp và result.
- Automation không thể thực hiện destructive command ngoài scope.
- Break-glass access có expiry và review.

### 17.2. Privacy/data minimization

- Không đưa raw PII vào metric labels.
- Log/trace chỉ giữ dữ liệu cần thiết.
- Retention phù hợp policy.
- Dashboard theo tenant dùng access control.
- Evidence link không mở rộng quyền xem dữ liệu.

### 17.3. Automation acceptance

Với runbook automation hoặc remediation bot:

- Dry-run/preview hiển thị target và impact.
- Scope allowlist được kiểm tra.
- Có confirmation/approval theo mức nguy hiểm.
- Retry/idempotency của automation được xác định.
- Timeout/partial execution có recovery path.
- Audit trail đầy đủ.
- Abort/kill switch hoạt động.

## 18. Test data và môi trường kiểm chứng

Acceptance chỉ đáng tin nếu dữ liệu và môi trường đủ đại diện cho failure mechanism.

### 18.1. Test data

- Đại diện cho volume/cardinality production.
- Có edge cases và malformed records.
- Có tenant skew/hot key nếu liên quan.
- Có dữ liệu late/duplicate/out-of-order.
- Có state pending/unknown/partial commit.
- Được anonymize/synthetic theo policy.

### 18.2. Environment parity

Ghi rõ khác biệt giữa:

- Unit/local.
- Integration test.
- Contract sandbox.
- Staging/pre-production.
- Canary.
- Production observation.

Một test pass ở staging với 100 operations không chứng minh queue fairness ở 10 triệu events hoặc provider quota ở production. Nếu không thể tái tạo production, ghi limitation và bổ sung canary/guarded rollout.

### 18.3. Không dùng production data tùy tiện

Test cần bảo vệ dữ liệu thật:

- Không chạy destructive test trên live customer records.
- Dùng sandbox/synthetic accounts cho payment.
- Mask/tokenize dữ liệu khi cần.
- Có approval và blast-radius guard cho production experiments.
- Lưu test evidence mà không sao chép secrets/PII.

## 19. Flaky tests, test quality và false confidence

Một test pass một lần không luôn là bằng chứng đủ. Flaky tests có thể che lỗi hoặc khiến đội bỏ qua test.

### 19.1. Tiêu chí cho test đáng tin

- Deterministic hoặc có variance được kiểm soát.
- Có setup/teardown và isolation.
- Không phụ thuộc thứ tự test.
- Timeout/retry của test không che lỗi hệ thống.
- Assertions kiểm tra outcome/invariant.
- Failure output đủ context để triage.
- Có ownership và cadence bảo trì.

### 19.2. Khi test flaky

- Ghi flaky rate và failure pattern.
- Không đơn giản tăng retry count để làm pipeline xanh.
- Phân loại environment instability và product defect.
- Có quarantine policy với owner và expiry.
- Không bỏ qua test bảo vệ data/security invariant.
- Tạo action sửa nguyên nhân flaky.

### 19.3. Acceptance cho test suite

Một action thêm test nên xác định:

- Scenario nào được bao phủ?
- Assertion nào chứng minh invariant?
- Test chạy ở pipeline/stage nào?
- Có thể tái hiện regression cũ không?
- Test có chạy khi code path/config liên quan thay đổi?
- Failure có chặn release theo policy không?

### 19.4. Không nhầm code coverage với risk coverage

Line/branch coverage cao không chứng minh các failure modes quan trọng đã được test. Đo coverage theo **risk scenario và invariant**:

- Retry after timeout.
- Duplicate callback.
- Partial commit.
- Queue saturation.
- Tenant starvation.
- No-data/collector outage.
- Rollback sau schema migration.

## 20. Test matrix cho action payment timeout

Giả sử action khắc phục là stable idempotency reference + durable pending state + reconciliation.

| Scenario | Expected behavior | Invariant/evidence |
|---|---|---|
| Provider success response | Operation final success. | Một logical operation, một effect. |
| Provider 429 | Tôn trọng Retry-After/budget. | Không retry storm. |
| Connect timeout trước khi request tới provider | Retry theo policy. | Stable reference giữ nguyên. |
| Response timeout sau capture | State pending/unknown. | Không tạo operation mới. |
| Duplicate callback | Callback xử lý idempotently. | Final state không đổi sai; effect không lặp. |
| Callback đến trước response | State machine xử lý out-of-order. | Không regression final state. |
| Provider status lookup unavailable | Retry inquiry có budget, giữ unknown. | Không tự kết luận failed/success. |
| Reconciliation replay | Cập nhật state an toàn nhiều lần. | Idempotent update. |
| DB write fail sau provider capture | Recovery path giữ reference và reconcile. | Không mất dấu transaction. |
| Duplicate client submit | Cùng logical key được deduplicate. | Không duplicate charge. |
| Region failover | Operation có thể tra cứu ở vùng khác theo contract. | Consistency/audit invariant. |
| Telemetry absent | No-data/coverage alert. | Không báo healthy giả. |

### 20.1. Acceptance criteria minh họa cho matrix

1. Stable reference giữ nguyên xuyên retries, callbacks và reconciliation.
2. Mọi timeout có thể xảy ra sau provider commit được lưu pending/unknown.
3. Một logical operation tạo tối đa một payment effect trong các scenarios đã xác định.
4. Final state không bị callback cũ ghi đè.
5. Reconciliation có bounded retry, owner và audit trail.
6. Unknown operation quá deadline được phát hiện theo provider/region.
7. No-data của telemetry không bị tính là success.

## 21. Thu thập evidence và lưu traceability

Evidence cần cho phép reviewer tái dựng vì sao tiêu chí được đánh dấu pass.

### 21.1. Evidence package

Một package có thể gồm:

- Action ID và source finding.
- Acceptance criteria version.
- Test plan/scenario IDs.
- Environment, build/config version và test data reference.
- Expected/actual results.
- Logs/trace/dashboard links đã được phân quyền.
- Test output và failure/exception list.
- Rollout/rollback record.
- Game day report.
- Verifier/approver và timestamp.
- Residual risk/limitations.

### 21.2. Traceability matrix

| Risk/finding | Acceptance criterion | Test/evidence | Result | Verifier |
|---|---|---|---|---|
| Retry amplification | Attempts/op trong budget | Retry matrix test | Pass/Fail | Payment owner |
| Duplicate effect | Một logical op tối đa một effect | Timeout-after-capture test | Pass/Fail | Data owner |
| Unknown state | Pending/unknown được lưu durable | DB/integration assertion | Pass/Fail | Payment reviewer |
| Delayed detection | Overdue alert phát đúng route | Alert test/game day | Pass/Fail | SRE |
| Recovery gap | Reconciliation xác định final state | Replay/reconcile test | Pass/Fail | Reliability lead |

### 21.3. Evidence phải có version

Khi acceptance criteria hoặc implementation thay đổi, lưu version/revision để biết test nào xác nhận revision nào. Không gắn một screenshot cũ vào ticket mới mà không rõ config/build.

### 21.4. Evidence retention

Theo policy của tổ chức:

- Lưu link bền vững.
- Giữ access controls.
- Không đính kèm secret/PII.
- Ghi thời điểm và người xác nhận.
- Có thể truy xuất khi audit hoặc incident tái diễn.

## 22. Pass, fail, blocked và not applicable

Không phải tiêu chí nào cũng chỉ có pass/fail. Cần phân biệt kết quả.

| Kết quả | Ý nghĩa | Xử lý |
|---|---|---|
| **Pass** | Bằng chứng đáp ứng đầy đủ criterion. | Verifier xác nhận. |
| **Fail** | Kết quả không đáp ứng hoặc invariant bị vi phạm. | Giữ action mở, sửa và test lại; có thể cần incident. |
| **Blocked** | Không thể kiểm tra do dependency/environment/approval. | Ghi blocker, owner, next review và risk. |
| **Not applicable** | Criterion không áp dụng cho scope được duyệt. | Ghi rationale và approver; không tự bỏ. |
| **Inconclusive** | Evidence/sample chưa đủ kết luận. | Thu thập thêm dữ liệu hoặc mở rộng test. |
| **Waived/accepted risk** | Có thẩm quyền chấp nhận không đạt/không thực hiện. | Risk record có expiry/review và residual impact. |

### 22.1. Inconclusive không phải pass

Nếu sample count thấp, telemetry mất hoặc test environment không đại diện, kết quả là inconclusive. Không dùng “không thấy lỗi” làm bằng chứng nếu test không có khả năng phát hiện lỗi.

### 22.2. N/A cần có lý do

Một criterion có thể N/A khi scope được thay đổi có phê duyệt. Ví dụ region không dùng provider đó. Ghi phạm vi và lý do; không đánh dấu N/A chỉ vì chưa có môi trường test.

### 22.3. Waiver không thay đổi sự thật kỹ thuật

Nếu business chấp nhận risk, criterion vẫn chưa đạt. Ghi waiver/accepted risk riêng, người duyệt và thời hạn. Không đổi kết quả test thành Pass.

## 23. Sign-off và quyền xác nhận

Người thực hiện, reviewer, verifier và risk approver có thể là các vai trò khác nhau. Sign-off phải phản ánh đúng quyền hạn.

### 23.1. Ai xác nhận điều gì?

| Sign-off | Nội dung xác nhận |
|---|---|
| **Implementer** | Thay đổi đã được thực hiện và evidence được cung cấp. |
| **Technical reviewer** | Thiết kế/code/config phù hợp contract và engineering standards. |
| **Test verifier** | Test cases và kết quả đáp ứng acceptance. |
| **Service owner** | Thay đổi phù hợp scope vận hành và service SLO. |
| **Business owner** | User/business behavior và trade-off được chấp thuận. |
| **Data owner** | Data invariants, reconciliation, retention và audit đạt. |
| **Security/privacy** | Access, secret, privacy và audit controls đạt. |
| **Risk owner** | Residual risk được ghi và chấp nhận theo policy. |

### 23.2. Sign-off không phải hình thức

Mỗi sign-off phải gắn với:

- Criterion/decision được duyệt.
- Evidence link/version.
- Scope/environment.
- Người xác nhận.
- Timestamp.
- Limitation hoặc exception.

“Approved” mà không có nội dung và evidence không đủ để audit.

### 23.3. Tách verifier với implementer khi rủi ro cao

Với data integrity, payment, security hoặc destructive automation, nên có verifier độc lập phù hợp. Không phải mọi unit test cần hội đồng; mức độc lập phải tương ứng mức hậu quả nếu acceptance sai.

## 24. PromQL minh họa cho acceptance và effectiveness

Metric bên dưới là **tên giả định**. Cần xác minh instrumentation, counter semantics, label cardinality, sample coverage và denominator trước khi dùng.

### 24.1. Logical payment success trong deadline

~~~promql
sum by (provider, region) (
  rate(logical_payment_operations_total{
    final_outcome="success",
    within_deadline="true"
  }[5m])
)
/
clamp_min(
  sum by (provider, region) (
    rate(logical_payment_operations_eligible_total[5m])
  ),
  0.000001
)
~~~

Numerator/denominator phải cùng logical operation cohort và event-time semantics. Không dùng attempt counter ở numerator và operation counter ở denominator.

### 24.2. Duplicate effects

~~~promql
sum by (provider, region) (
  increase(payment_duplicate_effects_total[1h])
)

sum by (provider, region) (
  increase(payment_logical_operations_total[1h])
)
~~~

Acceptance có thể yêu cầu duplicate effect bằng 0 trong test cohort. Production alerting cần xem data completeness và reconciliation lag; absence of duplicate samples không chứng minh instrumentation đầy đủ.

### 24.3. Pending/unknown overdue

~~~promql
sum by (provider, region) (
  payment_operations{state="unknown", overdue="true"}
)

max by (provider, region) (
  payment_unknown_oldest_age_seconds
)
~~~

Phân biệt current gauge với cumulative counter. Oldest age phải được reset/update đúng khi operation được reconcile.

### 24.4. Alert coverage và no-data

~~~promql
max by (service, region) (
  time() - last_successful_telemetry_timestamp_seconds
)

sum by (service, region) (
  synthetic_journey_checks_total{outcome="success"}
)
/
clamp_min(
  sum by (service, region) (
    synthetic_journey_checks_total
  ),
  0.000001
)
~~~

Query đầu minh họa ingestion freshness; query thứ hai chỉ meaningful khi có samples. Cần rule riêng cho missing series và schedule/collector failures. clamp_min tránh chia cho zero nhưng không thay thế no-data handling.

### 24.5. Queue fairness

~~~promql
max by (tenant_tier) (
  queue_oldest_pending_age_seconds
)

sum by (tenant_tier) (
  rate(queue_completed_jobs_total[5m])
)

sum by (tenant_tier) (
  rate(queue_admission_rejections_total[5m])
)
~~~

Fairness acceptance cần kết hợp oldest age, throughput, rejected demand và workload mix. Một tenant ít jobs có oldest age cao vẫn có thể bị starvation dù tổng throughput tốt.

## 25. SQL kiểm tra acceptance và evidence

Các truy vấn dùng **schema PostgreSQL giả định**:

- acceptance_criteria: criterion_id, action_id, criterion_text, scope, threshold, required, status, approved_by.
- acceptance_runs: run_id, criterion_id, environment, build_version, started_at, finished_at, result, sample_count, evidence_uri, verifier, verified_at.
- action_items: action_id, title, state, due_at, completed_at.

### 25.1. Criteria chưa có kết quả nghiệm thu

~~~sql
SELECT
    c.action_id,
    c.criterion_id,
    c.criterion_text,
    c.scope,
    c.required,
    c.status
FROM acceptance_criteria c
WHERE c.required = TRUE
  AND c.status NOT IN ('pass', 'waived')
ORDER BY c.action_id, c.criterion_id;
~~~

Waived cần có record risk acceptance riêng và approver hợp lệ; không coi waiver là kỹ thuật đã pass.

### 25.2. Criteria pass nhưng thiếu evidence/verifier

~~~sql
SELECT
    c.action_id,
    c.criterion_id,
    r.run_id,
    r.result,
    r.evidence_uri,
    r.verifier,
    r.verified_at
FROM acceptance_criteria c
JOIN acceptance_runs r
  ON r.criterion_id = c.criterion_id
WHERE r.result = 'pass'
  AND (
      r.evidence_uri IS NULL
      OR r.verifier IS NULL
      OR r.verified_at IS NULL
  );
~~~

Đây là exception report. Có thể evidence được lưu ở hệ thống khác, nhưng phải có URI/reference truy xuất và quyền phù hợp.

### 25.3. Actions Done khi required criteria chưa pass

~~~sql
SELECT
    a.action_id,
    a.title,
    a.state,
    COUNT(*) FILTER (
      WHERE c.required = TRUE
        AND c.status <> 'pass'
    ) AS required_criteria_not_passed
FROM action_items a
JOIN acceptance_criteria c
  ON c.action_id = a.action_id
WHERE a.state = 'done'
GROUP BY a.action_id, a.title, a.state
HAVING COUNT(*) FILTER (
    WHERE c.required = TRUE
      AND c.status <> 'pass'
) > 0;
~~~

Waived criteria cần được báo riêng và không được ẩn dưới trạng thái pass. Truy vấn cần bổ sung logic waiver/approval theo schema thực tế.

### 25.4. Test evidence thiếu sample hoặc nằm ngoài scope

~~~sql
SELECT
    c.action_id,
    c.criterion_id,
    r.run_id,
    c.scope AS required_scope,
    r.environment,
    r.sample_count,
    r.result
FROM acceptance_criteria c
JOIN acceptance_runs r
  ON r.criterion_id = c.criterion_id
WHERE r.sample_count IS NULL
   OR r.sample_count = 0
   OR r.environment IS NULL;
~~~

Đây là kiểm tra sơ bộ. Để so sánh scope chính xác, schema cần lưu scope dimensions có cấu trúc (region, provider, tenant cohort, version) thay vì chỉ text.

## 26. Mẫu acceptance plan

~~~yaml
action_id: ACT-PAY-042
title: 'Đảm bảo payment timeout không tạo duplicate effect'
source:
  incident_id: INC-PAY-184
  finding_id: FIND-07
risk:
  statement: >-
    Timeout sau provider capture có thể để operation ở trạng thái unknown;
    retry mới có thể tạo payment effect trùng.
  scope:
    service: payment
    journey: checkout
    providers:
      - provider-a
    regions:
      - region-a
outcome:
  - 'Stable reference xuyên retries và callbacks'
  - 'Pending/unknown được reconcile tới final state'
  - 'Một logical operation tối đa một payment effect'
criteria:
  - id: AC-01
    name: 'Stable reference'
    when: 'Retry hoặc callback lặp'
    expected: 'Reference không đổi theo logical operation'
    test:
      - 'Duplicate client submit'
      - 'Retry after timeout'
    required: true
  - id: AC-02
    name: 'Timeout after capture'
    when: 'Provider đã capture nhưng response timeout'
    expected: 'Operation chuyển pending/unknown'
    test:
      - 'Fault injection after provider commit'
    required: true
  - id: AC-03
    name: 'No duplicate effect'
    when: 'Retry, replay hoặc duplicate callback'
    expected: 'Một logical operation không tạo effect thứ hai'
    test:
      - 'Concurrency test'
      - 'Duplicate callback replay'
    required: true
  - id: AC-04
    name: 'Overdue detection'
    when: 'Unknown operation vượt deadline'
    expected: 'Alert đúng provider/region và route'
    test:
      - 'Alert rule test'
      - 'On-call notification exercise'
    required: true
guardrails:
  - 'Không log payment token hoặc raw PII'
  - 'Reconciliation retry có budget'
  - 'No-data không được tính là success'
environment:
  - 'Integration test'
  - 'Provider sandbox'
  - 'Controlled game day'
evidence:
  test_report: ''
  provider_ledger: ''
  dashboard: ''
  alert_route: ''
  game_day: ''
signoff:
  technical_reviewer: ''
  data_owner: ''
  service_owner: ''
  verifier: ''
residual_risk:
  description: 'Provider outage kéo dài có thể giữ operation pending'
  owner: 'Payment risk owner'
  review_at: ''
~~~

Đây là mẫu acceptance plan để tham khảo, không phải runtime config. Ngưỡng, scope, environment và test data phải được xác nhận theo provider contract và policy thực tế.

## 27. Quy trình thiết kế acceptance từ finding tới sign-off

~~~mermaid
flowchart TD
    A["Incident finding + evidence"] --> B["Risk statement + intended outcome"]
    B --> C["Define scope, cohort and invariants"]
    C --> D["Write measurable acceptance criteria"]
    D --> E["Build test matrix and evidence plan"]
    E --> F["Run tests in representative environment"]
    F --> G{"All required criteria pass?"}
    G -->|"No"| H["Fail / inconclusive / blocked"]
    H --> I["Fix, gather evidence or approved re-scope"]
    I --> D
    G -->|"Yes"| J["Review rollout and operational readiness"]
    J --> K["Verifier / approver sign-off"]
    K --> L["Record residual risk and handoff"]
    L --> M["Monitor effectiveness after rollout"]
~~~

### 27.1. Các bước

1. Đọc incident/finding và kiểm tra evidence.
2. Viết risk statement và outcome.
3. Chọn scope/cohort, environment và invariants.
4. Viết criteria có trigger, behavior, threshold, guardrail.
5. Xây test matrix và chỉ định evidence owner.
6. Chạy test trong môi trường đại diện.
7. Ghi Pass/Fail/Blocked/Inconclusive/N/A/Waived cho từng criterion.
8. Sửa và chạy lại nếu không đạt; thay đổi tiêu chí phải có decision trail.
9. Kiểm tra rollout, rollback, security và operational readiness.
10. Verifier/approver ký xác nhận.
11. Ghi residual risk, handoff và effectiveness review.

### 27.2. Không đợi cuối dự án mới nghĩ đến test

Acceptance criteria nên được viết trước khi implement. Test data, sandbox, telemetry và verifier cần được chuẩn bị sớm. Nếu chờ tới lúc code xong mới tìm provider sandbox hoặc người duyệt data, action có thể nằm ở Verifying nhiều tuần.

## 28. Case study: nghiệm thu action xử lý payment timeout

### 28.1. Bối cảnh incident

Payment provider chậm trong 12 phút. Gateway và worker retry nhiều tầng; pool outbound cạn. Một số giao dịch đã capture nhưng response timeout. On-call giảm concurrency và rollback một config, nhưng còn 640 logical operations ở trạng thái unknown.

**Tín hiệu giả định:**

| Metric | Baseline | Incident |
|---|---:|---:|
| Logical payment operations/s | 250 | 270 |
| Provider attempts/s | 260 | 1.080 |
| Attempts/logical operation | 1,04 | 4,0 |
| Checkout on-time success | 99,7% | 82% |
| Unknown outcomes | 3 | 640 |
| Outbound pool pending | 2 | 180 |

### 28.2. Action

**ACT-PAY-042:** Đảm bảo payment timeout không tạo duplicate effect và unknown outcomes có thể reconciliation.

**Risk:** Timeout sau provider capture có thể để operation unknown; client retry mới tạo payment effect thứ hai.

**Outcome:** Stable reference, durable pending/unknown state, idempotent reconciliation, overdue detection và runbook.

### 28.3. Acceptance matrix

| Criterion | Test | Expected result | Evidence |
|---|---|---|---|
| Stable reference | Duplicate client submit | Same logical key/reference | Integration trace |
| Timeout before provider commit | Connection timeout | Bounded retry theo policy | Test report |
| Timeout after capture | Drop response after commit | Pending/unknown, không submit operation mới | Provider sandbox ledger |
| Duplicate callback | Replay callback nhiều lần | Final state không đổi sai | Event replay assertion |
| Callback out of order | Callback đến trước response | State machine giữ final state hợp lệ | State transition audit |
| Reconciliation retry | Provider lookup tạm unavailable | Retry budget, giữ unknown | Worker metrics/log |
| No duplicate effect | Combined retry/replay scenarios | Một logical operation tối đa một effect | Ledger comparison |
| Overdue alert | Unknown vượt deadline | Alert đúng provider/region/rotation | Alert test |
| No-data | Exporter/collector ngừng gửi | Coverage warning, không success giả | Telemetry test |
| Operational readiness | On-call xử lý scenario | Đúng runbook, không yêu cầu user retry mù | Game day report |

### 28.4. Test result minh họa

| Criterion | Result | Ghi chú |
|---|---|---|
| Stable reference | Pass | Same key qua 3 retries. |
| Timeout before commit | Pass | Retry trong budget. |
| Timeout after capture | Pass | Pending/unknown được lưu durable. |
| Duplicate callback | Pass | Callback replay idempotent. |
| Callback out of order | Fail | Callback cũ có thể ghi đè final state. |
| Reconciliation retry | Pass | Bounded retry và audit trail. |
| No duplicate effect | Inconclusive | Ledger sandbox chưa cover mọi race condition. |
| Overdue alert | Pass | Route đúng rotation trong test. |
| No-data | Pass | Collector absence tạo coverage warning. |
| Operational readiness | Blocked | Runbook exercise chưa có ca trực tham gia. |

### 28.5. Quyết định nghiệm thu

Action **chưa đủ điều kiện Done** vì:

- Callback out of order còn fail.
- Duplicate-effect evidence chưa đủ sample/race coverage.
- Runbook exercise chưa hoàn thành.

Nhóm cần:

1. Sửa state transition để callback cũ không ghi đè final state.
2. Mở rộng concurrency/duplicate callback tests.
3. Chạy ledger reconciliation trong sandbox đủ điều kiện.
4. Tổ chức on-call exercise.
5. Verifier xác nhận lại criteria.

Không đổi Fail thành Pass vì phần lớn test đã xanh. Nếu business cần rollout giới hạn trước, phải có decision/risk acceptance riêng, scope, guard, approver và expiry.

### 28.6. Sau rollout

Theo dõi:

- Attempts/logical operation.
- Duplicate effect/reconciliation mismatch.
- Unknown oldest age.
- On-time checkout success.
- Alert coverage/no-data.
- Provider/region/client cohort.

Production trend bổ sung bằng chứng effectiveness; nó không thay thế các acceptance tests bắt buộc trước release.

## 29. Lỗi thường gặp khi viết acceptance criteria

| Lỗi | Vì sao không đủ | Cách sửa |
|---|---|---|
| **“Đã merge code.”** | Chỉ chứng minh implementation. | Thêm behavior assertions và evidence. |
| **“Latency tốt hơn.”** | Không có metric, scope, threshold, sample. | Chọn SLI/percentile/window theo SLO. |
| **Chỉ test happy path.** | Không cover incident trigger/partial failure. | Thêm negative, boundary, concurrency và replay. |
| **Dùng request success thay logical success.** | Retry/202 có thể che business failure. | Định nghĩa logical operation và final outcome. |
| **Không định nghĩa denominator.** | Tỷ lệ có thể bị double count hoặc exclude sai. | Ghi numerator, denominator, exclusions. |
| **No-data thành healthy.** | Telemetry mất có thể che outage. | No-data/coverage state riêng. |
| **Không phân đoạn cohort.** | Aggregate che region/tenant/client lỗi. | Scope theo risk statement. |
| **Ngưỡng tùy ý.** | Test pass nhưng không bảo vệ user/SLO. | Nguồn ngưỡng từ SLO/contract/baseline/capacity. |
| **Chỉ đo resource.** | CPU xanh không chứng minh user journey/data đúng. | Thêm business/data outcome. |
| **Không kiểm tra side effects.** | Mitigation có thể tạo duplicate, stale hoặc rejected demand. | Guardrail và negative assertions. |
| **Test flaky nhưng vẫn retry tới khi xanh.** | Che product defect. | Quản lý flaky rate, quarantine có expiry và owner. |
| **Coverage được coi là risk coverage.** | Nhiều dòng code được test nhưng failure mode chưa. | Matrix theo failure mechanisms/invariants. |
| **Không có verifier.** | Người thực hiện tự đánh giá mọi tiêu chí. | Chỉ định verifier phù hợp rủi ro. |
| **Waiver được ghi Pass.** | Làm sai sự thật nghiệm thu. | Ghi Waived/Accepted Risk riêng. |
| **Không ghi residual risk.** | Ticket Done tạo cảm giác mọi rủi ro đã hết. | Risk register, owner và review date. |

## 30. Runbook nhanh cho người viết acceptance criteria

~~~text
1. SOURCE
   Link incident, finding, risk statement and evidence.

2. OUTCOME
   State the user/service/data behavior that must become true.

3. SCOPE
   Define service, journey, provider, region, tenant, version,
   environment and workload.

4. INVARIANTS
   List what must never happen: duplicate, loss, stale state,
   cross-tenant access, unbounded retry or unsafe rollback.

5. METRICS
   Define numerator, denominator, exclusions, threshold,
   sample size, time window and no-data behavior.

6. TEST MATRIX
   Happy, negative, boundary, concurrency, replay,
   partial failure, recovery and regression.

7. EVIDENCE
   Assign test, dashboard, audit, game day and evidence owner.

8. PASS / FAIL RULE
   Define required, optional, N/A, blocked and waiver handling.

9. SIGN-OFF
   Technical, service, business, data, security and verifier
   according to risk and decision rights.

10. RESIDUAL RISK
    Record limitations, owner, temporary guard and review date.

11. ROLLOUT
    Define canary, stop conditions, rollback and monitoring.

12. EFFECTIVENESS
    Review production outcomes and control drift after release.
~~~

### Checklist nghiệm thu

- [ ] Criterion liên kết với risk/finding cụ thể?
- [ ] Outcome mô tả behavior có thể quan sát?
- [ ] Trigger/precondition và scope rõ?
- [ ] Threshold/time window có nguồn?
- [ ] Numerator/denominator và exclusions nhất quán?
- [ ] Pending/unknown/no-data được định nghĩa?
- [ ] Invariants và side effects cần tránh đã nêu?
- [ ] Test matrix có negative/boundary/concurrency/partial failure?
- [ ] Test data/environment đủ đại diện?
- [ ] Rollout/rollback và security guard được kiểm tra?
- [ ] Evidence có version, link và verifier?
- [ ] Pass/Fail/Blocked/Inconclusive/N/A/Waived được phân biệt?
- [ ] Residual risk và ongoing owner được ghi?
- [ ] Sign-off đúng quyền hạn?

## 31. Bài tập tự kiểm tra và đáp án

### Bài 1 — Checklist hay acceptance?

“Tạo dashboard và merge alert rule” có phải acceptance criteria không?

**Đáp án:** Không. Đây là deliverables/checklist. Acceptance phải xác định signal đúng, threshold, route, no-data behavior và test result.

### Bài 2 — Viết lại tiêu chí mơ hồ

“Retry an toàn hơn” cần được viết lại thế nào?

**Đáp án mẫu:** Với mỗi logical operation, retry chỉ áp dụng lỗi transient được duyệt, không vượt attempt/time budget, giữ stable idempotency key; timeout-after-commit chuyển pending/unknown và reconciliation xác định final outcome.

### Bài 3 — Request hay logical operation?

Payment có ba attempts, một success cuối cùng. Denominator business success nên đếm gì?

**Đáp án:** Logical operations đủ điều kiện, mỗi operation một lần. Attempt counters được dùng riêng để đo retry amplification.

### Bài 4 — HTTP 202

HTTP 202 được trả về. Có thể tính payment là success không?

**Đáp án:** Không mặc định. 202 thường chỉ biểu thị accepted/queued; cần final business outcome theo contract.

### Bài 5 — No-data

Metric failure biến mất và dashboard hiển thị 0%. Acceptance có đạt không?

**Đáp án:** Không. Metric absent/stale phải được biểu diễn no-data/coverage gap, không success giả.

### Bài 6 — Aggregate masking

99% traffic region A khỏe, region B 1% traffic lỗi toàn bộ. Aggregate gần 99%. Cần bổ sung gì?

**Đáp án:** Acceptance theo region/cohort của risk statement, sample count và no-data handling; aggregate chỉ là một view.

### Bài 7 — Threshold

Đội chọn latency dưới 500 ms vì “nghe hợp lý”. Thiếu gì?

**Đáp án:** Nguồn threshold: SLO, business deadline, contract, baseline hoặc capacity test; thêm percentile, scope và sample window.

### Bài 8 — Happy path

Retry test chỉ thử HTTP 503 thành công. Đủ không?

**Đáp án:** Chưa. Cần 429/Retry-After, connect timeout, timeout-after-commit, duplicate callback, replay và partial failures.

### Bài 9 — Idempotency invariant

Acceptance nào chứng minh duplicate protection?

**Đáp án mẫu:** Cùng logical idempotency key qua concurrent submits/retries/callback replay tạo tối đa một payment effect; state transitions giữ final outcome.

### Bài 10 — Mitigation side effect

Rate limit làm CPU giảm nhưng rejected checkout tăng mạnh. Có thể pass?

**Đáp án:** Không nếu user/business guardrail bị vi phạm. Cần đo goodput, rejected demand, fairness và logical journey SLI.

### Bài 11 — Runbook acceptance

Runbook được publish nhưng chưa ai exercise. Đã nghiệm thu operational readiness chưa?

**Đáp án:** Chưa. Cần người trực thực hiện scenario theo rubric, kiểm tra permissions, commands, escalation và recovery verification.

### Bài 12 — Attendance

100% on-call tham dự training. Có đủ bằng chứng năng lực?

**Đáp án:** Không. Cần observed performance trong exercise và rubric, không chỉ attendance.

### Bài 13 — Flaky test

Test fail ngẫu nhiên, nhóm tăng retries tới khi pass. Có nên chấp nhận?

**Đáp án:** Không. Cần điều tra flakiness, xác định environment/product cause, owner và expiry cho quarantine nếu được phép.

### Bài 14 — Code coverage

Branch coverage 95% nhưng không test timeout-after-capture. Có đủ risk coverage không?

**Đáp án:** Không. Coverage code không chứng minh failure mechanism quan trọng đã được kiểm tra.

### Bài 15 — Waiver

Một required criterion fail nhưng product owner chấp nhận risk. Có thể đổi result thành Pass?

**Đáp án:** Không. Ghi Fail và waiver/accepted risk riêng, approver, rationale, scope và expiry.

### Bài 16 — Evidence

Screenshot dashboard không có build version hoặc time range. Có đủ audit evidence không?

**Đáp án:** Chưa. Cần version, scope, time range, sample, source và người xác nhận; link phải truy cập được.

### Bài 17 — Sample size

Một synthetic check pass duy nhất. Có thể kết luận success rate 100%?

**Đáp án:** Không có ý nghĩa thống kê đáng tin. Ghi sample count, window, low-volume handling và tiếp tục thu thập.

### Bài 18 — Callback out of order

Callback cũ đến sau final success và ghi đè state. Criterion nào bị fail?

**Đáp án:** State machine/final-state invariant và out-of-order callback handling. Cần version/monotonic transition hoặc cơ chế chống stale update.

### Bài 19 — Rollback

Code rollback pass nhưng schema đã migrate không tương thích version cũ. Rollback acceptance đạt không?

**Đáp án:** Không. Cần kiểm tra schema/data compatibility, in-flight operations, restore/reconcile và rollback end-to-end.

### Bài 20 — Done hay chưa?

Integration tests pass, alert route pass, nhưng game day chưa thử timeout-after-capture và ledger sample chưa đủ. Có thể Done không?

**Đáp án:** Không nếu game day/ledger validation là required criteria. Trạng thái Inconclusive/Verifying; bổ sung test và evidence, hoặc tạo waiver có thẩm quyền mà vẫn ghi rõ risk.

## 32. Kết luận

**Tiêu chí nghiệm thu phải chứng minh hành động khắc phục đã thay đổi đúng hành vi tạo ra rủi ro.** Bắt đầu từ finding và risk statement, xác định outcome/invariant, scope/cohort, trigger, threshold, time window và no-data behavior. Viết criteria theo hành vi có thể quan sát; xây test matrix bao gồm happy path, negative, boundary, concurrency, replay, partial failure và recovery.

Đánh giá theo đúng đơn vị: request khác logical operation; accepted khác final success; resource health khác user/data correctness. Với prevention, kiểm tra trigger và invariant; với mitigation, kiểm tra blast radius cùng rejected/deferred demand; với detection, kiểm tra signal, routing và coverage; với recovery, kiểm tra final state, reconciliation và audit. Runbook/training phải được exercise, rollout phải có stop/rollback conditions, và security/privacy phải được giữ trong toàn bộ evidence chain.

Một criterion chỉ Pass khi có bằng chứng phù hợp, đúng scope và người xác nhận có thẩm quyền. Fail, Blocked, Inconclusive, N/A và Waived phải được ghi đúng bản chất. **Implementation complete không tự động là Done; waiver không phải Pass; không có dữ liệu không phải healthy.** Khi acceptance được định nghĩa và kiểm chứng như vậy, action item mới chứng minh được rằng thay đổi đã hoạt động và phần rủi ro còn lại được quản lý minh bạch.
