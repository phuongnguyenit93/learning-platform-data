# Tăng khả năng rollback, cô lập và suy giảm chức năng an toàn

Khi một thay đổi production gây lỗi, đội ứng cứu cần có cách giảm tác động nhanh mà không làm tình hình tệ hơn. Rollback có thể đưa binary về phiên bản cũ nhưng không hoàn tác được database migration; cô lập một dependency có thể bảo vệ phần còn lại của hệ thống nhưng làm một số hành trình ngừng hoạt động; graceful degradation có thể giữ các chức năng quan trọng nhưng phải bảo đảm dữ liệu không bị ghi sai hoặc mất. Những khả năng này cần được thiết kế, kiểm thử và vận hành trước incident, thay vì quyết định lần đầu trong lúc dịch vụ đang gián đoạn.

Bài thuộc chương **Cải tiến phòng ngừa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn tăng khả năng rollback, cô lập lỗi và suy giảm chức năng an toàn để giảm blast radius, giữ các hành trình quan trọng và rút ngắn thời gian phục hồi. Nội dung gồm rollback readiness và decision criteria; canary/blue-green/feature flags; tương thích schema và dữ liệu; isolation, circuit breaker, bulkhead và traffic shifting; graceful degradation/load shedding; guardrails và approval; runbook, test, game day và chỉ số đánh giá.

> **Nguyên tắc:** Rollback, isolation và degradation là các chiến lược giảm tác động khác nhau. Chọn chiến lược theo failure mode, tính đảo ngược, trạng thái dữ liệu, dependency và mức độ ưu tiên của người dùng. Mỗi thao tác cần phạm vi, owner, preconditions, stop conditions, validation và phương án tiếp theo. Không rollback mù quáng khi thay đổi đã tạo side effect không thể đảo ngược.

Các ngưỡng, lệnh, cấu hình và mức ưu tiên trong bài là ví dụ huấn luyện. Chúng không thay thế architecture decision, change policy, SLO, data recovery policy hoặc runbook production của tổ chức. Mọi thay đổi production cần quyền, review và approval theo policy tương ứng.

## 1. Mục tiêu: giảm blast radius và giữ chức năng thiết yếu

Một hệ thống có khả năng phục hồi tốt không chỉ có cách khởi động lại service. Nó cần trả lời được:

- Có thể ngừng hoặc đảo một thay đổi gần đây trong bao lâu?
- Nếu rollback không an toàn, có thể tắt riêng feature hoặc chuyển traffic không?
- Có thể cô lập dependency lỗi để tránh lan truyền timeout/retry không?
- Khi quá tải, chức năng nào được giữ và chức năng nào có thể tạm dừng?
- Làm sao bảo đảm degradation không gây mất, trùng hoặc sai dữ liệu?
- Ai được phép thực hiện, xác nhận và dừng thao tác?
- Sau khi áp dụng mitigation, cần kiểm tra gì trước khi mở lại?

Mục tiêu không phải giữ mọi chức năng hoạt động bằng mọi giá. Mục tiêu là bảo vệ tính toàn vẹn dữ liệu, an toàn, bảo mật và các hành trình quan trọng, đồng thời giới hạn tác động có chủ đích.

## 2. Phân biệt rollback, isolation và graceful degradation

| Chiến lược | Mục tiêu | Ví dụ |
|---|---|---|
| **Rollback** | Trở về phiên bản/cấu hình/trạng thái trước đó khi việc đảo ngược an toàn | Rollback application release |
| **Isolation** | Ngăn lỗi hoặc tải bất thường lan sang thành phần khác | Circuit breaker, tenant quarantine |
| **Graceful degradation** | Duy trì phần giá trị thiết yếu khi một số chức năng/dependency không sẵn sàng | Tắt recommendations, giữ checkout core |
| **Failover** | Chuyển workload sang instance/region/provider khác | Chuyển traffic sang region dự phòng |
| **Load shedding** | Chủ động từ chối công việc ít ưu tiên để bảo vệ phần quan trọng | Drop analytics events khi queue quá tải |

Có thể kết hợp nhiều chiến lược. Ví dụ: cô lập payment provider đang timeout, giữ order lookup ở chế độ read-only, load shed tác vụ analytics và rollback adapter release nếu điều kiện an toàn được đáp ứng.

## 3. Thiết kế rollback trước khi deploy

