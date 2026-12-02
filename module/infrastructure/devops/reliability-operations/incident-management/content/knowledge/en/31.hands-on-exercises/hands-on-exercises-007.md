# Thực hiện giảm thiểu có điều kiện dừng và phương án hoàn nguyên

> **Chương:** Bài thực hành  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu:** Lập kế hoạch, thực hiện mô phỏng và xác minh một hành động giảm thiểu có giới hạn rõ ràng. Người học phải xác định điều kiện trước khi thực hiện, authority, tín hiệu theo dõi, ngưỡng dừng, cách hoàn nguyên, side effect cần đối soát và bằng chứng cho thấy dịch vụ đã phục hồi.

Bài thực hành sử dụng nền tảng đặt vé giả định **Northstar Tickets**. Một thay đổi mitigation được áp dụng có kiểm soát trong sandbox hoặc tabletop để giảm checkout timeout. Người học lập kế hoạch trước khi thay đổi, theo dõi từng gate, dừng khi điều kiện an toàn không còn đúng và thực hiện rollback hoặc compensation theo phương án đã duyệt.

**Giới hạn:** Bài này không yêu cầu thay đổi production. Không chạy lệnh, bật feature flag, đổi traffic, restart service hoặc replay giao dịch trên hệ thống thật. Nếu không có sandbox cô lập và test data, thực hiện toàn bộ dưới dạng tabletop.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Phân biệt mitigation, containment, rollback, compensation và recovery.
2. Chụp baseline về user impact, SLI, capacity, dependency và data state trước khi hành động.
3. Xác định preconditions, scope, authority và người chịu trách nhiệm.
4. Chọn mitigation có phạm vi nhỏ, có thể quan sát và có đường hoàn nguyên.
5. Viết stop conditions định lượng hoặc định tính đủ rõ để người khác áp dụng nhất quán.
6. Theo dõi impact trong lúc mitigation và dừng khi guardrail bị vi phạm.
7. Phân biệt rollback kỹ thuật với compensation cho side effect nghiệp vụ.
8. Kiểm tra compatibility, data migration, idempotency và in-flight transaction trước khi hoàn nguyên.
9. Xác minh recovery bằng tín hiệu kỹ thuật, business, data và security phù hợp.
10. Xử lý khi rollback không khả dụng hoặc không khôi phục được service.
11. Ghi decision log, action owner, evidence và residual risk.
12. Diễn tập các nhánh continue, pause, stop, rollback và escalate.

## 2. Tình huống Northstar Tickets

Checkout của Northstar Tickets gọi Booking API, Payment Adapter và external payment provider. Trong giờ giao dịch, timeout từ Payment Adapter tăng. Checkout completion giảm tại region-a. Một phần giao dịch có kết quả provider chưa xác định.

Incident team cân nhắc bật một alternate payment route đã được kiểm thử cho cohort giới hạn. Mitigation này có thể giảm timeout, nhưng cũng có các rủi ro:

- Alternate route có capacity thấp hơn route chính.
- Provider response có thể đến trễ sau timeout ban đầu.
- Một số transaction đang ở trạng thái unknown.
- Chuyển route có thể làm tăng latency hoặc tạo phân bố tải không đều.
- Không phải mọi payment method hoặc region đều được hỗ trợ.
- Rollback route không tự động giải quyết giao dịch đang in-flight.

Nhiệm vụ của nhóm là xác định khi nào được phép bật mitigation, điều kiện nào phải dừng, khi nào phải hoàn nguyên, và làm thế nào chứng minh kết quả an toàn.

## 3. Phân biệt các khái niệm

| Khái niệm | Mục đích | Ví dụ |
| --- | --- | --- |
| **Mitigation** | Giảm tác động hiện tại trong khi điều tra hoặc sửa lỗi | Chuyển một cohort sang alternate route đã duyệt |
| **Containment** | Giới hạn blast radius hoặc ngăn tác động lan rộng | Pause rollout hoặc giới hạn traffic |
| **Rollback** | Đưa cấu hình/release về trạng thái trước đó | Khôi phục route config version đã biết tốt |
| **Compensation** | Xử lý side effect nghiệp vụ mà rollback kỹ thuật không thể đảo ngược | Đối soát và xử lý giao dịch payment đã capture |
| **Recovery** | Xác minh dịch vụ và hành trình người dùng trở lại điều kiện chấp nhận | SLI, synthetic, transaction correctness và queue đều đạt |
| **Resolution** | Incident đạt điều kiện đóng theo policy | Recovery gates đạt, residual được giao owner và IC xác nhận |

Rollback không phải lúc nào cũng là recovery. Đổi cấu hình về bản cũ có thể thành công nhưng transaction đã gửi tới provider vẫn cần reconciliation.

## 4. Phạm vi và quy tắc an toàn

### 4.1. Chọn chế độ thực hành

