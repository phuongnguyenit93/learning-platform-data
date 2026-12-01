# Viết bước kiểm tra với tín hiệu đầu vào và kết quả mong đợi

## Mục tiêu học tập

Sau bài học, người học có thể:

- Viết một bước kiểm tra runbook đủ rõ để người trực biết kiểm tra điều gì, ở phạm vi nào, dùng tín hiệu nào và đọc kết quả ra sao.
- Xác định input signal cùng nguồn, đơn vị, time window, freshness, scope và điều kiện dữ liệu hợp lệ.
- Viết expected output có ngưỡng, trạng thái, tolerance và điều kiện PASS/FAIL/UNKNOWN.
- Phân biệt kết quả lệnh chạy thành công với trạng thái dịch vụ thực sự đạt yêu cầu.
- Thiết kế nhánh xử lý an toàn khi kết quả đúng, sai, thiếu dữ liệu, mâu thuẫn hoặc vượt ngưỡng.
- Đưa precondition, permission, safety guard, stop condition, evidence và owner vào từng bước có rủi ro.
- Sắp xếp các check theo thứ tự từ xác minh phạm vi, quan sát tín hiệu, kiểm tra dependency/data đến xác nhận mitigation hoặc recovery.
- Kiểm thử runbook bằng tabletop/game day và cải tiến sau incident trong **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Vì sao một bước kiểm tra phải có tín hiệu đầu vào và kết quả mong đợi?

Một runbook ghi “kiểm tra database”, “xem queue” hoặc “xác nhận dịch vụ khỏe” chưa đủ để người trực hành động nhất quán. Hai kỹ sư có thể mở hai dashboard khác nhau, chọn hai khoảng thời gian khác nhau và đưa ra hai kết luận trái ngược. Một người có thể thấy metric màu xanh rồi tiếp tục recovery, trong khi metric thực tế không có traffic hoặc exporter đã ngừng gửi dữ liệu.

Một bước kiểm tra tốt phải nối được ba phần:

1. **Input signal:** bằng chứng nào cần quan sát, đến từ đâu và có hợp lệ không?
2. **Expected output:** kết quả nào được xem là bình thường, bất thường, chưa đủ dữ liệu hoặc nguy hiểm?
3. **Next action:** mỗi loại kết quả dẫn tới hành động, người chịu trách nhiệm và điểm dừng nào?

Trong **DEVOPS_INCIDENT_MANAGEMENT**, runbook được dùng dưới áp lực thời gian, có thể bởi người không trực tiếp xây dựng dịch vụ. Vì vậy, bước kiểm tra phải giảm việc suy đoán và giúp người trực tái tạo được kết luận.

Ví dụ chưa đủ:

> Kiểm tra DB pool. Nếu ổn thì tiếp tục.

Ví dụ có thể thực hiện:

> Trong 5 phút gần nhất, xem db_pool_wait_seconds p95 theo pool của checkout ở region A. Nguồn phải cập nhật trong 2 phút gần nhất và có ít nhất 100 observations. PASS nếu p95 dưới 50 ms và active connections còn dưới 80% giới hạn. HOLD nếu thiếu mẫu hoặc metric stale. FAIL nếu p95 từ 50 ms trở lên trong hai cửa sổ liên tiếp. STOP recovery ngay nếu vượt hard cap 100 ms hoặc checkout error rate vượt hard-stop threshold. Ghi timestamp, dashboard link và người xác minh.

Các ngưỡng trên chỉ là ví dụ đào tạo; production phải lấy từ SLO, capacity test và policy của service.

> **Nguyên tắc:** Không viết “kiểm tra X”. Hãy viết “quan sát tín hiệu Y trong scope Z; dữ liệu hợp lệ khi A; PASS khi B; nếu C thì HOLD/STOP và thực hiện hành động D”.

### 1.1. Check step, action step và decision step

| Loại bước | Mục đích | Ví dụ |
| --- | --- | --- |
| **Check** | Thu thập và diễn giải bằng chứng | Đọc p99 latency của route checkout trong 5 phút |
| **Action** | Thay đổi trạng thái có kiểm soát | Pause replay lane theo lệnh IC |
| **Decision** | Chọn nhánh theo kết quả | Nếu queue age vượt ngưỡng thì giữ worker cap |
| **Verification** | Xác nhận action có hiệu lực | Kiểm tra worker thực tế đã nhận concurrency mới |

Một command trả exit code 0 chỉ chứng minh command hoàn tất theo cách công cụ báo cáo. Nó không chứng minh mọi instance đã nhận config, queue đã dừng, payment đã đối soát hoặc người dùng đã hết lỗi.

### 1.2. Runbook phải giúp người trực trả lời

- Tôi đang kiểm tra service, region, route hay cohort nào?
- Tín hiệu này đo cái gì và đơn vị là gì?
- Dữ liệu mới tới mức nào?
- Cần bao nhiêu mẫu hoặc bao nhiêu cửa sổ?
- Kết quả nào là PASS, FAIL, UNKNOWN hoặc INVALID?
- Kết quả nào cần dừng ngay?
- Tôi được phép thực hiện hành động nào?
- Ai cần được gọi khi kết quả ngoài dự kiến?
- Bằng chứng nào phải lưu để người khác xác minh?

## 2. Cấu trúc chuẩn của một check step

Một bước kiểm tra có thể dùng cấu trúc sau:

| Thành phần | Nội dung cần ghi |
| --- | --- |
| Step ID/title | Mã và tên hành động dễ tìm |
| Purpose | Câu hỏi mà bước này cần trả lời |
| Scope | Service, environment, region, route, cohort, queue hoặc version |
| Preconditions | Điều kiện trước khi chạy |
| Input signal | Metric, log, event, state hoặc business outcome |
| Source | Dashboard, query, API, audit store hoặc người xác nhận |
| Window/freshness | Khoảng đo và tuổi dữ liệu tối đa |
| Sample/denominator | Số quan sát tối thiểu và đơn vị đếm |
| Procedure | Các thao tác/command/query cụ thể |
| Expected output | Giá trị, trạng thái, range hoặc invariant mong đợi |
| Decision branches | PASS, FAIL, HOLD, UNKNOWN, INVALID |
| Safety/stop | Điều kiện dừng và hành động không được làm |
| Evidence | Timestamp, output, query version, link và người thực hiện |
| Owner/escalation | Người chịu trách nhiệm và đường gọi hỗ trợ |

