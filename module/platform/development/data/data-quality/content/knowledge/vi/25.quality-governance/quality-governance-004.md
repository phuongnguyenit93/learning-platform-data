# Thiết kế quy trình đề xuất, duyệt và ngừng áp dụng quy tắc

## 1. Tại sao một quy tắc chất lượng dữ liệu cần được quản trị như một thay đổi có rủi ro?

Một hệ thống **DATA_QUALITY** có thể kiểm tra độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời bằng SQL, Java, profiling, các quy tắc nghiệp vụ và giám sát pipeline. Nhưng một quy tắc được viết đúng cú pháp vẫn có thể gây hậu quả khi **được bật, chỉnh ngưỡng, tạm dừng hoặc gỡ bỏ**:

- Tăng ngưỡng cho phép `NULL` từ 1% lên 20% có thể làm dữ liệu nguồn trông “xanh” hơn trong khi completeness thực tế không đổi.
- Thay `order_id` unique theo `tenant` bằng unique theo toàn tổ chức có thể chặn nhầm hai đơn hàng hợp lệ ở hai tenants.
- Tắt rule đối soát tiền ngay khi nó phát hiện sự cố sẽ làm mất tuyến phòng vệ cuối cùng.
- Rule dùng reference customer snapshot chưa hoàn tất có thể báo hàng triệu `UNKNOWN_CUSTOMER` sai.
- Sửa `quantity > 0` thành `quantity >= 0` có thể làm thay đổi hợp đồng nghiệp vụ với billing/fulfillment.
- Ngừng một rule sau khi schema chuyển đổi có thể hợp lý, **nhưng phải xác định rule thay thế, consumer impact và lịch sử audit**.

Vì vậy câu hỏi không chỉ là *“SQL/Java chạy được chưa?”* mà còn là:

> **Ai được quyền thay đổi quy tắc, căn cứ nào cho thấy thay đổi đúng, lúc nào được áp dụng, ai chịu trách nhiệm nếu có tác động, và làm sao chứng minh quy tắc cũ đã được ngừng an toàn?**

**Quản trị chất lượng** (quality governance) tạo một cơ chế quyết định có bằng chứng; **kiểm thử quy tắc** (rule testing) xác nhận hành vi kỹ thuật; **vận hành/giám sát** theo dõi kết quả thực tế. Ba hoạt động liên quan nhưng không thay thế nhau.

### 1.1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Mô hình hóa vòng đời **DRAFT → PROPOSED → REVIEWED → APPROVED → SCHEDULED → ACTIVE → SUNSETTING → RETIRED**, kèm **REJECTED**, **EMERGENCY_PAUSED** và **SUPERSEDED** khi phù hợp.
2. Xác định **roles, trách nhiệm phê duyệt, Separation of Duties (SoD)** và người chịu trách nhiệm cuối cùng, kể cả khi nhóm nhỏ phải áp dụng kiểm soát bù trừ.
3. Viết **rule change proposal** có mục đích, scope, population/denominator, logic SQL/Java, data lineage, mức độ quan trọng, tests, tác động downstream, rollback và bằng chứng.
4. Phân biệt **thay version**, **thay ngưỡng**, **đổi mức severity**, **tạm dừng khẩn cấp**, **sunset** và **retirement**, không gọi mọi trạng thái là “disabled”.
5. Thiết kế **approval gates**: owner/approver, test oracle, privacy, consumer notification, reference readiness, rollout/rollback, replacement coverage.
6. Thực hành bộ **10 yêu cầu thay đổi giả lập** với **4 quyết định có thể chấp thuận và 6 quyết định phải chặn**, có kết quả kỳ vọng độc lập.
7. Hiện thực chính sách mẫu bằng **PostgreSQL CTE** và **Java 17**, kiểm chính xác decision code, lý do và quyền; không chỉ đếm số approvals.
8. Thiết lập audit, telemetry, release gates, emergency controls, phân tích tác động, xử lý sự cố và chỉ số hiệu quả governance.

### 1.2. Một thay đổi rule có hai luồng độc lập

```mermaid
flowchart LR
    A["Proposed rule change"] --> B["Governance review"]
    B --> C{"Approval gates"}
    C -->|"BLOCK / REQUEST_CHANGES"| D["Fix proposal; no rollout"]
    C -->|"APPROVED"| E["Schedule effective version"]
    E --> F["Technical deployment + attestations"]
    F --> G["Monitor rule outcomes / consumer impact"]
    G --> H{"Continue / rollback / sunset?"}
    H -->|"Continue"| G
    H -->|"Rollback or emergency pause"| I["Controlled mitigation + audit"]
    H -->|"Retire"| J["Replacement/impact evidence"]
    J --> K["Archive evaluation history"]

    L["Data plane: source → evaluation → DQ findings"]
    F --> L
    L --> G
```

Một yêu cầu **APPROVED** trong **control plane** chưa chắc đã **ACTIVE** trong **data plane**. Phải kiểm deployment/version, effective time, live evaluator heartbeat, source coverage và consumer outcomes. Một yêu cầu **RETIRED_APPROVED** chưa có nghĩa runtime đã ngừng chạy, hay kết quả cũ được phép xóa.

## 2. Ngôn ngữ quản trị: rule, version, scope, decision và bằng chứng

### 2.1. Định danh rule đúng từ đầu

Một rule nên có định danh logic bền vững, cộng với phiên bản:

```text
rule_id: DQ-REQUIRED-CUSTOMER
rule_version: 1.0.0
dimension: COMPLETENESS
dataset: orders
source: ORDER_API
tenant_scope: tenant-group-A
grain: logical_order_event
population: finalized orders expected by manifest
field: /customerId
predicate: customerId IS NOT NULL
action_on_fail: quarantine + source-owner notification
severity: CRITICAL
window: 5 minutes
effective_from: 2026-12-11T00:00:00Z
effective_to: null
```

Đây là **hợp đồng minh họa**, không phải rule được kích hoạt thật. `rule_id` không thay thế `rule_version`. Đổi từ null check thành nonblank/trim/canonicalization hoặc đổi cách tính mẫu số có thể làm biến đổi nghĩa vụ downstream, dù tên rule vẫn giống.

Một danh tính đầy đủ cho **một kết quả đánh giá** thường cần:

```text
(environment, source, tenant, dataset,
 rule_id, rule_version, policy_version,
 execution_run_id, input_snapshot_id,
 reference_snapshot_id, window_start, window_end)
```

Tùy grain và contract, còn cần partition, entity identity, event version, rule applicability/waiver context. Nếu dashboard gộp results của v1/v2 nhưng không ghi effective versions, việc giải thích cải thiện/giảm sút chất lượng có thể **sai vì quy tắc đã đổi**, không phải dữ liệu đổi.

### 2.2. Các thao tác thay đổi không giống nhau

| Action | Ý nghĩa | Kiểm soát quan trọng |
|---|---|---|
| `NEW` | Đưa rule mới vào danh mục, kiểm thử và đề xuất kích hoạt. | Business meaning, owner, baseline, false-positive risk, initial rollout. |
| `CHANGE` | Thay predicate, threshold, population, severity hoặc behavior. | Diff semantics, regression/negative controls, compatibility, versioning. |
| `REPLACE` | Cho rule phiên bản mới thay rule cũ trong phạm vi cụ thể. | Coverage tương đương, cutover/rollback, tránh overlap hoặc gap. |
| `EMERGENCY_PAUSE` | Tạm ngừng **thực thi/blocking/notification** trong phạm vi và thời hạn có kiểm soát. | Incident, fallback, giới hạn thời gian, người phê duyệt, review hậu kiểm. |
| `SUNSET` | Thông báo sẽ ngừng rule, triển khai dual-run/monitor và điều kiện exit. | Consumer notices, lịch thay thế, evidence, owner. |
| `RETIRE` | Ngừng áp dụng vĩnh viễn rule/version trong scope đã duyệt. | Replacement/coverage, terminal state, lưu history, dashboard diễn giải. |
| `REJECT` | Không chấp nhận proposal. | Reason code và quyền gửi lại phiên bản mới. |

Một số hệ thống phân biệt **disable evaluation**, **disable blocking**, **disable notification**. Đây là **ba hành động khác nhau**: tắt pager không được tự làm `rule_outcome=PASS`, ngừng block dữ liệu không được tự xóa findings, và ngừng evaluator phải tạo khoảng `NOT_EVALUATED` trong coverage.

### 2.3. Rule policy và exception/waiver phải có phiên bản riêng

Một record sai có thể được **miễn chặn có thời hạn** bằng waiver có người phê duyệt, nhưng bản thân rule vẫn giữ logic và trạng thái:

```text
rule_outcome=FAIL
waiver_status=APPROVED_FOR_SCOPE_UNTIL_2026-12-12
publication_decision=ALLOW_WITH_EXCEPTION
audit=scope + reason + approver + cutoff
```

Đừng sửa rule thành `PASS` cho mọi bản ghi để mô phỏng miễn trừ. **Rule result** là quan sát; **waiver** là một quyết định kinh doanh có kiểm soát; **release gate** đánh giá cả hai. Khi waiver hết hạn, logic cũ phải có hiệu lực theo đúng scope; không còn trường hợp tự động miễn vĩnh viễn.

## 3. Vai trò và phân tách trách nhiệm

### 3.1. Những vai trò tiêu biểu

| Vai trò | Trách nhiệm chính | Không được mặc định làm gì |
|---|---|---|
| **Rule proposer** | Nêu vấn đề, đề xuất predicate/threshold/impact và test evidence. | Tự đề xuất rồi tự phê duyệt mọi rủi ro nếu policy yêu cầu độc lập. |
| **Business/data owner** | Định nghĩa ý nghĩa, mức độ nghiêm trọng, consumer requirements và quyết định chịu trách nhiệm. | Chấp thuận thay đổi không hiểu tác động tới downstream/ngoại lệ. |
| **Data steward / quality lead** | Chuẩn hóa dimension, denominator, rule catalog, coverage và traceability. | Dùng tỷ lệ đã giảm sau đổi rule như bằng chứng chất lượng tăng. |
| **Data engineering / platform** | Review SQL/Java, performance, idempotency, deployment, rollback và monitoring. | Dựa vào test syntax để thay business approval. |
| **Privacy/security/compliance reviewer** | Review dữ liệu nhạy cảm, quyền, retention và rủi ro liên quan trong scope được áp dụng. | Mặc định mọi rule cần cùng approval pháp lý; requirements phụ thuộc classification/policy. |
| **Consumer owner** | Xác nhận downstream contract, SLA, notification và migration acceptance. | Im lặng được coi là đồng ý khi policy yêu cầu xác nhận rõ. |
| **Change approver** | Quyết định trên evidence, risk, SoD và approvals từ vai trò liên quan. | Tự đổi rule/version sau khi chấp thuận mà không tạo change record. |
| **On-call/incident commander** | Dùng emergency process khi rule gây gián đoạn hoặc cần giảm thiểu rủi ro tức thời. | Tắt critical control vô thời hạn không có compensating control. |
| **Auditor / governance reviewer** | Kiểm traceability, exceptions, expiries và hiệu quả kiểm soát. | Trực tiếp thay đổi test oracle để làm đẹp kết quả. |

Tên vai trò, số người duyệt và quyền cụ thể phụ thuộc tổ chức. Đây là **mô hình thiết kế đào tạo**, không phải tuyên bố rằng mọi công ty đều phải có đúng các phòng ban trên. Với nhóm nhỏ, có thể dùng người phê duyệt từ nhóm khác hoặc **compensating review** phù hợp risk, nhưng phải lưu lý do, phạm vi và quyền độc lập theo policy nội bộ.

### 3.2. RACI cho vòng đời

Chữ cái: **R** thực hiện, **A** chịu trách nhiệm cuối cùng, **C** được tham vấn, **I** được thông báo.

| Hoạt động | Proposer | Data owner | Steward | Engineering | Approver | Consumer |
|---|---|---|---|---|---|---|
| Soạn rule change proposal | R | A | C | C | I | C |
| Định nghĩa business semantics/denominator | C | A | R | C | I | C |
| Viết SQL/Java và test oracle | C | C | C | R/A | I | C |
| Review chất lượng/coverage và rule version | C | A | R | C | I | C |
| Phê duyệt activation/cutover | I | C | C | C | A | C |
| Triển khai và ghi effective version | I | A | C | R | I | I |
| Theo dõi sau kích hoạt | I | A | R | R | I | C |
| Đề xuất sunset/retire | R | A | R | C | I | C |
| Phê duyệt retire/critical exception | I | C | C | C | A | C |
| Lưu lịch sử và bằng chứng | I | A | R | R | I | I |

Ở bảng minh họa, một số hàng có **R/A** trong cùng engineering khi chỉ nói về chất lượng thực thi; **final change approver** vẫn phải độc lập với proposer khi chính sách SoD yêu cầu. Nếu tổ chức dùng một RACI có **A duy nhất trên mọi hàng**, phải cụ thể hóa owner ở từng quy trình; không dùng bảng mẫu để phủ nhận authority matrix chính thức.

### 3.3. Separation of Duties (SoD) trên quyết định

Ví dụ policy:

```text
proposal.requested_by != approval.approved_by
approval.roles include steward + engineering
privacy_review required when classification says so
consumer acceptance required for contract-breaking retirement
critical rule retirement requires verified replacement or
  explicit, time-bounded exception with strong escalation
```

Nếu một người là cả proposer và approver, approval workflow phải **BLOCK_SELF_APPROVAL** hoặc dùng cơ chế ủy quyền có policy độc lập được ghi rõ. **Không** chỉ kiểm approver name khác proposer bằng chuỗi ký tự: production cần authenticated identities, group membership, quyền theo scope/effective time, tránh tài khoản phụ hoặc role spoofing.

**SoD kiểm quyền và xung đột lợi ích, không đảm bảo thay đổi đúng về mặt học thuật.** Vẫn cần test, profiling, business sign-off và evidence. Ngược lại, mọi test xanh cũng không làm một self-approval không hợp lệ trở thành hợp lệ.

## 4. Thiết kế bản đề xuất thay đổi rule: một hợp đồng có thể kiểm thử

### 4.1. Mười hai nhóm thông tin tối thiểu

Một bản đề xuất không nên chỉ chứa câu “đổi threshold cho ít báo lỗi hơn”. Nó phải cung cấp:

1. **Identity và hành động:** `request_id,rule_id,current_version,candidate_version,action`; môi trường, nguồn, tenant, dataset, partition.
2. **Vấn đề cần giải quyết:** incident/defect evidence, business impact, consumer SLA, chỉ số baseline và khoảng quan sát.
3. **Dimension, semantics:** completeness, validity, accuracy, consistency, uniqueness hoặc timeliness; rule goal/cases.
4. **Population và denominator:** `expected_n,observed_n,eligible_n,evaluated_n,invalid_n`, grain và chính sách empty/unknown.
5. **Predicate/code:** ví dụ SQL query, Java validator, rule engine expression và versioned build/config; không chỉ screenshot.
6. **Reference dependencies:** source of truth, version/as-of cutoff, freshness, completeness và join cardinality.
7. **Expected output và action:** reason codes, severity, pass/fail/not-evaluated, quarantine/block/review/notification.
8. **Evidence kiểm thử:** synthetic fixtures có positive/negative/boundary; regression, false positives, backfill/differential run và oracle.
9. **Data lineage và impact:** field/row/dataset dependencies, consumers, dashboards, contracts và backward compatibility.
10. **Risk/privacy:** classification, sensitive fields/logs, regulatory/consumer controls nếu áp dụng; abuse/misconfiguration failure modes.
11. **Rollout/rollback/retirement:** dual-run/shadow, effective interval, traffic percentages, monitoring/watchdog, fallback, stop condition.
12. **Quyết định và trách nhiệm:** proposer, owner, stewardship/engineering/consumer reviewers, approver, signed evidence, expiry và change ticket.

Nếu một source dữ liệu **không có expected manifest**, completeness rate trên records đã quan sát không tự chứng minh nguồn đầy đủ. Nếu một rule đánh giá thất bại vì reference không sẵn, phải có `NOT_EVALUATED` thay vì tạo “PASS” từ mẫu số không xác định. Những định nghĩa này là nội dung quản trị, không chỉ triển khai kỹ thuật.

### 4.2. Mẫu rule proposal (ví dụ minh họa)

```yaml
request_id: GOV-EXAMPLE-001
action: NEW
rule_id: DQ-REQUIRED-CUSTOMER
candidate_version: 1.0.0
scope:
  environment: training
  source: SYN_ORDER_API
  tenant: training
  dataset: orders
  grain: logical_order_event
dimension: COMPLETENESS
predicate: customer_id IS NOT NULL
population:
  expected_source: synthetic_manifest_v1
  eligible_definition: finalized logical orders
  measured_as_of: '2026-12-10T09:00:00Z'
  zero_denominator: NOT_EVALUATED
outcome:
  on_fail: QUARANTINE
  severity: CRITICAL
  reason_code: MISSING_CUSTOMER_ID
tests:
  oracle_ref: synthetic_customer_cases_v1
  required_tests_passed: true
  source_coverage_verified: true
  negative_and_positive_controls: present
rollout:
  deployment: shadow_then_enforce
  effective_from: '2026-12-11T00:00:00Z'
  rollback_ref: rollback_plan_v1
  owner_ack_required: true
security:
  data_classification: RESTRICTED_TEST_SCHEMA
  sensitive_raw_logging: false
review:
  requested_by: analyst-alpha
  business_owner: orders-owner
  engineering_review: APPROVED
  steward_review: APPROVED
  final_approver: governance-reviewer
  approval_record_ref: approval_event_v1
```

Đây là **YAML tham khảo trong bài học**, không phải file trong module cần tạo. Trong triển khai thật, không lưu chính chuỗi `APPROVED` tự khai trong proposal như bằng chứng chữ ký; hệ thống IAM/workflow cần phát hành **immutable approval events** theo identity và quyền có thể kiểm.

### 4.3. Định nghĩa rule bằng SQL cần nêu đúng mẫu số

Ví dụ kiểm rule `DQ-REQUIRED-CUSTOMER` trên một tập giả:

```sql
WITH expected_events(event_id) AS (
    VALUES ('SYN-E01'::text),('SYN-E02'),('SYN-E03'),('SYN-E04')
),
observed(event_id,customer_id) AS (
    VALUES
      ('SYN-E01'::text,'C-SYN-01'::text),
      ('SYN-E02','C-SYN-02'),
      ('SYN-E03',NULL::text)
),
measured AS (
    SELECT
      (SELECT COUNT(*) FROM expected_events) AS expected_n,
      (SELECT COUNT(*) FROM observed) AS observed_n,
      (SELECT COUNT(*) FROM observed
       WHERE customer_id IS NULL) AS evaluated_missing_n
)
SELECT
  expected_n,observed_n,evaluated_missing_n,
  CASE WHEN expected_n=0 THEN NULL::numeric
       ELSE observed_n::numeric/expected_n
  END AS source_presence,
  CASE WHEN observed_n=0 THEN NULL::numeric
       ELSE evaluated_missing_n::numeric/observed_n
  END AS missing_rate_among_observed
FROM measured;
```