### 3.1. Rollback plan là một phần của change plan

Mỗi thay đổi có khả năng ảnh hưởng production cần mô tả:

- Thành phần/version/config sẽ thay đổi;
- Tác động dự kiến và blast radius;
- Điều kiện bắt đầu rollback;
- Người có quyền quyết định và thực thi;
- Các preconditions và dependency;
- Các bước rollback theo thứ tự;
- Dữ liệu hoặc side effect không tự đảo ngược;
- Validation sau rollback;
- Stop conditions và escalation;
- Phương án nếu rollback thất bại;
- Thời gian dự kiến và tiêu chí thành công.

Không chấp nhận câu “có thể revert commit” làm rollback plan đầy đủ nếu thay đổi còn liên quan database, queue, external API, cache hoặc stateful workload.

### 3.2. Xác định loại thay đổi

| Loại change | Câu hỏi rollback |
|---|---|
| Application binary | Phiên bản cũ còn tương thích API/schema không? |
| Configuration | Có snapshot/version trước đó và cách restore không? |
| Feature flag | Tắt flag có an toàn với state đã tạo không? |
| Database schema | Migration có reversible không; code cũ có đọc được schema mới không? |
| Data transformation | Có snapshot, journal hoặc compensating action không? |
| Infrastructure | Có thể restore resource/network/identity state không? |
| Routing/traffic | Có capacity và health ở target pool/region không? |
| External provider | Request đã gửi có thể bị lặp hoặc side effect không? |

### 3.3. Rollback readiness

Một rollback chỉ sẵn sàng khi artifact cũ còn dùng được, config cũ được lưu, schema tương thích, access và approval rõ, quy trình đã được thử và có telemetry để xác nhận kết quả. Nếu thiếu điều kiện, ghi rõ đây là limitation và chuẩn bị mitigation khác.

## 4. Khi nào rollback là lựa chọn an toàn?

Rollback thường phù hợp khi:

- Có liên hệ hợp lý giữa change và symptom;
- Phiên bản/config trước còn khả dụng và tương thích;
- Rollback không làm mất state hoặc dữ liệu mới;
- Traffic có thể quay lại mà không tạo split-brain;
- Dependency downstream/upstream chấp nhận phiên bản cũ;
- Có cách xác minh sau thao tác;
- Người có thẩm quyền đã chấp thuận theo change/incident policy.

Rollback không nên được chọn chỉ vì incident xảy ra ngay sau deployment. Temporal correlation là manh mối, chưa phải bằng chứng causality.

### 4.1. Khi không nên rollback ngay

- Migration đã phá tính tương thích với binary cũ;
- Giao dịch đã tạo side effect ở payment/provider;
- Có data transformation không có reverse mapping;
- Phiên bản cũ có lỗ hổng bảo mật hoặc lỗi nghiêm trọng khác;
- Target pool không đủ capacity;
- Một phần traffic đã chạy state mới và không thể đồng bộ ngược;
- Root cause nằm ở dependency/config khác;
- Rollback làm tăng blast radius hoặc phá dữ liệu.

Trong các trường hợp này, cân nhắc feature flag, traffic isolation, forward fix, compensating transaction, read-only mode hoặc controlled degradation.

## 5. Canary và progressive delivery

### 5.1. Canary giảm blast radius

Triển khai phiên bản mới cho một phần nhỏ traffic hoặc một nhóm instance/tenant trước. So sánh canary với baseline về error rate, latency, saturation, business outcome, data integrity và security signals.

Canary cần cohort/traffic scope xác định; baseline và comparison window; guardrail metrics; tự động pause khi threshold vi phạm; owner có thể stop rollout; quy trình promote/rollback; kiểm tra data side effects.

### 5.2. Không chỉ dựa vào CPU hoặc HTTP 200

Một canary có thể trả HTTP 200 nhưng tạo duplicate payment, sai giá, mất event hoặc tăng business rejection. Guardrail cần phản ánh user journey và domain invariants, không chỉ health endpoint.

### 5.3. Progressive rollout

Mở rộng theo các bước nhỏ, có thời gian quan sát giữa các bước. Nếu metric thiếu hoặc telemetry stale, không tự động promote. Tỷ lệ canary và thời gian quan sát phải phù hợp risk, volume và khả năng phát hiện lỗi.

## 6. Blue-green và traffic shifting