Không phải bước nào cũng cần mọi trường ở mức chi tiết như nhau. Một bước đọc dashboard đơn giản có thể gọn; một bước thay đổi routing, database hoặc payment state phải có precondition, approval, safety và verification đầy đủ.

### 2.1. Purpose phải là câu hỏi có thể trả lời

Tốt:
- “Xác nhận 5xx của checkout tại region A có vượt ngưỡng incident không.”
- “Xác định queue oldest age có tăng dù worker đã pause hay không.”
- “Kiểm tra mọi worker thuộc scope đã áp dụng concurrency cap.”
- “Đối chiếu các payment operation UNKNOWN với provider ledger.”

Chưa tốt:
- “Kiểm tra checkout.”
- “Xem database.”
- “Đảm bảo mọi thứ ổn.”

Một purpose rõ giúp người trực biết tại sao bước này tồn tại và không bị lạc vào dashboard không liên quan.

### 2.2. Scope phải đủ cụ thể

Ghi tối thiểu:
- Environment: production, staging hoặc sandbox.
- Service/component.
- Region/zone/cluster.
- Route, queue, job class hoặc dependency.
- Version/config/feature cohort nếu có rollout.
- Time range và timezone.

Không kiểm tra metric toàn cầu rồi kết luận một region đã an toàn nếu lỗi chỉ xảy ra trong một region. Không dùng staging để khẳng định production đã phục hồi.

### 2.3. Preconditions phải nêu điều kiện an toàn

Ví dụ:
- Chỉ chạy query read-only.
- Xác minh đang ở đúng environment và account.
- Có Incident Commander hoặc người phê duyệt trước khi thay đổi.
- Không chạy replay khi còn payment UNKNOWN.
- Đã ghi baseline và mitigation state.
- Có rollback/stop path và executor sẵn sàng.

Nếu precondition chưa đạt, kết quả là BLOCKED/HOLD; không tự bỏ qua để tiếp tục.

## 3. Chọn input signal đúng

### 3.1. Nhóm tín hiệu thường dùng

| Nhóm | Ví dụ tín hiệu | Câu hỏi |
| --- | --- | --- |
| User-facing | 5xx, timeout, p95/p99, success SLI | Người dùng có hoàn thành journey không? |
| Capacity | CPU, memory, GC, DB pool wait, thread saturation | Còn headroom không? |
| Dependency | Provider 429/5xx, latency, circuit breaker | Phụ thuộc bên ngoài có ổn không? |
| Queue/workload | Depth, oldest age, consumer lag, retry rate | Công việc có được xử lý đúng hạn không? |
| Data correctness | Duplicate, mismatch, UNKNOWN, checksum | Kết quả nghiệp vụ có đúng không? |
| Deployment/config | Version distribution, config generation, flag state | Thay đổi đã áp dụng ở đâu? |
| Telemetry health | Scrape freshness, exporter heartbeat, missing series | Có đủ dữ liệu để kết luận không? |
| Business | Payment final state, order transition, settlement | Outcome cuối đã được xác nhận chưa? |

Một check có thể cần nhiều tín hiệu bổ sung. Ví dụ checkout latency bình thường nhưng payment final state còn UNKNOWN; chỉ kiểm tra latency là chưa đủ để kết luận correctness.

### 3.2. Tín hiệu phải có đơn vị và semantics

Ghi rõ:
- Counter, gauge, histogram, event hay state.
- Đơn vị: requests/s, milliseconds, seconds, bytes, operations, jobs.
- Numerator và denominator.
- Event time hay ingest time.
- Đếm attempts hay logical operations.
- Metric có bao gồm retry, synthetic traffic hoặc rejected requests không?

Không dùng hai metric có semantics khác nhau trong cùng một phép chia. Không gọi attempt count là customer count.

### 3.3. Nguồn tín hiệu và quyền hạn

Ví dụ:
- Prometheus/Grafana cho service metrics.
- Logs/traces có quyền truy cập cho request investigation.
- Queue console/API cho backlog và consumer state.
- Deployment/control plane cho desired config.
- Process/runtime metrics cho effective config.
- Provider ledger hoặc operation ledger cho final financial outcome.
- Audit store cho data/security evidence.

Ghi nguồn nào là authoritative cho từng loại kết luận. Control plane có thể nói config đã được yêu cầu; process-level metric mới cho biết config đã thực sự có hiệu lực.

### 3.4. Freshness và coverage

Một tín hiệu chỉ có giá trị nếu dữ liệu đủ mới và bao phủ đúng scope:
- Scrape interval và scrape lag.
- Ingest/processing delay.
- Missing series hoặc exporter heartbeat.
- Sampling rate.
- Region/instance coverage.
- Counter reset.
- Retention và watermark.

Nếu dashboard không có dữ liệu, không tự coi giá trị là zero. Phân biệt:
- **FRESH:** dữ liệu trong freshness limit.
- **STALE:** dữ liệu cũ hơn giới hạn.
- **MISSING:** không có series/event.
- **PARTIAL:** chỉ một phần scope có dữ liệu.
- **INVALID:** schema, unit hoặc filter sai.

### 3.5. Đặt sample floor

Một tỷ lệ trên 8 requests không có cùng độ tin cậy với tỷ lệ trên 8.000 requests. Bước kiểm tra nên ghi:
- Sample tối thiểu.
- Denominator.
- Số cửa sổ liên tiếp.
- Cohort nào cần đủ mẫu.
- Cách xử lý low-volume service.

Nếu sample chưa đủ, kết quả là INSUFFICIENT_SAMPLE/HOLD. Có thể dùng synthetic checks hoặc kiểm thử có kiểm soát nếu được policy cho phép; không tự tạo tải production để đủ mẫu.