Kết quả:

```text
expected_n=4
observed_n=3
evaluated_missing_n=1
source_presence=3/4=75%
missing_rate_among_observed=1/3=33.33...%
```

Hai phép đo **khác mẫu số**. Một record nguồn `SYN-E04` chưa quan sát được không được tự tính là `customer_id=NULL` nếu chưa thấy payload; nó là **source-presence gap** theo manifest. Rule áp trên ba observations có thể báo `FAIL` do E03, đồng thời source coverage báo thiếu E04; **không** kết luận tất cả bốn records đều đã được kiểm. Có thể cần data release gate chặn vì nguồn chưa đủ.

### 4.4. Khi thay đổi ngưỡng phải nêu tác động định lượng

Giả sử một rule window báo khi missing rate `>= 1%`. Đề xuất nâng thành `>= 20%` có thể làm báo động ít đi. Để đánh giá:

- Chạy **shadow evaluation** v1/v2 trên **cùng population và cutoff**, không so hai ngày có source mix khác nhau rồi gọi là effect.
- Thống kê số cửa sổ `v1 FAIL, v2 PASS`, kèm affected record count, dataset/tenant, severity và consumer impact.
- Dùng controlled synthetic regressions: rates 0%, 0.99%, 1%, 19.99%, 20%, và empty/partial windows.
- Kiểm false negatives bằng labeled incidents và business outcomes; không gọi “ít alerts hơn” là “dữ liệu sạch hơn”.
- Xác định rõ phép so `>=` hay `>`, rounding, numeric precision và denominator.
- Nếu policy thay đổi nghĩa vụ kiểm soát, cần steward/consumer/owner approvals theo risk, không chỉ platform performance review.

Một thay đổi threshold có thể là **rule version mới** dù SQL chỉ đổi hằng số; đánh dấu baseline comparison/migration để dashboard không hiểu nhầm.

## 5. Vòng đời rule: trạng thái logic, thời điểm hiệu lực và hậu quả

### 5.1. Mô hình trạng thái chuẩn

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PROPOSED: submit with evidence
    PROPOSED --> IN_REVIEW: validate scope and ownership
    IN_REVIEW --> CHANGES_REQUESTED: missing or failed gates
    CHANGES_REQUESTED --> PROPOSED: revised proposal
    IN_REVIEW --> REJECTED: not acceptable
    IN_REVIEW --> APPROVED: authorized decision event
    APPROVED --> SCHEDULED: effective window booked
    SCHEDULED --> ACTIVE: verified deployment + cutover
    ACTIVE --> SUNSETTING: approved retirement plan
    SUNSETTING --> RETIRED: replacement/impact verified
    ACTIVE --> EMERGENCY_PAUSED: time-boxed incident override
    EMERGENCY_PAUSED --> ACTIVE: validated restoration
    EMERGENCY_PAUSED --> SUNSETTING: governed migration
    ACTIVE --> SUPERSEDED: successor version activated
    REJECTED --> [*]
    RETIRED --> [*]
```

Đây là một **state machine minh họa**; policy thực tế có thể có `ROLLED_BACK`, `CANCELLED`, `SUSPENDED`, `EXPIRED`, `APPROVED_WITH_CONDITIONS`. Quan trọng là mỗi chuyển trạng thái phải có **actor, timestamp, evidence, current version, allowed transition và reason**. Tránh update trực tiếp `status='ACTIVE'` trong database mà không qua change event.

### 5.2. Điều gì xảy ra nếu proposal có đủ chữ ký nhưng deploy chưa hoàn tất?

```text
request=GOV-EXAMPLE-001
governance_decision=APPROVED
scheduled_effective_at=2026-12-11T00:00:00Z
deployment_state=NOT_STARTED
rule_runtime_state=INACTIVE
source_coverage=NOT_EVALUATED_BY_NEW_RULE
```

**Không** đưa rule này vào denominator của **rules thực sự đã chạy** trước activation. Đồng thời watchdog/release plan phải phát hiện **approved-but-not-deployed** nếu đã qua deadline; không tự coi approval là evidence pipeline đã chấm dữ liệu.

### 5.3. Quy tắc chọn phiên bản đang có hiệu lực

Một contract ví dụ:

\[
\mathrm{ActiveRule}(s,t) = v
\quad\text{khi}\quad
\mathrm{scopeMatch}(v,s)
\land \mathrm{effectiveFrom}_v \le t
\land (t < \mathrm{effectiveTo}_v\;\text{hoặc không có end}).
\]

Với mode **ENFORCEMENT**, cần chính sách **không có hai phiên bản cùng cùng scope/effective interval** trừ khi áp một cơ chế precedence rõ. Với mode **SHADOW**, có thể chạy v1/v2 đồng thời để so kết quả nhưng **chỉ một phiên bản được phép tạo blocking effect**. Đừng vô tình double-quarantine, double-send alerts hoặc double-count issues từ shadow.

| Trạng thái | Được đánh giá? | Được chặn dữ liệu? | Có được xóa history? |
|---|---|---|---|
| DRAFT/PROPOSED | Chỉ trong test/sandbox | Không | Không |
| APPROVED/SCHEDULED | Shadow theo rollout được duyệt | Chưa, nếu chưa ACTIVE | Không |
| ACTIVE | Có theo applicable population | Có theo severity/gate policy | Không |
| EMERGENCY_PAUSED | Tùy tắt evaluation hay chỉ tắt blocking; phải nêu rõ | Theo scoped override | Không |
| SUNSETTING | Có thể dual-run cho coverage/consumer migration | Theo cutover plan | Không |
| RETIRED/SUPERSEDED | Không cho evaluation mới theo version cũ nếu đã cutover | Không cho hiệu lực mới | **Không** xóa các findings lịch sử |

**Time of approval** khác **effective business time** khác **time of deployment**. Nếu deployment trễ sau effective timestamp, phải ghi deployment gap/incident và quyết định liệu `effective_from` có cần reschedule/revision hay không; không retroactively tuyên bố rule đã chạy khi chưa có evaluator.

### 5.4. Ngừng áp dụng có ít nhất ba kiểu kết quả

1. **Retire vì rule không còn hợp đồng:** schema field bị thay thế, consumer đã chuyển, mọi historical outcomes vẫn truy được.
2. **Supersede vì có version mới:** v2 thay v1, cutover với rollback và so differential false positives/coverage. Không lấy v1/v2 cùng version ID.
3. **Emergency pause:** dừng blocking hoặc evaluation trong incident có thời hạn. Khi hết hạn phải restore, có re-approval/incident extension hoặc có replacement được duyệt, **không tự kéo dài mãi**.

Nếu một critical rule dừng toàn bộ mà không có replacement hoặc compensating control, bộ kiểm soát có thể bị mất khả năng phát hiện sai lệch quan trọng. Cần fail-closed hoặc một process ngoại lệ rất rõ; không dùng `RETIRED` như một nhãn để che sự cố.

## 6. Gates để đề xuất, duyệt, phát hành và ngừng rule

### 6.1. Các gate không thay thế nhau

| Gate | Bằng chứng tối thiểu | Nếu không đạt |
|---|---|---|
| **Scope/owner** | Rule identity, tenant/source/dataset, business owner và áp dụng vào grain rõ. | `BLOCK_OWNER_OR_SCOPE` |
| **Segregation of duties** | Proposer khác final approver; quyền được xác thực trong scope. | `BLOCK_SELF_APPROVAL` |
| **Steward/engineering review** | Business meaning và executable semantics được review. | `BLOCK_REQUIRED_REVIEWS` |
| **Unit/regression tests** | Positive, negative, boundary, null/missing, reference, false-positive controls. | `BLOCK_TESTS` |
| **Privacy/security** | Data classification và approval khi policy yêu cầu. | `BLOCK_PRIVACY` |
| **Rollout/rollback** | Shadow/canary, effective interval, objective stop conditions, owner, evidence. | `BLOCK_ROLLOUT` |
| **Replacement/migration** | Old/new coverage, scopes, compatible rule behavior và rollback. | `BLOCK_REPLACEMENT` |
| **Consumer notification** | Contract owners biết thời gian ảnh hưởng và acknowledge khi cần. | `BLOCK_CONSUMER_NOTICE` |
| **Emergency guardrails** | Incident ID, two-person decision, time limit, fallback, recheck/restore. | `BLOCK_EMERGENCY_SAFEGUARDS` |
| **Runtime verification** | Deployed build/version đúng, evaluator heartbeat, metrics và release evidence. | `HOLD_NOT_ACTIVATED` |

**Approval gate khác runtime activation gate.** Bộ golden ở phần sau kiểm **quyết định governance ở thời điểm as-of cố định**, chưa thực thi deploy hay tắt một rule nào. Không dùng output `APPROVE_*` của bài như bằng chứng phát hành production thành công.

### 6.2. Đặc biệt với rule CRITICAL

Một rule CRITICAL có thể điều khiển việc publish dữ liệu thanh toán, dữ liệu khách hàng hoặc nguồn bắt buộc. Để retire:

- Xác định **cùng phạm vi bảo vệ**: source, tenant, grain, population và consumer; thay rule trên dataset khác chưa đủ.
- So **behavioral equivalence hoặc accepted risk delta**, không chỉ tên mới giống tên cũ.
- Verify v2 hoặc compensating control đã deploy và có coverage/heartbeat.
- Test các trường hợp v1 PASS/v2 FAIL và v1 FAIL/v2 PASS; định nghĩa quyết định conflict.
- Duy trì history và alerting để tránh blind spots trong cutover.
- Có rollback/fallback, impact owner và phê duyệt theo risk.
- Nếu tạm dừng khẩn cấp, dùng **timeboxed exception** và liên tục kiểm critical control gap.

Trong ví dụ đào tạo, retirement CRITICAL **không có replacement đã verified** sẽ bị chặn. Thế giới thật đôi khi chấp nhận risk exception với cấp phê duyệt đặc biệt; một exception như vậy phải là **record khác, scope/time/reason/controls cụ thể**, không sửa giả Boolean replacementVerified thành true.

### 6.3. Zero-data và NOT_EVALUATED khi rule bị tạm dừng

Một vấn đề thường bị bỏ sót: rule bị pause nên không sinh FAIL; dashboard đọc `COUNT(fails)=0` rồi báo 100% healthy. Thay vào đó:

```text
eligible_records=10_000
evaluated_records=0
rule_result=NOT_EVALUATED_PAUSED
evaluation_coverage=0%
waiver/exception_id=EMERGENCY-INCIDENT-...
publication_effect=FALLBACK_REVIEW_OR_HOLD
```

Không thể coi paused evaluation như PASS. Nếu tắt chỉ **notification** nhưng evaluator vẫn chạy, vẫn lưu FAIL và incident; nếu tắt **blocking** nhưng kiểm vẫn chạy, giữ FAIL + `ALLOW_WITH_EXCEPTION`; nếu tắt evaluator, báo coverage gap và fallback. **Ghi rõ mode được phép tắt** ở proposal và decision.

## 7. Golden dataset: mười đề xuất, bốn đề xuất đủ điều kiện, sáu đề xuất bị chặn

Để có oracle minh bạch, ta xây **10 yêu cầu thay đổi hoàn toàn giả**, không có tài khoản hay hệ thống production thật. Mỗi dòng chỉ là một request trong **một lần đánh giá policy** tại thời điểm `2026-12-10T09:00:00Z`. Không có thay đổi nào được deploy hoặc làm ngừng một rule ngoài đời.

### 7.1. Policy cố định cho bài thực hành

```text
as_of                     = 2026-12-10T09:00:00Z
default_effective_at      = 2026-12-11T00:00:00Z
max_emergency_pause       = 2 hours
steward_reviewed          = true for all 10 test requests
engineering_reviewed      = true for all 10 test requests
rollout_ready             = true for all 10 test requests
consumer_impact_reviewed  = true for all 10 test requests
history_retention_ready   = true for all 10 test requests
approval_authentication   = simulated; not real signed events
```

Ngoại trừ những trường thể hiện ở bảng, các điều kiện vừa liệt kê **được cố định là đạt trong fixture** để cô lập từng lỗi. Ở production chúng là **facts phải có evidence từ nguồn được tin cậy**, không được hard-code như demo. Các requests nghỉ việc phê duyệt formal/workflow review chỉ **mô phỏng** xem gate đủ điều kiện hay không.

### 7.2. Mười yêu cầu giả lập

| ID | Action | Rule / candidate version | Risk | Thay đổi được đề nghị |
|---|---|---|---|---|
| **Q01** | NEW | `DQ-REQUIRED-CUSTOMER / v1` | CRITICAL | Bật required customer check với đầy đủ owner/review, oracle và rollout. |
| **Q02** | CHANGE | `DQ-NULL-RATE / v2` | WARN | Người đề xuất tự dùng cùng identity để final approve. |
| **Q03** | CHANGE | `DQ-AMOUNT-PRESERVATION / v2` | CRITICAL | Regression test không đạt; phương án thay thế có dự kiến nhưng không được deploy. |
| **Q04** | RETIRE | `DQ-AMOUNT-PRESERVATION / v1` | CRITICAL | Xin ngừng rule critical mà **chưa có replacement được verified**. |
| **Q05** | RETIRE | `DQ-LEGACY-CHANNEL / v1` | WARN | Rule cũ không còn hợp đồng; consumer notice/evidence đã đủ. |
| **Q06** | EMERGENCY_PAUSE | `DQ-REF-CUSTOMER / v1` | CRITICAL | Incident `INC-SYN-006`, tạm dừng có fallback, hết hạn sau1 giờ. |
| **Q07** | NEW | `DQ-SOURCE-PRESENCE / v1` | CRITICAL | Proposal chưa có business/data owner. |
| **Q08** | NEW | `DQ-EMAIL-DOMAIN / v1` | WARN | Xử lý field nhạy cảm phải review privacy nhưng chưa được chấp thuận. |
| **Q09** | CHANGE | `DQ-UNIQUE-ORDER / v2` | CRITICAL | Replacement/compatibility plan đã verified; chuẩn bị staged cutover. |
| **Q10** | RETIRE | `DQ-TIMELINESS / v1` | WARN | Thiếu xác nhận thông báo consumer về việc ngừng rule. |

### 7.3. Dữ liệu đầu vào chi tiết

Các cột có giá trị:

- `owner_id` là người chịu trách nhiệm về rule; `approver_id` là identity được đề nghị cho final decision.
- Trong fixture, `owner_id` cũng là identity của người **đang đề xuất** để minh họa SoD đơn giản. Production phải lưu và kiểm **`requested_by` riêng** với `owner_id`, final approver và mọi role có xung đột lợi ích theo authority matrix.
- `tests_pass` là kết quả bộ kiểm thử thiết kế sẵn, không phải “compile thành công” đơn thuần.
- `privacy_required/privacy_approved` là đầu vào từ data classification và review theo policy.
- `replacement_verified` là evidence có replacement/cutover bảo đảm scope; với `RETIRE CRITICAL` bắt buộc true.
- `consumers_notified` bắt buộc true khi `RETIRE` trong fixture.
- `emergency_incident,emergency_expires_at,fallback_ready` chỉ có nghĩa cho `EMERGENCY_PAUSE`.
- `rollout_ready`, `steward_reviewed` và `engineering_reviewed` đều true trong bộ mẫu, nhưng vẫn được kiểm trong thuật toán.

| ID | Owner vs approver | Tests | Privacy needed / approved | Replacement verified | Consumer notice | Incident / fallback / expiry |
|---|---|---|---|---|---|---|
| Q01 | Khác nhau | PASS | No / Yes | No | Yes | N/A |
| Q02 | **Trùng identity** | PASS | No / Yes | No | Yes | N/A |
| Q03 | Khác nhau | **FAIL** | No / Yes | Yes | Yes | N/A |
| Q04 | Khác nhau | PASS | No / Yes | **No** | Yes | N/A |
| Q05 | Khác nhau | PASS | No / Yes | No | **Yes** | N/A |
| Q06 | Khác nhau | PASS | No / Yes | No | Yes | `INC-SYN-006` / **Yes** / 10:00 UTC |
| Q07 | **Thiếu owner** | PASS | No / Yes | No | Yes | N/A |
| Q08 | Khác nhau | PASS | **Yes / No** | No | Yes | N/A |
| Q09 | Khác nhau | PASS | No / Yes | **Yes** | Yes | N/A |
| Q10 | Khác nhau | PASS | No / Yes | No | **No** | N/A |

**Chú thích privacy:** `privacy_approved=Yes` ở các rows `privacy_required=No` chỉ là giá trị boolean mặc định của fixture để tránh cài thêm lỗi; không có nghĩa mọi request thực tế đã phải trải qua một quy trình privacy riêng. Ở hệ thống thật nên lưu `NOT_REQUIRED` khác với `APPROVED` để auditor hiểu đúng.

### 7.4. Quy tắc ưu tiên trong quyết định mẫu

Khi một request có **nhiều lý do không đạt**, kết quả `primary_decision_code` lấy nguyên nhân đầu tiên theo thứ tự sau; **mọi lỗi phụ vẫn được lưu** trong detail audit:

1. Thiếu owner → `BLOCK_OWNER`.
2. Thiếu approver hoặc proposer == approver → `BLOCK_SELF_APPROVAL`.
3. Thiếu steward/engineering reviews → `BLOCK_REQUIRED_REVIEWS`.
4. Tests không đạt → `BLOCK_TESTS`.
5. Privacy-required nhưng chưa được approve → `BLOCK_PRIVACY`.
6. NEW/CHANGE thiếu rollout plan → `BLOCK_ROLLOUT`.
7. CHANGE CRITICAL thiếu verified replacement plan → `BLOCK_REPLACEMENT_PLAN`.
8. RETIRE CRITICAL thiếu replacement → `BLOCK_CRITICAL_REPLACEMENT`.
9. RETIRE thiếu consumer notice → `BLOCK_CONSUMER_NOTICE`.
10. EMERGENCY_PAUSE thiếu incident/fallback/timebox ≤2 giờ → `BLOCK_EMERGENCY_SAFEGUARDS`.
11. Nếu các điều kiện đạt, trả `APPROVE_NEW`, `APPROVE_CHANGE`, `APPROVE_RETIRE` hoặc `APPROVE_EMERGENCY_PAUSE` theo action.

Đây là thứ tự **chọn primary reason để kiểm thử**, không bắt buộc đội vận hành phải xem/khắc phục các vấn đề đúng thứ tự này. Production nên xuất **toàn bộ failed gates**, cấp kiểm soát bất biến, policy version và quyền truy cập. Một request thiếu approver + privacy review không được trở thành “privacy PASS” chỉ vì primary code là SoD.

### 7.5. Expected oracle độc lập

| ID | Expected decision | Ý nghĩa |
|---|---|---|
| Q01 | **APPROVE_NEW** | Đủ điều kiện đi tiếp qua formal approval/scheduling. |
| Q02 | **BLOCK_SELF_APPROVAL** | SoD fail, không được tự ký. |
| Q03 | **BLOCK_TESTS** | Regression fail, không được coi replacement an toàn. |
| Q04 | **BLOCK_CRITICAL_REPLACEMENT** | Chưa có kiểm soát thay thế cho critical rule. |
| Q05 | **APPROVE_RETIRE** | Đủ điều kiện ra quyết định retirement có kiểm soát. |
| Q06 | **APPROVE_EMERGENCY_PAUSE** | Có incident, fallback và timebox một giờ trong policy. |
| Q07 | **BLOCK_OWNER** | Chưa có owner chịu trách nhiệm. |
| Q08 | **BLOCK_PRIVACY** | Thiếu review dữ liệu nhạy cảm cần thiết. |
| Q09 | **APPROVE_CHANGE** | Có test/plan/cutover cho rule critical v2. |
| Q10 | **BLOCK_CONSUMER_NOTICE** | Chưa đáp ứng nghĩa vụ thông báo consumer. |

Kết quả mong đợi:

```text
total_requests           = 10
governance_eligible      = 4
governance_blocked       = 6
unique_expected_codes    = 10
oracle_mismatches        = 0
runtime_deployments      = 0  (fixture không triển khai)
rules_actually_retired   = 0  (fixture không tác động runtime)
emergency_pause_applied  = 0  (chỉ duyệt mô phỏng)
```

Vì mỗi case có một decision code khác nhau, số unique expected codes bằng10; đây là **cách cố ý xây bài kiểm thử**, không phải thực tế mọi batch yêu cầu có mười loại lý do độc lập.

\[
\mathrm{FixtureEligibleShare}=\frac{4}{10}=40\%,\quad
\mathrm{FixtureBlockedShare}=\frac{6}{10}=60\%.
\]

**Không** gọi 40% là approval rate thực của tổ chức; 10 requests được chủ động thiết kế để kiểm policy, không phải mẫu đại diện.

### 7.6. Tại sao Q06 không tự động tắt rule?

`APPROVE_EMERGENCY_PAUSE` là **quyết định đủ điều kiện**, không thực thi trong bài. Một tổ chức thật phải có:

```text
decision recorded with trusted reviewer identities
incident INC-SYN-006 verified and in scope
pause mode and target tenant/source/partitions explicit
fallback/compensating control confirmed active
effective_from and expires_at verified
runtime config deployed with checksum/version
coverage + data release behavior watched
automatic expiry/review/restore reconciliation
```

Nếu một yêu cầu chỉ có `expires_at` mà không có time zone, owner hay runtime watchdog, không được gọi đó là time-boxed safe pause. Trong fixture, `as_of=09:00Z` và `expiry=10:00Z`, thời lượng **1 giờ** trong giới hạn **2 giờ**, nhưng một hệ thống thật còn cần **thời điểm pause bắt đầu**, incident creation time và maximum cumulative emergency extension policy.

## 8. Vì sao ngừng rule là một thay đổi dữ liệu, không phải xóa cấu hình?

### 8.1. Retirement checklist theo các lớp

| Lớp | Câu hỏi | Bằng chứng mong đợi |
|---|---|---|
| **Nghiệp vụ** | Rule hết hợp đồng hay được thay bằng kiểm soát mới? | Consumer approval, owner decision, rationale. |
| **Dữ liệu** | Nó bảo vệ grain/population/source nào? | Scope manifest, impacted partitions/tenants. |
| **Thay thế** | Có coverage tương đương? | Test v1/v2 differential, critical control mapping, fallback. |
| **Runtime** | Tắt version cũ khi nào, có gap/overlap không? | Cutover IDs, effective window, active version telemetry. |
| **Quality evidence** | Kết quả cũ có còn tra được không? | Immutable results, policy/rule version, archive/retention. |
| **Consumer** | Dashboard, alert, pipelines, audit đọc kết quả nào? | Consumer inventory và acknowledgement. |
| **Security/Privacy** | Có ảnh hưởng controls/retention không? | Review theo classification, scope và data handling. |
| **Recovery** | Sau khi retire phát hiện gap thì làm sao? | Rollback/countermeasure/recommission plan. |

### 8.2. Sunset theo hai giai đoạn

**Giai đoạn 1 — chuẩn bị và dual-run:** rule cũ ACTIVE/enforcing, version mới hoặc replacement được chạy shadow; compare positive/negative samples, coverage và alerts. Thông báo consumers về change, define exit criteria.

**Giai đoạn 2 — cutover và archive:** nhận approval trên evidence; chuyển enforcement sang rule mới hoặc chấm dứt theo contract, tạo **single authoritative evaluation version**, verify runtime/consumer, ghi end effective interval cho version cũ và lưu lịch sử. Một thời gian theo dõi sau cutover phát hiện gaps và false positives.

Các bước có thể được rút gọn theo mức độ rủi ro, nhưng **không** được bỏ mọi evidence cho việc ngừng một rule critical. Với Q05, policy fixture cho phép một WARN legacy rule retire khi consumer notice và controls chung đã đạt. Với Q04, một CRITICAL rule thiếu verified replacement không thể retire chỉ bằng ghi “không còn phù hợp”.

### 8.3. Không được xóa các kết quả lịch sử

Nếu v1 từng phát hiện 500 errors, khi v2 được activate:

```text
historical_evaluation(v1) remains queryable
historical_finding(v1) retains rule_version and input snapshot
v2 evaluates new data or approved backfill
dashboard annotates policy cutover
SLO/data-quality trends use comparable rule versions or explicit breaks
```

Không lấy v2 mới rồi sửa lại `rule_version` trên findings v1. Nếu cần tái tính lịch sử theo v2 để so sánh, lưu **separate replay run** với `evaluated_at, input snapshot, rule version`, không giả đây là kết quả “đã quan sát ở thời điểm v1”.

### 8.4. Trường hợp sunset rule có thể gây mất bảo vệ

Một rule timeliness có thể đang chặn data publish quá muộn. Nếu ngừng nó và chỉ còn null-rate check, dashboard có thể nhận **đủ dữ liệu nhưng sai ngày**. Hai rule không thay thế nhau chỉ vì đều cho ra PASS/FAIL.

Đánh giá replacement cần so **quality dimension, population, input authority, severity, decision action và consumer consequences**. Không được coi một WARN rule khác là compensating control đầy đủ của một CRITICAL financial reconciliation nếu chưa có accepted risk review.

## 9. PostgreSQL: kiểm policy phê duyệt trên mười requests giả lập

Ví dụ sau chạy trong PostgreSQL bằng các CTE `VALUES`, không tạo bảng, không đọc dữ liệu sản xuất và không thực hiện deployment. Nó chỉ tính **decision candidates** từ input đã khai báo ở mục 7, rồi so với một **oracle viết độc lập**. Trong thực tế, các cờ review/test phải được lấy từ hệ thống quản trị được xác thực chứ không từ người gửi proposal.

### 9.1. Truy vấn tự chứa

```sql
WITH
settings(as_of, max_pause) AS (
    VALUES (
      TIMESTAMPTZ '2026-12-10 09:00:00+00',
      INTERVAL '2 hours'
    )
),
requests(
    request_id, change_action, rule_id, candidate_version,
    risk, owner_id, approver_id, tests_pass,
    privacy_required, privacy_approved,
    replacement_verified, consumers_notified,
    emergency_incident_id, fallback_ready, emergency_expires_at
) AS (
    VALUES
      ('Q01'::text,'NEW'::text,
       'DQ-REQUIRED-CUSTOMER'::text,'v1'::text,
       'CRITICAL'::text,'owner-01'::text,'approver-01'::text,
       TRUE,FALSE,TRUE,FALSE,TRUE,NULL::text,FALSE,
       NULL::timestamptz),
      ('Q02','CHANGE','DQ-NULL-RATE','v2',
       'WARN','actor-02','actor-02',
       TRUE,FALSE,TRUE,FALSE,TRUE,NULL,FALSE,NULL),
      ('Q03','CHANGE','DQ-AMOUNT-PRESERVATION','v2',
       'CRITICAL','owner-03','approver-03',
       FALSE,FALSE,TRUE,TRUE,TRUE,NULL,FALSE,NULL),
      ('Q04','RETIRE','DQ-AMOUNT-PRESERVATION','v1',
       'CRITICAL','owner-04','approver-04',
       TRUE,FALSE,TRUE,FALSE,TRUE,NULL,FALSE,NULL),
      ('Q05','RETIRE','DQ-LEGACY-CHANNEL','v1',
       'WARN','owner-05','approver-05',
       TRUE,FALSE,TRUE,FALSE,TRUE,NULL,FALSE,NULL),
      ('Q06','EMERGENCY_PAUSE','DQ-REF-CUSTOMER','v1',
       'CRITICAL','owner-06','approver-06',
       TRUE,FALSE,TRUE,FALSE,TRUE,'INC-SYN-006',TRUE,
       TIMESTAMPTZ '2026-12-10 10:00:00+00'),
      ('Q07','NEW','DQ-SOURCE-PRESENCE','v1',
       'CRITICAL',NULL,'approver-07',
       TRUE,FALSE,TRUE,FALSE,TRUE,NULL,FALSE,NULL),
      ('Q08','NEW','DQ-EMAIL-DOMAIN','v1',
       'WARN','owner-08','approver-08',
       TRUE,TRUE,FALSE,FALSE,TRUE,NULL,FALSE,NULL),
      ('Q09','CHANGE','DQ-UNIQUE-ORDER','v2',
       'CRITICAL','owner-09','approver-09',
       TRUE,FALSE,TRUE,TRUE,TRUE,NULL,FALSE,NULL),
      ('Q10','RETIRE','DQ-TIMELINESS','v1',
       'WARN','owner-10','approver-10',
       TRUE,FALSE,TRUE,FALSE,FALSE,NULL,FALSE,NULL)
),
reviews AS (
    SELECT
      r.*,
      TRUE::boolean AS steward_reviewed,
      TRUE::boolean AS engineering_reviewed,
      TRUE::boolean AS rollout_ready,
      TRUE::boolean AS consumer_impact_reviewed,
      TRUE::boolean AS history_retention_ready
    FROM requests AS r
),
evaluated AS (
    SELECT
      r.*,
      CASE
        WHEN r.owner_id IS NULL OR btrim(r.owner_id)=''
          THEN 'BLOCK_OWNER'
        WHEN r.approver_id IS NULL
          OR btrim(r.approver_id)=''
          OR r.owner_id=r.approver_id
          THEN 'BLOCK_SELF_APPROVAL'
        WHEN NOT r.steward_reviewed
          OR NOT r.engineering_reviewed
          OR NOT r.consumer_impact_reviewed
          OR NOT r.history_retention_ready
          THEN 'BLOCK_REQUIRED_REVIEWS'
        WHEN NOT r.tests_pass
          THEN 'BLOCK_TESTS'
        WHEN r.privacy_required AND NOT r.privacy_approved
          THEN 'BLOCK_PRIVACY'
        WHEN r.change_action IN ('NEW','CHANGE')
          AND NOT r.rollout_ready
          THEN 'BLOCK_ROLLOUT'
        WHEN r.change_action='CHANGE'
          AND r.risk='CRITICAL'
          AND NOT r.replacement_verified
          THEN 'BLOCK_REPLACEMENT_PLAN'
        WHEN r.change_action='RETIRE'
          AND r.risk='CRITICAL'
          AND NOT r.replacement_verified
          THEN 'BLOCK_CRITICAL_REPLACEMENT'
        WHEN r.change_action='RETIRE'
          AND NOT r.consumers_notified
          THEN 'BLOCK_CONSUMER_NOTICE'
        WHEN r.change_action='EMERGENCY_PAUSE'
          AND (
            r.emergency_incident_id IS NULL
            OR btrim(r.emergency_incident_id)=''
            OR NOT r.fallback_ready
            OR r.emergency_expires_at IS NULL
            OR r.emergency_expires_at <= s.as_of
            OR r.emergency_expires_at > s.as_of + s.max_pause
          )
          THEN 'BLOCK_EMERGENCY_SAFEGUARDS'
        WHEN r.change_action='NEW'
          THEN 'APPROVE_NEW'
        WHEN r.change_action='CHANGE'
          THEN 'APPROVE_CHANGE'
        WHEN r.change_action='RETIRE'
          THEN 'APPROVE_RETIRE'
        WHEN r.change_action='EMERGENCY_PAUSE'
          THEN 'APPROVE_EMERGENCY_PAUSE'
        ELSE 'BLOCK_UNSUPPORTED_ACTION'
      END AS actual_decision
    FROM reviews AS r
    CROSS JOIN settings AS s
),
expected(request_id, expected_decision) AS (
    VALUES
      ('Q01'::text,'APPROVE_NEW'::text),
      ('Q02','BLOCK_SELF_APPROVAL'),
      ('Q03','BLOCK_TESTS'),
      ('Q04','BLOCK_CRITICAL_REPLACEMENT'),
      ('Q05','APPROVE_RETIRE'),
      ('Q06','APPROVE_EMERGENCY_PAUSE'),
      ('Q07','BLOCK_OWNER'),
      ('Q08','BLOCK_PRIVACY'),
      ('Q09','APPROVE_CHANGE'),
      ('Q10','BLOCK_CONSUMER_NOTICE')
),
compared AS (
    SELECT
      e.request_id,e.change_action,e.rule_id,e.candidate_version,
      e.risk,e.expected_decision,evaluated.actual_decision
    FROM (
      SELECT r.request_id,r.change_action,r.rule_id,
             r.candidate_version,r.risk,x.expected_decision
      FROM requests AS r
      JOIN expected AS x USING(request_id)
    ) AS e
    JOIN evaluated
      ON evaluated.request_id=e.request_id
)
SELECT
    request_id,change_action,rule_id,candidate_version,risk,
    expected_decision,actual_decision,
    CASE WHEN expected_decision=actual_decision
         THEN 'MATCH' ELSE 'MISMATCH'
    END AS oracle_check,
    COUNT(*) OVER () AS total_requests,
    COUNT(*) FILTER (
      WHERE actual_decision LIKE 'APPROVE_%'
    ) OVER () AS eligible_requests,
    COUNT(*) FILTER (
      WHERE actual_decision LIKE 'BLOCK_%'
    ) OVER () AS blocked_requests,
    COUNT(*) FILTER (
      WHERE expected_decision<>actual_decision
    ) OVER () AS oracle_mismatches