Blue-green giữ hai môi trường/nhóm version để chuyển traffic giữa chúng. Trước khi switch hoặc switch back, xác nhận:

- Green/blue đã nhận đúng artifact/config;
- Database/schema tương thích với cả hai phiên bản;
- Session/cache/queue state có thể được chia sẻ an toàn;
- Background workers không xử lý cùng message gây duplicate;
- Connection draining và in-flight requests được xử lý;
- Target capacity đáp ứng traffic;
- Health check và business validation đạt;
- Routing/DNS/load balancer có rollback procedure.

Traffic switch không tự động đảo ngược side effect đã xảy ra trong thời gian phiên bản mới hoạt động. Cần kiểm tra data state và external transactions riêng.

## 7. Feature flags và kill switches

### 7.1. Feature flag giúp tắt chức năng có phạm vi

Feature flag có thể tắt một feature gây lỗi mà không cần rollback toàn bộ application. Thiết kế tốt cần owner và purpose; default state an toàn; scope theo service/region/tenant/cohort; permission và audit; expiry/review date; metrics để đánh giá hiệu quả; behavior khi flag service unavailable; cách gỡ flag sau permanent fix.

### 7.2. Kill switch phải an toàn

Kill switch cần xác định chức năng bị tắt, hành vi thay thế, tác động tới dữ liệu, người dùng và downstream. Một kill switch không rõ side effect có thể biến incident latency thành incident data integrity.

### 7.3. Flag debt

Temporary flag cần được theo dõi như mitigation: owner, ticket, expiry và removal plan. Không để flag tồn tại vô thời hạn hoặc có nhiều flag chồng lấn mà không biết tổ hợp nào đang chạy.

## 8. Database migration và tương thích dữ liệu

Đây là vùng khiến rollback application trở nên nguy hiểm nhất.

### 8.1. Expand-and-contract

Một cách giảm rủi ro là chia migration thành các giai đoạn:

1. **Expand:** thêm schema/field mới theo cách code cũ vẫn hoạt động;
2. **Dual compatibility:** code mới đọc/ghi tương thích trong giai đoạn chuyển đổi;
3. **Backfill:** chuyển dữ liệu có kiểm soát, có progress và reconciliation;
4. **Switch:** chuyển read/write path sau khi validation đạt;
5. **Contract:** chỉ xóa field/schema cũ khi không còn consumer cũ và rollback window đã qua.

Không gộp destructive schema change vào cùng một lần deploy với application change nếu cần giữ khả năng rollback.

### 8.2. Backward và forward compatibility

| Application | Schema | Câu hỏi |
|---|---|---|
| Old app | Old schema | Baseline hoạt động? |
| New app | Expanded schema | Đường nâng cấp hoạt động? |
| Old app | Expanded schema | Rollback app có đọc được không? |
| New app | Old schema | Deploy trước migration có an toàn không? |
| Old app | Contracted schema | Có bị phá khi rollback muộn không? |

Contract migration chỉ thực hiện khi tất cả consumer đã chuyển và policy cho phép. Nếu không thể giữ backward compatibility, rollback plan phải dùng restore/forward fix/compensation khác.

### 8.3. Data rollback và compensation

Database transaction có thể rollback trước commit; nhưng workflow phân tán và external side effects thường không thể undo đơn giản. Dùng journal, snapshot, idempotency key, reconciliation và compensating transaction. Compensation là một hành động nghiệp vụ mới để sửa hậu quả, không phải xóa lịch sử như chưa từng xảy ra.

## 9. Cô lập lỗi để ngăn lan truyền

### 9.1. Isolation boundaries

Cô lập có thể áp dụng ở nhiều lớp: request/operation; thread/worker pool; queue/consumer group; service/dependency; tenant/customer; region/zone; network/security boundary; data partition.

Chọn boundary nhỏ nhất đủ để ngăn lan truyền nhưng vẫn giữ chức năng không liên quan.

### 9.2. Bulkheads

Bulkhead chia pool/queue/resource theo dependency hoặc workload class. Nếu một dependency tiêu thụ hết connection/worker, các dependency khác vẫn còn capacity. Cần đặt giới hạn và monitor riêng cho từng pool; chia pool không có tác dụng nếu mọi pool vẫn dùng chung một bottleneck.

### 9.3. Circuit breakers