## 4. Viết expected output có thể kiểm chứng

### 4.1. Expected output không chỉ là “OK”

Một expected output tốt nêu:
- Metric/state mong đợi.
- Ngưỡng hoặc invariant.
- Scope và cửa sổ.
- Số mẫu.
- Freshness.
- Điều kiện business/correctness nếu liên quan.

Ví dụ:
- PASS: checkout 5xx dưới 1% trong hai cửa sổ 5 phút, mỗi cửa sổ có ít nhất 500 eligible requests, telemetry mới trong 2 phút.
- FAIL: checkout 5xx từ 1% trở lên trong hai cửa sổ đủ mẫu.
- STOP: duplicate capture được xác nhận ở bất kỳ thời điểm nào.
- HOLD: sample dưới 500 hoặc cohort chưa mature.
- INVALID: numerator/denominator dùng hai cohort khác nhau.

Ngưỡng phải có nguồn từ service SLO/runbook owner, không sao chép ví dụ này sang production.

### 4.2. Phân biệt PASS, FAIL, HOLD, UNKNOWN và INVALID

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| **PASS** | Dữ liệu hợp lệ, đủ mẫu, trong ngưỡng | Tiếp tục bước kế tiếp nếu các gate khác cũng PASS |
| **FAIL** | Dữ liệu hợp lệ, đủ mẫu và vi phạm tiêu chí | Theo nhánh xử lý/mitigation đã định |
| **HOLD** | Chưa đủ điều kiện hoặc còn outcome pending | Chờ, thu thêm evidence hoặc gọi owner |
| **UNKNOWN** | Không thể xác định trạng thái từ bằng chứng hiện có | Giữ an toàn, điều tra nguồn authoritative |
| **INVALID** | Dữ liệu/query/scope không đúng semantics | Sửa nguồn/query; không dùng kết quả để quyết định |

Không ép UNKNOWN thành PASS/FAIL. Thiếu dữ liệu là một kết quả cần xử lý.

### 4.3. Ngưỡng, tolerance và hysteresis

Ghi:
- Hard threshold tức thời.
- Statistical threshold qua nhiều cửa sổ.
- Tolerance cho dao động đo lường.
- Hysteresis để tránh flapping.
- Cooldown sau thay đổi.
- Điều kiện reset/exit.

Hard safety signals như duplicate payment, wrong-tenant access hoặc data corruption không được chờ nhiều cửa sổ. Hysteresis chỉ phù hợp với metric có nhiễu và có thể đánh giá theo thời gian.

### 4.4. Expected output phải phản ánh mục đích nghiệp vụ

Ví dụ một API trả HTTP 200 chưa chứng minh payment đã capture. Nếu mục đích của bước là xác nhận thanh toán, expected output phải lấy từ provider/ledger state theo operation ID, không chỉ từ HTTP response.

Một queue depth giảm cũng chưa chứng minh công việc thành công; có thể message bị dead-letter hoặc bị mất. Cần kiểm tra completion, retry, DLQ và business outcome.

## 5. Thiết kế nhánh quyết định và next action

### 5.1. Mỗi kết quả phải dẫn tới một hành động

| Result | Next action | Owner |
| --- | --- | --- |
| PASS | Ghi evidence và tiếp tục step tiếp theo | Người trực |
| FAIL | Kích hoạt mitigation/escalation theo runbook | IC/technical lead |
| HOLD | Chờ sample, propagation hoặc maturity; đặt review time | Signal/business owner |
| UNKNOWN | Dừng quyết định phụ thuộc kết quả; truy vấn nguồn authoritative | Domain owner |
| INVALID | Sửa query/scope/schema và chạy lại an toàn | Signal owner |
| STOP | Ngừng recovery/action có rủi ro, bảo vệ trạng thái | IC/executor |

Đừng ghi “nếu fail thì xử lý”. Nêu hành động, người thực hiện, điều kiện và bước xác minh.

### 5.2. Dùng decision table

Một decision table giúp tránh câu điều kiện mơ hồ:

| DB pool wait p95 | Checkout 5xx | Telemetry | Kết quả |
| --- | --- | --- | --- |
| Dưới 50 ms | Dưới 1% và đủ mẫu | Fresh, full scope | PASS |
| Từ 50 ms trong 2 cửa sổ | Bất kỳ | Fresh | FAIL: giữ/khôi phục worker cap |
| Trên hard cap 100 ms | Bất kỳ | Fresh hoặc corroborated | STOP ngay |
| Bất kỳ | Bất kỳ | Stale/Missing | HOLD; không mở rộng recovery |
| Dưới ngưỡng | Chưa đủ sample | Fresh | HOLD |

Các ngưỡng chỉ là ví dụ; hard stop phải dựa trên capacity/safety policy thật.

### 5.3. Đặt thứ tự check theo dependency

Thường nên:
1. Xác minh incident ID, environment, scope và thời gian.
2. Kiểm tra telemetry health/freshness.
3. Kiểm tra user-facing signals và impact.
4. Kiểm tra capacity/dependency/queue.
5. Kiểm tra data/business correctness.
6. Kiểm tra mitigation/recovery action đã có hiệu lực.
7. Chốt decision, owner và evidence.

Thứ tự có thể thay đổi theo incident. Nếu có hard safety signal, xử lý ngay; không chờ chạy hết checklist.

### 5.4. Không biến runbook thành chuỗi mù quáng

Mỗi bước phải có quyền dừng:
- Nếu scope không đúng, dừng.
- Nếu telemetry invalid, không suy diễn.
- Nếu hard safety trigger xuất hiện, dừng recovery.
- Nếu command có side effect ngoài dự kiến, ngừng và báo IC.
- Nếu kết quả mâu thuẫn, giữ trạng thái an toàn và gọi domain owner.