FROM compared
ORDER BY request_id;
```

### 9.2. Kết quả dự kiến và cách đọc

| Request | Actual decision theo policy | Oracle |
|---|---|---|
| Q01 | APPROVE_NEW | MATCH |
| Q02 | BLOCK_SELF_APPROVAL | MATCH |
| Q03 | BLOCK_TESTS | MATCH |
| Q04 | BLOCK_CRITICAL_REPLACEMENT | MATCH |
| Q05 | APPROVE_RETIRE | MATCH |
| Q06 | APPROVE_EMERGENCY_PAUSE | MATCH |
| Q07 | BLOCK_OWNER | MATCH |
| Q08 | BLOCK_PRIVACY | MATCH |
| Q09 | APPROVE_CHANGE | MATCH |
| Q10 | BLOCK_CONSUMER_NOTICE | MATCH |

Các cột thống kê **lặp trên cả 10 dòng**, mỗi dòng dự kiến ghi:

```text
total_requests    = 10
eligible_requests = 4
blocked_requests  = 6
oracle_mismatches = 0
```

**Không SUM các cột window statistics** trên 10 dòng để báo có 100 requests. Nếu cần tóm tắt chỉ một hàng, query `SELECT DISTINCT` đúng tập các cột global hoặc gom từ CTE `compared` vào một `GROUP BY` duy nhất.

### 9.3. Điểm nguy hiểm khi chỉ lưu kết quả PASS/BLOCK

Code `CASE` dùng dữ liệu đầu vào **đã chuẩn hóa và mặc định đáng tin** theo fixture. Trong production, nó chưa kiểm được:

- Identity của `owner_id/approver_id` có thật và có quyền approve rule/scope đó hay không.
- Steward/engineering review có chữ ký, được ban hành trước as-of và không bị thu hồi.
- Tests có chạy với đúng candidate code/rule version, input/reference snapshots và negative controls không.
- Privacy classification có đúng, evidence đã được review theo policy hay không.
- Replacement thực sự đang ACTIVE và bao phủ đúng nguồn/tenant/dimension chứ không phải một flag từ requester.
- Consumer notices có được nhận và acknowledge theo hợp đồng, không chỉ nhấn nút “đã gửi”.
- Emergency incident còn mở, fallback đang thực thi, rule pause mode và watchdog expiry đã được triển khai.
- Effective intervals có chồng lấn bản enforcing hoặc để hổng coverage.

**Vì vậy `APPROVE_*` là kết quả của một “policy simulation gate”, không phải approval event có hiệu lực.** Một workflow thật phải kiểm các bằng chứng này và ghi signed decision trước khi chuyển lifecycle sang `APPROVED`.

### 9.4. Bảo vệ trước missing values và action lạ

Trong golden fixture, mọi Boolean đều không null. Với dữ liệu thật, các cột `tests_pass,steward_reviewed,replacement_verified` thiếu phải là **UNKNOWN/BLOCK**, không tự `COALESCE(NULL,TRUE)`. PostgreSQL dùng three-valued logic: `NOT NULL` vẫn là NULL; các nhánh `WHEN` chỉ chạy nếu biểu thức TRUE. Vì thế nên:

- Đặt `NOT NULL` và default **false/UNKNOWN** trên cờ điều kiện, không default true.
- Hoặc kiểm `IS NOT TRUE` thay cho `NOT boolean` ở các required gates.
- Kiểm action thuộc allowlist và risk thuộc taxonomy đã version hóa.
- Ghi primary + all failed gates, không chỉ CASE branch đầu.
- Xác định behavior khi một external approval service không sẵn: **HOLD/NOT_VERIFIED**, không phê duyệt ngầm.

Trong ví dụ, các review flags được cố tình tạo bằng `TRUE` để tập trung vào sáu failure reasons khác nhau. Nếu copy thẳng CTE `reviews` vào production sẽ tạo **lỗ hổng approval nghiêm trọng**.

### 9.5. Phân biệt quyết định và áp dụng vào runtime

Một query kiểm rule registry khi triển khai cần so:

```sql
-- Minh họa bảng hợp đồng production, KHÔNG phụ thuộc CTE.
SELECT
    rule_id,rule_version,scope_key,
    governance_decision,
    desired_effective_at,
    runtime_state,
    deployed_build_digest,
    last_successful_evaluation_at