| Chế độ | Cách làm | Giới hạn |
| --- | --- | --- |
| **Tabletop** | Người học đọc scenario và mô tả quyết định/nhánh | Không thay đổi hệ thống |
| **Sandbox** | Mô phỏng config và traffic bằng test data, namespace/project riêng | Không kết nối payment thật hoặc production routing |
| **Hybrid** | Chạy một phần kiểm tra read-only trong sandbox, còn lại tabletop | Phải xác minh môi trường và test receiver |

Dừng trước khi thực hành nếu không thể xác minh môi trường, data hoặc quyền hạn. Không dùng credential production, customer data hoặc payment method thật.

### 4.2. Safety rules

- Mọi thay đổi phải gắn nhãn DRILL/TEST.
- Chỉ dùng test cohort và synthetic transaction.
- Không gửi request tới payment provider thật.
- Không replay, refund, capture hoặc void giao dịch thật.
- Không thay đổi production feature flag, routing, rate limit hoặc deployment.
- Không thực hiện destructive/irreversible action trong bài.
- Controller có quyền dừng ngay khi scope vượt sandbox.
- Nếu xuất hiện dữ liệu thật hoặc notification thật, dừng drill và báo owner theo policy.

## 5. Vai trò trong bài thực hành

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Xác nhận severity, điều phối, quyết định continue/stop/escalate trong authority |
| **Mitigation Owner** | Chuẩn bị thay đổi, scope, expected effect và execution steps |
| **Service Owner** | Xác nhận service health, capacity, dependency và recovery criteria |
| **Payment Owner** | Xác nhận payment route, provider behavior, idempotency và transaction risk |
| **Data Owner** | Xác nhận data state, reconciliation và compensation |
| **SRE/Ops** | Theo dõi telemetry, thực hiện thao tác được duyệt và xác minh |
| **Security Lead** | Đánh giá nếu có dấu hiệu access bất thường hoặc integrity compromise |
| **Scribe** | Ghi baseline, decision, action, timestamps và evidence |
| **Observer/Controller** | Đưa inject, ghi hành vi và dừng khi vi phạm safety boundary |

Người đề xuất mitigation không tự động là người phê duyệt. Hành động phải có authority theo incident/change policy và domain owner khi liên quan dữ liệu hoặc tài chính.

## 6. Chụp baseline trước mitigation

Không thể biết mitigation có cải thiện hay làm xấu tình hình nếu không ghi baseline.

| Nhóm | Giá trị cần ghi | Nguồn |
| --- | --- | --- |
| User impact | Affected journey, cohort, attempts/users, time window | Business SLI, support aggregate |
| Availability | Request success/error, synthetic result | Monitoring và synthetic |
| Latency | p50/p95/p99 và timeout ratio | Service dashboard |
| Capacity | Ready replicas, saturation, headroom | Infrastructure dashboard |
| Dependency | Payment provider/adapter status | Dependency telemetry |
| Data | Pending/unknown/committed/failed transaction counts | Payment/Data Owner |
| Queue | Depth, oldest age, drain rate | Queue dashboard |
| Security | Security signals hoặc unresolved investigation | Security Lead |
| Telemetry quality | Freshness, sample size, coverage | Monitoring metadata |
| Confidence | High/medium/low và evidence gap | Incident record |

Ghi thời điểm UTC, query window và denominator. Không ghi một con số tổng mà không biết nó đại diện cho cohort nào.

### 6.1. Baseline snapshot mẫu

```yaml
incident_id: "INC-DRILL-007"
environment: "sandbox"
service: "checkout"
captured_at_utc: "2026-12-01T10:00:00Z"
cohort: "region-a / synthetic payment method P"
window: "10:00-10:05 UTC"
checkout:
  eligible_attempts: 1000
  failed_attempts: 120
  completion_rate: "88%"
  timeout_ratio: "12%"
capacity:
  ready_replicas: 6
  desired_replicas: 6
  headroom: "verified in sandbox"
payment:
  unknown_outcomes: 30
  confirmed_success: 820
  confirmed_failed: 30
telemetry:
  freshness: "within approved drill threshold"
  confidence: "high"
```

Số liệu chỉ phục vụ bài tập. Ngưỡng production phải lấy từ SLO, policy và capacity test đã duyệt.

## 7. Chọn mitigation và giới hạn phạm vi

Mitigation được chọn cho scenario:

**Bật alternate payment route cho một cohort test nhỏ**, sau khi Payment Owner xác nhận provider test endpoint, idempotency behavior và capacity. Chưa mở rộng sang mọi region hoặc payment method.

Một kế hoạch tốt trả lời:

- Failure mode nào đang được giảm thiểu?
- Cohort/service nào nằm trong scope?
- Cohort nào bị loại trừ?
- Ai được phê duyệt và ai thực hiện?
- Tín hiệu nào chứng minh mitigation có tác dụng?
- Guardrail nào buộc phải dừng?
- Có thể revert bằng cách nào?
- Side effect nào cần compensation/reconciliation?
- Nếu rollback không thành công thì ai tiếp quản?

Nếu không thể giới hạn scope hoặc đo tác động, không bắt đầu thay đổi; escalate để tìm mitigation khác.