```mermaid
flowchart TD
    A[Confirm incident, environment and scope] --> B[Check telemetry freshness and coverage]
    B --> C{Input valid and sample sufficient?}
    C -- No --> H[HOLD or mark INVALID; assign signal owner]
    C -- Yes --> D[Run bounded check and capture evidence]
    D --> E{Compare with expected output}
    E -- PASS --> F[Record result and continue]
    E -- FAIL --> G[Follow mitigation/escalation branch]
    E -- UNKNOWN --> H
    E -- Hard safety breach --> I[STOP risky action and invoke safety procedure]
    G --> J[Verify effective state and business outcome]
    F --> K[Check next required gate]
    H --> K
    I --> J
    J --> K
```

## 6. Viết procedure và command an toàn

### 6.1. Command phải có context

Trước command:
- Environment/account/cluster rõ.
- Namespace/project/region rõ.
- Read-only hay mutating được ghi.
- Permission cần thiết.
- Time range/filter/limit.
- Cách xác minh output.
- Cách dừng nếu sai scope.

Ví dụ chỉ đọc Kubernetes:

```bash
kubectl --context prod-region-a -n checkout get pods -l app=checkout-api -o wide
```

Expected output:
- Chỉ liệt kê pod thuộc checkout-api ở production region A.
- Pod count và READY count phù hợp desired replicas.
- Không có pod ở trạng thái CrashLoopBackOff/Pending kéo dài.
- Image/version đúng với rollout đang điều tra.

Không dùng kubectl delete, scale, rollout undo trong một check step. Đó là action step riêng, cần approval, scope, safety và verification.

### 6.2. Query nên bounded và read-only

Ví dụ SQL minh họa:

```sql
SELECT
    status,
    COUNT(*) AS operation_count
FROM payment_operation_ledger
WHERE updated_at >= :window_start
  AND updated_at < :window_end
  AND region = :region
GROUP BY status;
```

Expected output:
- Chỉ đọc một time range và region đã xác định.
- Trả số logical operations theo final status.
- UNKNOWN/PENDING được giữ thành nhóm riêng.
- Query chạy trên read replica/warehouse được duyệt nếu primary đang chịu tải.

Không dùng SELECT * hoặc truy vấn không giới hạn trên bảng lớn trong incident.

### 6.3. Ghi output có thể tái lập

Lưu:
- Command/query và version.
- Parameters/filters đã dùng.
- Timestamp/timezone.
- Source và scope.
- Output count/state.
- Người thực hiện.
- Incident ID và step ID.

Không dán secrets, token hoặc PII vào incident record rộng. Dùng evidence link có phân quyền.

## 7. Các bước kiểm tra theo lớp hệ thống

### 7.1. Xác minh service và request path

**Input signals**
- Request count, 5xx/timeout ratio.
- p95/p99 latency.
- Synthetic probe hoặc user journey check.
- Region/route/version distribution.

**Expected output**
- Metric fresh và đủ sample.
- Cohort/scope khớp incident.
- Error rate/latency nằm trong SLO hoặc ngưỡng đã ghi.
- Rejected/deferred requests được đo riêng.

**Nhánh**
- PASS: tiếp tục kiểm tra dependency và business outcomes.
- FAIL: xác định route/cohort, gọi technical lead và áp dụng mitigation đã duyệt.
- HOLD: low traffic hoặc chưa đủ sample.
- INVALID: dashboard filter không khớp scope.

### 7.2. Xác minh capacity

**Input signals**
- CPU/memory/GC.
- DB pool active/wait.
- Thread/worker saturation.
- File descriptors/network connection.
- Autoscaling desired vs actual.

**Expected output**
- Headroom còn trên guardrail.
- Không có xu hướng saturation.
- Desired và actual replicas/concurrency hội tụ.
- Không có resource leak tăng theo thời gian.

Nếu capacity vượt hard limit, dừng recovery/ramp theo policy trước khi chờ user SLI xấu.

### 7.3. Xác minh dependency

**Input signals**
- Dependency latency/error/429.
- Quota remaining/Retry-After.
- Circuit breaker state.
- DNS/TLS/connectivity.
- Provider status hoặc contract-specific response.

**Expected output**
- Dependency trong quota và timeout budget.
- Retry amplification không tăng.
- Circuit breaker state phù hợp.
- Fallback có semantics và capacity đã xác minh.

Không kết luận dependency khỏe chỉ vì một health endpoint trả 200; health endpoint có thể không kiểm tra quota, write path hoặc business operation.

### 7.4. Xác minh queue và worker

**Input signals**
- Queue depth và oldest age.
- Consumer lag/in-flight.
- Completion, retry, DLQ.
- Worker effective concurrency và lease/fencing state.

**Expected output**
- Queue age nằm trong deadline.
- Completion rate phù hợp arrival rate.
- Không có poison message hoặc DLQ tăng bất thường.
- Worker đã nhận config và không còn stale worker ghi ngoài lease.

Queue depth giảm không đủ; phải kiểm tra completed outcomes và DLQ.

### 7.5. Xác minh data/business correctness

**Input signals**
- Operation ledger.
- Provider final status.
- Reconciliation mismatch.
- Duplicate side effect.
- Order/inventory/payment state transitions.

**Expected output**
- Mọi operation trong scope có disposition hoặc được giữ UNKNOWN/PENDING với owner.
- Không có duplicate/incorrect side effect mới.
- State transition hợp lệ.
- Reconciliation coverage đủ cho quyết định cần đưa ra.

Hard correctness breach phải kích hoạt safety procedure ngay.

### 7.6. Xác minh deployment/configuration

**Input signals**
- Desired config generation.
- Effective config theo process/instance.
- Version distribution.
- Feature flag state.
- Traffic split và rollout status.

**Expected output**
- Actual state hội tụ trong scope.
- Không có instance chạy version/config ngoài dự kiến.
- Traffic split đúng với canary plan.
- T_effective được ghi riêng với T_apply.

Control plane accepted không đồng nghĩa process đã nhận config.

## 8. Case study giả định: runbook kiểm tra checkout suy giảm

> **Service, số liệu, ngưỡng và thời gian dưới đây là giả định đào tạo.** Không dùng trực tiếp làm SLO hay production thresholds.

### 8.1. Bối cảnh