FROM dq_rule_registry
WHERE change_request_id=:request_id;
```

Nếu `governance_decision=APPROVED` nhưng `runtime_state=NOT_DEPLOYED`, phải xử lý `APPROVED_NOT_ACTIVE` hoặc escalation theo SLA; không tự đánh dấu `ACTIVE`. Khi retired, verify bản cũ không còn **enforcing** ở scope mới nhưng history vẫn queryable. Khi emergency paused, kiểm expiry/fallback/coverage thay vì chỉ nhìn Boolean `enabled=false`.

## 10. Java 17: một policy engine có expected oracle độc lập

Ví dụ Java sau **không truy cập hệ thống thật, không deploy và không thay registry**. Nó mô phỏng 10 requests, dùng thời gian cố định để có thể chạy lại, trả primary decision code và so **exact per-request oracle**. Đây là unit-test của logic quyết định, **không** thay IAM/signature/approval evidence của tổ chức.

### 10.1. Các type nên tách riêng

- `Action`: NEW, CHANGE, RETIRE, EMERGENCY_PAUSE.
- `Risk`: WARN hoặc CRITICAL theo taxonomy của fixture.
- `Request`: candidate change và **các facts được giả định đã xác thực**, không chứa raw production data.
- `DecisionCode`: outcome primary được version hóa.
- `Decision`: `requestId,code`; production còn cần all failed gates, reviewer evidence, policy version, observed time.
- `evaluate`: pure function theo `Request + asOf`, có thể kiểm test oracle độc lập.

**Một quyết định “APPROVE” từ chương trình không có side effect.** Production flow khác phải kiểm authorized approval event trước khi áp lệnh activation/retirement.

### 10.2. Chương trình `RuleGovernanceDemo.java` (JDK 17 thuần)

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RuleGovernanceDemo {
    private static final Instant AS_OF =
        Instant.parse("2026-12-10T09:00:00Z");
    private static final Duration MAX_PAUSE =
        Duration.ofHours(2);

    public enum Action {
        NEW, CHANGE, RETIRE, EMERGENCY_PAUSE
    }
    public enum Risk { WARN, CRITICAL }

    public enum DecisionCode {
        BLOCK_OWNER,
        BLOCK_SELF_APPROVAL,
        BLOCK_REQUIRED_REVIEWS,
        BLOCK_TESTS,
        BLOCK_PRIVACY,
        BLOCK_ROLLOUT,
        BLOCK_REPLACEMENT_PLAN,
        BLOCK_CRITICAL_REPLACEMENT,
        BLOCK_CONSUMER_NOTICE,
        BLOCK_EMERGENCY_SAFEGUARDS,
        APPROVE_NEW,
        APPROVE_CHANGE,
        APPROVE_RETIRE,
        APPROVE_EMERGENCY_PAUSE
    }

    public record Request(
        String requestId,
        Action action,
        String ruleId,
        String candidateVersion,
        Risk risk,
        String ownerId,
        String approverId,
        boolean testsPass,
        boolean privacyRequired,
        boolean privacyApproved,
        boolean replacementVerified,
        boolean consumerNotified,
        String emergencyIncidentId,
        boolean fallbackReady,
        Instant emergencyExpiresAt,
        boolean stewardReviewed,
        boolean engineeringReviewed,
        boolean rolloutReady,
        boolean consumerImpactReviewed,
        boolean historyRetentionReady
    ) {}

    public record Decision(
        String requestId,
        DecisionCode code
    ) {}

    private RuleGovernanceDemo() {}

    // Tạo một fixture, KHÔNG ghi approval events thật.
    // 5 flags cuối là true như giả định ở mục 7.1.
    private static Request fixture(
        String id, Action action,
        String ruleId, String version, Risk risk,
        String owner, String approver,
        boolean testsPass,
        boolean privacyRequired,
        boolean privacyApproved,
        boolean replacementVerified,
        boolean consumerNotified,
        String incidentId,
        boolean fallbackReady,
        Instant emergencyExpiresAt
    ) {
        return new Request(
            id,action,ruleId,version,risk,
            owner,approver,
            testsPass,privacyRequired,privacyApproved,
            replacementVerified,consumerNotified,
            incidentId,fallbackReady,emergencyExpiresAt,
            true,true,true,true,true
        );
    }

    public static List<Request> goldenRequests() {
        return List.of(
            fixture("Q01",Action.NEW,
                "DQ-REQUIRED-CUSTOMER","v1",Risk.CRITICAL,
                "owner-01","approver-01",
                true,false,true,false,true,
                null,false,null),
            fixture("Q02",Action.CHANGE,
                "DQ-NULL-RATE","v2",Risk.WARN,
                "actor-02","actor-02",
                true,false,true,false,true,
                null,false,null),
            fixture("Q03",Action.CHANGE,
                "DQ-AMOUNT-PRESERVATION","v2",Risk.CRITICAL,
                "owner-03","approver-03",
                false,false,true,true,true,
                null,false,null),
            fixture("Q04",Action.RETIRE,
                "DQ-AMOUNT-PRESERVATION","v1",Risk.CRITICAL,
                "owner-04","approver-04",
                true,false,true,false,true,
                null,false,null),
            fixture("Q05",Action.RETIRE,
                "DQ-LEGACY-CHANNEL","v1",Risk.WARN,
                "owner-05","approver-05",
                true,false,true,false,true,
                null,false,null),
            fixture("Q06",Action.EMERGENCY_PAUSE,
                "DQ-REF-CUSTOMER","v1",Risk.CRITICAL,
                "owner-06","approver-06",
                true,false,true,false,true,
                "INC-SYN-006",true,
                Instant.parse("2026-12-10T10:00:00Z")),
            fixture("Q07",Action.NEW,
                "DQ-SOURCE-PRESENCE","v1",Risk.CRITICAL,
                null,"approver-07",
                true,false,true,false,true,
                null,false,null),
            fixture("Q08",Action.NEW,
                "DQ-EMAIL-DOMAIN","v1",Risk.WARN,
                "owner-08","approver-08",
                true,true,false,false,true,
                null,false,null),
            fixture("Q09",Action.CHANGE,
                "DQ-UNIQUE-ORDER","v2",Risk.CRITICAL,
                "owner-09","approver-09",
                true,false,true,true,true,
                null,false,null),
            fixture("Q10",Action.RETIRE,
                "DQ-TIMELINESS","v1",Risk.WARN,
                "owner-10","approver-10",
                true,false,true,false,false,
                null,false,null)
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    // Hàm thuần: không gọi production, không cấp quyền,
    // không kích hoạt hay ngừng bất kỳ một rule thật nào.
    public static Decision evaluate(Request r, Instant asOf) {
        Objects.requireNonNull(r);
        Objects.requireNonNull(asOf);
        Objects.requireNonNull(r.action());
        Objects.requireNonNull(r.risk());
        if (blank(r.requestId()) || blank(r.ruleId())
            || blank(r.candidateVersion())) {
            throw new IllegalArgumentException(
                "MALFORMED_REQUEST_ENVELOPE");
        }

        DecisionCode result;
        if (blank(r.ownerId())) {
            result = DecisionCode.BLOCK_OWNER;
        } else if (blank(r.approverId())
            || r.ownerId().equals(r.approverId())) {
            result = DecisionCode.BLOCK_SELF_APPROVAL;
        } else if (!r.stewardReviewed()
            || !r.engineeringReviewed()
            || !r.consumerImpactReviewed()
            || !r.historyRetentionReady()) {
            result = DecisionCode.BLOCK_REQUIRED_REVIEWS;
        } else if (!r.testsPass()) {
            result = DecisionCode.BLOCK_TESTS;
        } else if (r.privacyRequired()
            && !r.privacyApproved()) {
            result = DecisionCode.BLOCK_PRIVACY;
        } else if (
            (r.action()==Action.NEW ||
             r.action()==Action.CHANGE)
             && !r.rolloutReady()) {
            result = DecisionCode.BLOCK_ROLLOUT;
        } else if (r.action()==Action.CHANGE
            && r.risk()==Risk.CRITICAL
            && !r.replacementVerified()) {
            result = DecisionCode.BLOCK_REPLACEMENT_PLAN;
        } else if (r.action()==Action.RETIRE
            && r.risk()==Risk.CRITICAL
            && !r.replacementVerified()) {
            result = DecisionCode.BLOCK_CRITICAL_REPLACEMENT;
        } else if (r.action()==Action.RETIRE
            && !r.consumerNotified()) {
            result = DecisionCode.BLOCK_CONSUMER_NOTICE;
        } else if (r.action()==Action.EMERGENCY_PAUSE
            && (
                blank(r.emergencyIncidentId())
                || !r.fallbackReady()
                || r.emergencyExpiresAt()==null
                || !r.emergencyExpiresAt().isAfter(asOf)
                || Duration.between(
                    asOf,r.emergencyExpiresAt()
                    ).compareTo(MAX_PAUSE)>0
            )) {
            result = DecisionCode.BLOCK_EMERGENCY_SAFEGUARDS;
        } else {
            result = switch (r.action()) {
                case NEW -> DecisionCode.APPROVE_NEW;
                case CHANGE -> DecisionCode.APPROVE_CHANGE;
                case RETIRE -> DecisionCode.APPROVE_RETIRE;
                case EMERGENCY_PAUSE ->
                    DecisionCode.APPROVE_EMERGENCY_PAUSE;
            };
        }
        return new Decision(r.requestId(),result);
    }

    // Oracle được viết từ yêu cầu của golden dataset.
    // KHÔNG tự lấy output evaluate() làm expected.
    public static Map<String,DecisionCode> oracle() {
        return Map.of(
            "Q01",DecisionCode.APPROVE_NEW,
            "Q02",DecisionCode.BLOCK_SELF_APPROVAL,
            "Q03",DecisionCode.BLOCK_TESTS,
            "Q04",DecisionCode.BLOCK_CRITICAL_REPLACEMENT,
            "Q05",DecisionCode.APPROVE_RETIRE,
            "Q06",DecisionCode.APPROVE_EMERGENCY_PAUSE,
            "Q07",DecisionCode.BLOCK_OWNER,
            "Q08",DecisionCode.BLOCK_PRIVACY,
            "Q09",DecisionCode.APPROVE_CHANGE,
            "Q10",DecisionCode.BLOCK_CONSUMER_NOTICE
        );
    }

    public static void main(String[] args) {
        List<Request> requests = goldenRequests();
        Map<String,DecisionCode> expected = oracle();
        Set<String> seenIds = new HashSet<>();
        List<Decision> actual = new ArrayList<>();

        for (Request r : requests) {
            if (!seenIds.add(r.requestId())) {
                throw new IllegalStateException(
                    "DUPLICATE_REQUEST_ID");
            }
            Decision d = evaluate(r,AS_OF);
            if (expected.get(d.requestId())!=d.code()) {
                throw new IllegalStateException(
                    "ORACLE_MISMATCH: " + d.requestId()
                    + " expected=" + expected.get(d.requestId())
                    + " actual=" + d.code());
            }
            actual.add(d);
        }

        long eligible = actual.stream()
            .filter(d -> d.code().name().startsWith("APPROVE_"))
            .count();
        long blocked = actual.stream()
            .filter(d -> d.code().name().startsWith("BLOCK_"))
            .count();
        long distinctDecisionCodes = actual.stream()
            .map(Decision::code).distinct().count();

        if (requests.size()!=10 || expected.size()!=10
            || actual.size()!=10 || eligible!=4
            || blocked!=6 || distinctDecisionCodes!=10) {
            throw new IllegalStateException(
                "GOVERNANCE_CONTROL_TOTAL_MISMATCH");
        }

        actual.stream()
            .sorted(Comparator.comparing(Decision::requestId))
            .forEach(d -> System.out.println(
                d.requestId()+" -> "+d.code()));

        System.out.println(
            "PASS: requests=10, eligible=4, blocked=6,"
            + " oracle_mismatches=0, deployed=0, retired=0");
    }
}
```

### 10.3. Cách chạy và expected output

Trên máy có JDK 17, lưu thành `RuleGovernanceDemo.java` rồi:

```text
javac RuleGovernanceDemo.java
java RuleGovernanceDemo
```

Kết quả **dự kiến theo logic mã minh họa**:

```text
Q01 -> APPROVE_NEW
Q02 -> BLOCK_SELF_APPROVAL
Q03 -> BLOCK_TESTS
Q04 -> BLOCK_CRITICAL_REPLACEMENT
Q05 -> APPROVE_RETIRE
Q06 -> APPROVE_EMERGENCY_PAUSE
Q07 -> BLOCK_OWNER
Q08 -> BLOCK_PRIVACY
Q09 -> APPROVE_CHANGE
Q10 -> BLOCK_CONSUMER_NOTICE
PASS: requests=10, eligible=4, blocked=6, oracle_mismatches=0, deployed=0, retired=0
```

Đây **không phải xác nhận Java đã được compile/chạy trong giai đoạn biên soạn**, và việc Java in `PASS` **không chứng minh tài khoản/approval thật hợp lệ**. Bước QA chuyên biệt sẽ kiểm thực thi và học thuật; tổ chức muốn dùng thật phải bổ sung IAM, signed approvals, durable events, policy version và audit.

### 10.4. Bài học từ cách thiết kế hàm pure decision

**Một** hàm quyết định thuần thuận tiện vì:

- Không cần kết nối production để kiểm positive/negative cases.
- Cùng input facts/policy/as-of đưa ra cùng primary decision.
- Mỗi policy branch có thể bị mutation test tắt để xem oracle bắt regression.
- Có thể ghi decision/evidence version để replay/kiểm audit độc lập.
- Thay code version không tự thay rule runtime state; actuation là bước riêng.

Nhưng production cần **nguồn facts đáng tin**: nếu người đề xuất có thể tự đặt `stewardReviewed=true` hoặc `replacementVerified=true` thì policy engine bị qua mặt dù Java logic hoàn hảo.

### 10.5. Các negative tests nên bổ sung

| Mutation / tình huống | Kỳ vọng |
|---|---|
| Q06 `emergencyExpiresAt=2026-12-10T12:00:00Z` (3 giờ sau as-of). | `BLOCK_EMERGENCY_SAFEGUARDS`. |
| Q06 `fallbackReady=false`. | `BLOCK_EMERGENCY_SAFEGUARDS`. |
| Q06 không có incident ID. | `BLOCK_EMERGENCY_SAFEGUARDS`. |
| Q05 thiếu consumer notice. | `BLOCK_CONSUMER_NOTICE`. |
| Q04 bổ sung verified replacement và các điều kiện khác không đổi. | `APPROVE_RETIRE` trong model; runtime vẫn cần cutover evidence. |
| Q03 sửa tests false→true, giữ verified replacement. | `APPROVE_CHANGE` trong model. |
| Q08 privacy false→true và classification vẫn yêu cầu review. | `APPROVE_NEW` sau khi có bằng chứng ký thật; trong fixture chỉ đổi flag. |
| Q01 thiếu steward review. | `BLOCK_REQUIRED_REVIEWS`. |
| Q09 thiếu rollout plan. | `BLOCK_ROLLOUT`. |
| Q02 đổi approver thành một reviewer có quyền khác owner. | `APPROVE_CHANGE` cho WARN trong fixture. |
| Hai requests dùng cùng request ID nhưng payload khác. | `REQUEST_ID_CONFLICT`, không ghi đè silently. |
| Reviewer đã bị revoke trước effective time. | HOLD/BLOCK cho approval bị mất hiệu lực. |
| Action lạ hoặc risk không được nhận diện. | Không APPROVE; validate envelope/policy taxonomy. |

**Đừng sửa oracle đồng thời với bug để tạo build xanh.** Với Q03, nếu test fail phải sửa rule hoặc test setup có căn cứ, chứ không đổi expected `BLOCK_TESTS` thành `APPROVE_CHANGE` cho phù hợp output lỗi.

### 10.6. SQL–Java parity cần so gì?

Không chỉ đối chiếu `4 approvals` và `6 blocks`; hai hệ thống có thể đều 4/6 nhưng Q04 bị duyệt sai và Q05 bị chặn sai, tạo nguy cơ lớn. So:

```text
request_id
change_action
rule_id + rule_version
primary_decision_code
all_failed_gate_ids (nếu có)
policy_version + evaluation_as_of
approval identity/scope evidence (trên hệ thống thật)
```

Với golden suite, **exact oracle agreement = 10/10** và thiếu/thừa decision codes bằng0. Một request được phê duyệt sai critical-retirement **không thể được bù** bằng một request WARN vô tình bị chặn để giữ tổng count.

## 11. Thiết kế dữ liệu quản trị: rule registry, approval ledger và runtime evidence

### 11.1. Đừng ghi đè một trường `enabled` duy nhất

Nếu hệ thống chỉ có:

```text
rule_id = DQ-REQUIRED-CUSTOMER
enabled = false
```

thì khi incident xảy ra không thể biết rule bị vô hiệu vì:

- Đang DRAFT, chưa được duyệt.
- Đã APPROVED nhưng chưa deploy.
- Có lịch effective từ ngày mai.
- Đang EMERGENCY_PAUSED có expiry.
- Đã RETIRED có replacement.
- Code runner bị lỗi và không thực thi mặc dù registry ghi ACTIVE.
- Đã disable notification nhưng evaluation vẫn chạy.

Một rule registry tốt tách **định nghĩa**, **yêu cầu thay đổi**, **quyết định**, **desired state**, **observed runtime state**, **exception** và **historical evaluations**. Nếu dùng một cờ `enabled` để suy mọi trạng thái, dashboard có thể đưa ra kết luận sai về data coverage.

### 11.2. Sáu đối tượng dữ liệu cơ bản

| Đối tượng | Grain / khóa | Bảo đảm gì? |
|---|---|---|
| **Rule definition** | `rule_id,rule_version,scope_version` | Predicate, dimension, impact, severity và schema phiên bản bất biến. |
| **Change request** | `request_id,request_revision` | Ai xin NEW/CHANGE/RETIRE/PAUSE, vì sao và evidence nào. |
| **Review/approval event** | `decision_event_id` | Người phê duyệt có quyền tại thời điểm nào, policy version và verdict gì. |
| **Activation interval** | `scope,rule_id,rule_version,mode,effective interval` | Phiên bản được phép thực thi/shadow/enforce vào lúc nào. |
| **Runtime attestation** | `deployment_id,rule_version,runner_id,observed_at` | Build nào thực sự đang đánh giá và publication gate ra sao. |
| **Exception/waiver** | `exception_id,scope,effective interval` | Trường hợp nào được miễn blocking hoặc tạm dừng, đến khi nào, ai chịu trách nhiệm. |