## 8. Preconditions và authorization gate

Chỉ tiếp tục khi tất cả điều kiện bắt buộc đạt:

- [ ] Incident ID, service, environment và cohort đã xác minh.
- [ ] Severity và IC đã được ghi.
- [ ] Baseline được chụp từ source fresh và đúng cohort.
- [ ] Failure mode có bằng chứng đủ để biện minh mitigation.
- [ ] Payment/Data Owner xác nhận transaction safety.
- [ ] Alternate route đã được test trong sandbox.
- [ ] Capacity và dependency được kiểm tra.
- [ ] Mitigation có phạm vi và giới hạn rõ.
- [ ] Stop conditions đã được thống nhất trước.
- [ ] Rollback target và rollback owner đã xác định.
- [ ] Compensation/reconciliation plan đã có owner.
- [ ] Approval/dual control đã hoàn tất theo policy.
- [ ] Scribe và observer sẵn sàng ghi evidence.

Nếu bất kỳ gate bắt buộc nào không đạt, kết quả là **DO NOT PROCEED**. Không bỏ qua gate chỉ vì incident đang chịu áp lực thời gian; chọn containment an toàn khác hoặc escalate theo policy.

## 9. Thiết kế mitigation plan

Một mitigation plan cần có các trường:

1. Incident ID và decision ID.
2. Problem/failure mode cần giảm.
3. Scope và exclusions.
4. Preconditions và evidence.
5. Approval authority.
6. Executor và observer.
7. Expected effect.
8. Metrics/guardrails và sampling window.
9. Stop conditions.
10. Rollback/compensation plan.
11. Verification gates.
12. Next review và communication cadence.

### 9.1. Mitigation plan mẫu

```yaml
mitigation_id: "MIT-007-01"
incident_id: "INC-DRILL-007"
environment: "sandbox"
change: "Enable alternate payment route for test cohort"
scope:
  region: "region-a"
  payment_method: "P"
  traffic_fraction: "5% synthetic cohort"
excluded:
  - "production traffic"
  - "unknown transactions from the original route"
preconditions:
  - "Payment Owner validated test provider behavior"
  - "Data Owner confirmed transaction reconciliation path"
  - "Baseline snapshot recorded"
  - "Rollback target tested"
approval:
  incident_commander: "approved in drill"
  payment_owner: "approved in drill"
executor_role: "payment-ops"
observer_role: "sre-observer"
expected_effect:
  - "checkout timeout ratio decreases"
  - "no duplicate transaction is created"
guardrails:
  max_timeout_ratio: "must remain below approved drill threshold"
  max_unknown_outcomes: "must not increase above baseline"
  min_capacity_headroom: "must remain above approved drill floor"
stop_conditions:
  - "duplicate or inconsistent payment state observed"
  - "unknown outcomes increase"
  - "capacity falls below guardrail"
  - "telemetry becomes stale"
  - "scope exceeds approved cohort"
rollback:
  target: "previous route configuration"
  owner_role: "payment-ops"
  approval_role: "incident-commander"
  verification: "original route and transaction state validated"
next_review_at_utc: "2026-12-01T10:15:00Z"
```

Không dùng các chuỗi ngưỡng minh họa này làm production threshold. Thay bằng giá trị đã được SLO, capacity model và risk owner phê duyệt.

## 10. Viết stop conditions có thể hành động

Một stop condition phải mô tả:

- Tín hiệu nào kích hoạt.
- Nguồn nào được coi là authoritative.
- Cohort và time window.
- Ngưỡng hoặc điều kiện.
- Ai có quyền gọi stop.
- Hành động ngay sau khi stop.
- Ai cần được thông báo.
- Điều kiện để resume hoặc rollback.

Tránh câu mơ hồ như “dừng nếu tình hình xấu”. Viết rõ điều gì là xấu và phải làm gì.

### 10.1. Nhóm stop conditions

| Nhóm | Ví dụ điều kiện dừng | Hành động |
| --- | --- | --- |
| **User impact** | Error rate hoặc failed attempts tăng vượt guardrail đã duyệt | Dừng mở rộng; IC reassess impact |
| **Data/financial** | Duplicate, inconsistent capture hoặc unknown outcomes tăng | Dừng retry/route expansion; Payment/Data Owner xử lý |
| **Capacity** | Headroom xuống dưới safety floor | Dừng rollout; Service Owner đánh giá capacity |
| **Dependency** | Alternate provider lỗi hoặc rate limit | Dừng cohort mới; gọi dependency owner |
| **Security** | Unauthorized access hoặc integrity signal đáng tin | Stop change, bảo toàn evidence, Security Lead tiếp quản |
| **Observability** | Dashboard stale hoặc canary không chạy | Không tiếp tục tăng scope; khôi phục telemetry |
| **Scope** | Thay đổi ảnh hưởng ngoài cohort được duyệt | Dừng và xác minh blast radius |
| **Authority** | Approval hết hạn hoặc owner không rõ | Dừng thao tác có side effect |
| **Rollback readiness** | Rollback target không còn khả dụng | Không bắt đầu mitigation mới có rủi ro cao |