Checkout API tại region A tăng 5xx và latency trong lúc worker reconciliation chạy. IC cần runbook giúp người trực xác định scope, kiểm tra tín hiệu và quyết định giữ mitigation.

Giả định ngưỡng đào tạo:
- Checkout 5xx: dưới 1% trong cửa sổ 5 phút và tối thiểu 500 requests.
- Checkout p99: dưới 700 ms.
- DB pool wait p95: dưới 50 ms; hard stop ở 100 ms.
- Queue oldest age: dưới 120 giây.
- Telemetry freshness: không quá 2 phút.
- Duplicate payment: hard stop ngay nếu xác nhận.

### 8.2. Check sequence và kết quả

| Step | Input signal / procedure | Expected output | Observed result | Decision |
| --- | --- | --- | --- | --- |
| C-01 Scope | Incident ID, service, region, route, environment | Production, checkout, region A, payment route | Khớp incident | PASS |
| C-02 Telemetry | Scrape freshness, target health, sample count | Fresh ≤2 phút, đủ 500 requests | Fresh 30 giây, 5.000 requests | PASS |
| C-03 User impact | 5xx/eligible requests, p99 trong 5 phút | 5xx <1%, p99 <700 ms | 410/5.000 = 8,2%; p99 1.800 ms | FAIL |
| C-04 Capacity | DB pool wait p95, active/limit | p95 <50 ms, headroom đủ | 92 ms, tăng trong hai cửa sổ | FAIL |
| C-05 Queue | Oldest age, completion, DLQ | Age <120 giây, DLQ ổn | 210 giây, DLQ không tăng | FAIL: backlog |
| C-06 Dependency | Provider 429/latency/Retry-After | Trong budget | 429 tăng; cần provider SME xác minh | HOLD |
| C-07 Mitigation | Effective worker concurrency, replay state | Cap đã áp dụng; replay pause | Worker còn 80, replay đang chạy | FAIL |
| C-08 Safety | Duplicate/mismatch trong operation ledger | Không có hard correctness issue | Chưa phát hiện duplicate; 18 operations UNKNOWN | HOLD cho outcome |
| C-09 Recheck | Sau khi mitigation effective, chạy lại C-03–C-08 | SLI/capacity/queue đạt; outcomes được phân loại | Service signals cải thiện; UNKNOWN còn owner | HOLD recovery completion |

Tính user impact:

```text
5xx ratio = 410 / 5,000 * 100 = 8.2%
```

Người trực không được kết luận “payment thất bại 410 giao dịch” từ metric 5xx. Đây là failed HTTP requests; logical operation final state cần ledger/provider reconciliation.

### 8.3. Action sau check

IC chỉ định Operations giảm worker concurrency từ 80 xuống 20 và pause replay lane theo action runbook riêng. Sau action, executor ghi T_apply; signal owner xác minh:
- Effective concurrency trên mọi worker thuộc scope là 20.
- Replay lane ở trạng thái PAUSED.
- Không có worker cũ tiếp tục xử lý ngoài lease.
- DB pool wait p95 giảm dưới 50 ms.
- Checkout 5xx và p99 trở về ngưỡng trong cửa sổ đủ mẫu.
- Queue age bắt đầu giảm; DLQ không tăng bất thường.
- 18 UNKNOWN có Payment Operations owner và next review.

Nếu control plane báo concurrency 20 nhưng process metrics vẫn 80, action chưa effective. Không đánh dấu PASS.

### 8.4. Ví dụ kết quả sau mitigation

Giả định cửa sổ 5 phút sau khi config hội tụ:
- 4.000 eligible checkout requests.
- 20 HTTP 5xx.
- p99 = 620 ms.
- DB pool wait p95 = 34 ms.
- Queue oldest age = 105 giây và giảm.
- Replay lane PAUSED.
- Worker effective concurrency = 20 trên toàn scope.
- 18 payment operations vẫn UNKNOWN, chưa được coi là success/failure.

Tính:

```text
5xx ratio = 20 / 4,000 * 100 = 0.5%
```

Service signals PASS theo ngưỡng giả định, nhưng business reconciliation vẫn HOLD. IC có thể ghi service mitigated/monitoring trong scope; không tuyên bố payment outcomes đã hoàn tất.

### 8.5. Điều gì làm ví dụ này hữu ích?

- Mỗi check có input signal và expected output cụ thể.
- Telemetry health được kiểm tra trước khi tin metric.
- Request-level impact không bị nhầm với transaction outcome.
- Desired config được phân biệt với effective config.
- PASS của service signals không tự động đóng business correctness.
- UNKNOWN có owner và next review.
- Action và verification được tách thành hai bước.

## 9. Mẫu check step có thể sao chép

### 9.1. Mẫu văn bản

```text
STEP ID / TITLE:
PURPOSE:
SCOPE:
PRECONDITIONS:
INPUT SIGNAL:
- Metric/event/state:
- Source:
- Unit and semantics:
- Time window:
- Freshness limit:
- Sample/denominator:
PROCEDURE:
EXPECTED OUTPUT:
- PASS:
- FAIL:
- HOLD:
- UNKNOWN:
- INVALID:
SAFETY / STOP:
NEXT ACTION BY RESULT:
EVIDENCE TO RECORD:
OWNER / ESCALATION:
```

### 9.2. Mẫu YAML

```yaml
step_id: "C-DB-01"
title: "Check checkout database pool pressure"
purpose: "Determine whether DB pool contention threatens checkout"
scope:
  environment: "production"
  service: "checkout-api"
  region: "region-a"
  pool: "checkout-primary"
preconditions:
  - "Incident ID and region confirmed"
  - "Read-only dashboard/query access"
input:
  signal: "db_pool_wait_seconds"
  statistic: "p95"
  window: "5m"
  freshness_limit: "2m"
  min_observations: 100
  source: "approved metrics dashboard"
procedure:
  - "Filter production, region-a and checkout-primary"
  - "Read p95, active connections and configured limit"
expected:
  pass: "p95 < 0.050s and active connections < 80% of limit"
  fail: "p95 >= 0.050s in 2 consecutive valid windows"
  stop: "p95 >= 0.100s or hard capacity limit breached"
  hold: "sample insufficient or telemetry stale/missing"
  invalid: "wrong region, pool or metric unit"
on_result:
  pass: "Record evidence and continue to next check"
  fail: "Notify IC; hold recovery and follow mitigation plan"
  stop: "Stop risky action and invoke approved safety procedure"
  hold: "Assign signal owner and review time"
  invalid: "Correct scope/query before using the result"
evidence:
  - "timestamp and timezone"
  - "dashboard/query link"
  - "scope, sample and output"
owner: "database on-call"
escalation: "incident-commander"
```