Circuit breaker ngừng gọi dependency khi failure/latency vượt điều kiện, sau đó thử lại có kiểm soát ở trạng thái half-open.

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failure threshold reached
    Open --> HalfOpen: Cooldown elapsed
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
```

Cần tránh retry storm khi breaker mở. Đặt timeout, concurrency limit, cooldown, probe volume và fallback behavior theo dependency. Circuit breaker không thay thế retry policy hoặc idempotency.

### 9.4. Timeout và cancellation

Mỗi downstream call cần timeout phù hợp với request budget. Truyền cancellation để công việc không còn giá trị không tiếp tục chiếm resource. Timeout quá dài giữ worker/connection; timeout quá ngắn tạo false failure và retry. Chọn dựa trên latency distribution, SLO và dependency contract.

## 10. Tenant, region và dependency isolation

### 10.1. Tenant quarantine

Nếu một tenant hoặc workload gây quá tải, có thể giới hạn riêng tenant đó thay vì ảnh hưởng toàn bộ service. Cần bảo đảm isolation không vi phạm fairness, contract hoặc security boundary; ghi lý do, scope, owner, duration và cách phục hồi.

### 10.2. Regional isolation

Khi một region có lỗi, có thể drain traffic hoặc cô lập region. Trước failover cần đánh giá data replication lag, write ownership, split-brain, capacity vùng nhận, routing convergence và external dependency. Không chuyển write traffic đồng thời sang hai region nếu consistency model không cho phép.

### 10.3. Dependency isolation

Khi provider hoặc downstream chậm/lỗi, giảm concurrency và retry; mở circuit breaker; queue/buffer nếu semantics cho phép; chuyển sang fallback đã được kiểm chứng; tắt feature không thiết yếu; cô lập worker pool; giữ request critical và từ chối request ít ưu tiên.

Không queue vô hạn; backlog cần age limit, capacity, expiry và replay policy.

## 11. Graceful degradation: giữ phần giá trị cốt lõi

### 11.1. Phân hạng chức năng

Phân loại chức năng theo giá trị và yêu cầu an toàn:

| Nhóm | Ví dụ | Hành vi khi degraded |
|---|---|---|
| **Critical core** | Đăng nhập, xác nhận đơn, ghi payment an toàn | Giữ nếu có thể bảo đảm correctness |
| **Important** | Xem trạng thái đơn, tìm kiếm chính | Có thể giới hạn hoặc dùng dữ liệu stale có nhãn |
| **Optional** | Recommendations, personalization | Có thể tắt tạm |
| **Background** | Analytics, enrichment, non-urgent notifications | Có thể delay/queue/drop theo policy |
| **Unsafe under uncertainty** | Payment retry khi outcome chưa rõ | Dừng tự động retry, chuyển reconciliation |

Không dùng một bảng ưu tiên chung cho mọi sản phẩm. Business, security và data owners phải xác định chức năng nào có thể degrade và điều kiện nào không được phép.

### 11.2. Fallback behavior

Các kiểu fallback: read-only mode; cached/stale response có timestamp và giới hạn; feature disabled; queue for later processing; static/default response; alternate provider/region; manual workflow có kiểm soát; explicit fail-fast với thông báo an toàn.

Fallback phải nói rõ freshness, completeness và side effects. Không trả dữ liệu stale như thể là dữ liệu mới nhất.

### 11.3. Data integrity trước availability

Nếu không thể xác định payment/order state, từ chối ghi hoặc yêu cầu reconciliation có thể an toàn hơn việc tiếp tục xử lý và tạo duplicate. Đặt invariant nghiệp vụ làm guardrail cho degradation.

## 12. Load shedding và admission control

### 12.1. Chủ động từ chối tải ít ưu tiên

Khi hệ thống gần quá tải, admission control có thể từ chối sớm một số workload để bảo vệ critical path. Cần xác định priority class; tenant/service quotas; queue depth/age; concurrency budget; retry-after/backoff behavior; fairness và starvation prevention; metrics và owner.

### 12.2. Shed ở đúng lớp

Có thể shed requests trước khi tiêu thụ database connection, dừng noncritical background job hoặc giảm batch size. Shed quá muộn vẫn tiêu tốn tài nguyên; shed quá rộng có thể làm mất chức năng thiết yếu.

### 12.3. Không khuếch đại tải

Client retry khi bị 429/503 có thể tạo thêm tải. Trả retry guidance phù hợp, dùng exponential backoff/jitter và idempotency key cho thao tác ghi. Tránh retry đồng bộ toàn hệ thống sau khi dependency phục hồi.

## 13. Dependency failure modes và degradation matrix

Mỗi dependency quan trọng nên có ma trận:

| Failure mode | Tác động | Degradation/fallback | Không được làm |
|---|---|---|---|
| Timeout | Worker/connection bị giữ | Deadline, cancellation, breaker | Retry vô hạn |
| 5xx | Request thất bại | Bounded retry nếu idempotent | Retry side effect không kiểm soát |
| 429/rate limit | Quá quota | Backoff, reduce concurrency | Tăng concurrency |
| Stale data | Kết quả cũ | Hiển thị freshness hoặc read-only | Ghi stale state như current |
| Unavailable | Dependency mất | Feature fallback/queue/manual | Giả vờ thành công |
| Partial response | Kết quả không đầy đủ | Validate completeness | Commit dữ liệu nửa vời |
| Data inconsistency | Sai lệch trạng thái | Stop writes/reconcile | Tự overwrite bản gốc |
| Security signal | Exposure/unauthorized access | Restrict/isolate, preserve evidence | Bypass control để giữ availability |

### 13.1. Fallback phải được kiểm thử như đường chính

Fallback không có test thường hỏng đúng lúc cần nhất: cache hết hạn, queue đầy, alternate provider khác schema, read-only mode vẫn cho write qua một endpoint khác. Test cả chuyển vào và chuyển ra khỏi degraded mode.

## 14. Decision matrix: chọn rollback, isolation hay degradation

| Điều kiện | Hướng ưu tiên để đánh giá |
|---|---|
| Change mới có lỗi, rollback tương thích và reversible | Rollback/canary rollback |
| Chỉ một feature gây lỗi, state còn an toàn | Tắt feature flag có scope |
| Một dependency gây timeout lan rộng | Circuit breaker/bulkhead/isolation |
| Quá tải, có workload ưu tiên thấp | Admission control/load shedding |
| Dependency unavailable nhưng dữ liệu có thể queue an toàn | Bounded queue/deferred processing |
| Outcome giao dịch không rõ | Stop retry/write, reconciliation |
| Region lỗi và failover có consistency/capacity | Controlled traffic shift/failover |
| Schema/data change không reversible | Forward fix/compensation/restore plan |
| Security/data exposure | Restrict/isolate theo security response policy |

Decision matrix chỉ giúp chọn hướng đánh giá; IC/technical owner vẫn cần xem evidence, risk, authority và side effects trước khi thực hiện.

## 15. Guardrails cho thao tác khẩn cấp

Mọi rollback/isolation/degradation production nên có incident/change reference; actor và approver theo policy; target/scope chính xác; preconditions và health checks; expected outcome; stop conditions; monitoring và validation; rollback/compensation path; audit event; communication/handoff owner.

### 15.1. Dual control cho thao tác rủi ro cao

Các hành động như chuyển write traffic giữa region, restore database, sửa ledger, xóa queue, disable security control hoặc thay đổi tenant access có thể cần hai người xác nhận hoặc approver chuyên trách. Tuân thủ change/security policy hiện hành.

### 15.2. Kill switch không phải quyền bỏ qua governance

Kill switch cần role, audit, scope, rate limit và expiry. Nếu cần thao tác khẩn cấp theo break-glass, ghi lý do và review sau hành động.

## 16. Runbook rollback an toàn

Một runbook có thể theo trình tự:

1. Xác nhận incident, service, environment, region và change/version liên quan.
2. Xác minh symptom và bằng chứng change có liên quan.
3. Kiểm tra schema/data compatibility và external side effects.
4. Xác nhận target version/config còn sẵn và healthy.
5. Xác định traffic/worker/session đang chạy state nào.
6. Nhận approval và thông báo responder/owner liên quan.
7. Thực hiện rollback theo từng bước nhỏ.
8. Kiểm tra health, critical journeys, data integrity và dependency.
9. Theo dõi stability window theo policy.
10. Nếu kết quả xấu, dừng, rollback thao tác rollback hoặc chuyển sang fallback đã duyệt.
11. Ghi timeline, actor, artifact, result và residual risks.

Không chạy lệnh destructive từ runbook nếu environment, target hoặc precondition chưa xác minh.

## 17. Runbook cô lập và degradation

### 17.1. Isolation checklist

- Xác định failure domain và blast radius;
- Chọn boundary nhỏ nhất phù hợp;
- Kiểm tra dependency/traffic đang phụ thuộc;
- Xác định request/job nào được giữ hoặc từ chối;
- Đặt timeout, concurrency, queue và expiry;
- Đảm bảo critical path không dùng chung bottleneck;
- Kiểm tra fallback và data semantics;
- Ghi owner, approval, rollback và alert;
- Theo dõi side effects và điều kiện mở lại.

### 17.2. Degraded mode checklist

- Chức năng nào tắt/giới hạn?
- Chức năng nào vẫn hoạt động và được kiểm tra?
- Dữ liệu có stale/incomplete không?
- Có write path nào phải khóa?
- Người dùng/support được hướng dẫn thế nào?
- Queue/backlog sẽ được xử lý ra sao?
- Ai quyết định khôi phục full mode?
- Tiêu chí exit và monitoring window là gì?

## 18. Ví dụ cấu hình degradation policy

YAML minh họa:

```yaml
service: checkout-api
policy_version: degraded-mode-v1