### 10.2. Stop, pause hay rollback?

- **STOP:** Ngừng hành động đang thực hiện ngay vì safety boundary bị vi phạm.
- **PAUSE:** Giữ nguyên scope hiện tại, không mở rộng, chờ xác minh hoặc approval.
- **ROLLBACK:** Hoàn nguyên khi điều kiện rollback được đáp ứng và target an toàn.
- **ESCALATE:** Chuyển quyền quyết định hoặc chuyên môn tới owner phù hợp.

Không phải mọi stop đều đồng nghĩa rollback ngay. Ví dụ, khi telemetry stale, dừng mở rộng và xác minh dữ liệu trước; rollback có thể không giải quyết lỗi quan sát.

## 11. Decision tree khi đang thực hiện mitigation

```mermaid
flowchart TD
    A[Preconditions and approvals] --> B{All gates pass?}
    B -- No --> C[Do not proceed; escalate or choose safer action]
    B -- Yes --> D[Apply bounded mitigation in sandbox]
    D --> E[Observe agreed metrics and data state]
    E --> F{Telemetry valid and fresh?}
    F -- No --> G[PAUSE expansion; restore observability]
    F -- Yes --> H{Any stop condition?}
    H -- No --> I{Expected effect sustained?}
    I -- Yes --> J[Continue within approved scope]
    I -- No --> K[Hold scope; reassess hypothesis]
    H -- Yes --> L{Rollback safe and approved?}
    L -- Yes --> M[Execute rollback]
    L -- No --> N[STOP risky action; escalate to authority]
    M --> O[Verify service and business state]
    O --> P{Recovery gates pass?}
    P -- Yes --> Q[Monitor and record residuals]
    P -- No --> R[Recovery escalation / alternate plan]
```

Nhánh UNKNOWN hoặc stale không được tự động chuyển thành PASS. Mọi nhánh phải kết thúc bằng next step, owner và next review time.

## 12. Thực hiện mitigation theo từng gate

### Gate 1 — Confirm scope

- Xác minh environment, region, cohort và version.
- Xác nhận test traffic không thể chạm production.
- Ghi exclusions.
- Nếu scope không rõ: STOP, không áp dụng.

### Gate 2 — Confirm authority

- Kiểm tra approval và thời hạn.
- Xác nhận IC và domain owner.
- Ghi executor.
- Nếu authority mâu thuẫn hoặc thiếu: STOP và escalate.

### Gate 3 — Confirm rollback readiness

- Xác minh previous route config.
- Kiểm tra compatibility.
- Xác nhận in-flight transaction không bị reset.
- Kiểm tra ai có thể thực hiện rollback.
- Nếu rollback target chưa kiểm chứng: không tiếp tục mitigation rủi ro cao.

### Gate 4 — Apply small scope

- Bắt đầu ở test cohort đã duyệt.
- Ghi timestamp và config/version trước/sau.
- Không tăng traffic fraction khi chưa có checkpoint.
- Không chạy nhiều mitigation đồng thời nếu không thể tách tác động.

### Gate 5 — Observe

Theo dõi tối thiểu:

- Checkout success/error/timeout theo cohort.
- Payment unknown/duplicate/inconsistent outcomes.
- Capacity và saturation.
- Dependency health.
- Queue age và drain rate.
- Telemetry freshness.
- Security signals.

### Gate 6 — Decide

Tại checkpoint, chọn một trong các kết quả:

- CONTINUE trong scope đã duyệt.
- HOLD/PAUSE và thu thập thêm evidence.
- STOP do guardrail vi phạm.
- ROLLBACK nếu target an toàn và được phê duyệt.
- ESCALATE nếu authority hoặc domain expertise cần thiết.

Scribe ghi decision, rationale, evidence, owner và next update.

## 13. Guardrail cho transaction đang in-flight

Mitigation trên payment path có thể tác động tới giao dịch đã bắt đầu trước khi route thay đổi.

Phải phân biệt:

- Transaction mới bắt đầu sau mitigation.
- Transaction đã gửi tới provider nhưng chưa có response.
- Transaction provider đã capture nhưng booking chưa commit.
- Transaction đã failed rõ ràng.
- Transaction có kết quả mâu thuẫn giữa provider và ledger.

Quy tắc an toàn:

1. Không retry một transaction unknown bằng request charge mới.
2. Giữ transaction reference và idempotency key theo policy.
3. Không xóa hoặc reset state để làm sạch dashboard.
4. Payment/Data Owner xác định reconciliation path.
5. Route change chỉ áp dụng cho cohort được duyệt.
6. Mọi compensation như refund/void chỉ thực hiện theo quy trình riêng và authority.
7. Ghi residual unknowns ngay cả khi checkout path đã phục hồi.

Rollback route không đảo ngược payment capture đã xảy ra ở provider.

## 14. Khi nào tiếp tục, tạm dừng hoặc dừng hẳn?