### 9.3. Mẫu ghi evidence

```text
Incident ID:
Step ID:
Executed by:
Timestamp / timezone:
Environment / scope:
Signal source / query version:
Window / freshness / sample:
Observed output:
Result: PASS / FAIL / HOLD / UNKNOWN / INVALID
Decision / next action:
Owner / next review:
Evidence link:
```

## 10. Viết expected output cho các tình huống khó

### 10.1. Telemetry thiếu hoặc stale

Không viết: “Nếu không thấy alert thì PASS.”

Viết:
- PASS chỉ khi target health, scrape freshness và sample đủ.
- HOLD nếu series stale/missing hoặc coverage partial.
- Kiểm tra exporter heartbeat, synthetic probe và nguồn độc lập.
- Không chuyển missing thành zero.

### 10.2. Không đủ traffic

Nếu service ít traffic:
- Ghi min sample và khoảng quan sát.
- Dùng synthetic journey theo policy.
- Có thể kéo dài cửa sổ.
- Không dùng percentile trên vài observations để kết luận.
- Ghi rõ cohort chưa được kiểm chứng.

### 10.3. Outcome trễ

Nếu business deadline là 10 phút và ingest lag là 2 phút:
- Cohort chỉ mature sau deadline cộng lag.
- PENDING không được tính PASS.
- Tách service-level gate và business-level gate.
- Giao owner xử lý các operation còn UNKNOWN.

### 10.4. Kết quả mâu thuẫn

Ví dụ:
- Dashboard cho thấy queue depth giảm.
- DLQ tăng.
- Completion rate không tăng.

Không chọn tín hiệu xanh đơn lẻ. Check step phải yêu cầu đối chiếu arrival, completion, DLQ và business outcome. Kết quả có thể là UNKNOWN/FAIL tùy semantics.

### 10.5. Tín hiệu hard safety

Nếu có duplicate payment, wrong-tenant access hoặc corruption:
- Dừng ngay action/recovery có nguy cơ.
- Bảo toàn evidence.
- Kích hoạt safety/security/payment procedure.
- Không chờ đủ sample hoặc hết cửa sổ.
- Chỉ tiếp tục khi owner có thẩm quyền cho phép.

## 11. Anti-pattern khi viết bước kiểm tra

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| “Check service health” | Không có scope/criteria | Ghi endpoint, region, signal, freshness và expected output |
| “Metric xanh là OK” | Có thể là no traffic/no data | Check sample, denominator, heartbeat |
| “Command exit 0 là thành công” | Desired state chưa effective | Xác minh runtime/process/business state |
| Ngưỡng không có đơn vị | So sánh sai | Ghi ms, %, count, seconds hoặc bytes |
| Không có time window | Kết quả khó tái lập | Ghi range và timezone |
| Không có nhánh UNKNOWN | Buộc người trực đoán | Thêm HOLD/UNKNOWN và owner |
| Không có stop condition | Tiếp tục khi nguy hiểm | Tách hard safety gate |
| Query không giới hạn | Tăng tải database | Bounded time range, limit, read replica |
| Metric attempts gọi là transactions | Báo cáo impact sai | Dùng đúng unit và dedup key |
| Không ghi evidence | Không audit được | Lưu timestamp, query, output, executor |
| Expected output “no errors” | Không định nghĩa nguồn/coverage | Ghi event type, scope, threshold và sample |
| Check/action trộn lẫn | Thay đổi ngoài ý muốn | Tách read-only check và mutating action |

## 12. Tổ chức thứ tự runbook và handoff

### 12.1. Nhóm bước theo phase

Một runbook incident có thể chia:
- **Orient:** xác nhận incident, scope, severity, owner.
- **Observe:** kiểm tra telemetry, user impact và capacity.
- **Diagnose:** kiểm tra dependency, queue, deployment và data.
- **Mitigate:** thực hiện action đã được duyệt.
- **Verify:** kiểm tra effective state và outcomes.
- **Handoff/close:** giao residual, owner, next review và re-escalation.

Mỗi phase cần điều kiện vào/ra. Không chuyển sang Mitigate chỉ vì một dashboard đỏ; cần đủ scope, safety và decision authority.

### 12.2. Không lặp lại các check tốn kém

- Dùng một snapshot timestamp cho nhóm query có cùng time window.
- Ghi output để bước sau dùng lại nếu dữ liệu vẫn fresh.
- Re-run khi có thay đổi state hoặc freshness hết hạn.
- Không chạy cùng query nặng từ nhiều người.
- Chỉ định một signal owner tổng hợp kết quả.

### 12.3. Handoff giữa người trực

Bàn giao cần:
- Các step đã PASS/FAIL/HOLD/UNKNOWN.
- Scope/time window và snapshot timestamp.
- Action đã thực hiện và T_effective.
- Các check chưa chạy và lý do.
- Residual/UNKNOWN, owner và deadline.
- Hard stop/rollback criteria.
- Next review time và channel.
- Evidence links.

Người nhận phải có thể tiếp tục từ kết quả đã ghi, không cần chạy lại toàn bộ hoặc đoán người trước đã kiểm tra gì.

## 13. Kiểm thử và bảo trì runbook

### 13.1. Kiểm thử nội dung

Với mỗi step, hỏi:
- Người mới trực có hiểu mục đích không?
- Scope có loại trừ nhầm production/region không?
- Input signal có nguồn và semantics?
- Query có bounded/read-only?
- Expected output có ngưỡng, đơn vị và sample?
- Có đủ nhánh PASS/FAIL/HOLD/UNKNOWN/INVALID?
- Safety/stop condition có rõ?
- Owner/escalation có hoạt động?
- Evidence có tái lập được?