Historical DQ evaluations/findings và data lineage giữ **grain riêng** theo dataset/rule/window/record/snapshot. Rule registry không nên chứa raw customer payloads; chỉ lưu references có quyền truy cập tới evidence store.

### 11.3. PostgreSQL DDL minh họa

Các câu `CREATE TABLE` sau là **thiết kế tham khảo**, không chạy trong quá trình viết bài. Production cần triển khai IAM/RLS, constraints, migrations, event signatures, retention và transaction control đầy đủ.

```sql
CREATE TABLE dq_rule_definitions (
    rule_id            text NOT NULL,
    rule_version       text NOT NULL,
    scope_key          text NOT NULL,
    dimension          text NOT NULL,
    severity           text NOT NULL,
    population_ref     text NOT NULL,
    predicate_ref      text NOT NULL,
    definition_digest  text NOT NULL,
    created_at         timestamptz NOT NULL,
    PRIMARY KEY (rule_id,rule_version,scope_key)
);

CREATE TABLE dq_change_requests (
    request_id         text PRIMARY KEY,
    action             text NOT NULL,
    rule_id            text NOT NULL,
    candidate_version  text NOT NULL,
    scope_key          text NOT NULL,
    request_revision   bigint NOT NULL,
    proposed_by        text NOT NULL,
    owner_id           text,
    lifecycle          text NOT NULL,
    risk_level         text NOT NULL,
    proposal_digest    text NOT NULL,
    evidence_ref       text NOT NULL,
    created_at         timestamptz NOT NULL,
    updated_at         timestamptz NOT NULL,
    CHECK (request_revision > 0)
);

CREATE TABLE dq_change_decision_events (
    event_id            text PRIMARY KEY,
    request_id          text NOT NULL
                        REFERENCES dq_change_requests(request_id),
    request_revision    bigint NOT NULL,
    policy_version      text NOT NULL,
    actor_id            text NOT NULL,
    actor_role          text NOT NULL,
    decision_code       text NOT NULL,
    decision_at         timestamptz NOT NULL,
    evidence_digest     text NOT NULL,
    authority_ref       text NOT NULL,
    previous_event_id   text,
    CHECK (request_revision > 0)
);

CREATE TABLE dq_rule_activation_intervals (
    activation_id       text PRIMARY KEY,
    rule_id             text NOT NULL,
    rule_version        text NOT NULL,
    scope_key           text NOT NULL,
    mode                text NOT NULL,
    effective_from      timestamptz NOT NULL,
    effective_to        timestamptz,
    change_request_id   text NOT NULL
                        REFERENCES dq_change_requests(request_id),
    deployment_id       text,
    applied_at          timestamptz,
    CHECK (mode IN ('SHADOW','ENFORCING')),
    CHECK (
        effective_to IS NULL OR effective_to > effective_from
    )
);

CREATE TABLE dq_rule_runtime_attestations (
    attestation_id     text PRIMARY KEY,
    activation_id      text NOT NULL
                       REFERENCES dq_rule_activation_intervals(
                           activation_id
                       ),
    runner_id          text NOT NULL,
    build_digest       text NOT NULL,
    rule_digest        text NOT NULL,
    source_snapshot_ref text,
    last_successful_evaluation_at timestamptz,
    observed_at        timestamptz NOT NULL,
    runtime_state      text NOT NULL
);

CREATE TABLE dq_rule_exceptions (
    exception_id       text PRIMARY KEY,
    rule_id            text NOT NULL,
    rule_version       text NOT NULL,
    scope_key          text NOT NULL,
    exception_kind     text NOT NULL,
    reason_ref         text NOT NULL,
    incident_ref       text,
    approved_by        text NOT NULL,
    effective_from     timestamptz NOT NULL,
    expires_at         timestamptz NOT NULL,
    fallback_ref       text,
    revoked_at         timestamptz,
    CHECK (expires_at > effective_from)
);
```

**Thiết kế này chưa tự bảo đảm**:

- Không trùng effective interval cho hai ENFORCING versions cùng scope.
- `approved_by` thực sự có quyền và khác requester.
- Decision events không thể bị UPDATE/DELETE bởi tài khoản có quyền cao.
- Exception không vượt thời lượng tối đa hoặc owner/approver không thể giả mạo.
- Deployment attestation không giả, runtime rule đúng predicate digest.
- Scope key có bản mã hóa canonical, không va chạm giữa tenants.

Vì vậy cần **immutable append-only event policy, RLS/ACL, authenticated approvals, exclusion constraint/serializable transaction và reconciler**. Một DDL có primary keys chỉ là một lớp bảo vệ, không thay governance control plane.

### 11.4. Kiểm chồng lấn ENFORCING versions

Một rule có thể chạy SHADOW v2 cùng ENFORCING v1, nhưng không thể vô tình chạy **hai ENFORCING versions** cùng source/scope/time theo policy của bài:

```sql
-- CTE độc lập: hai intervals minh họa cho cùng rule/scope.
-- V1 kết thúc lúc 12:00, V2 bắt đầu lúc 11:55 => overlap 5 phút.
WITH active_intervals(
    rule_id,scope_key,rule_version,mode,
    effective_from,effective_to
) AS (
    VALUES
      ('DQ-UNIQUE-ORDER'::text,'training/orders'::text,
       'v1'::text,'ENFORCING'::text,
       TIMESTAMPTZ '2026-12-11 00:00:00+00',
       TIMESTAMPTZ '2026-12-11 12:00:00+00'),
      ('DQ-UNIQUE-ORDER','training/orders','v2','ENFORCING',
       TIMESTAMPTZ '2026-12-11 11:55:00+00',
       NULL::timestamptz)
)
SELECT
    a.rule_id,a.scope_key,
    a.rule_version AS version_a,
    b.rule_version AS version_b,
    GREATEST(a.effective_from,b.effective_from)
      AS overlap_starts_at,
    LEAST(
      COALESCE(a.effective_to,'infinity'::timestamptz),
      COALESCE(b.effective_to,'infinity'::timestamptz)
    ) AS overlap_ends_at
FROM active_intervals AS a
JOIN active_intervals AS b
  ON a.rule_id=b.rule_id
 AND a.scope_key=b.scope_key
 AND a.rule_version<b.rule_version
WHERE a.mode='ENFORCING'
  AND b.mode='ENFORCING'
  AND a.effective_from
      < COALESCE(b.effective_to,'infinity'::timestamptz)
  AND b.effective_from
      < COALESCE(a.effective_to,'infinity'::timestamptz);
```

Kết quả: một dòng cảnh báo **v1/v2 overlap từ 11:55 đến 12:00 UTC**. Nếu đổi `v2.effective_from` thành12:00, hai intervals **kề nhau theo quy ước nửa mở** `[start,end)` và query không báo overlap.

**Query phát hiện không thay unique constraint an toàn trước concurrent updates.** Production có thể dùng PostgreSQL `EXCLUDE USING gist` trên scope và `tstzrange` với `btree_gist` hoặc transaction khóa scope/serializable, rồi verify runtime attestation. Không tạo 2 active versions xong mới dựa dashboard phát hiện.

### 11.5. Approval event phải liên kết tới proposal revision cụ thể

Giả sử Q09 request revision1 đã được duyệt cho predicate “unique per tenant”, nhưng trước khi deploy, proposer sửa thành “unique toàn tổ chức” và tăng revision2. **Approval của revision1 không có hiệu lực cho revision2**.

```text
Q09 rev1:
  proposal_digest=hash-A
  approved_at=2026-12-10T09:00Z
  decision=APPROVED_FOR_REV1

Q09 rev2:
  proposal_digest=hash-B
  decision=REVIEW_REQUIRED
```

Một cơ chế an toàn cần so `request_id,request_revision,proposal_digest,rule_definition_digest,policy_version,approval identity` trước deployment. Nếu một field logic thay đổi sau approval, quay lại review/approve theo policy, không giữ nhãn APPROVED cho một payload mới.

### 11.6. Không xóa approvals và findings khi retirement

Khi retire v1, vẫn phải truy lại:

```text
who requested retirement and why
who reviewed / approved which proposal revision
which rule/build version was active at each window
what DQ evaluations/findings were produced under v1
which consumers received the retirement notice
what replacement/exception was verified
when the runtime actually stopped enforcing v1
when the rule catalog was archived
```

Phục vụ RCA, audit và tái hiện đúng historical decisions, không phục vụ việc ghi đè v1 thành v2 trong quá khứ. Nếu retention/privacy policy yêu cầu xóa một số raw evidence, có thể giữ metadata có kiểm soát và ghi `EVIDENCE_EXPIRED`; không tự giả đã giữ đầy đủ dữ liệu.

## 12. Triển khai thay đổi an toàn: từ shadow đến retirement

### 12.1. Quy trình activation của NEW/CHANGE

1. **Approved proposal revision:** owner/reviewer/signer và proof of tests được xác nhận.
2. **Freeze artifacts:** build digest, schema/rule version, reference snapshot và config.
3. **Shadow chạy riêng:** evaluator v2 ghi outcomes mới nhưng **không** chặn dữ liệu, không gửi duplicate customer notifications theo policy.
4. **Compare v1/v2:** cùng snapshots/population/cutoff, so reason codes, false positives, per-tenant coverage, latency và resource cost.
5. **Canary rollout:** chỉ scope có giới hạn, có owner/monitor/stop criteria, không làm rơi expected partitions.
6. **Effective cutover:** cho đúng một ENFORCING version mỗi scope/time; ghi activation event và version end/start.
7. **Runtime verification:** runner digest/version, heartbeat, actual rule evaluations, source presence và consumer outputs.
8. **Post-activation watch:** kiểm unexpected FAIL/PASS, missing coverage, quarantine rate, false alerts và business impact.
9. **Rollback nếu cần:** versioned change, không xóa current/old findings; có compensating corrections nếu dữ liệu đã publish.
10. **Close change:** signed evidence, actual cutover timestamps, owner acknowledgement, orphan/overlap checks.

**Shadow không phải giá trị chất lượng của dữ liệu sản xuất đã được áp dụng:** shadow outcomes có thể được lưu để so, nhưng không được trộn với official enforcement results rồi tính số findings gấp đôi.

### 12.2. Thí nghiệm differential testing

Rule v1: `quantity > 0`. Rule v2 đề xuất: `quantity >= 0`. Chạy trên bốn quantity giả:

| Quantity | v1 | v2 | Delta |
|---:|---|---|---|
| −1 | FAIL | FAIL | Không đổi. |
| 0 | **FAIL** | **PASS** | Mở rộng dữ liệu được chấp nhận. |
| 1 | PASS | PASS | Không đổi. |
| 2 | PASS | PASS | Không đổi. |

Đây là **hành vi quan trọng cần được business owner chấp thuận**, không được gọi v2 “ít false positives hơn” trước khi có authoritative policy xác nhận quantity0 hợp lệ. Nếu quantity0 nghĩa hủy đơn/không tồn kho, cần kiểm downstream contract và data classification; một test compiler PASS không giải quyết nghiệp vụ.

### 12.3. Chọn stop/rollback criteria theo rủi ro

Ví dụ tiêu chí kiểm soát (minh họa, cần hiệu chỉnh):

```text
critical_rule_missing_coverage > 0  -> STOP / HOLD
unexpected rule engine exceptions    -> STOP
runtime digest != approved digest    -> STOP
reference snapshot unavailable       -> NOT_EVALUATED + FALLBACK
duplicate enforcer versions          -> STOP
critical reason-code drift           -> REVIEW immediately
unexpected consumer quarantine spike -> STOP canary
post-deploy event lag > agreed SLA    -> STOP/ROLLBACK depending cause
```

Không định nghĩa rollback chỉ bằng “quá nhiều alerts” vì số alerts có thể tăng do rule mới **phát hiện lỗi thực** mà rule cũ bỏ sót. Phải xem sample/evidence, consumer impact và original policy; đồng thời đừng bỏ qua critical failures chỉ để canary tiếp tục.

### 12.4. Sunset và retirement của rule version cũ

Một kế hoạch ngừng:

```text
owner: assigned + acknowledged
rule to retire: DQ-UNIQUE-ORDER v1
successor: DQ-UNIQUE-ORDER v2
old_scope = new_scope: verified
old/new invariant coverage: reviewed
shadow diff and migration report: approved
consumer notices: accepted
cutover time UTC: explicit
v1 effective_to: exactly at cutover
v2 effective_from: exactly at cutover
observed v1 enforcing after cutover: false
observed v2 enforcing after cutover: true
history and audit: retained per policy
rollback: approved before cutover
```

Nếu v1 ở dataset orders/tenantA nhưng v2 chỉ phủ tenantB, **không** được coi v2 là replacement để retire v1. Nếu rule CRITICAL bị retire trước khi v2 hoạt động, cần phát hiện **unprotected population gap** và fail release/incident escalation, không tự xem data PASS.

### 12.5. Emergency pause: khác retirement và waiver

Ví dụ Q06:

```text
request=Q06
rule=DQ-REF-CUSTOMER/v1
action=EMERGENCY_PAUSE
incident=INC-SYN-006
as_of=2026-12-10T09:00:00Z
expires_at=2026-12-10T10:00:00Z
fallback=manual-reference-review in isolated workflow
decision_candidate=APPROVE_EMERGENCY_PAUSE
actual_runtime_pause=NOT_APPLIED_IN_FIXTURE
```

Nói rõ pause **evaluation**, **blocking** hay **notification**:

| Pause mode | Data quality outcome | Publication decision | Rủi ro |
|---|---|---|---|
| **NOTIFICATION_ONLY** | FAIL/PASS vẫn ghi bình thường. | Blocking rule vẫn có thể có hiệu lực. | On-call im lặng; phải có watcher/expiry. |
| **BLOCKING_ONLY** | FAIL vẫn được tính và lưu. | Có thể ALLOW_WITH_EXCEPTION theo scope. | Consumer nhận dữ liệu lỗi; phải có approved fallback. |
| **EVALUATION_PAUSED** | `NOT_EVALUATED_PAUSED` cho eligible population. | HOLD/FALLBACK, không giả PASS. | Mất khả năng quan sát; phải đo coverage gap. |

**Retire** là kết thúc hiệu lực của rule/version; **waiver** là ngoại lệ cho bản ghi/phạm vi theo điều kiện; **emergency pause** là mitigation tạm thời trong incident. Không gộp ba loại vào một Boolean `disabled`.

### 12.6. Phát hiện emergency pause hết hạn

Một scheduler có thể kiểm:

```sql
-- Mô tả contract bảng đã giới thiệu ở mục 11.
SELECT
    exception_id,rule_id,scope_key,
    expires_at,approved_by,incident_ref
FROM dq_rule_exceptions
WHERE exception_kind='EMERGENCY_PAUSE'
  AND revoked_at IS NULL
  AND expires_at <= :as_of;
```

Khi hết hạn, hệ thống cần **reconcile runtime và fallback state**: tự khôi phục nếu an toàn theo policy, hoặc giữ HOLD/alert và yêu cầu extension có approval mới. Không tự bật rule cũ gây sự cố mà không chạy health checks; cũng không kéo dài pause im lặng vì một task scheduler không hoạt động.

## 13. Theo dõi hiệu quả governance và phát hiện các lỗ hổng kiểm soát

### 13.1. Đo gì và dùng mẫu số nào?

| Chỉ số | Công thức / grain | Điều phải lưu ý |
|---|---|---|
| **Proposal completeness** | Proposals đủ evidence bắt buộc / proposals được nhận vào review. | Không tính yêu cầu thiếu fields như đã được duyệt. |
| **Approval eligibility share** | Gate-passed requests / evaluated requests. | Mẫu fixture có tỷ lệ 4/10 cố ý, không phản ánh tổ chức. |
| **SoD violation rate** | Requests bị flag conflict / requests kiểm SoD được. | Authenticated identities/role scopes cần tin cậy. |
| **Test-evidence coverage** | Requests có đúng oracle/regression evidence / applicable requests. | “Không cần test” cần exception hợp lệ; không tính trống là PASS. |
| **Critical replacement readiness** | Critical retire/replacement requests có verified coverage / critical requests cần thay. | Replacement phải active/coverage đúng scope; tên rule giống chưa đủ. |
| **Consumer notice coverage** | Consumers đã acknowledge / consumers cần notice trong scope. | Không dùng số email đã gửi thay xác nhận khi policy yêu cầu. |
| **Approved-to-active lead time** | Thời gian từ signed approval đến runtime verified activation. | Chỉ tính trên requests đã kích hoạt; báo separately pending/censored. |
| **Approved-not-deployed backlog** | Approved requests quá effective deadline nhưng runtime chưa xác minh. | Số0 không có nghĩa mọi approved requests đã deploy nếu registry coverage thiếu. |
| **Critical unprotected scope** | Expected critical scopes thiếu enforcing rule hoặc compensating control. | Mẫu số expected từ manifest/contract, không chỉ active registry. |
| **Expired emergency overrides** | Emergency exceptions hết hạn nhưng runtime chưa reconcile. | Cần watchdog độc lập với evaluator có thể bị pause. |
| **Decision audit completeness** | Decisions có actor/authority/revision/evidence/policy version / decisions cần lưu. | Lưu đầy đủ fields chưa chứng minh approvals hợp lệ. |
| **Rollout rollback frequency** | Rollbacks / completed activations, phân tách nguyên nhân. | Tăng rollback có thể phản ánh detection tốt, cần context. |
| **Policy drift incidents** | Run/enforcer dùng rule digest khác signed proposal. | Critical dù ít, cần cảnh báo riêng. |
| **Post-change DQ coverage** | Evaluated eligible population / eligible expected population. | Tách data quality outcome và evaluation health. |

**Không tối ưu “số approved càng lớn càng tốt”.** Một hệ thống approve mọi yêu cầu có approval rate 100% nhưng không có khả năng chặn thay đổi nguy hiểm. Ngược lại, tỷ lệ block cao có thể là governance chặn hiệu quả hoặc quy trình proposal kém. Cần theo dõi **lý do, severity, time-to-decision, remediation và consumer impact**, không chỉ tỷ lệ chung.

### 13.2. Các con số đúng trên golden fixture

```text
requests assessed                = 10
eligible decision candidates     = 4
blocked decision candidates      = 6
unique primary codes             = 10
oracle matches                   = 10/10

blocked due to self-approval     = 1  (Q02)
blocked due to failed tests      = 1  (Q03)
blocked critical retirement     = 1  (Q04)
blocked due to missing owner    = 1  (Q07)
blocked due to privacy review   = 1  (Q08)
blocked due to consumer notice  = 1  (Q10)

CRITICAL requests                = 6  (Q01,Q03,Q04,Q06,Q07,Q09)
CRITICAL eligible                = 3  (Q01,Q06,Q09)
CRITICAL blocked                 = 3  (Q03,Q04,Q07)
WARN requests                    = 4  (Q02,Q05,Q08,Q10)
WARN eligible                    = 1  (Q05)
WARN blocked                     = 3  (Q02,Q08,Q10)

runtime rule activations         = 0  (demo)
runtime rule retirements         = 0  (demo)
runtime emergency pauses         = 0  (demo)
```