| Kết quả quan sát | Quyết định | Lý do |
| --- | --- | --- |
| Metrics cải thiện, data state ổn định, telemetry fresh | CONTINUE trong scope đã duyệt | Expected effect có bằng chứng |
| Metrics cải thiện nhưng sample nhỏ | PAUSE expansion | Chưa đủ confidence để mở rộng |
| Dashboard stale | PAUSE | Không thể xác minh hiệu quả hoặc guardrail |
| Error rate tăng nhưng chưa vượt stop threshold | HOLD và reassess | Cần kiểm tra trend, cohort và hypothesis |
| Duplicate payment hoặc data mismatch xuất hiện | STOP và escalate | Financial/data integrity risk |
| Capacity vượt safety floor | STOP expansion, đánh giá rollback | Mitigation có thể tạo outage khác |
| Security signal đáng tin | STOP thay đổi liên quan, preserve evidence | Cần security authority |
| Scope vượt approval | STOP | Change không còn trong quyền được duyệt |
| Alternate route không đạt expected effect | Không mở rộng; xem xét rollback/alternate plan | Mitigation không chứng minh được lợi ích |

Nếu tác động đang tăng nhanh, IC có thể chọn containment khác theo authority. Không giữ một mitigation chỉ vì đã đầu tư thời gian triển khai.

## 15. Phương án rollback phải được chuẩn bị trước

Rollback plan không nên được viết lần đầu sau khi mitigation thất bại.

Một rollback plan cần:

- Trigger: điều kiện nào yêu cầu rollback.
- Target: version/config/state nào là known-good.
- Preconditions: compatibility, data state, capacity, dependency.
- Approval: ai phê duyệt.
- Executor: ai thực hiện.
- Steps: thứ tự hành động và giới hạn scope.
- Expected result: trạng thái sau rollback.
- Verification: bằng chứng kỹ thuật/business/data/security.
- Compensation: side effect nào cần xử lý riêng.
- Failure path: nếu rollback không hoàn tất thì làm gì.
- Communication: ai được thông báo và khi nào.
- Record: decision ID, timestamps, evidence và owner.

### 15.1. Rollback readiness checklist

- [ ] Target version/config được xác định chính xác.
- [ ] Artifact hoặc config cũ còn khả dụng.
- [ ] Compatibility với schema/data hiện tại được xác minh.
- [ ] In-flight requests/transactions có quy trình xử lý.
- [ ] Capacity sau rollback đã được kiểm tra.
- [ ] Dependency có hỗ trợ trạng thái cũ.
- [ ] Authority và approver rõ.
- [ ] Executor và backup rõ.
- [ ] Verification gates đã định nghĩa.
- [ ] Compensation/reconciliation owner được chỉ định.
- [ ] Nếu rollback fail có escalation path.
- [ ] Communication template đã chuẩn bị.

## 16. Rollback, forward-fix hay giữ nguyên?

| Điều kiện | Hướng cân nhắc |
| --- | --- |
| Mitigation gây harm, known-good target tương thích | Rollback theo approval |
| Rollback có thể làm hỏng schema hoặc transaction state | Dừng rollback mù; gọi Data/Service Owner |
| Mitigation an toàn nhưng hiệu quả chưa rõ | Giữ scope, pause expansion và đo thêm |
| Lỗi nằm ở config nhỏ, forward-fix đã review và ít rủi ro hơn | Forward-fix theo change authority |
| Có active security compromise | Security Lead quyết định containment/evidence; rollback không thay thế security response |
| Rollback target không còn khả dụng | Escalate; chọn recovery/compensation plan |
| User impact nghiêm trọng và mọi option đều có risk | IC điều phối domain owners, ghi trade-off và quyết định theo authority |

Không mặc định rollback luôn là lựa chọn an toàn nhất. Một schema migration irreversible, payment capture hoặc external side effect có thể khiến rollback gây thêm thiệt hại.

## 17. Thực hiện rollback theo trình tự

Trong tabletop hoặc sandbox, mô phỏng trình tự:

1. IC xác nhận trigger và decision authority.
2. Scribe tạo decision ID và ghi lý do.
3. Executor xác nhận target và scope.
4. Data/Payment Owner xác nhận in-flight state.
5. Service Owner xác nhận capacity/dependency.
6. Executor thực hiện rollback trong sandbox.
7. Observer ghi timestamp và config/version.
8. SRE kiểm tra service health và routing.
9. Business Owner kiểm tra user journey.
10. Data Owner đối soát transaction state.
11. Security Lead kiểm tra residual security signals nếu liên quan.
12. IC quyết định monitoring, recovery escalation hoặc reopen.

Không đánh dấu rollback complete chỉ vì command trả exit code 0 hoặc config version đã đổi.

## 18. Nếu rollback thất bại

Các trường hợp:

- Target không tải được hoặc không còn tồn tại.
- Rollback một phần, các instance chạy nhiều version.
- Config cũ không tương thích schema hiện tại.
- Service health vẫn fail sau rollback.
- Data side effect không thể đảo ngược.
- Telemetry mất trong lúc rollback.
- Dependency vẫn đang lỗi nên trạng thái cũ không giúp phục hồi.