### 13.2. Game day

Trong staging/sandbox:
1. Làm metric stale để kiểm tra HOLD.
2. Tạo low-volume cohort để kiểm tra sample floor.
3. Tạo lỗi chỉ ở một region để kiểm tra scope.
4. Cho command thành công nhưng config chưa propagation.
5. Làm queue depth giảm trong khi DLQ tăng.
6. Đưa payment outcome thành UNKNOWN.
7. Tạo hard safety event để kiểm tra stop condition.
8. Yêu cầu người trực đi theo runbook và ghi evidence.
9. Đổi ca giữa chừng để kiểm tra handoff.
10. Ghi bước nào gây nhầm lẫn và cập nhật runbook.

Không inject lỗi hoặc tạo side effect trên production nếu chưa có authorization, scope, stop conditions và rollback được duyệt.

### 13.3. Quản lý version và owner

Mỗi runbook nên có:
- Service owner.
- Technical reviewer.
- Incident process owner.
- Version và ngày review.
- Preconditions/environment.
- Link dashboard/query đã duyệt.
- Dependency/contact path.
- Change history và lý do cập nhật.

Sau incident, cập nhật step đã gây chậm trễ, kết luận sai hoặc thiếu bằng chứng. Không sửa ngưỡng production chỉ từ một incident mà không review SLO/capacity.

## 14. Postmortem và cải tiến bước kiểm tra

### 14.1. Câu hỏi hồi cứu

- Step nào không có input signal rõ?
- Nguồn dữ liệu có stale/missing hoặc sai scope?
- Người trực có nhầm attempts, operations, transactions hoặc customers?
- Expected output có ngưỡng, unit, sample và time window?
- Có command thành công nhưng trạng thái thực tế chưa effective?
- Nhánh UNKNOWN/HOLD có được định nghĩa?
- Có hard safety trigger bị chờ theo statistical window?
- Query có gây tải thêm lên hệ thống?
- Evidence có đủ để người khác tái lập?
- Owner/escalation có phản hồi đúng lúc?
- Handoff có giữ trạng thái từng step?
- Runbook có lỗi do giả định kiến thức ngầm?

Không kết luận “người trực không đọc kỹ”. Tìm hiểu liệu cấu trúc, tín hiệu, quyền truy cập, tooling và decision path có hỗ trợ người trực làm đúng dưới áp lực hay không.

### 14.2. Hành động cải tiến có thể kiểm định

| Phát hiện | Cải tiến | Cách xác minh |
| --- | --- | --- |
| Không rõ metric scope | Bắt buộc service/region/route filters | Tabletop lỗi một region |
| Dashboard stale bị coi là zero | Thêm freshness/heartbeat gate | Tắt exporter trong sandbox |
| Không đủ sample vẫn PASS | Định nghĩa sample floor | Test low-volume traffic |
| Desired config bị nhầm effective | Thêm runtime config verification | Delay propagation |
| Queue depth giảm nhưng DLQ tăng | Kiểm tra completion và DLQ cùng nhau | Inject poison message |
| UNKNOWN bị tính là failure/success | Outcome state model và owner | Simulate lost provider response |
| Query gây tải primary DB | Read replica, bounded query, limit | Query review/load test |
| Không có stop branch | Thêm hard safety gate | Inject duplicate/corruption |
| Không lưu evidence | Evidence fields và timestamp | Handoff exercise |
| Runbook không dùng được khi đổi ca | Test handoff với người chưa tham gia | Blind runbook walkthrough |

## 15. Checklist viết một check step

- [ ] Step có ID và purpose dạng câu hỏi có thể trả lời.
- [ ] Scope gồm environment, service, region, route/cohort.
- [ ] Preconditions và quyền thực hiện rõ.
- [ ] Input signal có unit, semantics, source và owner.
- [ ] Time window, timezone và freshness limit được ghi.
- [ ] Sample/denominator và cohort được xác định.
- [ ] Query/command bounded, read-only nếu chỉ là check.
- [ ] Expected output có giá trị/ngưỡng/invariant.
- [ ] PASS, FAIL, HOLD, UNKNOWN và INVALID được phân biệt.
- [ ] Hard safety trigger có nhánh STOP tức thời.
- [ ] Mỗi kết quả có next action và owner.
- [ ] Action step tách khỏi check step.
- [ ] Verification đo effective state, không chỉ command response.
- [ ] Evidence có timestamp, query version, scope và output.
- [ ] Có escalation path và next review.
- [ ] Step đã được kiểm thử bằng tabletop/game day.

## 16. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – Step mơ hồ.** “Kiểm tra database và xác nhận ổn” thiếu gì?

**Gợi ý:** Purpose, scope, input signal/source/unit/window/freshness/sample, expected output, decision branches, safety, evidence và owner.

**Bài 2 – Metric stale.** Dashboard hiển thị 0 errors nhưng scrape timestamp cách đây 12 phút, freshness limit 2 phút. Kết quả?

**Gợi ý:** STALE/HOLD, không PASS. Kiểm tra exporter/heartbeat hoặc nguồn độc lập.

**Bài 3 – Low sample.** Có 12 requests trong cửa sổ, p99 dưới ngưỡng. Có thể PASS?

**Gợi ý:** Chỉ khi sample floor đã định cho phép và có phương pháp phù hợp; nếu yêu cầu 500 thì HOLD/INSUFFICIENT_SAMPLE.

**Bài 4 – Denominator.** Có 410 5xx trên 5.000 eligible requests. Tỷ lệ?

**Gợi ý:** 410/5.000 × 100 = **8,2%**.

**Bài 5 – Attempts vs operations.** Một logical operation có ba attempts. Một metric gateway đếm gì?

**Gợi ý:** Nếu metric đếm request attempts thì ghi ba attempts; không diễn giải thành ba logical operations.

**Bài 6 – Command exit code.** Lệnh update config trả exit code 0 nhưng process metrics vẫn là giá trị cũ. Kết quả?