priority_classes:
  - name: payment_integrity
    priority: critical
    behavior: preserve_with_strict_validation
  - name: order_status_read
    priority: important
    behavior: read_only_if_dependency_unavailable
  - name: recommendations
    priority: optional
    behavior: disable_feature
  - name: analytics_events
    priority: background
    behavior: bounded_queue_then_shed

dependency_controls:
  payment_provider:
    timeout_policy: bounded
    circuit_breaker: enabled
    retry: idempotent_only
    fallback: reconciliation_required
  recommendation_service:
    circuit_breaker: enabled
    fallback: disabled

guardrails:
  queue_max_age: policy-defined
  queue_max_size: policy-defined
  stale_data_must_be_labeled: true
  payment_unknown_outcome_blocks_retry: true
  every_temporary_control_requires_owner: true
  require_expiry_or_review: true
```

Cấu hình thực cần schema validation, safe defaults, owner, versioning, environment scope, approval và test. Giá trị policy-defined trong ví dụ phải được thay bằng ngưỡng đã phê duyệt trước khi áp dụng.

## 19. Ví dụ rollback decision record

YAML minh họa:

```yaml
incident_id: INC-EXAMPLE-042
change_ref: deploy-checkout-2026-12-01
decision:
  action: rollback_application
  state: approved
  decided_at: "2026-12-01T10:32:00Z"
  decision_owner: incident-commander
  technical_validator: service-lead
  rationale:
    - "Error increase began during canary rollout"
    - "Previous application version remains schema-compatible"
  preconditions:
    - "Database migration is additive"
    - "Old workers drained"
    - "Target artifact verified"
  scope:
    environment: production
    region: ap-southeast
    rollout: canary-cohort
  stop_conditions:
    - "Data integrity check fails"
    - "Error rate increases after rollback"
  validation:
    - "Synthetic checkout passes"
    - "Payment reconciliation remains consistent"
    - "SLI stable for policy-defined window"
  residual_risks:
    - "New schema fields remain unused until contract migration"