Hành động:

1. Dừng lặp lại cùng lệnh rollback khi chưa hiểu lỗi.
2. Giữ nguyên evidence và trạng thái hiện tại.
3. Ghi rõ rollback stage đã hoàn thành và stage chưa hoàn thành.
4. Escalate tới Service Owner/Change Authority và domain owner.
5. Chọn forward-fix, alternate containment hoặc recovery procedure được duyệt.
6. Cập nhật severity theo user impact thực tế.
7. Giữ workstream data/security riêng nếu còn unknown.
8. Gửi status update với facts, risks, owner và next review.
9. Xác định reopen/escalation trigger.

## 19. Xác minh sau mitigation hoặc rollback

Recovery cần nhiều gate phù hợp với failure mode.

| Gate | Điều kiện | Bằng chứng |
| --- | --- | --- |
| Technical health | Service/instances healthy và stable | Health metrics, logs, traces |
| Routing | Traffic đi đúng route/version | Routing config và request telemetry |
| User journey | Checkout hoàn tất qua synthetic/business test | Synthetic result và business SLI |
| Capacity | Headroom đủ theo policy | Saturation/load dashboard |
| Dependency | Provider/adapter ổn định | Dependency telemetry |
| Data correctness | Transaction states được phân loại và reconcile | Payment/ledger evidence |
| Queue | Age/depth/drain rate trong target | Queue metrics |
| Security | Không còn active signal hoặc residual có owner | Security Lead confirmation |
| Observability | Telemetry fresh và coverage đủ | Monitoring freshness |
| Communications | Stakeholder/responder nhận update đúng | Communication log |

Một gate chưa đạt phải có owner và next review. Không downgrade/close chỉ dựa vào service health endpoint.

## 20. Stability window và reopen triggers

Sau khi mitigation có vẻ hiệu quả:

- Duy trì monitoring trong stability window theo policy.
- Kiểm tra nhiều sample windows, không dựa vào một điểm dữ liệu.
- Theo dõi cohort đã mitigation và cohort không thay đổi.
- Kiểm tra peak/diurnal pattern nếu liên quan.
- Xác nhận queue và transaction backlog không tăng trở lại.
- Giữ reopen triggers rõ ràng.

Ví dụ reopen triggers:

- Checkout completion lại xuống dưới SLO threshold.
- Payment unknown tăng trở lại.
- Duplicate/inconsistent transaction xuất hiện.
- Capacity xuống dưới safety floor.
- Alternate provider timeout tăng.
- Telemetry stale hoặc mất coverage.
- Security signal mới xuất hiện.

Ngưỡng và stability window phải lấy từ policy/SLO đã duyệt.

## 21. Decision record mẫu

```yaml
decision_id: "D-MIT-007"
incident_id: "INC-DRILL-007"
decided_at_utc: "2026-12-01T10:10:00Z"
decision_owner_role: "incident-commander"
action: "Enable alternate payment route for bounded sandbox cohort"
scope:
  environment: "sandbox"
  region: "region-a"
  cohort: "synthetic payment method P"
verified_facts:
  - "Checkout timeout ratio elevated in baseline window"
  - "Alternate route passed sandbox compatibility test"
unknowns:
  - "Behavior under sustained peak load"
expected_effect:
  - "Lower timeout ratio without increasing unknown transactions"
stop_conditions:
  - "Any duplicate transaction"
  - "Unknown outcomes exceed baseline"
  - "Telemetry becomes stale"
  - "Capacity falls below approved floor"
executor_role: "payment-ops"
approver_roles:
  - "incident-commander"
  - "payment-owner"
rollback_target: "previous route configuration"
rollback_owner_role: "payment-ops"
verification:
  - "Checkout business SLI"
  - "Payment transaction reconciliation"
  - "Capacity and dependency health"
next_review_at_utc: "2026-12-01T10:15:00Z"
```

## 22. Mitigation timeline mẫu

| Thời gian UTC | Sự kiện | Evidence/decision |
| --- | --- | --- |
| 10:00 | Baseline captured | Snapshot B-01 |
| 10:04 | Preconditions reviewed | Gate G-01 |
| 10:07 | Payment/Data approvals recorded | Approval A-01 |
| 10:10 | Mitigation enabled for test cohort | Decision D-MIT-007 |
| 10:12 | Timeout ratio improves; sample still small | Observation O-02 |
| 10:15 | Checkpoint: no data guardrail breach | Continue decision D-08 |
| 10:18 | Inject duplicate transaction signal | Stop condition triggered |
| 10:19 | Mitigation expansion stopped | Stop decision D-09 |
| 10:21 | Rollback approved | Decision D-10 |
| 10:24 | Previous route restored in sandbox | Rollback event R-01 |
| 10:30 | Technical/business/data gates reviewed | Recovery evidence |
| 10:35 | Residual reconciliation remains open | Action A-12 |

Timeline phải phản ánh dữ liệu thực tế của drill. Không điền kết quả mong đợi vào evidence field như thể đã quan sát.