\[
\mathrm{ExactOracleAgreement}=\frac{10}{10}=100\%,\qquad
\mathrm{CriticalGateBlockShare}=\frac{3}{6}=50\%.
\]

**Các tỷ lệ này là kết quả mô phỏng bộ test tự chọn**, không phải KPI thực của governance. Đặc biệt “critical gate block share” không là tỷ lệ rủi ro critical được phát hiện ngoài đời; có nhiều loại request/incident không xuất hiện trong fixture.

### 13.3. Một con số 0 có thể không nói lên thành công

| Dashboard hiển thị | Cách giải thích đúng |
|---|---|
| `0 active exceptions` | Có thể chưa có ngoại lệ, hoặc registry exception đang mất dữ liệu. Cần heartbeat/expected-state reconciliation. |
| `0 rule failures` | Có thể rules đã bị pause/retired/không được chấm; kiểm evaluation coverage. |
| `0 unprotected critical scopes` | Chỉ đáng tin nếu scope inventory/contract đầy đủ và version coverage đã xác minh. |
| `0 incident notifications` | Có thể không có sự cố hoặc pager đã bị silence/đứt pipeline. |
| `100% approvals reviewed` | Cần xác minh actor authority, proposal revision, evidence digest và policy time. |

Governance quality cũng là một **bài toán data quality**: các records workflow phải đầy đủ, hợp lệ, đúng người, nhất quán theo state, không trùng và kịp thời. Một approval log bị mất, sai version hoặc không có timestamp có thể làm audit sai dù evaluator vẫn chạy.

### 13.4. Đối soát expected rules với observed runtime

Đề xuất một phép đối soát hai phía:

```text
expected_control_scope:
  environment,tenant,dataset,rule_family
  enforcing_rule_version,criticality,effective_at

observed_runtime_scope:
  runner_id,rule_digest,rule_version,mode,
  last_evaluated_at,eligible_n,evaluated_n

compare:
  expected_active - observed_active        => MISSING_ENFORCEMENT
  observed_active - expected_active        => UNAPPROVED_ACTIVATION
  expected_version != observed_version     => VERSION_DRIFT
  evaluated_n < eligible_n                 => COVERAGE_GAP
  two enforcers for same scope/time        => OVERLAPPING_RULES
```

Không tự tạo row `expected_active` từ chính observed registry rồi dùng nó làm oracle: nếu rule biến mất khỏi runtime, cả hai phía cùng thiếu thì đối soát sai PASS. Expected inventory phải có nguồn độc lập từ **signed policy + scope/consumer manifest**.

### 13.5. Monitoring sau rule cutover phải tách policy drift và data drift

Giả sử sau khi v2 thay v1, invalid rate giảm từ 10% xuống2%. Ba giả thuyết:

1. Dữ liệu thực sự được cải thiện.
2. v2 đổi predicate/denominator khiến rule bỏ qua nhiều records.
3. Pipeline chấm ít population hơn hoặc reference unavailable.

Cần so `eligible/assessed/unknown counts` và chạy v1/v2 trên **cùng input snapshot** để đo policy effect; đồng thời so input distributions/lineage để đánh giá data drift. **Không gộp lịch sử v1/v2 vào một đường trend không có nhãn cutover** rồi công bố tỷ lệ lỗi giảm80% do chất lượng nguồn.

### 13.6. Ai xem metrics nào?

- **Data owner:** impact theo business dimension, critical unprotected scopes, consumer acknowledgements.
- **Steward:** rule catalog correctness, coverage, exemptions, denominators và version drift.
- **Engineering:** runtime attestations, deployment gaps, false alerts, latency, rollbacks/CPU.
- **Privacy/security:** approval authority, sensitive-field rules, waiver/exception scope, access audit.
- **Executive/governance review:** aggregate decision cycle time, overdue control gaps, approved risk exceptions và remediation effectiveness.

Với multi-tenant, dashboards và logs không được hiển thị raw customer/order evidence của tenant khác; request titles, field names, object paths và reviewer IDs cũng có thể là dữ liệu nhạy cảm. Access control áp cả **metadata governance**.

## 14. Runbook: khi rule cần đổi, tạm dừng hoặc ngừng áp dụng

### 14.1. Quy trình chuẩn cho một yêu cầu NEW/CHANGE

1. **Tạo ticket:** requester mô tả vấn đề, owner, scope, dimension, current/candidate version và proposed effective time.
2. **Check schema và population:** grain, source manifest, denominator, missing/unknown/reference semantics.
3. **Chốt business semantics:** expected PASS/FAIL, risk, consumer consequences, severities.
4. **Kiểm code và data flow:** SQL/Java, field lineage, source/ref snapshot, UDF/config/build digest.
5. **Kiểm tests:** positive/negative/boundary, mutation, differential v1/v2, false-positive cases, load/latency và reproducibility.
6. **Review authority:** steward, engineering, privacy/security khi cần, consumer/owner và SoD; không tự ký.
7. **Quyết định:** approved/rejected/request changes với primary + all reason codes, policy version, actor và evidence.
8. **Đặt lịch:** effective window, canary/shadow, hold/rollback conditions, approvals còn hiệu lực.
9. **Deploy/attest:** rule digest/runtime state/observed coverage, no overlapping enforcement.
10. **Theo dõi sau deploy:** baseline outcomes, invalid counts, missing evaluations, consumer errors, on-call.
11. **Đóng change:** evidence, owner acknowledgement, historical version and incident records.

Nếu một bước bắt buộc thiếu evidence, trạng thái `WAITING_FOR_EVIDENCE` hoặc `BLOCKED` phù hợp hơn là mặc định `APPROVED`.

### 14.2. Khi Q03 có regression test thất bại

`Q03` đề xuất đổi `DQ-AMOUNT-PRESERVATION` v1→v2 nhưng `tests_pass=false`:

- Dừng phê duyệt/activation; không đổi các runtime controls đã có.
- Lưu **test IDs, expected/actual findings, input snapshots, build digest** và lý do lỗi.
- Kiểm xem bug ở candidate predicate hay test oracle; không tự sửa expected cho khớp actual.
- Khi sửa candidate, tăng request revision/artifact digest và chạy lại tests.
- Nếu thay semantics so với yêu cầu đã duyệt, quay lại business/steward review.
- Chỉ sau khi đúng suite và evidence mới xem xét `APPROVE_CHANGE`.

Không “tạm disable test đang đỏ” rồi triển khai một rule CRITICAL với lý do đã review code.

### 14.3. Khi Q04 xin retire CRITICAL không có replacement

`Q04` có owner và reviewer, tests PASS nhưng `replacement_verified=false`:

1. Kiểm scope nào sẽ mất control và consumer nào dựa vào rule.
2. Tìm successor control cùng dimension/authority/grain với coverage có bằng chứng.
3. Nếu chưa có, **BLOCK_CRITICAL_REPLACEMENT** và giữ version v1 ENFORCING.
4. Nếu v1 hiện gây outage thật, mở **emergency incident** riêng; không dùng retirement ticket để “tắt nhanh”.
5. Nếu tổ chức quyết định chấp nhận risk đặc biệt, phải theo **risk-acceptance/compensating-control policy** có scope/thời hạn/chữ ký phù hợp, không bịa `replacement_verified=true`.
6. Sau khi successor đã được kiểm, lập cutover/rollback và consumer notice, rồi xem lại retirement request revision.

Đây là nơi governance bảo vệ chức năng kiểm soát dữ liệu **trước khi sự cố xảy ra**, không chỉ truy lỗi sau khi rule đã bị xóa.

### 14.4. Khi Q06 cần emergency pause

`Q06` có incident ID, fallback và hạn 10:00 UTC, nhưng state machine vận hành cần:

- **Confirm reason/authority:** incident tồn tại, đúng người/role, đúng thời điểm.
- **Lock scope:** tenant/source/rule version/partitions và pause mode rõ, không tắt toàn module.
- **Record affected population:** số records sẽ không đánh giá/chặn, expected manifests và downstream HOLD/ALLOW conditions.
- **Check fallback:** manual review/rule thay thế có owner và capacity, không chỉ tên kế hoạch.
- **Publish pause event:** signed event + runtime digest + activation interval/expiry.
- **Watchdog:** nhắc trước expiry, reconcile real runtime state, alert khi fallback thất bại.
- **Restore hoặc extend:** chỉ theo policy, không kéo dài không hạn; cần incident follow-up.
- **Post-incident review:** tại sao rule gây sự cố, sửa bug, replay những records chưa kiểm và document waivers.

Một pause được duyệt không cho phép đổi `NOT_EVALUATED_PAUSED` thành `PASS` để giải phóng dữ liệu tùy tiện. Khi cần publish ngoại lệ, phải có **separate release decision** với scope, người phê duyệt và audit.

### 14.5. Khi Q08 chạm dữ liệu nhạy cảm nhưng thiếu review

Rule email domain có thể cần xử lý email/customer identifiers trong evaluator/log. Nếu data classification yêu cầu privacy review:

1. Xác nhận **không copy raw production emails** vào repository/test fixtures hoặc ticket.
2. Đánh giá data minimization, hashing/tokenization assumptions, retention và access.
3. Kiểm log/alert không chứa raw email, API tokens hoặc dynamic keys nhạy cảm.
4. Xin review từ vai trò có thẩm quyền; ghi decision signed theo candidate revision.
5. Dùng synthetic test emails (ví dụ `example.invalid`) và test-only sinks.
6. Nếu chưa xong, giữ `BLOCK_PRIVACY`, không dùng câu “chỉ test format” để bỏ qua review có điều kiện bắt buộc.

Privacy gate không đồng nghĩa tất cả requests đều cần phê duyệt của cùng một bộ phận; nó phụ thuộc classification/risk và policy. Nhưng khi `privacy_required=true`, không thể mặc định approval vì deadline gấp.

### 14.6. Khi Q09 được duyệt nhưng deployment gây overlap

`Q09` đủ điều kiện `APPROVE_CHANGE` trong fixture. Giả sử cutover từ `v1 ENFORCING` sang `v2 ENFORCING` nhưng scheduler đặt v2 trước khi v1 hết hạn5 phút:

- Giữ incident/change ở trạng thái **HOLD_ACTIVATION** hoặc rollback canary.
- Kiểm effective intervals và actual runtime attestations theo scope.
- Phân biệt SHADOW v2 (có thể overlap) và ENFORCING v2 (không được overlap theo contract).
- Nếu các records đã bị kiểm/chặn hai lần, đối soát finding idempotency và downstream side effects.
- Sửa schedule bằng revisioned change event; không sửa lịch sử trống trơn.
- Revalidate v1/v2 outcomes và owner acceptance trước khi tuyên bố cutover complete.

Approval đúng không bảo đảm deployment đúng; **control-plane attestation** và **data-plane verification** là hai cổng khác nhau.

### 14.7. Khi Q10 xin retire mà chưa báo consumer

Rule timeliness v1 có thể được dùng bởi dashboard SLA hoặc công cụ cảnh báo downstream. Trước khi retire:

- Liệt kê consumer inventory dựa trên lineage và dependency contracts.
- Thông báo thay đổi semantics/effective time, replacement hay ảnh hưởng đến dashboards.
- Xác nhận owner/consumer acknowledgement theo policy, không dùng `email_sent=true` thay `consumer_notified` nếu contract đòi acceptance.
- Kiểm backfill/history và cách truy các kết quả cũ sau retirement.
- Cập nhật request/evidence version, rerun gate và chỉ retire khi đủ điều kiện.

Một rule không còn là critical **không có nghĩa mọi consumer đều biết nó đã bị tắt**.

### 14.8. Khi governance dashboard xanh nhưng rule đã ngừng đánh giá

Các tín hiệu cần điều tra:

```text
approved rule registry says ACTIVE
runtime attestation absent or stale
eligible population > 0
evaluated population = 0
DQ_FAIL_COUNT = 0
dashboard = GREEN
```

Đây có thể là **monitoring blind spot**, không phải rule quality PASS. Cần watchdog source/runner, expected vs observed evaluations, stale approvals/config digests và consumer gate status. Khi thiếu evaluator, mở operational incident `MISSING_RULE_EVALUATION` và xử lý theo severity; không retire rule chỉ vì nó không còn phát alerts.

### 14.9. Kết luận một thay đổi đã hoàn tất khi nào?

**NEW/CHANGE** chỉ hoàn tất khi đúng signed proposal revision, deploy digest, effective time, runtime heartbeat, evaluation coverage, consumer effect và post-deploy review. **RETIRE** chỉ hoàn tất khi old enforcer ngừng đúng scope, replacement/accepted exceptions thực sự hoạt động, lịch sử còn truy được và consumers đã được đối soát. **EMERGENCY_PAUSE** chỉ đóng incident khi pause được khôi phục/được chuyển có approval, các records chưa được đánh giá đã được xử lý và fallback không còn gap.

Không lấy `decision_candidate=APPROVE_*` hoặc `change_ticket=CLOSED` làm bằng chứng thay cho runtime/consumer outcomes.

## 15. Bài thực hành

Tất cả bài tập sau dùng **golden dataset Q01–Q10** và thời gian cố định **2026-12-10T09:00:00Z**, trừ khi đề bài ghi khác. Mỗi phép thay đổi dữ liệu ở một câu là **tình huống độc lập**: không tích lũy các mutations từ câu trước. Bài tập kiểm **logic policy simulation**, không thực hiện approval thật hoặc tác động runtime. Khi trả lời hãy nêu **decision code**, lý do, evidence cần có, scope và trạng thái data-plane sau quyết định.

### Bài 1 — Nhận diện đối tượng và vòng đời

1. Phân biệt `rule_id`, `rule_version`, `change_request_id`, `decision_event_id` và `activation_id`.
2. Vì sao `APPROVED` không đồng nghĩa `ACTIVE`?
3. Phân biệt `SHADOW` và `ENFORCING` trong một giai đoạn dual-run.
4. Vì sao một rule đã `RETIRED` vẫn cần giữ evaluation findings cũ?
5. Phân biệt `EMERGENCY_PAUSE`, `WAIVER` và `SUNSET/RETIRE`.
6. Một rule được đánh dấu `ACTIVE` nhưng runner mất heartbeat. Có thể kết luận rule thực sự đang chấm không?
7. Nếu proposal revision2 đổi predicate sau khi revision1 được duyệt, approval cũ có hiệu lực với revision2 không?
8. Với Q01, một `APPROVE_NEW` từ SQL CTE có được phép ghi `runtime_state=ACTIVE` ngay không?

### Bài 2 — Đánh giá cả mười yêu cầu

1. Nêu action/rule/version và expected decision của từng Q01–Q10.
2. Những requests nào đủ điều kiện, và lý do chúng chưa được xem là runtime deployments?
3. Những requests nào bị chặn, mỗi request bị chặn bởi gate nào?
4. Tính số CRITICAL, WARN requests và tách eligible/blocked theo từng risk.
5. Q04 đủ business owner/tests nhưng vẫn bị chặn do đâu?
6. Vì sao Q05 được phép retire theo policy mẫu nhưng Q04 không được?
7. Q06 hết hạn lúc mấy giờ UTC? Tại thời điểm as-of có thời lượng pause bao nhiêu?
8. Có thể suy approval rate thực của một tổ chức từ `4/10` không? Vì sao?

### Bài 3 — Mutation đối với SQL policy

Giữ oracle gốc để xem việc thay input làm mismatch, sau đó viết oracle mới được duyệt nếu semantics thay đổi:

1. Q02 đổi approver thành `reviewer-02` độc lập. Decision thay thế là gì?
2. Q03 sửa tests FAIL thành PASS, giữ verified replacement. Decision trở thành gì?
3. Q04 xác nhận replacement verified nhưng các flags khác không đổi. Decision mới?
4. Q05 đổi `consumers_notified=false`. Decision mới?
5. Q06 đổi expiry thành `2026-12-10T12:00:00Z`. Decision mới?
6. Q06 giữ expiry10:00 nhưng `fallback_ready=false`. Decision mới?
7. Q07 gắn owner `owner-07`. Decision mới?
8. Q08 privacy approval được ký hợp lệ và flag đổi sang true. Decision mới?
9. Q09 đổi rollout ready từ true sang false. Decision mới?
10. Q10 hoàn tất consumer notice. Decision mới?

### Bài 4 — Java 17, oracle và độ tin cậy của facts

1. Chạy `RuleGovernanceDemo` dự kiến thấy bao nhiêu dòng Qxx và chuỗi tổng?
2. Vì sao code dùng `Instant.parse(...)` thay vì lấy `Instant.now()` cho golden test?
3. Vì sao `oracle()` phải viết độc lập với `evaluate()`?
4. Nếu xóa nhánh `BLOCK_CRITICAL_REPLACEMENT`, request nào phải làm test FAIL?
5. Nếu kiểm chỉ `eligible=4,blocked=6`, có thể bỏ lọt hai decisions bị tráo không?
6. Nếu người đề xuất tự truyền `stewardReviewed=true` mà không có signed event, pure function có đảm bảo governance không?
7. Nếu một request có cùng request ID nhưng nội dung khác và được gửi lại, nên xử lý thế nào?
8. Code có thực sự ký approval, cấp quyền cho rule hoặc pause một evaluator không?

### Bài 5 — SoD, vai trò và approval evidence

1. Với Q02, tại sao hai identity cùng nhau là vấn đề?
2. Một data engineer viết code và đã tự test có thể tự chấp thuận thay đổi policy critical không?
3. Thế nào là approval có hiệu lực đối với đúng proposal revision?
4. Người review bị thu hồi quyền trước effective date; có được dùng event cũ cho activation không?
5. Vì sao tên hiển thị khác nhau không nhất thiết chứng minh approvers độc lập?
6. Nếu nhóm chỉ có hai người, đề xuất một compensating control không để một người tự quyết critical change.
7. Khi một consumer không phản hồi retirement notice, có thể coi email đã gửi là `consumer_notified=true` không?
8. Phân biệt review **code correctness**, **business acceptance**, **privacy** và **final authority**.

### Bài 6 — Active intervals, shadow, cutover và rollback