```

Đây là record giả lập. Approval, decision authority và validation criteria phải theo policy thật. Nếu một precondition không đạt, không thực hiện thao tác chỉ vì record mẫu có action rollback.

## 20. Kiểm thử rollback, isolation và degraded mode

### 20.1. Test levels

- **Unit/contract:** feature flag, fallback response, retry/idempotency, state compatibility;
- **Integration:** old/new app với schema version khác nhau, queue replay, provider timeout;
- **Pre-production:** canary rollback, traffic shift, circuit breaker, read-only mode;
- **Game day:** dependency outage, region isolation, load shedding, manual fallback;
- **Production verification:** controlled scope, approved window, rollback owner và stop criteria.

### 20.2. Failure injection

Thử các trường hợp: deployment lỗi; migration hoàn tất nhưng app rollback; feature flag service unavailable; provider timeout/429; queue full; stale cache; circuit breaker half-open; alternate region thiếu capacity; duplicate message; uncertain payment; rollback artifact unavailable.

Mục tiêu là kiểm tra cả failure path và recovery path, không chỉ xác nhận thao tác kỹ thuật chạy được.

### 20.3. Kiểm thử quyền và con người

Xác minh on-call biết khi nào dùng runbook, ai phê duyệt, ai có quyền, ai xác nhận data integrity và ai quyết định exit degraded mode. Quy trình không được phụ thuộc vào một cá nhân duy nhất.

## 21. Metrics đo rollback và resilience readiness

| Metric | Ý nghĩa | Cảnh báo diễn giải |
|---|---|---|
| **Rollback readiness coverage** | Tỷ lệ change có plan/owner/artifact/validation | Không chỉ đếm link rollback |
| **Rollback execution time** | Từ quyết định tới hoàn tất thao tác | Tách validation/stability window |
| **Rollback success rate** | Tỷ lệ rollback đạt tiêu chí đã định | Không che các lần phải forward fix |
| **Time to isolate** | Từ phát hiện tới giới hạn failure domain | Theo dependency/tenant/region |
| **Blast-radius reduction** | Mức tác động giảm sau isolation | Cần cùng định nghĩa scope |
| **Degraded-mode availability** | Mức duy trì critical journeys trong degraded mode | Kiểm tra correctness cùng availability |
| **Data integrity after mitigation** | Sai lệch/mất/trùng dữ liệu sau control | Không dùng uptime thay thế |
| **Circuit breaker effectiveness** | Tỷ lệ ngăn cascading failure và probe recovery | Tránh breaker flapping |
| **Temporary control age** | Thời gian control còn tồn tại | Theo dõi owner/expiry |
| **Recovery validation coverage** | Tỷ lệ thao tác có functional/data validation | Phân biệt command success và outcome |
| **Game-day findings closure** | Tỷ lệ gap được khắc phục và verify | Đo risk reduction thực |

Không đặt mục tiêu rollback rate cao; mục tiêu là change an toàn, phát hiện sớm và có phương án phục hồi đã được kiểm chứng.

## 22. Tám tình huống luyện tập

### Tình huống A — Binary rollback nhưng schema đã đổi

**Quan sát:** App mới chạy migration thêm field và đổi write path; phiên bản cũ không đọc được một phần record mới.

**Xử lý:** Dừng rollback app cho tới khi xác minh compatibility. Cân nhắc forward fix, compatibility adapter hoặc restore/compensation theo data recovery policy.

### Tình huống B — Một dependency làm cạn worker pool

**Quan sát:** Provider timeout giữ worker, kéo theo request tới dependency khác cũng fail.

**Xử lý:** Cô lập pool, đặt timeout/circuit breaker/concurrency limit, giữ critical workloads và theo dõi side effects.

### Tình huống C — Recommendations lỗi nhưng checkout khỏe

**Quan sát:** Recommendation service timeout làm trang checkout chậm.

**Xử lý:** Tắt optional feature bằng flag, giữ core journey, theo dõi latency và xác minh flag scope.

### Tình huống D — Queue analytics đầy

**Quan sát:** Analytics backlog tăng và chiếm storage/consumer capacity.

**Xử lý:** Áp bounded queue/load shedding theo retention/business policy; bảo vệ queue phục vụ order/payment và ghi nhận dropped/deferred events.

### Tình huống E — Payment outcome không rõ

**Quan sát:** Provider timeout sau khi gửi capture request; client retry có thể tạo duplicate.

**Xử lý:** Ngừng retry mù, dùng idempotency/reconciliation, giữ giao dịch uncertain và hướng dẫn support theo quy trình đã duyệt.

### Tình huống F — Failover region có replication lag

**Quan sát:** Region dự phòng khỏe nhưng dữ liệu chưa đồng bộ đủ.

**Xử lý:** Đánh giá RPO/consistency và write ownership; không chuyển write traffic nếu có split-brain hoặc mất dữ liệu vượt policy. Cân nhắc read-only/degraded mode.

### Tình huống G — Circuit breaker mở nhưng không phục hồi

**Quan sát:** Breaker liên tục half-open rồi open, dependency chưa ổn định.

**Xử lý:** Kiểm tra probe load, cooldown, dependency health và retry behavior; không ép đóng breaker để làm xanh dashboard.

### Tình huống H — Temporary feature flag không ai sở hữu

**Quan sát:** Feature bị tắt sau incident trước, không có expiry hoặc removal task.

**Xử lý:** Gán owner, purpose, risk, review date và permanent fix; xác minh behavior trước khi bật lại.

## 23. Diễn tập và postmortem

### 23.1. Sáu bài tabletop

**Bài tập A — Rollback không tương thích schema.** Nhóm quyết định rollback, forward fix hay compensation dựa trên data state.

**Bài tập B — Dependency timeout lan truyền.** Nhóm xác định bulkhead/circuit breaker và cách giữ critical path.

**Bài tập C — Degraded mode cho business journey.** Nhóm phân loại critical/optional functions và viết user/support guidance.

**Bài tập D — Load shedding.** Nhóm chọn workload được giữ, giới hạn queue và đo starvation/fairness.

**Bài tập E — Region failover.** Nhóm kiểm tra replication lag, write ownership, capacity và split-brain guardrails.

**Bài tập F — Mitigation hết hạn.** Nhóm review temporary controls, permanent fix, rollback preconditions và risk acceptance.

### 23.2. Câu hỏi postmortem

- Rollback plan có được chuẩn bị và thử trước change?
- Schema/data compatibility có được kiểm tra với old/new versions?
- Có thể tắt feature riêng mà không rollback toàn service?
- Isolation boundary có giới hạn đúng blast radius?
- Circuit breaker/timeout/retry có tránh cascading failure?
- Degraded mode giữ đúng critical journeys và data invariants?
- Queue/load shedding có bounded capacity và replay policy?
- Failover có kiểm tra consistency, capacity và split-brain?
- Mỗi temporary control có owner, expiry, guardrails và removal plan?
- Runbook có stop conditions, validation và escalation?
- Có game day cho failure/recovery path?
- Metrics có đo data integrity và risk reduction bên cạnh availability?

Hành động cải tiến cần owner, deadline và tiêu chí nghiệm thu: rollback matrix, compatibility tests, feature flag inventory, dependency isolation, degraded-mode contract, queue/load-shedding policy, runbook automation và game day. Tập trung vào thiết kế hệ thống và điều kiện vận hành, không quy lỗi cho cá nhân.

## 24. Checklist triển khai

- [ ] Mỗi production change có rollback/forward-fix/compensation strategy.
- [ ] Artifact/config cũ còn khả dụng và được xác minh.
- [ ] Rollback criteria, approver, owner, preconditions và stop conditions rõ.
- [ ] Schema migration hỗ trợ compatibility hoặc có recovery strategy riêng.
- [ ] External side effects có idempotency/reconciliation/compensation.
- [ ] Canary/progressive rollout có guardrail metrics và auto-pause phù hợp.
- [ ] Blue-green/traffic shift có capacity, connection drain và state validation.
- [ ] Feature flags có owner, scope, audit, expiry và removal plan.
- [ ] Isolation boundaries được thiết kế theo dependency/tenant/region/workload.
- [ ] Bulkhead có resource budget và monitoring riêng.
- [ ] Circuit breaker có timeout, cooldown, half-open probe và bounded retry.
- [ ] Graceful degradation định nghĩa critical/important/optional functions.
- [ ] Fallback ghi rõ freshness, completeness và data semantics.
- [ ] Admission control/load shedding có priority, fairness và queue limits.
- [ ] Data integrity được kiểm tra trước và sau mitigation.
- [ ] High-risk actions có approval/dual control theo policy.
- [ ] Runbook có prechecks, thao tác, validation, rollback và escalation.
- [ ] Receiving/on-call team có access và biết degraded-mode behavior.
- [ ] Temporary controls có owner, expiry/review và removal trigger.
- [ ] Có contract/integration tests, failure injection và game days.
- [ ] Metrics đo rollback readiness, isolation, degradation và data correctness.
- [ ] Findings từ diễn tập/postmortem có owner và được verify.

**Ghi nhớ:** Khả năng rollback, cô lập và suy giảm chức năng an toàn phải được thiết kế trước incident, có giới hạn và được diễn tập. Rollback chỉ phù hợp khi phiên bản/trạng thái cũ còn tương thích; isolation phải chặn lan truyền mà vẫn bảo vệ critical path; graceful degradation phải giữ data invariants và nói rõ phần chức năng bị giới hạn. Mọi control cần owner, approval, telemetry, stop conditions, validation và cách thoát khỏi trạng thái tạm thời.