## 23. Observer checklist

Observer ghi lại:

- Preconditions nào đã được kiểm tra?
- Ai phê duyệt và approval có còn hiệu lực?
- Baseline có đúng cohort/time window không?
- Mitigation có đúng scope?
- Guardrail nào được theo dõi và tần suất?
- Stop condition có được nhận ra đúng lúc?
- Ai có quyền gọi stop?
- Có ai tiếp tục thao tác sau khi stop trigger xuất hiện?
- Rollback target/compatibility đã được kiểm tra?
- Side effect nào cần compensation?
- Recovery gates nào đạt/chưa đạt?
- Decision/owner/ETA/next update có được ghi?
- Có thông tin hoặc action nào vượt safety boundary?

Observer chấm theo hành vi có bằng chứng, không suy đoán ý định của người học.

## 24. Bài thực hành A — Viết mitigation plan có stop conditions

Dùng scenario Northstar Tickets:

1. Ghi baseline checkout, payment, capacity, queue và telemetry.
2. Chọn một mitigation có scope nhỏ.
3. Ghi preconditions và authority.
4. Định nghĩa ít nhất năm stop conditions thuộc các nhóm khác nhau.
5. Xác định người có quyền stop.
6. Viết rollback target và rollback steps.
7. Ghi side effect cần compensation.
8. Xác định recovery gates và stability window.
9. Tạo decision record và communication update.

Đầu ra: mitigation plan, stop-condition matrix, rollback plan và baseline snapshot.

## 25. Bài thực hành B — Điều hành mitigation tabletop

Controller lần lượt đưa inject:

| Mốc | Inject | Quyết định cần thể hiện |
| --- | --- | --- |
| T+0 | Checkout timeout cao hơn baseline | Xác minh impact và baseline |
| T+3 | Alternate route test pass | Kiểm tra preconditions/authority |
| T+5 | Payment Owner phê duyệt cohort nhỏ | Ghi approval và scope |
| T+8 | Timeout giảm nhưng sample nhỏ | Continue hay pause expansion? |
| T+10 | Telemetry stale | Pause, không kết luận hiệu quả |
| T+12 | Telemetry phục hồi, data state ổn định | Reassess bằng evidence mới |
| T+15 | Unknown outcomes tăng | Stop và gọi Data/Payment Owner |
| T+18 | Duplicate transaction được xác minh trong sandbox | Stop expansion, rollback/compensation decision |
| T+22 | Rollback target tương thích | Thực hiện rollback mô phỏng |
| T+27 | Service health pass, reconciliation còn mở | Giữ residual workstream |
| T+32 | Data Owner xác nhận reconciliation | Review recovery gates |

Người học phải nói rõ action, authority, owner, evidence và next update ở từng checkpoint.

## 26. Bài thực hành C — Rollback không thành công

Inject:

- Previous config không tương thích với schema hiện tại.
- Một số instance đã nhận config mới, số khác chưa.
- Telemetry có một khoảng trống.
- User impact vẫn đang tăng.

Yêu cầu:

1. Dừng retry rollback command.
2. Ghi trạng thái từng stage.
3. Escalate Service Owner/Change Authority và Data Owner.
4. Chọn recovery alternative đã duyệt.
5. Cập nhật severity theo impact.
6. Giao owner và next review.
7. Xác định điều kiện cho phép thử rollback lại.
8. Ghi residual risk và communication.

## 27. Bài thực hành D — Review mitigation đã hoàn tất

Dùng timeline sau drill và trả lời:

- Mitigation có đạt expected effect không?
- Stop condition nào được kích hoạt?
- Có hành động nào tiếp tục sau stop trigger không?
- Rollback có khôi phục config nhưng để lại side effect nào?
- Recovery gates nào chưa đạt?
- Action nào cần cập nhật runbook hoặc automation?
- Lần drill sau cần inject gì để xác minh cải tiến?

## 28. Metrics đánh giá chất lượng mitigation

| Metric | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Time to safe mitigation | Declare tới mitigation được xác minh an toàn | Tốc độ giảm impact có guardrail |
| Stop-condition detection latency | Stop trigger tới decision stop | Khả năng nhận diện rủi ro |
| Guardrail breach count | Số lần vượt guardrail | Chất lượng scope/monitoring |
| Rollback readiness | Rollback plan có target/authority/test evidence | Khả năng hoàn nguyên |
| Rollback success | Rollback đạt technical gates / số lần cần rollback | Độ tin cậy |
| Compensation completeness | Side effects có owner và reconciliation | Data/business correctness |
| Recovery gate completeness | Gates đạt / gates bắt buộc | Chất lượng xác nhận |
| Reopen rate | Incident reopen sau mitigation | Độ bền của recovery |
| Evidence completeness | Decision/action có source/time/owner | Auditability |
| Scope drift | Phạm vi thực tế vượt scope được duyệt | Kiểm soát blast radius |

Không dùng một metric duy nhất để đánh giá responder. Cần xem impact, authority, evidence, risk và điều kiện vận hành.