1. V1 ENFORCING từ00:00 đến12:00, v2 ENFORCING từ11:55 cùng ngày. Khoảng overlap bao nhiêu phút?
2. Nếu v2 bắt đầu đúng12:00, còn overlap không theo interval `[start,end)`?
3. Nếu v2 chỉ ở SHADOW từ11:55 đến12:05, có thể cùng chạy v1 ENFORCING không?
4. Nếu v1 kết thúc11:55 nhưng v2 bắt đầu12:00, phát sinh gap mấy phút?
5. Trong giai đoạn shadow, có nên cộng v1 FAIL và v2 FAIL thành hai data defects của cùng một record không?
6. Nếu Q09 được APPROVE nhưng runtime digest khác approved digest, gate xử lý gì?
7. Nếu rollback sau cutover, có thể sửa history v2 thành v1 cho gọn không?
8. Vì sao production cần exclusion/transaction control chứ không chỉ chạy SQL báo overlap sau khi deploy?

### Bài 7 — Emergency pause và quality coverage

1. Q06 có incident, fallback, thời hạn10:00; decision giả lập là gì?
2. Nếu expiry vượt hai giờ hoặc đã quá as-of, outcome gì?
3. Nếu disable **notification only**, nên lưu rule outcome thế nào?
4. Nếu disable **blocking only**, có thể publish dữ liệu fail mà không có exception approval không?
5. Nếu disable **evaluation** và eligible population10.000, evaluated0, kết luận DQ coverage và data-quality status là gì?
6. Silence/ACK có thể tự đổi `FAIL` thành `PASS` không?
7. Hết thời hạn pause, có nên tự bật lại rule cũ vô điều kiện không?
8. Một incident emergency được gia hạn liên tục mà không review làm mất kiểm soát nào?

### Bài 8 — Metrics và diễn giải governance

1. Tính eligible share, blocked share và oracle agreement của bộ mẫu.
2. Tính tỷ lệ CRITICAL eligible/blocked và WARN eligible/blocked.
3. Những block reason nào xuất hiện đúng một lần?
4. Tại sao approval share40% không là “rule quality40%”?
5. Vì sao `0 FAIL` có thể xuất hiện khi runtime không chạy rule?
6. Thế nào là `approved_not_deployed_backlog` và mẫu số cần dùng?
7. Giả sử sau cutover v2 invalid rate giảm từ10% xuống2%, có thể nói nguồn cải thiện80% không?
8. Nêu năm metric quan trọng cho watchdog quản trị và hai dấu hiệu một exception đang bị lạm dụng.

### Bài 9 — Runbook xử lý thay đổi không hợp lệ

1. Khi Q03 test FAIL, làm những bước nào trước khi đề nghị lại?
2. Khi Q04 cần ngừng rule CRITICAL ngay vì gây lỗi vận hành, dùng retirement hay một incident emergency riêng?
3. Khi Q08 thiếu privacy review, cần bảo vệ những dữ liệu nào trong fixtures, logs và tickets?
4. Khi Q09 được duyệt nhưng hai ENFORCING versions cùng chạy, phải kiểm và khắc phục gì?
5. Khi rule registry ghi ACTIVE nhưng no evaluations, có nên gửi dashboard GREEN không?
6. Khi một rule đã retired nhưng vẫn sinh finding mới theo rule_version cũ, hệ thống nên xử lý thế nào?
7. Khi Q10 consumer phản đối ngừng timeliness check, có thể retire theo đúng policy mẫu không?
8. Những evidence nào cần để kết luận một change thực sự COMPLETED?

### Bài 10 — Thiết kế quy trình governance production

Giả sử hệ thống có ba nguồn ORDER_API, CRM_SYNC và PAYMENT_LEDGER, nhiều tenants, rule amount critical, null-rate WARN và timeliness critical. Một bản cập nhật schema đang chuẩn bị release, trong khi một reference service bị outage.

1. Thiết kế proposal schema ít nhất 15 fields, gồm identity, scope, denominator, code, tests và rollback.
2. Định nghĩa role matrix tối thiểu tránh tự phê duyệt và có owner cho từng critical control.
3. Phân biệt quy trình NEW, CHANGE, RETIRE, emergency pause cho PAYMENT_LEDGER rule.
4. Đề xuất bộ test dương/âm và differential runbook trên cùng input snapshots.
5. Khi reference outage khiến rules `NOT_EVALUATED`, nên áp governance/quality gates thế nào?
6. Thiết kế idempotent actuation/outbox và runtime attestation tránh hai workers cùng bật hai rule versions.
7. Nêu cách giữ historical results khi policy đổi, và cách dashboard thể hiện một cutover.
8. Đề xuất ít nhất mười fields cho signed approval/retirement audit event.
9. Chọn ba điều kiện không được bỏ qua dù team muốn giảm số alerts.
10. Thiết kế một post-change verification checklist xác nhận không mất source coverage, không có critical unprotected scope và không còn stale emergency pause.

## 16. Đáp án, checklist vận hành và tổng kết

### 16.1. Bài 1 — Vòng đời và định danh

1. `rule_id` là định danh logic ổn định của rule; `rule_version` xác định predicate/threshold/population semantics tại một thời điểm. `change_request_id` xác định một lần xin thay đổi; `decision_event_id` xác định một hành động phê duyệt/từ chối cụ thể của reviewer; `activation_id` xác định khoảng hiệu lực/mode được dự kiến hoặc áp dụng trong runtime.
2. `APPROVED` nói policy review đã chấp thuận một proposal revision có đủ evidence; `ACTIVE` cần deployment đúng artifact/version, effective time, runtime attestation, source/evaluation coverage và consumer readiness. Có thể approval chậm deploy hoặc deployment thất bại.
3. `SHADOW` là chạy thử phiên bản mới và ghi kết quả so sánh nhưng không tạo blocking effect như official rule; `ENFORCING` là phiên bản được phép ảnh hưởng data release/gate trong scope. Nếu cùng record được chấm bởi hai versions, shadow result không tự là một data defect thứ hai.
4. Kết quả lịch sử v1 cần giữ để RCA, audit, giải thích báo cáo ngày trước, đánh giá policy cutover và bảo vệ người dùng khỏi việc “xóa đi” các incidents từng phát sinh.
5. `EMERGENCY_PAUSE` là giảm/tạm ngừng một khả năng theo scope/timebox trong incident; `WAIVER` là ngoại lệ release/record/scope có duyệt, rule outcome vẫn FAIL; `SUNSET` là lộ trình ngừng, `RETIRE` là trạng thái kết thúc hiệu lực của version.
6. **Không.** Registry ACTIVE chỉ là desired/control state. Runner heartbeat, deployment digest, actual evaluated count và source manifest là observed runtime evidence; nếu thiếu phải có `MISSING_EVALUATION/HOLD`.
7. **Không.** Proposal revision2 và digest khác cần review/approval mới theo policy. Quyết định cho revision1 không tự áp dụng cho nội dung mới.
8. **Không.** `APPROVE_NEW` là candidate trong SQL demo. Cần formal signed decision event, schedule, thực thi deployment, kiểm effective/version và runtime evidence. Trong fixture số actual activations là **0**.

### 16.2. Bài 2 — Quyết định mười requests

| Request | Action | Rule/version | Decision | Giải thích |
|---|---|---|---|---|
| Q01 | NEW | DQ-REQUIRED-CUSTOMER/v1 | APPROVE_NEW | Có owner, khác approver, tests/reviews và rollout. |
| Q02 | CHANGE | DQ-NULL-RATE/v2 | BLOCK_SELF_APPROVAL | Cùng identity xin và duyệt. |
| Q03 | CHANGE | DQ-AMOUNT-PRESERVATION/v2 | BLOCK_TESTS | Test regression FAIL. |
| Q04 | RETIRE | DQ-AMOUNT-PRESERVATION/v1 | BLOCK_CRITICAL_REPLACEMENT | Rule CRITICAL chưa có replacement verified. |
| Q05 | RETIRE | DQ-LEGACY-CHANNEL/v1 | APPROVE_RETIRE | WARN legacy, consumer notice và reviews đủ trong fixture. |
| Q06 | EMERGENCY_PAUSE | DQ-REF-CUSTOMER/v1 | APPROVE_EMERGENCY_PAUSE | Incident/fallback, hạn trong2 giờ. |
| Q07 | NEW | DQ-SOURCE-PRESENCE/v1 | BLOCK_OWNER | Owner không được cung cấp. |
| Q08 | NEW | DQ-EMAIL-DOMAIN/v1 | BLOCK_PRIVACY | Cần privacy review nhưng chưa có. |
| Q09 | CHANGE | DQ-UNIQUE-ORDER/v2 | APPROVE_CHANGE | Critical replacement plan verified, tests và rollout đầy đủ. |
| Q10 | RETIRE | DQ-TIMELINESS/v1 | BLOCK_CONSUMER_NOTICE | Chưa đáp ứng consumer notification gate. |

Các requests đủ điều kiện: **Q01, Q05, Q06, Q09**, tổng4. Bị chặn: **Q02, Q03, Q04, Q07, Q08, Q10**, tổng6. Đủ điều kiện không đồng nghĩa **đã ký thật/đã deploy**; bộ mẫu không có actuator hay active registry.

CRITICAL gồm **Q01,Q03,Q04,Q06,Q07,Q09** =6, trong đó đủ điều kiện **Q01,Q06,Q09** =3, bị chặn **Q03,Q04,Q07** =3. WARN gồm **Q02,Q05,Q08,Q10** =4, đủ điều kiện **Q05** =1, bị chặn **Q02,Q08,Q10** =3.

Q04 phải có verified replacement hoặc exception/risk acceptance rất rõ vì là **retirement critical**; Q05 là WARN legacy rule đã hoàn tất consumer impact/notice trong policy mẫu. Không suy tất cả WARN rules có thể xóa mà không review.

Q06: `as_of=09:00 UTC`, `expires_at=10:00 UTC`, duration **1 giờ**, nằm trong limit2 giờ. **Không** có runtime pause thật trong fixture.

\[
\mathrm{FixtureEligibleShare}=\frac{4}{10}=40\%,
\quad \mathrm{FixtureBlockedShare}=\frac{6}{10}=60\%.
\]

Đây là **tỷ lệ của 10 requests do tác giả chủ động thiết kế**, không là tỷ lệ phê duyệt thật của một tổ chức hay dữ liệu chất lượng40%.

### 16.3. Bài 3 — Mutation SQL

Các kết quả dưới đây giả định **chỉ thay đúng trường nêu**, mọi reviews/flags còn lại như golden dataset:

| Mutation độc lập | Decision mới | Lý do |
|---|---|---|
| Q02 approver thành `reviewer-02` độc lập. | **APPROVE_CHANGE** | SoD pass, WARN CHANGE, tests/rollout đạt. |
| Q03 tests FAIL→PASS. | **APPROVE_CHANGE** | Có critical replacementVerified=true nên qua gate tiếp. |
| Q04 replacementVerified false→true. | **APPROVE_RETIRE** | CRITICAL replacement và consumer notice đều đạt trong model. |
| Q05 consumersNotified true→false. | **BLOCK_CONSUMER_NOTICE** | RETIRE phải báo consumer. |
| Q06 expiry10:00→12:00 (as-of09:00). | **BLOCK_EMERGENCY_SAFEGUARDS** | Thời lượng3 giờ, vượt2 giờ. |
| Q06 fallbackReady true→false. | **BLOCK_EMERGENCY_SAFEGUARDS** | Không có compensating control. |
| Q07 owner null→`owner-07`. | **APPROVE_NEW** | Tất cả gate còn lại đạt. |
| Q08 privacyApproved false→true. | **APPROVE_NEW** | Privacy gate đạt theo giả định signed approval thực. |
| Q09 rolloutReady true→false. | **BLOCK_ROLLOUT** | Không được activation khi thiếu rollback/canary plan. |
| Q10 consumersNotified false→true. | **APPROVE_RETIRE** | Các gate còn lại đã đạt. |

**Lưu ý:** đầu bài Q06 nói “đổi expiry thành 12:00”, không đổi thời điểm as-of; thời hạn tổng3 giờ. Còn **Q04** chỉ từ BLOCK thành APPROVE theo mô hình; production vẫn phải verify successor **thực sự đang chạy**, overlap/gap, consumer impact và lưu audit.

Nếu giữ **oracle gốc** trong SQL/Java mà mutate input, case liên quan phải thành `MISMATCH`. Đó là **kết quả đúng của regression test** khi bạn thay đổi fixture nhưng chưa duyệt oracle mới; đừng sửa oracle để che logic bất hợp lệ.

### 16.4. Bài 4 — Java và trust boundary

1. Java in **10 dòng `Q01..Q10`** rồi một dòng `PASS: requests=10, eligible=4, blocked=6, oracle_mismatches=0, deployed=0, retired=0`.
2. `Instant.parse` cố định as-of làm Q06 luôn so cùng deadline1 giờ, bất kể chạy ở tháng/năm nào. `Instant.now()` khiến golden test đổi kết quả theo thời gian.
3. Oracle định nghĩa kết quả từ **requirements**. Nếu sinh oracle bằng `evaluate()` rồi so kết quả với chính nó, một bug có thể làm cả expected/actual thay đổi giống nhau và test luôn xanh.
4. Nếu bỏ branch chặn RETIRE CRITICAL không replacement, **Q04** có thể chuyển sang `APPROVE_RETIRE` và exact oracle phải FAIL.
5. **Có.** Một block nhầm và một approve nhầm có thể giữ tổng4/6; so chính xác `requestId→decisionCode`, đặc biệt cho critical control.
6. **Không.** Input flags giả phải được xác minh qua signed approval/test artifacts, authority và revision. Code pure function không thể chứng minh người dùng không tự truyền `true`.
7. Một `request_id` được gửi lại cùng revision/payload có thể được idempotent replay; cùng identity/revision nhưng khác payload phải thành **REQUEST_ID_CONFLICT** và quarantine/audit; revision mới hợp lệ cần approval riêng.
8. **Không.** Code không gọi IAM, không gửi signed event, không tạo bảng hay gọi API deploy/pause. Nó chỉ kiểm policy trong bộ nhớ và in kết quả dự kiến.

### 16.5. Bài 5 — Phân tách trách nhiệm và phê duyệt hợp lệ

1. Q02 `owner_id=approver_id=actor-02`, không đạt yêu cầu **independent final approval**. Một người có thể tự bỏ qua checks/che tác động của thay đổi họ đề xuất. Gate báo `BLOCK_SELF_APPROVAL`, không dựa vào việc SQL có thể chạy.
2. Data engineer review code và test là phần kỹ thuật; với thay đổi **business policy CRITICAL**, cần data owner/steward/final approver theo authority matrix. Không mặc định người viết code có quyền đơn phương quyết định thay business rule.
3. Approval có hiệu lực cần `request_id,request_revision,proposal_digest,rule definition/build digest,scope,decision,actor authenticated identity,authority at decision time,policy_version,decision_at`. Khi proposal thay nội dung, revision/digest đổi; approval cũ không tự bao phủ.
4. Nếu quyền bị revoke trước cutover, **không tự coi approval còn hợp lệ** mà không kiểm chính sách hiệu lực/revocation. Revalidate authority tại thời điểm yêu cầu và deployment, hoặc yêu cầu người có quyền duyệt lại.
5. Tên hiển thị có thể khác cho cùng người/tài khoản nhóm/tài khoản phụ. Dùng **IAM principal IDs, role membership, delegated authority, scope và separation rules**; không so ký tự của tên người.
6. Với nhóm nhỏ: người đề xuất không được final approve change critical của chính mình; xin approval từ owner độc lập/steering committee hoặc reviewer được ủy quyền ở nhóm khác, kèm signed risk acceptance, audit và post-change review. **Compensating control phải thực sự độc lập theo policy**, không chỉ nhờ người cùng nhóm nhấn đồng ý.
7. Nếu policy yêu cầu **consumer acknowledgement**, email đã gửi chưa chứng minh người tiêu thụ đã chấp nhận. Q10 phải tiếp tục `BLOCK_CONSUMER_NOTICE` cho đến khi evidence đã đạt hợp đồng; nếu policy chỉ đòi delivery confirmation, ghi rõ cách xác nhận đó, không lẫn hai khái niệm.
8. **Engineering review** kiểm code/performance/idempotency; **business owner** kiểm ý nghĩa/consumer impact; **privacy/security** kiểm rủi ro dữ liệu và quyền khi applicability yêu cầu; **final authority** quyết định dựa trên toàn bộ evidence, risk và SoD. Một review không thế chỗ những review khác khi gate quy định rõ.

### 16.6. Bài 6 — Effective interval và cutover

1. `v1=[00:00,12:00)`, `v2=[11:55,+∞)` ⇒ overlap từ11:55 tới12:00 = **5 phút**, risk double enforcing.
2. Nếu v2 bắt đầu đúng12:00, hai intervals nửa mở kề nhau **không overlap**; tại đúng12:00, v1 đã hết hiệu lực, v2 bắt đầu.
3. **Được**, nếu v2 ở `SHADOW` và không có blocking/alerting effects chính thức. V1 vẫn là bản ENFORCING duy nhất; shadow results phải tách ra và không nhân business defects.
4. `v1` kết thúc11:55, `v2` bắt đầu12:00 ⇒ **5 phút gap không có enforcing control** trên scope đó; cần HOLD/alert/rollback hoặc điều chỉnh cutover.
5. **Không.** Cùng một logical record có thể có v1/v2 evaluations khác nhau; lưu theo rule version/experiment mode, không cộng chúng thành hai business errors hoặc gửi hai lần quarantine nếu policy chỉ một enforcer.
6. `approved_digest≠deployed_digest` ⇒ **STOP/HOLD** và điều tra unapproved artifact/config drift, không công bố activation PASS dù request Q09 đủ điều kiện.
7. **Không** sửa/xóa kết quả v2 thành v1. Rollback là **change có version**, giữ audit lịch sử outcomes/side effects và actual effective intervals, đồng thời reconcile consumer effects.
8. Một query phát hiện overlap sau khi hai workers đã deploy **quá muộn** để ngăn double processing; dùng transaction/exclusion/locks, writer fencing, idempotency và runtime attestation. Query vẫn hữu ích làm watchdog và auditor control, không thay prevent gate.

### 16.7. Bài 7 — Emergency pause và hệ quả dữ liệu