**Gợi ý:** Action chưa effective. Verification FAIL/HOLD; kiểm tra propagation và runtime state.

**Bài 7 – Queue depth.** Queue depth giảm 1.000 xuống 100 nhưng DLQ tăng 0 lên 900. Có PASS?

**Gợi ý:** Không. Có thể message bị dead-letter; kiểm tra completion, DLQ và business outcomes.

**Bài 8 – DB pool.** p95 wait 92 ms, ngưỡng PASS dưới 50 ms và hard stop 100 ms. Kết quả?

**Gợi ý:** FAIL nếu đủ hai cửa sổ hợp lệ; chưa tới hard stop 100 ms. Giữ/áp dụng mitigation theo nhánh đã duyệt.

**Bài 9 – Hard safety.** Phát hiện duplicate payment đã xác nhận. Có đợi hai cửa sổ?

**Gợi ý:** Không. STOP ngay và kích hoạt payment/data safety procedure.

**Bài 10 – UNKNOWN.** Provider không trả final state cho 18 operations. Có tính 18 là failure?

**Gợi ý:** Không. Ghi UNKNOWN, giao owner và next review; không dùng làm PASS hoặc confirmed failure.

**Bài 11 – Scope.** Incident chỉ ở region A nhưng query bỏ filter region. Có dùng kết quả?

**Gợi ý:** INVALID. Chạy lại query đúng scope trước khi quyết định.

**Bài 12 – Unit.** Metric ghi db_pool_wait_seconds nhưng người viết so với ngưỡng 50 milliseconds mà không đổi đơn vị. Rủi ro?

**Gợi ý:** Sai hệ số 1.000. Ghi đơn vị rõ và chuẩn hóa 50 ms = 0,050 s.

**Bài 13 – Telemetry partial.** 8/10 instances có metrics, hai instance mất series. Kết luận?

**Gợi ý:** PARTIAL/HOLD cho toàn scope; xác minh hai instance hoặc giới hạn kết luận cho phần coverage đã có.

**Bài 14 – Dependency health.** Health endpoint trả 200 nhưng provider 429 vượt quota. Có PASS dependency?

**Gợi ý:** Không. Health endpoint không đại diện quota/write path; kiểm tra business/dependency signals.

**Bài 15 – Query cost.** Một query không time filter scan toàn bảng production trong incident. Nên sửa?

**Gợi ý:** Dùng bounded time range, partition, limit/read replica hoặc warehouse được duyệt; đánh giá query cost trước.

**Bài 16 – Expected output.** “Không có lỗi” có đủ làm expected output?

**Gợi ý:** Không. Nêu error class, scope, time window, threshold, sample và freshness.

**Bài 17 – Hysteresis.** p99 dao động quanh ngưỡng 500 ms. Có thể áp dụng gì?

**Gợi ý:** Ngưỡng vào/ra khác nhau, consecutive windows và cooldown cho metric nhiễu; không áp dụng để trì hoãn hard safety stop.

**Bài 18 – Business outcome.** API trả 200 nhưng payment ledger chưa có final state. Bước xác nhận payment có PASS?

**Gợi ý:** Không. HTTP success không chứng minh capture; cần provider/ledger reconciliation.

**Bài 19 – Precondition.** Runbook yêu cầu pause replay nhưng chưa có IC approval. Người trực nên làm gì?

**Gợi ý:** HOLD, liên hệ IC/authorized owner; chỉ thực hiện tự động nếu policy đã phê duyệt trước.

**Bài 20 – Evidence.** Một người ghi “DB ổn lúc 10:00”. Cần bổ sung gì?

**Gợi ý:** Metric/query, scope, window, sample, freshness, output, timezone, executor và evidence link.

**Bài 21 – Handoff.** Có ba step PASS, một FAIL và hai UNKNOWN. Handoff ghi thế nào?

**Gợi ý:** Liệt kê từng Step ID/result, scope/time, evidence, action/owner, unknown owner/next review và stop conditions.

**Bài 22 – Runtime config.** Control plane hiển thị concurrency 20 nhưng một worker vẫn chạy 80. Kết quả?

**Gợi ý:** FAIL/partial convergence; không đánh dấu mitigation effective toàn scope. Isolate/đưa instance lệch về safe state theo runbook.

**Bài 23 – Telemetry zero.** Query increase(errors_total[5m]) trả 0 nhưng request count cũng 0. Có chứng minh không lỗi?

**Gợi ý:** Không. Không có cơ hội quan sát; kiểm tra traffic/synthetic/coverage và ghi INSUFFICIENT_SAMPLE.

**Bài 24 – Viết check step.** Hãy viết một bước kiểm tra checkout 5xx với threshold 1% và minimum 500 requests.

**Gợi ý:** “Trong production region A, đọc increase(checkout_requests_total[5m]) và increase(checkout_requests_5xx_total[5m]) từ dashboard đã duyệt. Xác minh dữ liệu mới trong 2 phút, cùng route/cohort và denominator ít nhất 500 requests. PASS nếu 5xx ratio dưới 1%; FAIL nếu từ 1% trở lên trong hai cửa sổ đủ mẫu; HOLD nếu sample thiếu hoặc telemetry stale; STOP nếu hard safety signal xuất hiện. Ghi timestamp, scope, numerator/denominator, query link và báo IC theo nhánh tương ứng.”

---

**Ghi nhớ:** **Viết bước kiểm tra với tín hiệu đầu vào và kết quả mong đợi** là biến kinh nghiệm vận hành thành quyết định có thể lặp lại. Mỗi bước phải có purpose, scope, precondition, input signal/source/freshness/sample, procedure, expected output, nhánh PASS/FAIL/HOLD/UNKNOWN/INVALID, safety, next action, evidence và owner. Kiểm tra command response riêng với effective state; không coi no-data là zero, queue giảm là job thành công hoặc HTTP 200 là business outcome. Khi thiếu bằng chứng, giữ trạng thái an toàn, ghi UNKNOWN và giao người xác minh thay vì bắt người trực đoán.