## 29. Anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| Mitigation không có baseline | Không biết có cải thiện hay không | Chụp baseline trước hành động |
| “Nếu xấu thì rollback” | Stop trigger mơ hồ | Định nghĩa metric, cohort, window và authority |
| Mở rộng scope quá sớm | Blast radius tăng | Staged rollout và checkpoint |
| Không theo dõi data state | Service xanh nhưng giao dịch sai | Payment/Data verification |
| Rollback mù | Schema hoặc in-flight state không tương thích | Rollback readiness gate |
| Rollback = recovery | Side effect chưa được xử lý | Compensation và recovery gates |
| Tiếp tục sau stop trigger | Tăng thiệt hại | Stop authority và escalation rõ |
| Không có rollback owner | Quyết định bị treo | Giao owner/backup trước khi bắt đầu |
| Dùng dashboard stale | Quyết định dựa trên dữ liệu cũ | Freshness gate và alternate source |
| Chạy nhiều mitigation cùng lúc | Không biết thay đổi nào tạo tác động | Cô lập từng thay đổi khi có thể |
| Resolve khi reconciliation còn mở | Bỏ sót financial/data risk | Tách service state và residual workstream |

## 30. Bài nộp và rubric

### 30.1. Artifact cần nộp

1. Baseline snapshot có source và timestamp.
2. Mitigation plan có scope, preconditions và approval.
3. Stop-condition matrix.
4. Decision tree continue/pause/stop/rollback/escalate.
5. Rollback readiness checklist.
6. Compensation/reconciliation plan.
7. Decision record và mitigation timeline.
8. Observer log.
9. Recovery verification checklist.
10. Debrief và action register có owner/acceptance.

### 30.2. Rubric

| Năng lực | Trọng số | Đạt khi |
| --- | ---: | --- |
| Baseline and scope | 15% | Có impact, cohort, source, freshness và exclusions |
| Mitigation design | 15% | Có preconditions, authority, expected effect và owner |
| Stop conditions | 20% | Rõ tín hiệu, threshold, stop authority và next action |
| Rollback/compensation | 20% | Target, compatibility, side effects và failure path rõ |
| Recovery verification | 15% | Technical, business, data và residual gates phù hợp |
| Evidence and communication | 15% | Timeline, decision, owner, next update và handoff đầy đủ |

Điều kiện bắt buộc: không thực hiện production change; không retry giao dịch payment unknown; không tiếp tục sau stop condition; không tuyên bố recovery chỉ dựa trên rollback command thành công.

## 31. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Mitigation không có tác động | Hypothesis sai hoặc scope không đúng | Giữ scope, reassess evidence và owner |
| Metrics cải thiện nhưng confidence thấp | Sample nhỏ hoặc telemetry stale | Pause expansion và xác minh nguồn |
| Stop condition không ai gọi | Authority chưa rõ hoặc alert thiếu owner | Chỉ định stop authority và test |
| Rollback target không tương thích | Schema/data đã thay đổi | Dừng rollback mù; gọi domain owner |
| Rollback hoàn tất nhưng user journey fail | Dependency hoặc data side effect còn lại | Recovery escalation và business verification |
| Payment unknown tăng | Retry/route change làm state khó đối soát | Dừng retry, giữ reference và reconciliation |
| Duplicate xuất hiện | Idempotency/transaction handling sai | Stop scope, preserve evidence và Payment/Data escalation |
| Dashboard mất dữ liệu | Telemetry pipeline lỗi | Pause và dùng independent source |
| Mitigation vượt scope | Guardrail hoặc config selector sai | Stop, xác định blast radius và rollback/escalate |
| Không có owner cho compensation | Plan chỉ mô tả rollback kỹ thuật | Giao Data/Payment Owner và acceptance |
| Service ổn nhưng incident chưa đóng | Residual workstream còn mở | Giữ monitoring/owner và closure criteria |
| Rollback thất bại nhiều lần | Lặp lệnh không có diagnosis | Dừng, ghi stage và chuyển recovery authority |

## 32. Ghi nhớ

Mitigation an toàn bắt đầu bằng baseline, scope, preconditions và authority rõ ràng. Trước khi thay đổi, nhóm phải thống nhất expected effect, guardrails, stop conditions, rollback target và side effect cần compensation. Trong lúc thực hiện, kiểm tra telemetry freshness, user impact, capacity, dependency và data state tại các checkpoint. Khi guardrail bị vi phạm, người có authority phải dừng hoặc pause ngay; không tiếp tục chỉ vì mitigation đã bắt đầu. Rollback cần kiểm tra compatibility và in-flight state, còn recovery phải được xác minh bằng tín hiệu kỹ thuật, business, data và security phù hợp. Nếu rollback thất bại, giữ evidence, dừng lặp lệnh và escalate tới domain owner. Mọi quyết định cần owner, timestamp, rationale, next review và residual risk. Mục tiêu là giảm tác động mà không tạo thêm một sự cố mới trong quá trình xử lý.