1. Q06 theo policy mẫu đạt **APPROVE_EMERGENCY_PAUSE**, với incident `INC-SYN-006`, fallback true và expiry10:00 UTC, đúng 1 giờ từ as-of.
2. Nếu expiry đã qua hoặc duration >2 giờ, chặn bằng **BLOCK_EMERGENCY_SAFEGUARDS**. Một emergency exception mới muốn gia hạn phải có event/approval mới, không sửa deadline cũ mất audit.
3. Pause **notification-only** vẫn phải lưu `rule_outcome=FAIL/PASS` thực tế, evaluation coverage bình thường và trạng thái `NOTIFICATION_SILENCED`; không che data-quality finding.
4. Pause **blocking-only** không cho phép publish FAIL tùy tiện: cần `ALLOW_WITH_EXCEPTION` hoặc `HOLD/FALLBACK` theo scope/approver/expiry, giữ finding và impact evidence.
5. `eligible=10_000,evaluated=0` ⇒ `evaluation_coverage=0/10_000=0%` và `rule_outcome=NOT_EVALUATED_PAUSED` (hoặc explicit not-evaluated reason), **không** `PASS=100%`. Có thể phải HOLD data publication hoặc dùng compensating review.
6. Silence/ACK chỉ là trạng thái giao tiếp/nhận biết incident, **không đổi FAIL thành PASS**. Điều này cũng đúng nếu on-call đã nhấn “đã xem” nhưng nguồn chưa khắc phục.
7. Không tự bật lại **vô điều kiện** nếu rule cũ gây outage; khi expiry, reconciler kiểm health, approved fallback/restore plan, runtime coverage và incident extension. Có thể cần HOLD + escalation thay vì tự restore hoặc tự gia hạn.
8. Gia hạn liên tục không review có thể biến emergency thành **control bị tắt vĩnh viễn**, làm mất visibility, consumer protection, owner accountability và risk acceptance. Theo dõi duration, scope, cumulative time, approvals, incident status và watchdog health.

### 16.8. Bài 8 — Metrics và mẫu số

\[
\mathrm{EligibleShare}=\frac{4}{10}=40\%,\quad
\mathrm{BlockedShare}=\frac{6}{10}=60\%.
\]

\[
\mathrm{ExactOracleAgreement}=\frac{10}{10}=100\%.
\]

Trong CRITICAL (6 requests): eligible3/6=**50%**, blocked3/6=**50%**. Trong WARN (4 requests): eligible1/4=**25%**, blocked3/4=**75%**. Đây là **phân bố fixture**, không đại diện mọi policies.

Sáu primary block codes xuất hiện mỗi loại **một lần**: `BLOCK_SELF_APPROVAL, BLOCK_TESTS, BLOCK_CRITICAL_REPLACEMENT, BLOCK_OWNER, BLOCK_PRIVACY, BLOCK_CONSUMER_NOTICE`. **Không** kết luận tỷ trọng sai phạm thực tế ngoài tổ chức từ tần suất1.

Approval share40% chỉ cho biết **tỷ lệ policy gate đủ điều kiện trong mười yêu cầu cố ý sinh**, không có denominator eligible records trong DQ pipeline và không đo completeness/accuracy của data. Một rule runtime không chạy có thể tạo **0 observed FAIL** trong khi `eligible_n>0,evaluated_n=0`; dashboard phải báo NOT_EVALUATED/MISSING_RULE_EVALUATION.

`approved_not_deployed_backlog` là số **approved changes qua SLA/effective deadline nhưng runtime activation/retirement chưa verified**; mẫu số có thể là tổng approved changes đã đến hạn, nhưng cần **tách pending trước hạn và cancelled requests**. Fixture có 4 eligible candidates và0 deployments vì không chạy production; không thể tự xem đó là “4 overdue deployments”.

Invalid rate sau cutover v2 từ10%→2% có thể do **policy/version đổi, denominator khác hoặc source coverage sụt**. Trên cùng snapshot chạy v1/v2 shadow để đo policy effect; theo dõi data drift/quality độc lập trước khi kết luận nguồn tốt hơn80%.

Năm metrics watchdog gợi ý: **critical unprotected scopes**, **approved/not-active over SLA**, **runtime rule digest drift**, **expired emergency exceptions không reconcile**, **evaluation coverage/NOT_EVALUATED**. Các metrics bổ trợ: pending approval age, audit completeness, enforcement overlaps, alert delivery failures, consumer notice gaps.

Hai dấu hiệu lạm dụng exception: **pause liên tục gia hạn quá risk budget mà không review** và **ngoại lệ có scope quá rộng/không có expiry**; thêm việc waiver biến mọi FAIL thành PASS hoặc owner đã mất quyền mà vẫn ký là cảnh báo nghiêm trọng.

### 16.9. Bài 9 — Runbook điều tra thay đổi không hợp lệ

1. **Q03 tests FAIL:** giữ v1 đang enforce, khóa candidate build/config/evidence, so expected/actual oracle trên cùng fixture/snapshot, xác định rule bug hay test bug, sửa và tạo proposal revision mới nếu semantics đổi, chạy regression/performance/privacy checks rồi yêu cầu review/phê duyệt lại. Không disable test đang đỏ để lấy approval.
2. **Q04 cần ngừng CRITICAL vì outage:** mở **incident emergency** riêng với approver/owner/compensating controls/timebox; không dùng RETIRE làm “nút tắt ngay” khi chưa có replacement. Nếu cần risk acceptance ngoài policy thường, phải tạo scoped exception có authority và hậu kiểm.
3. **Q08 privacy:** bảo vệ raw email, customer IDs, dynamic field names, test payload, logs, stack traces, CI artifacts, screenshots, request metadata và reference links; không copy records thật vào repository. Synthetic fixtures dùng reserved domain, test-only sinks; privacy review xác minh data classification, access và retention.
4. **Q09 overlap:** kiểm desired intervals và actual attestation của từng runner/partition, digest, mode, effective time, fencing và idempotency ledger. HOLD cutover hoặc rollback một enforcer, reconcile rows bị đánh giá/chặn kép, sửa schedule bằng revisioned decision và verify no gap/overlap trước khi close.
5. **ACTIVE nhưng không evaluations:** không báo GREEN; source/runner heartbeat, expected-vs-observed populations và `last_successful_evaluation_at` phải được kiểm. Phát `MISSING_RULE_EVALUATION/NOT_EVALUATED`; có thể HOLD publication khi critical scope không được bảo vệ.
6. **Retired nhưng vẫn sinh finding mới:** kiểm thời gian hiệu lực và input event time vs processing time, replay/backfill policy và actual runner digest. Nếu đó là **historical replay có rule_version v1 và input snapshot cũ**, có thể hợp lệ khi audit rõ; nếu là **new evaluation ngoài khoảng hiệu lực**, đó là unapproved runtime drift, cần stop/quarantine và reconcile.
7. **Q10 consumer phản đối:** không được coi consumer notice/acceptance gate PASS nếu policy yêu cầu acknowledgement và họ chưa chấp thuận. Review impact, negotiate replacement/exception/effective time; ghi blocker và chưa retire.
8. **Hoàn tất change:** có signed approval đúng revision, deployment/retirement event, actual runtime digest/version và effective interval, source/evaluation coverage, consumer outcomes, no duplicate enforcer, correct exceptions, rollback status và immutable audit/evidence; “ticket closed” không đủ.

### 16.10. Bài 10 — Thiết kế production cho ba nguồn

**(1) Proposal schema ít nhất 15 fields:**

```text
request_id,request_revision,action
rule_id,current_version,candidate_version
environment,tenant_scope,source_system,dataset_id
quality_dimension,record_grain,population_definition
expected_source_manifest,denominator_policy
predicate_ref,code_digest,rule_config_version
reference_snapshot_ref,lookup_as_of
severity,reason_code,decision_on_fail
owner_id,proposer_id,approver_id,reviewer_roles
synthetic_oracle_ref,regression_result_ref
privacy_classification,privacy_review_ref
consumer_inventory,consumer_notice_evidence
effective_from,effective_to,rollout_plan_ref
rollback_ref,compensating_control_ref
proposal_digest,policy_version,created_at
```

Không nhét raw card/customer/payment data vào chính proposal; evidence refs phải có quyền truy cập và retention phù hợp.

**(2) Role matrix:** nguồn ORDER_API/CRM_SYNC/PAYMENT_LEDGER có business/data owner chịu trách nhiệm theo source/scope; steward review rule semantics và metric denominator; engineering review build/deployment; privacy/security review khi classification yêu cầu; final approver khác proposer có quyền theo criticality; consumer owners phê duyệt break contract/retirement; on-call giữ emergency process nhưng không tự kéo dài ngoại lệ. Với rule critical của PAYMENT_LEDGER, có thể yêu cầu thêm owner/finance/compliance risk sign-off tùy chính sách.

**(3) NEW/CHANGE/RETIRE/PAUSE:** NEW tạo rule/owner/version mới và shadow/test; CHANGE phải so diff v1/v2 trên cùng snapshots; RETIRE chỉ sau verified replacement/consumer notice/history archive; emergency pause chỉ trong incident, scoped, timeboxed, có fallback/expiry. Không thay một trong các loại bằng cách trực tiếp sửa `enabled`.

**(4) Tests:** tạo synthetic orders/customers/payments và reference fixtures tách khỏi production, bao gồm positive/null/missing, duplicate business key, out-of-domain numeric, delayed events, missing reference, amount mismatch, partial source coverage, boundary dates/timezones và retry. Chạy v1/v2 cùng input snapshots trong shadow, so exact reason/affected records và population denominators; có rollback thử trước cutover.

**(5) Reference outage:** quy tắc FK/accuracy phụ thuộc reference trả `NOT_EVALUATED_REFERENCE_UNAVAILABLE`; không tự gán mọi customer UNKNOWN hoặc giả PASS. Source presence và rule-evaluation coverage độc lập, critical release gate HOLD hoặc approved fallback; governance cần incident, owner và plan replay sau recovery.

**(6) Idempotent actuation:** use immutable approval event + request revision/digest, scope-level lock/exclusion, writer fencing epoch, deployment operation ID và transactional/outbox reconciliation. Enforcer chọn đúng một version per scope/interval, runner ghi attestation digest, consumer retries dùng stable IDs để không nhân blocking effect. Audit mọi trạng thái desired/observed.

**(7) Lịch sử v1/v2:** giữ evaluation results theo `(rule_id,rule_version,source_snapshot,execution_run,cutoff)`, không overwrite. Dashboard hiển thị policy cutover time, v1/v2 series riêng hoặc adjusted comparison trên cùng snapshot; không nói invalid rate giảm do source cải thiện khi predicate thay đổi.

**(8) Signed approval/retirement audit event:**

```text
decision_event_id
request_id,request_revision,proposal_digest
rule_id,current_version,candidate_version,scope
action,decision_code,policy_version
actor_principal_id,actor_role,authority_ref
steward_review_event_ref,engineering_review_ref
privacy_review_ref,consumer_notice_ref
test_oracle_ref,regression_summary_digest
reference_snapshot_ref,rollout_plan_ref,rollback_ref
critical_replacement_coverage_ref
effective_time,decision_at,expiration_time_if_any
incident_id_if_emergency,fallback_ref
prior_decision_event_id,signature_or_immutable_event_digest
runtime_attestation_ref,retirement_archive_ref
```

Các fields cần có policy bảo vệ IAM, lưu version và retention; không tin vào tên actor được gửi trong JSON từ client nếu chưa xác thực.

**(9) Ba điều kiện không được bỏ qua dù muốn giảm alerts:** **giữ critical control coverage**, **không coi NOT_EVALUATED là PASS**, **không cho self-approval/unauthorized retirement**. Các điều kiện khác gồm consumer impact, privacy controls và không làm double-enforcement do overlap.

**(10) Post-change verification:**

```text
[ ] Approved proposal revision/digest = actual deployed rule digest
[ ] One intended ENFORCING rule version per critical scope/time
[ ] Old version has correct effective_to and archived results
[ ] Expected source partitions/windows are present or flagged
[ ] Eligible vs evaluated records reconciled; unknown is visible
[ ] Reference snapshot as-of and cardinality verified
[ ] No unapproved exceptions / expired pauses without reconciliation
[ ] All consumer notices and owner acknowledgements recorded
[ ] No duplicated quarantine/notification effects from retries
[ ] Canary/regression and rollback smoke tests match exact oracle
[ ] Runtime heartbeat, SLO and critical watch alerts operational
[ ] Signed final deployment/retirement report with owners and timestamps
```

Với PAYMENT_LEDGER critical, nếu một scope không có enforcer/fallback được xác minh hoặc evaluator không đánh giá eligible records, phát **HOLD/incident** theo risk policy, không chốt thành công dù approvals đã đủ.

### 16.11. Checklist trước khi duyệt một rule change

**A. Định nghĩa và ownership**

1. `rule_id` và `candidate_version` bất biến, có source/tenant/dataset/grain và owner.
2. Dimension/expected behavior/predicate, applicability, severity và reason code rõ ràng.
3. Expected source population, manifest, denominator và `NOT_EVALUATED` semantics không mơ hồ.
4. Current rule version và mọi alternative/existing coverage đã được kê khai.
5. Data lineage, reference as-of và consumer dependencies đúng scope.
6. Proposal có lý do, baseline evidence và risk classification, không chỉ mong “ít cảnh báo”.

**B. Reviews và bằng chứng**

7. Business/steward/engineering reviews đúng người, đúng candidate revision và còn hiệu lực.
8. Final approver có thẩm quyền, độc lập với requester theo SoD policy.
9. Unit/regression/negative/boundary tests có **independent oracle**, không tự sinh expected từ actual.
10. Performance, failure modes, source coverage và reference unavailable được kiểm.
11. Privacy/security review được thực hiện nếu classification yêu cầu.
12. Consumer acknowledgements/notice khi thay contract hoặc retire có evidence.
13. Approval events gắn proposal digest/policy version/actor identity, không tự khai `approved=true`.

**C. Rollout, pause và retirement**

14. Shadow/canary, effective UTC interval, rollback owner và stop conditions rõ.
15. Critical replacement plan bao phủ cùng risk, dimension, grain, scope và consumer, đã verified.
16. Không có unintended ENFORCING overlap hoặc gap trong từng source/tenant/partition.
17. ACTIVATE chỉ sau runtime attestation, không từ control-plane approval riêng.
18. Emergency pause có incident, fallback, scope, pause mode, approver và expiry.
19. Rule disabled không làm `FAIL` biến thành `PASS` hoặc evaluation coverage biến thành100%.
20. Retired/superseded versions giữ historical findings, decision/waiver history và consumer lineage.

**D. Theo dõi và kiểm toán**

21. Current desired registry state và observed runtime state được đối soát.
22. Nêu đủ owner, status, pending/block reasons và remediation deadlines.
23. Dashboard tách policy effect, data drift và loss of evaluation.
24. Alert/watchdog cho approved-not-active, expired pause, missing critical coverage và digest drift.
25. Mọi correction/replay giữ stable IDs, source/output versions và không nhân effect.
26. Rule exceptions có scope/time/reason, không được ẩn khỏi báo cáo kiểm soát.
27. Metadata governance/lineage được phân quyền; không ghi raw sensitive payload vào approval logs.
28. Định nghĩa điều kiện CLOSED của một change bằng **runtime/consumer evidence**, không chỉ ticket status.

### 16.12. Năm câu hỏi tự kiểm nhanh

**Câu 1.** Một người đề xuất Q02 tự xác nhận kết quả test và final approve. Vì tests đều PASS, có được chấp nhận không?

**Đáp án:** **Không.** Q02 vi phạm **Separation of Duties**, nên primary decision `BLOCK_SELF_APPROVAL`. Có test evidence không thay thẩm quyền phê duyệt độc lập.

**Câu 2.** Q04 muốn retire một rule đối soát CRITICAL nhưng replacement chưa được verified. Có thể retire để giảm alert noise không?

**Đáp án:** **Không theo policy mẫu**: `BLOCK_CRITICAL_REPLACEMENT`. Nếu có incident thật, dùng emergency/risk exception có authority, timebox và fallback; không xóa critical control vô hạn.

**Câu 3.** Q06 có `APPROVE_EMERGENCY_PAUSE`. Điều này có nghĩa rule đã tạm dừng chưa?

**Đáp án:** **Chưa.** Đó chỉ là **decision candidate** trong fixture. Runtime pause cần signed event, đúng scope/expiry, deployment attestation và watchdog; bộ mẫu không thực hiện bất kỳ tạm dừng thật nào.

**Câu 4.** V1 ENFORCING đến12:00, v2 ENFORCING từ11:55. Có phải hệ thống bảo vệ dữ liệu tốt hơn vì chạy hai kiểm tra đồng thời?

**Đáp án:** Không mặc định. Có **overlap5 phút**, có thể gây double-block/duplicate findings. Nếu muốn so v2 thì để v2 ở mode `SHADOW`; chỉ một enforcer theo policy.

**Câu 5.** Sau deployment, `COUNT(FAIL)=0` nhưng `eligible_n=10000,evaluated_n=0`. Có thể hiển thị DQ PASS không?

**Đáp án:** **Không.** `evaluation_coverage=0%`, outcome `NOT_EVALUATED` hoặc missing evaluation. Cần kiểm monitor/runner/source và xử lý HOLD/fallback theo risk.

### 16.13. Tổng kết: quy tắc có chủ, có phiên bản, có bằng chứng và có điểm kết thúc

Một quy trình quản trị chất lượng dữ liệu có thể diễn đạt bằng **bốn hợp đồng**:

| Hợp đồng | Bảo đảm phải chứng minh |
|---|---|
| **Đề xuất** | Rule/version/scope/denominator, mục tiêu nghiệp vụ, ảnh hưởng, test và owner rõ. |
| **Phê duyệt** | SoD, authority, steward/engineering/privacy/consumer reviews theo policy, signed decision đúng revision. |
| **Kích hoạt** | Một enforcer đúng scope/time, artifact digest được xác thực, source/evaluation coverage và rollback. |
| **Ngừng áp dụng** | Có sunset/replacement hoặc ngoại lệ được chấp nhận, timebox, runtime verification, consumer notice và history. |

Trong golden dataset, **10 requests** cho **4 decisions đủ điều kiện** và **6 blocked decisions**. SQL PostgreSQL và Java 17 kiểm chính xác quyết định theo request, nhưng **0 quy tắc thực sự được triển khai hoặc retired**, vì bài học chỉ mô phỏng governance gate. Khi đưa vào pipeline **DATA_QUALITY**, phải nối policy engine với **workflow có thẩm quyền, immutable approval ledger, effective rule registry, runtime attestation, quality gates, consumer impact analysis và emergency watchdog**.

**Ghi nhớ:** **Quản trị một rule không phải là làm cho cột `enabled` chuyển từ false sang true hoặc ngược lại.** Đó là quá trình tạo bằng chứng để **đề xuất đúng, duyệt đúng người, áp dụng đúng phiên bản, giám sát đúng population và ngừng đúng phạm vi**. Một rule đã tạm dừng không tự PASS, một rule đã được duyệt không tự ACTIVE, và một rule đã retired không được xóa lịch sử. Thực hiện nghiêm các nguyên tắc này giúp hệ thống **DATA_QUALITY** duy trì kiểm soát độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời ngay cả khi policy, dữ liệu nguồn và pipeline liên tục thay đổi.
