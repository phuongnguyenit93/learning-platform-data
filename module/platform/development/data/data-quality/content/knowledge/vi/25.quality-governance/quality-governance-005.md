# Quản lý ngoại lệ chất lượng có thời hạn và người chịu trách nhiệm

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **phát hiện lỗi chất lượng**, **incident**, **yêu cầu ngoại lệ**, **quyết định chấp nhận rủi ro có điều kiện**, **biện pháp giảm thiểu tạm thời** và **quyết định công bố dữ liệu**.
2. Thiết kế ngoại lệ có **phạm vi hẹp**, **lý do nghiệp vụ**, **thời điểm có hiệu lực**, **thời điểm hết hạn**, **người chịu trách nhiệm**, **người phê duyệt độc lập**, **giới hạn rủi ro** và **bằng chứng kiểm soát bù trừ**.
3. Phân định **dataset owner, rule owner/data steward, source/pipeline custodian, business risk approver, on-call và auditor** theo RACI và nguyên tắc phân tách nhiệm vụ.
4. Áp dụng khoảng thời gian **nửa mở [valid_from, expires_at)**, phân biệt thời gian sự kiện bị lỗi, thời gian phê duyệt, thời gian đánh giá, thu hồi, hết hạn và thời gian công bố.
5. Hiểu vì sao **ngoại lệ không sửa numerator/denominator của sáu chiều chất lượng**, không làm quy tắc FAIL thành PASS, và không được tự động bỏ qua hard gate của dữ liệu trọng yếu.
6. Xây quy trình **đề xuất → đánh giá ảnh hưởng → phê duyệt → giám sát → cảnh báo sắp hết hạn → thu hồi/đóng/gia hạn bằng quyết định mới**, với bằng chứng và audit bất biến.
7. Viết **PostgreSQL** quản lý hợp đồng ngoại lệ, lịch sử owner, rule criticality, 15 findings và 13 chính sách ngoại lệ giả lập; phân loại đúng trường hợp hết hạn, chưa hiệu lực, thu hồi, vượt giới hạn, thiếu chứng cứ và thiếu phê duyệt.
8. Viết **Java 17** dùng `BigDecimal` cùng 15 findings/13 ngoại lệ để tái tạo quyết định, phân biệt phép đo chất lượng với quyền sử dụng ngoại lệ.
9. Lập **owner worklist**, báo động trước hạn, bộ golden tests, negative tests, runbook kiểm toán và phương án xử lý khi nguồn/monitor chưa có bằng chứng.
10. Áp dụng các nguyên tắc của dịch vụ **DATA_QUALITY**: đánh giá **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** bằng data profiling, quy tắc/metric, bất thường, xử lý bản ghi lỗi, giám sát pipeline và SQL/Java.

## 1. Ngoại lệ chất lượng là gì và không phải là gì?

Trong chương **Quản trị chất lượng**, một **ngoại lệ chất lượng được quản lý** là **quyết định có thẩm quyền cho phép một phạm vi sử dụng dữ liệu cụ thể tạm thời chấp nhận một sai lệch đã biết, trong giới hạn, thời hạn và điều kiện kiểm soát đã duyệt**. Nó khác việc “tắt rule cho xanh”.

Ví dụ: hệ thống đơn hàng bị thiếu 8/1.000 khóa dự kiến trong phân vùng NORTH, nhưng một báo cáo vận hành phi tài chính vẫn có thể sử dụng tập dữ liệu **với cảnh báo thiếu hụt, phạm vi chỉ NORTH, trần tối đa 10 bản/1%, có người chịu trách nhiệm sửa và hạn kết thúc**. Khi đủ bằng chứng và business approval, có thể quyết định sử dụng hạn chế. Tuy nhiên:

- Metric completeness của population này **vẫn là 992/1.000 = 99,2%**, không ghi giả 100%.
- Rule `completeness_missing` **vẫn FAIL** cho 8 khóa.
- Quyết định “ACCEPTED_WITH_EXCEPTION” chỉ áp dụng cho **mục đích tiêu thụ đã được duyệt**.
- Nếu thiếu 11 thay vì 8 khóa, ngoại lệ **không còn đủ điều kiện** vì vượt trần 10.
- Nếu ngoại lệ hết hạn, bị thu hồi, chủ sở hữu không còn hợp lệ hoặc nguồn bằng chứng chưa FINAL, **không tiếp tục dùng theo ngoại lệ cũ**.
- Với dữ liệu đối soát tiền trọng yếu, một amount mismatch có thể bị **hard gate không được miễn trừ** trong cơ chế ngoại lệ thông thường.

### 1.1. Các khái niệm thường bị nhầm

| Khái niệm | Bản chất | Thay đổi kết quả kiểm tra dữ liệu? |
|---|---|---|
| **Finding / DQ violation** | Bằng chứng một rule FAIL trên record/window/snapshot | Không; đó là kết quả đo |
| **Incident** | Công việc xử lý vấn đề, có assignee, severity và SLA | Không |
| **Exception request** | Hồ sơ xin tạm chấp nhận rủi ro, chưa có hiệu lực tự thân | Không |
| **Approved exception** | Quyết định có thời hạn/phạm vi/controls theo thẩm quyền | Không |
| **Suppression** | Giảm thông báo trùng hoặc điều chỉnh paging, có audit | Không; không làm lỗi biến mất |
| **Quarantine** | Cách cô lập bản ghi lỗi | Không; vẫn phải tính nguồn raw/eligible |
| **Compensating control** | Biện pháp hạn chế tác động khi chưa khắc phục root cause | Không |
| **Permanent policy change** | Sửa chuẩn/định nghĩa rule với version và approval | Có thể đổi cách đánh giá kỳ sau, **khác ngoại lệ** |
| **Publication approval** | Quyết định consumer có được dùng bản dữ liệu nào | Tách riêng quality measurement |
| **Correction / restatement** | Bằng chứng sửa nguồn và phát hành revision mới | Có thể cải thiện metric sau đo lại |

Chưa có người phê duyệt không có nghĩa ngoại lệ “tạm coi đã duyệt”; trạng thái SUBMITTED phải được giữ riêng. Một APPROVED chưa đến `valid_from` cũng **chưa được áp dụng**.

### 1.2. Vì sao ngoại lệ phải luôn hữu hạn?

Một lời miễn trừ vô thời hạn làm ba việc nguy hiểm: biến temporary workaround thành tiêu chuẩn ngầm, làm mất động lực sửa source và khiến người sử dụng không còn biết rủi ro cũ vẫn tồn tại. Chính sách nên yêu cầu:

- **Ngày bắt đầu và kết thúc rõ ràng**, bắt buộc hết hạn; không dùng `NULL expires_at` cho ngoại lệ theo thời hạn.
- **Review cadence** và owner accountable.
- **Remediation due date**; có thể trước expiration.
- **Impact cap** trên số lượng và tỷ lệ; đặt theo đúng population.
- **Reapproval** nếu scope/impact/duration/owner/rule thay đổi.
- **Escalation khi quá hạn hoặc vượt cap**, không tự gia hạn.
- **Evidence trail** có thể tái lập: quyết định đã được cấp khi nào và dựa trên gì.

## 2. Sáu chiều chất lượng: ngoại lệ không được xóa phép đo

Mỗi ngoại lệ phải gắn **rule ID và chiều chất lượng**; không tạo nhãn chung kiểu “dataset này được ngoại lệ mọi lỗi”.

| Chiều | Finding minh họa | Điều khoản ngoại lệ có thể nêu | Điều vẫn phải đo |
|---|---|---|---|
| **Completeness** | Thiếu expected order IDs ở NORTH | Tối đa 10 expected keys thiếu, ≤1% manifest, kỳ vận hành được phép | Matched/expected, manifest version, missing IDs |
| **Validity** | Thuộc tính chưa nằm trong enum hoặc sai JSON type | Chỉ một source/version/field đã nêu, có controlled mapping | Invalid/eligible physical rows, source payload |
| **Accuracy** | Số tiền lệch ledger | **Thường không được bỏ hard gate tài chính**; cần cơ chế chấp nhận rủi ro riêng nếu pháp lý/quản trị cho phép | Matched/reference-assessed, reference coverage |
| **Consistency** | Trạng thái và số tiền hoặc FK mâu thuẫn | Phạm vi partition và record type được biết, compensating reconciliation | Consistent/eligible, affected keys |
| **Uniqueness** | Duplicate business key do retry | Số duplicate giới hạn, idempotent downstream verified | Distinct/physical theo đúng identity grain |
| **Timeliness** | Dữ liệu đến sau deadline trong kỳ chuyển đổi | Tối đa X bản/Y%, lag upper bound và cảnh báo consumer | On-time/eligible, event/ingest clock, backlog |

Một finding có thể vi phạm nhiều rules. Vì vậy **không** cộng số invalid + late + duplicate để khẳng định tổng distinct bad records nếu chưa có stable IDs và phép union đúng scope. Cũng không dùng số incident làm số record ảnh hưởng.

### 2.1. Metric và exception eligibility là hai lớp khác nhau

Ví dụ một tập có 1.000 expected keys, quan sát đủ 992:

\[
completeness_{\mathrm{raw}}=\frac{992}{1000}=0.992.
\]

Ngoại lệ cho phép tối đa 10 thiếu và tỷ lệ thiếu tối đa 1%:

\[
affected=8\le 10,\qquad
\frac{8}{1000}=0.008\le0.01.
\]

Nếu tất cả điều kiện khác đạt, kết luận là **finding FAIL được chấp nhận tạm thời trong phạm vi ngoại lệ**, **không** thay `completeness_raw` từ 99,2% thành 100%.

Cần luôn hiển thị **quality status thực**, **exception disposition** và **publication decision** ở ba cột khác nhau. Một dataset có ngoại lệ hợp lệ vẫn có thể bị BLOCKED do critical rule khác.

### 2.2. Sai phạm dữ liệu và không đủ bằng chứng

- Một rule FAIL đã đo với evidence FINAL là **vi phạm đã xác nhận**.
- Một rule UNKNOWN vì chưa có manifest/reference là **chưa đủ chứng cứ**, không phải 0 lỗi.
- ERROR_EVALUATING là **lỗi của phép đo**, cần routing tới hệ thống đo và owner.
- NOT_APPLICABLE chỉ hợp lệ nếu có eligibility rule và lý do được version hóa.
- Một ngoại lệ APPROVED **không** được dùng để biến UNKNOWN/ERROR thành ACCEPTED.

Ví dụ accuracy 39/40=97,5% nhưng reference coverage 40/50=80% phải hiện cả hai tỷ lệ. Không được viết “97,5% chính xác có ngoại lệ nên coi 100%” hay giả mười bản chưa đối soát là đúng.

## 3. Mô hình trách nhiệm: ai được đề xuất, ai được chấp thuận?

### 3.1. Vai trò trong vòng đời ngoại lệ

| Vai trò | Trách nhiệm chính | Điều không được tự quyết một mình |
|---|---|---|
| **Dataset/business owner** | Chịu trách nhiệm rủi ro sử dụng, scope và remediation | Tự phê duyệt ngoại lệ mình đề xuất nếu thiếu kiểm soát độc lập |
| **Data steward/rule owner** | Xác minh nghĩa rule, mẫu số, nguồn chuẩn và CDE | Tự biến rule FAIL thành PASS không qua policy |
| **Source system owner** | Chịu trách nhiệm sửa payload, manifest, business key | Tự phê duyệt chấp nhận rủi ro downstream |
| **Technical custodian/on-call** | Giữ pipeline, monitor, replay, quarantine và evidence | Tắt guardrail critical để làm xanh báo cáo |
| **Business risk approver** | Phê duyệt hoặc từ chối phạm vi, thời hạn, residual risk | Chấp thuận ngoài thẩm quyền CDE/regulatory |
| **Compliance/security/audit** | Soi SoD, quyền truy cập, audit, giới hạn statutory | Thay thế operator xử lý nguồn |
| **Consumer owner** | Nhận biết hạn chế của dữ liệu và cam kết cách dùng | Dùng ngoại lệ để xuất báo cáo ngoài purpose đã duyệt |

**Người đề xuất, owner chịu trách nhiệm và người phê duyệt** nên được lưu tách biệt. Việc cùng một team hoặc người có nhiều vai trò cần **SoD override theo quy trình đặc biệt** với người phê duyệt cấp cao hơn, không mặc định hợp lệ.

### 3.2. RACI ví dụ cho ngoại lệ thiếu order IDs

| Hoạt động | Orders owner | Source owner | Steward | Risk approver | On-call |
|---|---|---|---|---|---|
| Đăng ký finding và scope | A | R | C | I | R |
| Đối chiếu manifest và risk | A | R | R | C | C |
| Đề xuất ngoại lệ có thời hạn | A/R | C | C | I | I |
| Phê duyệt residual risk | R | C | C | **A** | I |
| Áp compensating control | A | R | R | I | R |
| Giám sát cap và expiry | A | R | R | I | R |
| Sửa source và reconcile | A | R | R | I | R |
| Quyết định publication/restatement | R | C | C | **A** | I |
| Thu hồi/đóng, audit evidence | A | C | R | C | R |

A = Accountable, R = Responsible, C = Consulted, I = Informed. RACI là ví dụ; production cần chốt **đúng một A theo hoạt động** và không để người tạo ngoại lệ có quyền phê duyệt không kiểm soát.

### 3.3. Lịch sử ownership không được ghi đè

Nếu customer_profiles chuyển từ `team_customer_data` sang `team_crm_platform` ngày 09/12, ngoại lệ được chấp thuận theo owner cũ **không tự động được owner mới chấp thuận**. Cần:
1. Xác minh owner as-of thời điểm quyết định và owner hiện hành.
2. Lưu handover event cùng acknowledgment.
3. Xác định có cần **recertify** scope/controls/residual risk không.
4. Không tự rewrite owner lịch sử trong decision audit.
5. Nếu chưa recertified theo policy, fail closed với `OWNER_INVALID/REAPPROVAL_REQUIRED`.

## 4. Hợp đồng ngoại lệ: những trường không thể thiếu

### 4.1. Minimum exception record

~~~yaml
exception_id: EX-ORD-001
dataset_id: orders_core
rule_id: completeness_missing
dimension: completeness
affected_scope:
  region: NORTH
  business_purpose: internal_order_operations_dashboard
  eligible_population: expected_order_keys_manifest
request:
  requested_by: team_orders
  submitted_at_utc: "2026-12-07T09:00:00Z"
  reason: source_partition_handover
risk:
  critical_hard_gate: false
  max_affected_keys: 10
  max_affected_fraction: "0.01"
  compensating_control: daily_independent_manifest_reconciliation
  control_attested: true
responsibility:
  accountable_owner: team_orders
  deputy_team: team_data_ops
  data_steward: team_orders_stewards
  risk_approver: team_sales_governance
decision:
  state: APPROVED
  approved_at_utc: "2026-12-07T11:00:00Z"
  valid_from_utc: "2026-12-08T00:00:00Z"
  expires_at_utc: "2026-12-12T00:00:00Z"
  revoked_at_utc: null
  remediation_due_at_utc: "2026-12-11T12:00:00Z"
  review_every_hours: 24
publication_scope: internal_operations_only
evidence:
  rule_version: dq-orders-v7
  policy_version: exception-policy-v1
  manifest_snapshot_id: manifest-orders-20261210
  approval_case_id: RISK-ORD-1207
~~~

Đây là **hồ sơ minh họa**, không phải ngoại lệ thật đang có hiệu lực trong công ty. Những giá trị như ngưỡng 1%, thời hạn 4 ngày và lịch review 24 giờ **chỉ là chính sách giả lập** phục vụ bài tập, không phải chuẩn ngành.

### 4.2. Các khóa scope phải đủ hẹp

Nên định danh theo:
- `dataset_id` ổn định, không chỉ tên hiển thị.
- `rule_id` và phiên bản rule/policy.
- `region/source/partition/business_event_type` phù hợp.
- `business_purpose` và consumer/data product được phép.
- `valid_from, expires_at`.
- `max_affected_rows/keys` và `max_affected_fraction` theo population đã định nghĩa.
- Owner/approver và evidence pointers.
- Quy tắc không được miễn: critical gates, PII/legal constraints.

**Không** tạo ngoại lệ kiểu “bỏ mọi rule của orders trong 30 ngày”. Scope rộng làm mất khả năng giám sát và đánh giá residual risk.

### 4.3. Những giới hạn không nên để dưới dạng text tự do

Nếu trần là “tối đa 5 bản và 0,5%”, phải lưu:
- `max_affected_count = 5`.
- `max_affected_fraction = 0.005`.
- `affected_count` và `eligible_count` ở đúng grain.
- **Cả hai điều kiện đều phải đạt** (AND), không dùng OR.
- Boundary đúng: `affected_count <= 5` **đạt**, `affected_count = 6` **vượt**; tỷ lệ bằng `0.005` **đạt**, lớn hơn mới vượt.

Nếu số lượng mẫu đổi hoặc điều kiện áp dụng chưa FINAL, không được so giới hạn trên số bị làm tròn.

## 5. Hạn hiệu lực, thời điểm đánh giá và giới hạn hồi tố

### 5.1. Khoảng thời gian nửa mở

Một ngoại lệ APPROVED chỉ hoạt động khi:

\[
valid\_from\le t < expires\_at,
\]

với `t` là thời điểm quyết định theo hợp đồng. Ví dụ một ngoại lệ có `expires_at = 2026-12-10T12:00:00Z` thì lúc **11:59:59** có thể còn hiệu lực, nhưng **đúng 12:00:00 đã hết hạn**. Không có "grace ngầm" sau hạn.

Ngoài ra phải xác nhận:
- Đã phê duyệt bởi người đủ thẩm quyền trước thời điểm sử dụng.
- Không REJECTED/REVOKED/CLOSED theo hiệu lực.
- Scope và risk controls còn đúng.
- Không có rule hard gate nằm ngoài cơ chế cho phép.
- Owner vẫn hợp lệ và có handover nếu đã đổi.
- Evidence FINAL cho kỳ cần dùng.

### 5.2. Ba đồng hồ quan trọng cho ngoại lệ

| Đồng hồ | Ý nghĩa | Không được |
|---|---|---|
| **Finding time / window** | Lúc dữ liệu vi phạm xảy ra và rule áp dụng | Áp ngoại lệ cho lỗi phát sinh trước `valid_from` |
| **Decision/publication as-of** | Khi consumer chuẩn bị dùng dữ liệu | Dùng ngoại lệ đã hết hạn để cấp quyền sử dụng mới |
| **Approval/event log time** | Lúc phê duyệt, thu hồi, chuyển owner, đóng | Tự backdate approval để hợp thức hóa sử dụng trước đó |

Quy tắc thận trọng cho bài mẫu: **cả finding window và decision as-of phải nằm trong khoảng hiệu lực**. Có workflow đặc biệt xử lý historical restatement (quyết định điều kiện hồi tố có thẩm quyền) thì cần policy riêng và audit, không “mở rộng thời gian” trong một câu SQL của dashboard.

### 5.3. Hết hạn, thu hồi và đóng là ba trường hợp khác nhau

- **EXPIRED:** đã qua `expires_at`; hết hiệu lực tự động theo clock, không cần bấm nút.
- **REVOKED:** approver/cơ quan có quyền chấm dứt sớm, thường do rủi ro tăng hoặc controls hỏng.
- **CLOSED:** nguyên nhân đã sửa, đã kiểm lại và hồ sơ được đóng, không cần tiếp tục miễn trừ.
- **REJECTED:** đề xuất không được cấp quyền ngay từ đầu.
- **NOT_YET_EFFECTIVE:** đã duyệt nhưng thời điểm bắt đầu ở tương lai.

Trạng thái có thể có trong audit event log, nhưng **tình trạng có hiệu lực tại t** nên **được tính từ timestamps, decision và controls**, không chỉ đọc một chuỗi `status = ACTIVE` lưu từ hôm qua.

### 5.4. Gia hạn không phải đổi ngày trên hàng cũ

Gia hạn cần **quyết định mới, ID/version mới**, kèm:
1. Giá trị lỗi hiện tại và evidence.
2. Những lần remediation đã thử, lý do chưa khép.
3. Residual risk mới và ảnh hưởng consumer.
4. Kiểm soát bù trừ còn hiệu lực.
5. Owner và approver tại thời điểm mới.
6. Phạm vi/hạn/giới hạn mới.
7. Quyền cấp ngoại lệ tối đa trong chính sách và phê duyệt ngoại lệ quá thời hạn nếu cần.
8. Link tới ngoại lệ cũ bằng `supersedes_exception_id`.

**Không** cập nhật `expires_at` của hồ sơ cũ mà không lưu phiên bản trước, vì sẽ không tái lập được quyết định đã có trong quá khứ.

## 6. Vòng đời ngoại lệ: request, approval, monitoring và closure

~~~mermaid
flowchart TD
    A["Finding FAIL đã xác nhận"] --> B["Đánh giá tác động & hard gates"]
    B --> C{"Rule được phép xem xét ngoại lệ?"}
    C -->|Không| X["BLOCKED: sửa nguồn và escalate"]
    C -->|Có| D["Submit request: scope, owner, TTL, caps, controls"]
    D --> E["Steward/source verify evidence"]
    E --> F{"Approver độc lập có quyền duyệt?"}
    F -->|Không| R["REJECTED / request bổ sung"]
    F -->|Có| G["APPROVED decision + immutable audit"]
    G --> H["Bắt đầu hiệu lực khi valid_from đến"]
    H --> I["Theo dõi theo từng finding/snapshot"]
    I --> J{"Hết hạn, thu hồi, vượt cap, mất evidence/owner?"}
    J -->|Có| K["Exception không còn áp dụng; notify/block"]
    J -->|Chưa| L["ACCEPTED_WITH_EXCEPTION cho scope đã duyệt"]
    K --> M["Correction / re-evaluation / reapproval riêng"]
    L --> M
    M --> N["Closure/approval và lưu lịch sử"]
~~~

### 6.1. Hai trạng thái phải giữ song song

**Workflow state**: DRAFT, SUBMITTED, APPROVED, REJECTED; các sự kiện REVOKE/CLOSE lưu cùng timestamp/actor. **Runtime eligibility**: chưa hiệu lực, đang hiệu lực, hết hạn, bị thu hồi, vượt cap, thiếu control, owner không hợp lệ hoặc scope không khớp.

Không cho frontend tự suy `APPROVED ⇒ áp dụng mọi lúc`. Decision engine phải kiểm time/scope/evidence/caps **trên mỗi evaluation hoặc publication request**, không chỉ lúc người dùng duyệt form.

### 6.2. Audit trail không thể chỉ là cột updated_at

Mỗi chuyển trạng thái nên có:
- `exception_id`, prior/new state, actor, approver authority.
- UTC event time và server-recorded time; request correlation ID.
- Reason, policy/rule/source/manifest/reference versions.
- Before/after scope, cap, owner, TTL, controls.
- Evidence checksum/pointer có kiểm soát quyền.
- Notification, escalation/ACK, downstream publication decision.
- Superseded/renewed exception ID.
- Chữ ký/approval/SoD evidence nếu rủi ro cao.

Một bảng hiện trạng giúp query nhanh, nhưng **append-only audit events** mới cho phép trả lời: “Tại 10:00 ngày hôm qua hệ thống cho phép dùng dữ liệu dựa trên quyết định nào?”. Cần lưu both **effective time** và **recorded/known time** khi có corrections.

## 7. Chính sách rủi ro: điều nào không thể miễn bằng quy trình thường?

### 7.1. Hard gates và giới hạn thẩm quyền

Ví dụ:
- Tiền lệch ledger so với nguồn chuẩn của financial CDE: **BLOCKED**, không dùng ngoại lệ tiêu chuẩn.
- Thiếu bằng chứng reference hoặc manifest FINAL cho dữ liệu tài chính: **HOLD_EVIDENCE/BLOCKED**.
- Vượt giới hạn luật định, hợp đồng hoặc dữ liệu cá nhân: chỉ xử lý qua legal/compliance process khi được phép; người triển khai dashboard không tự chấp thuận.
- Dataset owner chưa xác minh hoặc hai owner chồng hiệu lực: **không có người chịu trách nhiệm hợp lệ** nên không tự apply ngoại lệ.
- Compensating control bị lỗi: phải **ngừng áp dụng** cho đến khi control phục hồi, không giả rằng approval cũ đủ.

Một exception engine không được có checkbox “ignore hard gate” do requester tự bật. Nếu tổ chức có cơ chế risk acceptance cấp cao đặc biệt, cần policy rõ, approver có thẩm quyền, evidence, tính hợp pháp và giao dịch ghi audit; không đồng nhất với bảng ngoại lệ thông thường.

### 7.2. Định giá residual risk có chứng cứ

Đánh giá ít nhất:
- **Severity/criticality** của dữ liệu và mục đích tiêu thụ.
- **Likelihood** của sai lệch và khả năng lan truyền downstream.
- **Affected records, revenue amount, data products/users, time range** (nếu xác minh được).
- **Detectability và time to correction**, rollback viability.
- **Compensating controls**: reconciliation thủ công độc lập, cảnh báo consumer, partial hold/quarantine.
- **Hard limits** và duration, dependency vào người/nguồn.
- **Risk appetite** đã được ban hành, không suy từ score tổng.

Có thể dùng ma trận likelihood×impact để hỗ trợ ưu tiên, nhưng **điểm risk trung bình không được bù trừ một hard gate tuyệt đối**. Nên ghi riêng “known residual risk accepted” và “data correctness still unresolved”.

## 8. Sơ đồ dữ liệu chuẩn cho vận hành ngoại lệ

| Bảng logic | Grain | Vai trò |
|---|---|---|
| `dataset_catalog` | dataset_id | Domain, CDE, business purpose |
| `dq_rule_catalog` | dataset_id × rule_id | Dimension, hard gate, owner |
| `owner_history` | dataset_id × [valid_from,valid_to) | Owner accountable theo thời gian |
| `quality_finding` | finding_id, liên kết snapshot/rule/scope | Tỷ lệ lỗi gốc và evidence |
| `exception_request` | exception_id / version | Scope, cap, TTL, reason, owner, approver |
| `exception_event_log` | exception_id × audit_event_id | Quyết định, revoke, reapproval, handover |
| `exception_disposition` | finding_id × decision_asof × revision | Có được áp dụng ngoại lệ hay không |
| `incident` | incident_id | Remediation, ACK, SLA và escalation |
| `publication_decision` | consumer/product × period × revision | APPROVED/PROVISIONAL/BLOCKED và authority |

**Không** dùng `exception_id` như ID của bản ghi lỗi: một ngoại lệ có thể bao một tập finding trong nhiều giờ (với cap và time bound), còn mỗi finding có thể có nhiều lý do FAIL. Cũng không đếm ngoại lệ APPROVED như số record chất lượng tốt.

### 8.1. Định nghĩa một finding trong ví dụ

~~~yaml
finding_id: F01
dataset_id: orders_core
rule_id: completeness_missing
dimension: completeness
region: NORTH
window_start_utc: "2026-12-10T11:00:00Z"
window_end_exclusive_utc: "2026-12-10T12:00:00Z"
evaluated_at_utc: "2026-12-10T12:00:00Z"
affected_count: 8
eligible_count: 1000
evidence_state: FINAL
quality_rule_result: FAIL
exception_evaluation_asof_utc: "2026-12-10T12:00:00Z"
~~~

F01 có `8/1000=0.8%` ảnh hưởng, **không phải completeness 0,8%**. Nếu population là expected keys, completeness trong ví dụ là `992/1000=99,2%`. Mọi finding phải định rõ denominator thuộc keys hay physical rows, không đổi grain khi trình bày.

## 9. Bộ tình huống giả lập và golden disposition

### 9.1. Phạm vi

Dữ liệu **synthetic**, không phản ánh ngoại lệ thực của bất kỳ công ty nào.

- **4 datasets**: `orders_core`, `customer_profiles`, `payments_settlement` và `inventory_stream`.
- **15 findings** của cùng cửa sổ **[11:00,12:00) UTC ngày 10/12/2026**.
- **13 exception records** với các điều kiện khác nhau.
- Thời điểm kiểm quyền sử dụng: **2026-12-10 12:00:00 UTC**.
- Hợp đồng cho phép ngoại lệ tối đa **14 ngày** trong SQL minh họa; production phải dùng policy do tổ chức phê duyệt.
- Rule `accuracy_amount_mismatch` trên payments là **critical hard gate không được phép miễn** bằng quy trình thường.
- Customer_profiles đổi accountable owner từ `team_customer_data` sang `team_crm_platform` vào **2026-12-09 00:00 UTC**.
- Mỗi finding có `affected_count>0`, cùng rule status **FAIL**; evidence thường FINAL, trừ F11 là PENDING.

### 9.2. Bảng tình huống và expected outcome

| Finding | Dataset/rule/region | Bản bị ảnh hưởng | Ngoại lệ | Golden disposition tại 12:00 |
|---|---|---:|---|---|
| **F01** | orders / completeness_missing / NORTH | 8/1000 | EX001 | **ACCEPTED_WITH_EXCEPTION** |
| F02 | orders / completeness_missing / SOUTH | 7/1000 | Không khớp scope EX001 | **NO_EXCEPTION_SCOPE** |
| F03 | customer / timeliness_late / SOUTH | 12/1000 | EX002 hết hạn lúc 10:00 | **EXPIRED** |
| F04 | payments / accuracy_amount_mismatch / ALL | 1/500 | EX003 mới SUBMITTED | **HARD_GATE_UNWAIVABLE** |
| F05 | inventory / validity_unknown_sku / SOUTH | 4/1000 | EX004 thu hồi lúc 11:00 | **REVOKED** |
| F06 | orders / uniqueness_duplicate / SOUTH | 6/1000 | EX005 cap 5/0,5% | **IMPACT_CAP_EXCEEDED** |
| F07 | customer / consistency_cross_field / NORTH | 2/1000 | EX006 bắt đầu ngày 11/12 | **NOT_YET_EFFECTIVE** |
| **F08** | inventory / timeliness_late / NORTH | 7/1000 | EX007 cap 10/0,8% | **ACCEPTED_WITH_EXCEPTION** |
| F09 | customer / completeness_missing / NORTH | 4/1000 | Không có ngoại lệ | **NO_EXCEPTION_SCOPE** |
| F10 | orders / validity_bad_enum / NORTH | 1/1000 | EX008 control chưa chứng thực | **CONTROL_NOT_VERIFIED** |
| F11 | inventory / validity_bad_qty / SOUTH | 2/1000 | EX009, evidence PENDING | **EVIDENCE_NOT_FINAL** |
| F12 | customer / uniqueness_duplicate / SOUTH | 2/1000 | EX010 vẫn gắn owner cũ | **OWNER_INVALID** |
| F13 | orders / validity_missing_zip / EAST | 1/1000 | EX011 hết hạn **đúng 12:00** | **EXPIRED** |
| **F14** | inventory / validity_missing_attr / EAST | **5/1000** | EX012 cap **5/0,5%** | **ACCEPTED_WITH_EXCEPTION** |
| F15 | inventory / consistency_missing_fk / EAST | 2/1000 | EX013 chỉ SUBMITTED | **DECISION_NOT_APPROVED** |

**Golden summary:** 15 findings → **3 được áp dụng ngoại lệ trong scope và thời hạn**, **12 không được áp dụng**. Không có finding nào từ FAIL chuyển thành PASS. Cụm “accepted” nói về **quyền sử dụng hạn chế**, không về dữ liệu đã đúng.

### 9.3. Năm điều kiện biên cần nhớ

1. **Đúng thời điểm expires_at** → đã hết hạn, vì khoảng nửa mở.
2. **Đúng max_count và max_fraction** → vẫn đạt điều kiện nếu chưa có hard gate.
3. **Thời điểm as-of trước valid_from** → chưa có hiệu lực, dù đã APPROVED.
4. **Evidence chưa FINAL** → không áp dụng ngoại lệ dù count nằm dưới cap.
5. **Owner đổi trong khoảng ngoại lệ** → phải xác nhận/recertify; không tự dùng phê duyệt theo owner đã hết hiệu lực.

## 10. PostgreSQL: dựng catalog, owner lịch sử và nguồn findings

### 10.1. Phạm vi, phiên bản và cách chạy

Các câu lệnh sử dụng **PostgreSQL 14+**, với `TEMP TABLE` và `TEMP VIEW`: chạy **theo thứ tự trong cùng một SQL session**. Các dữ liệu là giả lập và không truy cập bảng production. Dùng một đồng hồ cố định để có thể tái lập golden tests:

~~~sql
CREATE TEMP VIEW dq_exc_clock AS
SELECT
  TIMESTAMPTZ '2026-12-10 12:00:00+00'
    AS decision_asof;
~~~

Lưu cả `finding_window_start/end` và `decision_asof`. Dùng đồng hồ của hệ thống riêng không có snapshot/version sẽ khiến kết quả phụ thuộc khi đọc tài liệu. Trong production, as-of là tham số có quyền, gắn transaction/cutoff và audit.

### 10.2. Catalog dữ liệu và quy tắc

~~~sql
CREATE TEMP TABLE dq_exc_dataset (
    dataset_id TEXT PRIMARY KEY,
    business_domain TEXT NOT NULL,
    criticality TEXT NOT NULL
      CHECK (criticality IN (
          'STANDARD','SENSITIVE','FINANCIAL_CDE'
      ))
);

INSERT INTO dq_exc_dataset VALUES
 ('orders_core','order_operations','STANDARD'),
 ('customer_profiles','customer_domain','SENSITIVE'),
 ('payments_settlement','finance','FINANCIAL_CDE'),
 ('inventory_stream','inventory','STANDARD');

CREATE TEMP TABLE dq_exc_rule (
    dataset_id TEXT NOT NULL
      REFERENCES dq_exc_dataset(dataset_id),
    rule_id TEXT NOT NULL,
    dimension TEXT NOT NULL CHECK (
      dimension IN (
        'completeness','validity','accuracy',
        'consistency','uniqueness','timeliness'
      )
    ),
    rule_version TEXT NOT NULL,
    critical_hard_gate BOOLEAN NOT NULL,
    PRIMARY KEY (dataset_id,rule_id)
);

INSERT INTO dq_exc_rule VALUES
 ('orders_core', 'completeness_missing', 'completeness', 'dq-orders-v7', FALSE),
 ('customer_profiles', 'timeliness_late', 'timeliness', 'dq-customers-v3', FALSE),
 ('payments_settlement', 'accuracy_amount_mismatch', 'accuracy', 'dq-payments-v4', TRUE),
 ('inventory_stream', 'validity_unknown_sku', 'validity', 'dq-inventory-v2', FALSE),
 ('orders_core', 'uniqueness_duplicate', 'uniqueness', 'dq-orders-v7', FALSE),
 ('customer_profiles', 'consistency_cross_field', 'consistency', 'dq-customers-v3', FALSE),
 ('inventory_stream', 'timeliness_late', 'timeliness', 'dq-inventory-v2', FALSE),
 ('customer_profiles', 'completeness_missing', 'completeness', 'dq-customers-v3', FALSE),
 ('orders_core', 'validity_bad_enum', 'validity', 'dq-orders-v7', FALSE),
 ('inventory_stream', 'validity_bad_qty', 'validity', 'dq-inventory-v2', FALSE),
 ('customer_profiles', 'uniqueness_duplicate', 'uniqueness', 'dq-customers-v3', FALSE),
 ('orders_core', 'validity_missing_zip', 'validity', 'dq-orders-v7', FALSE),
 ('inventory_stream', 'validity_missing_attr', 'validity', 'dq-inventory-v2', FALSE),
 ('inventory_stream', 'consistency_missing_fk', 'consistency', 'dq-inventory-v2', FALSE);
~~~

`critical_hard_gate` mô hình hóa một nhóm rule **không được miễn qua ngoại lệ chuẩn**. Chính sách này phải được kiểm bằng quyền/approval ở service và database, không cho requester tự đổi cột thành FALSE.

### 10.3. Lịch sử owner theo khoảng hiệu lực

~~~sql
CREATE TEMP TABLE dq_exc_owner_history (
    dataset_id TEXT NOT NULL
      REFERENCES dq_exc_dataset(dataset_id),
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    primary_owner TEXT NOT NULL,
    deputy_team TEXT NOT NULL,
    PRIMARY KEY (dataset_id,valid_from),
    CHECK (valid_to IS NULL OR valid_to>valid_from)
);

INSERT INTO dq_exc_owner_history VALUES
 ('orders_core','2026-01-01 00:00:00+00',NULL,
  'team_orders','team_data_ops'),
 ('customer_profiles','2026-01-01 00:00:00+00',
  '2026-12-09 00:00:00+00',
  'team_customer_data','team_data_ops'),
 ('customer_profiles','2026-12-09 00:00:00+00',NULL,
  'team_crm_platform','team_data_ops'),
 ('payments_settlement','2026-01-01 00:00:00+00',NULL,
  'team_finance_ops','team_payments_sre'),
 ('inventory_stream','2026-01-01 00:00:00+00',NULL,
  'team_inventory_ops','team_data_ops');
~~~

Đây là khoảng **nửa mở**: customer_profiles từ ngày09/12 thuộc team_crm_platform, không thuộc đội cũ. PK theo valid_from chưa chặn mọi owner intervals chồng; cần kiểm `owner_matches=1` và dùng exclusion constraint/service transaction trong production.

### 10.4. Bảng findings, không ghi đè kết quả rule

~~~sql
CREATE TEMP TABLE dq_exc_finding (
    finding_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    region TEXT NOT NULL,
    business_purpose TEXT NOT NULL,
    finding_window_start TIMESTAMPTZ NOT NULL,
    finding_window_end TIMESTAMPTZ NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    affected_count INTEGER NOT NULL,
    eligible_count INTEGER NOT NULL,
    evidence_state TEXT NOT NULL
      CHECK (evidence_state IN (
        'FINAL','PENDING','ERROR_EVALUATING'
      )),
    source_snapshot_id TEXT NOT NULL,
    manifest_snapshot_id TEXT NOT NULL,
    FOREIGN KEY(dataset_id,rule_id)
      REFERENCES dq_exc_rule(dataset_id,rule_id),
    CHECK (finding_window_end>finding_window_start),
    CHECK (evaluated_at>=finding_window_end),
    CHECK (
      eligible_count>0 AND affected_count>0
      AND affected_count<=eligible_count
    )
);

INSERT INTO dq_exc_finding VALUES
 ('F01', 'orders_core', 'completeness_missing', 'dq-orders-v7', 'NORTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 8, 1000, 'FINAL', 'source-F01', 'manifest-F01'),
 ('F02', 'orders_core', 'completeness_missing', 'dq-orders-v7', 'SOUTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 7, 1000, 'FINAL', 'source-F02', 'manifest-F02'),
 ('F03', 'customer_profiles', 'timeliness_late', 'dq-customers-v3', 'SOUTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 12, 1000, 'FINAL', 'source-F03', 'manifest-F03'),
 ('F04', 'payments_settlement', 'accuracy_amount_mismatch', 'dq-payments-v4', 'ALL', 'financial_settlement', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 1, 500, 'FINAL', 'source-F04', 'manifest-F04'),
 ('F05', 'inventory_stream', 'validity_unknown_sku', 'dq-inventory-v2', 'SOUTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 4, 1000, 'FINAL', 'source-F05', 'manifest-F05'),
 ('F06', 'orders_core', 'uniqueness_duplicate', 'dq-orders-v7', 'SOUTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 6, 1000, 'FINAL', 'source-F06', 'manifest-F06'),
 ('F07', 'customer_profiles', 'consistency_cross_field', 'dq-customers-v3', 'NORTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 2, 1000, 'FINAL', 'source-F07', 'manifest-F07'),
 ('F08', 'inventory_stream', 'timeliness_late', 'dq-inventory-v2', 'NORTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 7, 1000, 'FINAL', 'source-F08', 'manifest-F08'),
 ('F09', 'customer_profiles', 'completeness_missing', 'dq-customers-v3', 'NORTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 4, 1000, 'FINAL', 'source-F09', 'manifest-F09'),
 ('F10', 'orders_core', 'validity_bad_enum', 'dq-orders-v7', 'NORTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 1, 1000, 'FINAL', 'source-F10', 'manifest-F10'),
 ('F11', 'inventory_stream', 'validity_bad_qty', 'dq-inventory-v2', 'SOUTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 2, 1000, 'PENDING', 'source-F11', 'manifest-F11'),
 ('F12', 'customer_profiles', 'uniqueness_duplicate', 'dq-customers-v3', 'SOUTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 2, 1000, 'FINAL', 'source-F12', 'manifest-F12'),
 ('F13', 'orders_core', 'validity_missing_zip', 'dq-orders-v7', 'EAST', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 1, 1000, 'FINAL', 'source-F13', 'manifest-F13'),
 ('F14', 'inventory_stream', 'validity_missing_attr', 'dq-inventory-v2', 'EAST', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 5, 1000, 'FINAL', 'source-F14', 'manifest-F14'),
 ('F15', 'inventory_stream', 'consistency_missing_fk', 'dq-inventory-v2', 'EAST', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 2, 1000, 'FINAL', 'source-F15', 'manifest-F15');
~~~

Mọi hàng trong fixture có ít nhất một affected record, vì thế **raw rule result vẫn FAIL**. F11 có PENDING evidence, nên không được chấp nhận tạm thời dù có chính sách ngoại lệ đủ cap. Các field `source_snapshot_id`, `manifest_snapshot_id` trong demo là pointer giả; production cần version, checksum, ownership và reference provenance có thật.

### 10.5. Kiểm tra nguồn trước khi quyết định

~~~sql
SELECT
    COUNT(*) AS finding_rows,
    COUNT(DISTINCT dataset_id) AS datasets,
    SUM(affected_count) AS affected_rule_observations,
    COUNT(*) FILTER (
      WHERE evidence_state<>'FINAL'
    ) AS nonfinal_findings,
    MIN(finding_window_start) AS first_window_start,
    MAX(finding_window_end) AS last_window_end
FROM dq_exc_finding;
~~~

Kỳ vọng:

~~~text
finding_rows=15
datasets=4
nonfinal_findings=1
first_window_start=2026-12-10 11:00 UTC
last_window_end=2026-12-10 12:00 UTC
~~~

Tổng `affected_rule_observations` **không mặc định bằng distinct affected business keys**, vì mỗi finding mô tả rule/scope riêng; một record có thể xuất hiện ở nhiều rules. Nếu muốn đếm union, cần stable source IDs theo đúng population.

## 11. PostgreSQL: hợp đồng ngoại lệ có kiểm soát

### 11.1. Chính sách thời hạn tối đa và SoD

Trong demo, yêu cầu `expires_at>valid_from` và **không quá 14 ngày**. Mỗi record có `accountable_owner, risk_approver, requested_by` tách biệt và approval timestamp. Khi một record được phê duyệt, `approved_at` không được NULL; khi mới SUBMITTED, `approved_at` phải NULL.

~~~sql
CREATE TEMP TABLE dq_exc_policy (
    exception_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    region TEXT NOT NULL,
    business_purpose TEXT NOT NULL,
    requested_by TEXT NOT NULL,
    workflow_state TEXT NOT NULL
      CHECK (workflow_state IN (
        'SUBMITTED','APPROVED','REJECTED'
      )),
    accountable_owner TEXT NOT NULL,
    risk_approver TEXT NOT NULL,
    submitted_at TIMESTAMPTZ NOT NULL,
    approved_at TIMESTAMPTZ,
    valid_from TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    closed_at TIMESTAMPTZ,
    max_affected_count INTEGER NOT NULL
      CHECK (max_affected_count>=0),
    max_affected_fraction NUMERIC(10,6) NOT NULL
      CHECK (max_affected_fraction BETWEEN 0 AND 1),
    compensating_control_verified BOOLEAN NOT NULL,
    remediation_due_at TIMESTAMPTZ NOT NULL,
    review_every_hours INTEGER NOT NULL
      CHECK (review_every_hours BETWEEN 1 AND 168),
    risk_case_id TEXT NOT NULL,
    FOREIGN KEY(dataset_id,rule_id)
      REFERENCES dq_exc_rule(dataset_id,rule_id),
    CHECK (expires_at>valid_from),
    CHECK (remediation_due_at>=valid_from AND remediation_due_at<=expires_at),
    CHECK (
      expires_at<=valid_from+INTERVAL '14 days'
    ),
    CHECK (submitted_at<expires_at),
    CHECK (
      (workflow_state='APPROVED' AND approved_at IS NOT NULL)
      OR
      (workflow_state<>'APPROVED' AND approved_at IS NULL)
    ),
    CHECK (
      approved_at IS NULL
      OR approved_at>=submitted_at
    ),
    CHECK (
      approved_at IS NULL
      OR approved_at<=valid_from
    ),
    CHECK (
      revoked_at IS NULL
      OR (
        revoked_at>=valid_from
        AND revoked_at<expires_at
      )
    ),
    CHECK (
      closed_at IS NULL OR closed_at>=valid_from
    ),
    CHECK (accountable_owner<>risk_approver)
);

INSERT INTO dq_exc_policy VALUES
 ('EX001', 'orders_core', 'completeness_missing', 'dq-orders-v7', 'NORTH', 'internal_operations', 'team_orders', 'APPROVED', 'team_orders', 'team_sales_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-12 00:00:00+00', NULL, NULL, 10, 0.01, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX001'),
 ('EX002', 'customer_profiles', 'timeliness_late', 'dq-customers-v3', 'SOUTH', 'internal_operations', 'team_crm_platform', 'APPROVED', 'team_crm_platform', 'team_crm_governance', '2026-12-06 09:00:00+00', '2026-12-06 11:00:00+00', '2026-12-07 00:00:00+00', '2026-12-10 10:00:00+00', NULL, NULL, 20, 0.02, TRUE, '2026-12-09 12:00:00+00', 24, 'RISK-EX002'),
 ('EX003', 'payments_settlement', 'accuracy_amount_mismatch', 'dq-payments-v4', 'ALL', 'financial_settlement', 'team_finance_ops', 'SUBMITTED', 'team_finance_ops', 'team_finance_governance', '2026-12-09 09:00:00+00', NULL, '2026-12-10 00:00:00+00', '2026-12-12 00:00:00+00', NULL, NULL, 2, 0.01, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX003'),
 ('EX004', 'inventory_stream', 'validity_unknown_sku', 'dq-inventory-v2', 'SOUTH', 'internal_operations', 'team_inventory_ops', 'APPROVED', 'team_inventory_ops', 'team_inventory_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-13 00:00:00+00', '2026-12-10 11:00:00+00', NULL, 5, 0.01, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX004'),
 ('EX005', 'orders_core', 'uniqueness_duplicate', 'dq-orders-v7', 'SOUTH', 'internal_operations', 'team_orders', 'APPROVED', 'team_orders', 'team_sales_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-11 00:00:00+00', NULL, NULL, 5, 0.005, TRUE, '2026-12-10 12:00:00+00', 24, 'RISK-EX005'),
 ('EX006', 'customer_profiles', 'consistency_cross_field', 'dq-customers-v3', 'NORTH', 'internal_operations', 'team_crm_platform', 'APPROVED', 'team_crm_platform', 'team_crm_governance', '2026-12-09 09:00:00+00', '2026-12-09 11:00:00+00', '2026-12-11 00:00:00+00', '2026-12-18 00:00:00+00', NULL, NULL, 4, 0.01, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX006'),
 ('EX007', 'inventory_stream', 'timeliness_late', 'dq-inventory-v2', 'NORTH', 'internal_operations', 'team_inventory_ops', 'APPROVED', 'team_inventory_ops', 'team_inventory_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-13 00:00:00+00', NULL, NULL, 10, 0.008, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX007'),
 ('EX008', 'orders_core', 'validity_bad_enum', 'dq-orders-v7', 'NORTH', 'internal_operations', 'team_orders', 'APPROVED', 'team_orders', 'team_sales_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-13 00:00:00+00', NULL, NULL, 3, 0.002, FALSE, '2026-12-11 12:00:00+00', 24, 'RISK-EX008'),
 ('EX009', 'inventory_stream', 'validity_bad_qty', 'dq-inventory-v2', 'SOUTH', 'internal_operations', 'team_inventory_ops', 'APPROVED', 'team_inventory_ops', 'team_inventory_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-13 00:00:00+00', NULL, NULL, 3, 0.003, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX009'),
 ('EX010', 'customer_profiles', 'uniqueness_duplicate', 'dq-customers-v3', 'SOUTH', 'internal_operations', 'team_crm_platform', 'APPROVED', 'team_customer_data', 'team_crm_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-13 00:00:00+00', NULL, NULL, 3, 0.003, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX010'),
 ('EX011', 'orders_core', 'validity_missing_zip', 'dq-orders-v7', 'EAST', 'internal_operations', 'team_orders', 'APPROVED', 'team_orders', 'team_sales_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-10 12:00:00+00', NULL, NULL, 3, 0.003, TRUE, '2026-12-10 06:00:00+00', 24, 'RISK-EX011'),
 ('EX012', 'inventory_stream', 'validity_missing_attr', 'dq-inventory-v2', 'EAST', 'internal_operations', 'team_inventory_ops', 'APPROVED', 'team_inventory_ops', 'team_inventory_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-13 00:00:00+00', NULL, NULL, 5, 0.005, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX012'),
 ('EX013', 'inventory_stream', 'consistency_missing_fk', 'dq-inventory-v2', 'EAST', 'internal_operations', 'team_inventory_ops', 'SUBMITTED', 'team_inventory_ops', 'team_inventory_governance', '2026-12-09 09:00:00+00', NULL, '2026-12-10 00:00:00+00', '2026-12-12 00:00:00+00', NULL, NULL, 3, 0.003, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX013');
~~~

**Quan trọng:** ví dụ SQL kiểm sơ bộ sự khác nhau giữa hai team trong SoD; production phải xác thực **actor thật, role/authority, org reporting line**, dual approval khi cần và cấm một cá nhân tự cấp quyền bằng hai nhãn team. Constraint cũng chưa chặn overlapping policies hoặc phê duyệt critical-rule: cần service-level authorization + transactional enforcement và kiểm chứng ở view dưới.

### 11.2. Không tạo chồng ngoại lệ cho cùng scope

Giả sử hai chính sách đều khớp dataset/rule/region và cùng thời điểm. Không nên tùy tiện `MIN(exception_id)` rồi coi đó là ngoại lệ áp dụng: một bản có cap 5, bản kia cap 50, việc chọn tùy ý sẽ thay residual risk.

Production cần:
- Exclusion/overlap policy theo time/scope/rule version.
- Transactional approval và kiểm unique active exception.
- Policy quyết định precedence nếu hierarchy được cho phép; không mặc định wildcard scope.
- Audit khi một request bị từ chối vì scope overlap.

Trong demo, mỗi finding có **0 hoặc 1 exception khớp scope**. Negative tests ở mục sau sẽ mô tả trường hợp >1.

**Giới hạn quan trọng của SQL học tập:** `candidate_count` đếm mọi ngoại lệ có cùng dataset/rule/version/region/purpose, **chưa phân tách các phiên bản có khoảng hiệu lực hoàn toàn rời nhau**. Trong production, hệ thống gia hạn tạo ID mới phải dùng **temporal candidate resolution** và policy-defined precedence, chọn đúng bản có hiệu lực trong lịch sử cần đánh giá, đồng thời phát hiện overlap thật bằng so giao các khoảng [valid_from, expires_at). Không coi hai ngoại lệ kế nhiệm hợp lệ, không giao thời gian, là xung đột chỉ vì cùng scope. Cần giữ riêng nhãn EXPIRED khi người dùng đang cố dùng bản đã hết hạn; không thay nó bằng NO_EXCEPTION_SCOPE một cách không giải thích.

### 11.3. Kiểm catalog và SoD cơ bản

~~~sql
SELECT
    exception_id,dataset_id,rule_id,region,
    workflow_state,accountable_owner,risk_approver,
    valid_from,expires_at,revoked_at,
    max_affected_count,max_affected_fraction
FROM dq_exc_policy
ORDER BY exception_id;
~~~

Kỳ vọng đúng **13 hồ sơ EX001–EX013**. Không suy tất cả 13 đã ACTIVE: một số SUBMITTED, hết hạn, chưa hiệu lực, bị thu hồi hoặc có owner/control không hợp lệ.

## 12. PostgreSQL: bộ phân loại eligibility tại thời điểm quyết định

### 12.1. Thứ tự kiểm soát và nguyên tắc fail closed

Một phép JOIN chỉ tìm một ngoại lệ có dataset/rule trùng tên **chưa đủ**. Phải kiểm các lớp theo thứ tự:

1. Rule có **critical hard gate không được miễn** không?
2. Finding có **evidence FINAL** và đúng rule implementation version không?
3. Có **đúng một** ngoại lệ khớp dataset/rule/version/region/**business purpose** không?
4. Decision có thực sự **APPROVED**, đã duyệt trước lúc sử dụng không?
5. Có đúng một owner có hiệu lực ở thời điểm quyết định, và owner của ngoại lệ còn là người accountable không?
6. Cả **finding window start và decision as-of** có nằm trong thời hạn không?
7. Đã bị **REVOKED** hoặc **CLOSED** trước khi sử dụng chưa?
8. Compensating control có được xác nhận còn hiệu lực không?
9. `affected_count <= max_affected_count` **và** `affected/eligible <= max_affected_fraction` có đều đúng không?
10. Chỉ sau khi qua toàn bộ kiểm tra mới có `ACCEPTED_WITH_EXCEPTION`.

Một production service cần thêm policy/approval authorization, source watermark, immutable event log và kiểm race conditions; ở đây SQL minh họa logic minh bạch trên 15 findings.

### 12.2. Nối đúng exception scope, không chọn ngẫu nhiên khi overlap

~~~sql
CREATE TEMP VIEW dq_exc_evaluation_base AS
SELECT
    f.finding_id,
    f.dataset_id,
    f.rule_id,
    f.rule_version,
    f.region,
    f.business_purpose,
    f.finding_window_start,
    f.finding_window_end,
    f.evaluated_at,
    f.affected_count,
    f.eligible_count,
    f.evidence_state,
    f.source_snapshot_id,
    f.manifest_snapshot_id,
    r.dimension,
    r.rule_version AS catalog_rule_version,
    r.critical_hard_gate,
    clock.decision_asof,
    matches.candidate_count,
    p.exception_id AS matched_exception_id,
    p.workflow_state AS exception_workflow_state,
    p.accountable_owner AS exception_accountable_owner,
    p.risk_approver,
    p.approved_at AS exception_approved_at,
    p.valid_from AS exception_valid_from,
    p.expires_at AS exception_expires_at,
    p.revoked_at AS exception_revoked_at,
    p.closed_at AS exception_closed_at,
    p.max_affected_count,
    p.max_affected_fraction,
    p.compensating_control_verified,
    p.remediation_due_at,
    p.review_every_hours,
    p.risk_case_id,
    owner_match.owner_count,
    CASE WHEN owner_match.owner_count=1
         THEN owner_match.current_owner END
       AS current_primary_owner,
    f.affected_count::NUMERIC
      /NULLIF(f.eligible_count,0)
       AS observed_affected_fraction
FROM dq_exc_finding AS f
JOIN dq_exc_rule AS r
  ON r.dataset_id=f.dataset_id
 AND r.rule_id=f.rule_id
CROSS JOIN dq_exc_clock AS clock
LEFT JOIN LATERAL (
    SELECT
      COUNT(*) AS candidate_count,
      MIN(q.exception_id) AS unique_candidate_id
    FROM dq_exc_policy AS q
    WHERE q.dataset_id=f.dataset_id
      AND q.rule_id=f.rule_id
      AND q.rule_version=f.rule_version
      AND q.region=f.region
      AND q.business_purpose=f.business_purpose
) AS matches ON TRUE
LEFT JOIN dq_exc_policy AS p
  ON matches.candidate_count=1
 AND p.exception_id=matches.unique_candidate_id
LEFT JOIN LATERAL (
    SELECT
      COUNT(*) AS owner_count,
      MIN(o.primary_owner) AS current_owner
    FROM dq_exc_owner_history AS o
    WHERE o.dataset_id=f.dataset_id
      AND clock.decision_asof>=o.valid_from
      AND (
          o.valid_to IS NULL
          OR clock.decision_asof<o.valid_to
      )
) AS owner_match ON TRUE;
~~~

Lưu ý `MIN(exception_id)` **không được dùng như cơ chế chọn chính sách khi nhiều bản cùng khớp**; chỉ JOIN chính sách được chọn khi `candidate_count=1`. Nếu có hai ngoại lệ overlap cùng scope, view phải báo **POLICY_OVERLAP**, không cho mức trần rộng hơn tự thắng.

### 12.3. Phân loại với thứ tự ưu tiên rõ ràng

~~~sql
CREATE TEMP VIEW dq_exc_decisions AS
SELECT
    x.*,
    CASE
      WHEN x.critical_hard_gate
        THEN 'HARD_GATE_UNWAIVABLE'
      WHEN x.evidence_state<>'FINAL'
        THEN 'EVIDENCE_NOT_FINAL'
      WHEN x.rule_version
           <>x.catalog_rule_version
        THEN 'RULE_VERSION_MISMATCH'
      WHEN x.candidate_count>1
        THEN 'POLICY_OVERLAP'
      WHEN x.candidate_count=0
        THEN 'NO_EXCEPTION_SCOPE'
      WHEN x.exception_workflow_state<>'APPROVED'
        OR x.exception_approved_at IS NULL
        OR x.exception_approved_at>x.decision_asof
        THEN 'DECISION_NOT_APPROVED'
      WHEN x.owner_count<>1
        OR x.exception_accountable_owner
             IS DISTINCT FROM x.current_primary_owner
        THEN 'OWNER_INVALID'
      WHEN x.decision_asof<x.exception_valid_from
        OR x.finding_window_start<x.exception_valid_from
        THEN 'NOT_YET_EFFECTIVE'
      WHEN x.decision_asof>=x.exception_expires_at
        OR x.finding_window_start>=x.exception_expires_at
        THEN 'EXPIRED'
      WHEN x.exception_revoked_at IS NOT NULL
       AND x.exception_revoked_at<=x.decision_asof
        THEN 'REVOKED'
      WHEN x.exception_closed_at IS NOT NULL
       AND x.exception_closed_at<=x.decision_asof
        THEN 'CLOSED'
      WHEN NOT x.compensating_control_verified
        THEN 'CONTROL_NOT_VERIFIED'
      WHEN x.affected_count>x.max_affected_count
        OR x.observed_affected_fraction
             >x.max_affected_fraction
        THEN 'IMPACT_CAP_EXCEEDED'
      ELSE 'ACCEPTED_WITH_EXCEPTION'
    END AS exception_disposition
FROM dq_exc_evaluation_base AS x;
~~~

**Quy tắc điều kiện thời gian:** cả `finding_window_start` và `decision_asof` phải nằm trong khoảng hữu hiệu. Production có thể kiểm thêm `finding_window_end<=expires_at` để ngăn một cửa sổ trải qua ranh giới hết hạn; ở fixture mọi cửa sổ là [11:00,12:00), còn EX011 hết hạn đúng12:00, nên điều kiện `end<=expires_at` vẫn đạt nhưng **decision_asof>=expires_at làm EXPIRED**.

**Trình tự các reasons mang ý nghĩa governance**. F04 có hồ sơ EX003 chưa APPROVED, nhưng lý do cao nhất là HARD_GATE_UNWAIVABLE vì rule tài chính không được miễn bằng cơ chế thường.

### 12.4. Đối chiếu toàn bộ quyết định

~~~sql
SELECT
    finding_id,
    dataset_id,
    rule_id,
    region,
    affected_count,
    eligible_count,
    ROUND(100*observed_affected_fraction,2)
      AS affected_pct_for_display,
    evidence_state,
    matched_exception_id,
    current_primary_owner,
    exception_accountable_owner,
    exception_disposition
FROM dq_exc_decisions
ORDER BY finding_id;
~~~

Kỳ vọng:

~~~text
F01  EX001  ACCEPTED_WITH_EXCEPTION
F02  NULL   NO_EXCEPTION_SCOPE
F03  EX002  EXPIRED
F04  EX003  HARD_GATE_UNWAIVABLE
F05  EX004  REVOKED
F06  EX005  IMPACT_CAP_EXCEEDED
F07  EX006  NOT_YET_EFFECTIVE
F08  EX007  ACCEPTED_WITH_EXCEPTION
F09  NULL   NO_EXCEPTION_SCOPE
F10  EX008  CONTROL_NOT_VERIFIED
F11  EX009  EVIDENCE_NOT_FINAL
F12  EX010  OWNER_INVALID
F13  EX011  EXPIRED
F14  EX012  ACCEPTED_WITH_EXCEPTION
F15  EX013  DECISION_NOT_APPROVED
~~~

**Không dùng** `ROUND(affected_pct,2)` để quyết định mức trần. F14 có `5/1000=0.005` bằng đúng cap 0,5% và bằng đúng trần 5; được chấp thuận vì điều kiện là `<=`. F06 `6/1000=0.006`, vượt cả count5 lẫn tỷ lệ0,5%; không được chấp thuận.

### 12.5. Summary đúng nghĩa “eligibility”, không phải “DQ passed”

~~~sql
SELECT
    COUNT(*) AS findings_evaluated,
    COUNT(*) FILTER (
      WHERE exception_disposition='ACCEPTED_WITH_EXCEPTION'
    ) AS temporarily_accepted,
    COUNT(*) FILTER (
      WHERE exception_disposition<>'ACCEPTED_WITH_EXCEPTION'
    ) AS not_covered_by_valid_exception,
    COUNT(*) FILTER (
      WHERE exception_disposition='EXPIRED'
    ) AS expired_findings,
    COUNT(*) FILTER (
      WHERE exception_disposition='NO_EXCEPTION_SCOPE'
    ) AS no_scope_findings
FROM dq_exc_decisions;
~~~

Kỳ vọng:

~~~text
findings_evaluated=15
temporarily_accepted=3
not_covered_by_valid_exception=12
expired_findings=2
no_scope_findings=2
~~~

**Cả 15 findings vẫn được lưu là rule FAIL**, bất kể có 3 dispositions tạm chấp nhận. Nếu tạo score tổng, numerator/denominator phải giữ raw metric, không trừ ba accepted findings khỏi số lỗi mà không công bố rõ một **chỉ số acceptance riêng** với định nghĩa khác.

### 12.6. Evidence/cap/owner phải giải thích được từng kết luận

~~~sql
SELECT
    finding_id,
    matched_exception_id,
    exception_disposition,
    affected_count,max_affected_count,
    observed_affected_fraction,max_affected_fraction,
    evidence_state,
    compensating_control_verified,
    current_primary_owner,exception_accountable_owner,
    exception_valid_from,exception_expires_at,
    exception_revoked_at
FROM dq_exc_decisions
WHERE finding_id IN (
  'F01','F05','F06','F08','F10','F11',
  'F12','F13','F14'
)
ORDER BY finding_id;
~~~

Mục tiêu là hiển thị **evidence behind decision** trên dashboard/incident, không chỉ một màu đỏ/vàng. Với F12, bảng cho thấy owner hiện hành **team_crm_platform** nhưng ngoại lệ cũ vẫn gắn **team_customer_data**, nên phải điều phối reapproval/handover.

## 13. PostgreSQL: chủ trách nhiệm, hạn xử lý và công việc cần làm

### 13.1. Worklist theo owner hiện hành và loại ngoại lệ

~~~sql
SELECT
    current_primary_owner,
    exception_disposition,
    COUNT(*) AS finding_count,
    SUM(affected_count) AS affected_rule_observations
FROM dq_exc_decisions
GROUP BY
    current_primary_owner,exception_disposition
ORDER BY
    current_primary_owner,exception_disposition;
~~~

`affected_rule_observations` là **số quan sát affected theo rule/scope**, không mặc nhiên số key phân biệt vì findings có thể chồng identities. Để báo tổng affected unique keys phải có bảng record-dispositions và `COUNT(DISTINCT stable_event_id)`.

### 13.2. Ngoại lệ sắp hết hạn trong 48 giờ

Đây là worklist phục vụ **nhắc review**, không thay quyết định eligibility theo finding. Một ngoại lệ có thể sắp hết hạn **đồng thời đang vượt cap**: vẫn cần cảnh báo cả hai.

~~~sql
SELECT
    p.exception_id,
    p.dataset_id,
    p.rule_id,
    p.region,
    p.accountable_owner,
    p.risk_approver,
    p.expires_at,
    p.expires_at-c.decision_asof AS time_remaining,
    p.remediation_due_at
FROM dq_exc_policy AS p
CROSS JOIN dq_exc_clock AS c
WHERE p.workflow_state='APPROVED'
  AND p.approved_at<=c.decision_asof
  AND p.expires_at>c.decision_asof
  AND p.expires_at<=c.decision_asof
      +INTERVAL '48 hours'
  AND (
    p.revoked_at IS NULL
    OR p.revoked_at>c.decision_asof
  )
  AND (
    p.closed_at IS NULL
    OR p.closed_at>c.decision_asof
  )
ORDER BY p.expires_at,p.exception_id;
~~~

Kỳ vọng **EX005** (hết hạn 11/12 00:00 UTC) và **EX001** (12/12 00:00 UTC). EX005 hiện có finding vượt cap nên phải cảnh báo **IMPACT_CAP_EXCEEDED** ngay; sắp hết hạn không phải nguyên nhân duy nhất để xử lý.

### 13.3. Việc remediation quá hạn hoặc chạm hạn

~~~sql
SELECT
    p.exception_id,
    p.accountable_owner,
    p.remediation_due_at,
    p.expires_at,
    CASE
      WHEN p.remediation_due_at<c.decision_asof
        THEN 'REMEDIATION_OVERDUE'
      WHEN p.remediation_due_at=c.decision_asof
        THEN 'REMEDIATION_DUE_NOW'
      ELSE 'REMEDIATION_NOT_YET_DUE'
    END AS remediation_state
FROM dq_exc_policy AS p
CROSS JOIN dq_exc_clock AS c
WHERE p.workflow_state='APPROVED'
ORDER BY p.remediation_due_at,p.exception_id;
~~~

Hạn sửa nguồn và hạn ngoại lệ **là hai clocks riêng**. Một remediation đã chậm không làm kéo dài hiệu lực ngoại lệ. Khi owner không đạt cam kết, cần mở/escalate incident hoặc thu hồi ngoại lệ theo policy.

### 13.4. Handover/recertification sau đổi owner

~~~sql
SELECT
    d.finding_id,
    d.dataset_id,
    d.matched_exception_id,
    d.exception_accountable_owner,
    d.current_primary_owner,
    d.exception_disposition
FROM dq_exc_decisions AS d
WHERE d.candidate_count=1
  AND (
      d.owner_count<>1
      OR d.exception_accountable_owner
           IS DISTINCT FROM d.current_primary_owner
  )
ORDER BY d.finding_id;
~~~

Kỳ vọng **F12**, gắn EX010 và owner cũ. Một dashboard tốt có:
- Owner as-of lúc ngoại lệ được phê duyệt.
- Owner hiện hành của dataset.
- Current assignee đang xử lý remediation/recertification.
- Handover acknowledgment và approver của quyết định mới.
- Ngày ngoại lệ cũ được kết thúc, và ID ngoại lệ kế nhiệm nếu được duyệt.

**Không** UPDATE hàng EX010 thành owner mới rồi xóa dấu vết owner cũ. Reapproval hoặc handover event có thẩm quyền cần lưu bản quyết định lịch sử.

## 14. PostgreSQL: kiểm thử biên, hành vi thu hồi và chống ghi đè quyết định

### 14.1. Đúng lúc hết hạn là không còn hiệu lực

EX011 hết hạn **2026-12-10 12:00 UTC**, bằng chính `decision_asof`. SQL:

~~~sql
SELECT
    p.exception_id,
    p.valid_from,
    p.expires_at,
    c.decision_asof,
    c.decision_asof>=p.valid_from
      AND c.decision_asof<p.expires_at
      AS effective_at_decision,
    p.expires_at-c.decision_asof AS remaining
FROM dq_exc_policy AS p
CROSS JOIN dq_exc_clock AS c
WHERE p.exception_id='EX011';
~~~

Kỳ vọng `effective_at_decision=FALSE` và `remaining=00:00:00`. Nếu một hệ thống dùng `decision_asof <= expires_at` thì sai: ngay tại thời điểm hết hạn nó vẫn áp ngoại lệ.

### 14.2. Bằng đúng trần và chỉ hơn trần một bản

F14 có affected5/1000, giới hạn EX012 là count5, rate0,5%.

~~~sql
SELECT
    f.finding_id,
    f.affected_count,
    p.max_affected_count,
    f.affected_count::NUMERIC/f.eligible_count
      AS affected_fraction,
    p.max_affected_fraction,
    (
      f.affected_count<=p.max_affected_count
      AND f.affected_count::NUMERIC/f.eligible_count
          <=p.max_affected_fraction
    ) AS at_cap_is_allowed,
    (
      f.affected_count+1<=p.max_affected_count
      AND (f.affected_count+1)::NUMERIC/f.eligible_count
          <=p.max_affected_fraction
    ) AS one_more_is_allowed
FROM dq_exc_finding AS f
JOIN dq_exc_policy AS p
  ON p.exception_id='EX012'
WHERE f.finding_id='F14';
~~~

Kỳ vọng `at_cap_is_allowed=TRUE` và `one_more_is_allowed=FALSE`. Kiểm count **và** fraction ở độ chính xác gốc. Với eligible=1000, tăng từ5 lên6 khiến affected rate từ0,5% lên0,6%, đồng thời vượt cả hai trần.

### 14.3. Ngoại lệ SUBMITTED không phải APPROVED

~~~sql
SELECT
    exception_id,workflow_state,
    submitted_at,approved_at
FROM dq_exc_policy
WHERE exception_id IN ('EX003','EX013')
ORDER BY exception_id;
~~~

Cả hai có `approved_at=NULL`. EX003 lại thuộc rule tiền đối chiếu critical, nên F04 nhận lý do ưu tiên **HARD_GATE_UNWAIVABLE**; EX013 thuộc rule được phép cân nhắc nhưng chưa phê duyệt, F15 nhận **DECISION_NOT_APPROVED**.

### 14.4. Nguyên tắc dual control cho critical rule

~~~sql
SELECT
    p.exception_id,
    p.dataset_id,p.rule_id,
    r.critical_hard_gate,
    p.workflow_state
FROM dq_exc_policy AS p
JOIN dq_exc_rule AS r
  ON r.dataset_id=p.dataset_id
 AND r.rule_id=p.rule_id
WHERE r.critical_hard_gate
  AND p.workflow_state='APPROVED';
~~~

Kỳ vọng **0 hàng** trong fixture. Nếu bất kỳ record nào xuất hiện, đây là lỗi governance **trước cả khi** kiểm eligibility finding. Production cần cấm approval qua quyền hệ thống, không chỉ dùng truy vấn báo cáo sau khi đã xảy ra sai phạm.

### 14.5. Không chọn một ngoại lệ khi hai chính sách cùng khớp

Tạo một dữ liệu **trong CTE**, không ghi thêm chính sách vào bảng vàng:

~~~sql
WITH candidates AS (
    SELECT
      exception_id,dataset_id,rule_id,
      rule_version,region,business_purpose
    FROM dq_exc_policy
    WHERE exception_id='EX001'
    UNION ALL
    SELECT
      'EX001-COLLISION'::TEXT,
      dataset_id,rule_id,rule_version,
      region,business_purpose
    FROM dq_exc_policy
    WHERE exception_id='EX001'
)
SELECT
    dataset_id,rule_id,region,business_purpose,
    COUNT(*) AS overlapping_candidate_rows
FROM candidates
GROUP BY
    dataset_id,rule_id,region,business_purpose;
~~~

Kỳ vọng candidate count=**2**. Một decision engine nếu thấy hai ứng viên có cùng scope/version phải trả **POLICY_OVERLAP**, không `MIN/MAX(exception_id)` rồi tự cho rằng một bản là thẩm quyền thật. Trong production còn cần so các **effective intervals**, business purpose và precedence nếu có scope hierarchy hợp pháp.

### 14.6. Khác biệt owner as-of và owner lúc phê duyệt

~~~sql
SELECT
    p.exception_id,
    p.accountable_owner AS owner_on_exception,
    h.primary_owner AS owner_at_approval,
    c.decision_asof,
    current_o.primary_owner AS owner_at_decision
FROM dq_exc_policy AS p
CROSS JOIN dq_exc_clock AS c
LEFT JOIN dq_exc_owner_history AS h
  ON h.dataset_id=p.dataset_id
 AND p.approved_at>=h.valid_from
 AND (
     h.valid_to IS NULL
     OR p.approved_at<h.valid_to
 )
LEFT JOIN dq_exc_owner_history AS current_o
  ON current_o.dataset_id=p.dataset_id
 AND c.decision_asof>=current_o.valid_from
 AND (
     current_o.valid_to IS NULL
     OR c.decision_asof<current_o.valid_to
 )
WHERE p.exception_id='EX010';
~~~

Kỳ vọng:
- `owner_on_exception=team_customer_data`.
- `owner_at_approval=team_customer_data`.
- `owner_at_decision=team_crm_platform`.

Cần **bàn giao/recertification** thay vì UPDATE `accountable_owner` không audit. Nếu hồ sơ mới thay ngoại lệ cũ, tạo new ID, link supersedes và ghi rõ ai chấp nhận residual risk sau handover.

### 14.7. Giữ policy và finding population bất biến

Một phép sửa sai như:

~~~sql
-- KHÔNG LÀM:
-- UPDATE dq_exc_finding
-- SET affected_count=0
-- WHERE finding_id='F01';
~~~

sẽ giả tạo quality PASS và làm mất bằng chứng, dù thực tế tám bản vẫn thiếu. Thay vì vậy lưu event:
- Source đã khắc phục/bản correction nào, theo version?
- Những record IDs đã đối soát?
- Kết quả rule đo lại (new snapshot) là gì?
- Ai phê duyệt publication?
- Ngoại lệ cũ đã CLOSED/REVOKED ở thời điểm nào?

## 15. Append-only audit, nguồn cảnh báo và chống race condition

### 15.1. Ví dụ event log minh họa

~~~sql
CREATE TEMP TABLE dq_exc_audit_event (
    audit_event_id TEXT PRIMARY KEY,
    exception_id TEXT NOT NULL
      REFERENCES dq_exc_policy(exception_id),
    event_type TEXT NOT NULL,
    actor_team TEXT NOT NULL,
    effective_at TIMESTAMPTZ NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    evidence_ref TEXT NOT NULL,
    details JSONB NOT NULL,
    CHECK (recorded_at>=effective_at)
);

INSERT INTO dq_exc_audit_event VALUES
 ('EV001','EX001','SUBMITTED','team_orders',
  '2026-12-07 09:00:00+00',
  '2026-12-07 09:00:00+00',
  'req-orders-001',
  '{"risk_case_id":"RISK-EX001"}'::JSONB),
 ('EV002','EX001','APPROVED','team_sales_governance',
  '2026-12-07 11:00:00+00',
  '2026-12-07 11:00:00+00',
  'approval-orders-001',
  '{"max_count":10,"max_fraction":0.01}'::JSONB),
 ('EV003','EX004','REVOKED','team_inventory_governance',
  '2026-12-10 11:00:00+00',
  '2026-12-10 11:00:00+00',
  'revocation-inventory-004',
  '{"reason":"new_risk_evidence"}'::JSONB),
 ('EV004','EX010','HANDOVER_REVIEW_REQUIRED',
  'team_crm_governance',
  '2026-12-09 00:00:00+00',
  '2026-12-09 00:00:00+00',
  'owner-handover-010',
  '{"from":"team_customer_data",
    "to":"team_crm_platform"}'::JSONB);
~~~

Đây mới là **một phần audit events** minh họa. Production phải ghi **đầy đủ mọi** submit/approve/reject/revoke/close/renew/handover/notify/override trong append-only storage, có authorized actor, correlation/idempotency key, version và retention thích hợp. Snapshot bảng chính sách chỉ là projection, không thay event ledger.

### 15.2. Tại sao không nên để worker tự gia hạn theo cron?

Một job thấy `expires_at <= NOW()` có thể:
- Tự cộng thêm bảy ngày và vô tình hợp thức hóa nguồn sai.
- Làm approval cũ bị áp cho scope/số lỗi mới.
- Ghi đè bằng chứng về tình trạng tại thời điểm phát hành trước.
- Tạo race với người đã REVOKED do rủi ro mới.
- Bỏ qua thay đổi owner, controls hoặc source.

**Cron chỉ được thông báo/escalate**, còn gia hạn phải có **đánh giá lại, quyết định mới và authority audit**. Có thể tự tính EXPIRED bằng clock, nhưng không tự tạo APPROVED mới.

### 15.3. Nhất quán khi người duyệt và job tiêu thụ chạy đồng thời

Giả sử 11:00 approver REVOKE EX004, còn publication worker đang giữ cache APPROVED từ10:30. Nếu worker không kiểm version/latest decision trước khi publish lúc12:00, nó có thể **fail open**.

Production nên có:
1. Version/ETag/sequence trên policy projection và event log.
2. Decision as-of server timestamp được lưu cùng publication request.
3. Transactional read/compare-and-swap hoặc isolation phù hợp để chặn TOCTOU.
4. Cache invalidation + conservative TTL, critical revocation push.
5. Outbox/inbox idempotent notifications, tránh mất revoke event.
6. Reconciliation job phát hiện publication xảy ra sau revocation/expiry.
7. Audit record: `finding_snapshot_id, exception_id/version, policy_version, decision_asof, decision_reason, actor, approval_case_id`.
8. Alert nếu không tải được exception registry: **không áp dụng ngoại lệ bằng cached stale approval** khi đã vượt max staleness contract.

**Không** đảm bảo an toàn chỉ bằng cách kiểm một boolean `is_active` trên frontend. Runtime decision tại thời điểm sử dụng phải có bằng chứng nhất quán.

### 15.4. Bảo vệ scope theo quyền truy cập

- UI tổng quan hiển thị aggregate/counts và owner team, không tự expose raw PII.
- CDE và sensitive data yêu cầu role-based access, masking và audit.
- Requester chỉ có quyền đề xuất trong dataset được cấp quyền; approver authority phải kiểm tra server-side.
- Business purpose của request phải gắn consumer/use case và permission, không chỉ chuỗi tùy ý.
- Không thể sửa `critical_hard_gate`, `rule_version` hay timestamps qua client side.
- Test authorization phải gồm cross-dataset access, self-approval, missing deputy, revoked approver và expired reviewer grants.
- Mã SQL học tập **không triển khai RBAC thật**; đây là hợp đồng cần thêm cho production.

## 16. Java 17: quyết định ngoại lệ theo thời gian, owner và giới hạn

### 16.1. Mục tiêu

Java service có thể tiếp nhận kết quả data profiling/rule evaluation, đối chiếu policy và trả disposition. Nó phải thống nhất với SQL về **scope, thời hạn nửa mở, SoD/owner hiệu lực, mẫu số, precedence, controls, hard gates và evidence**.

Bộ mã bên dưới dùng **đúng 14 rules, 15 findings, 13 policies từ các INSERT PostgreSQL đã ghi**; dùng Java 17 chuẩn và `BigDecimal` để tránh làm tròn trước khi so ngưỡng. Đây là ví dụ học tập, chưa có authorization, event sourcing hoặc kết nối production.

### 16.2. Chương trình độc lập

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class QualityExceptionGovernance {
    static final MathContext MC = MathContext.DECIMAL128;
    static final Instant AS_OF =
        Instant.parse("2026-12-10T12:00:00Z");

    record Rule(
        String dataset,String id,String dimension,
        String version,boolean hardGate
    ) {}

    record Finding(
        String id,String dataset,String rule,String version,
        String region,String purpose,
        Instant windowStart,Instant windowEnd,
        Instant evaluatedAt,int affected,int eligible,
        String evidence,String sourceSnapshot,
        String manifestSnapshot
    ) {}

    record Policy(
        String id,String dataset,String rule,String version,
        String region,String purpose,String requester,
        String workflow,String accountableOwner,
        String riskApprover,
        Instant submittedAt,Instant approvedAt,
        Instant validFrom,Instant expiresAt,
        Instant revokedAt,Instant closedAt,
        int maxCount,BigDecimal maxFraction,
        boolean controlVerified,Instant remediationDueAt,
        int reviewHours,String riskCase
    ) {}

    record Owner(
        String dataset,Instant from,Instant until,
        String primary,String deputy
    ) {
        boolean active(String dataset,Instant at) {
            return this.dataset.equals(dataset)
                && !at.isBefore(from)
                && (until==null || at.isBefore(until));
        }
    }

    record Decision(
        String findingId,String exceptionId,
        String currentOwner,int candidateCount,
        String reason
    ) {}

    static Instant utc(String sqlTime) {
        return sqlTime==null?null:
            Instant.parse(
                sqlTime.replace(' ','T').replace("+00","Z"));
    }

    static void check(boolean ok,String message) {
        if (!ok) throw new IllegalStateException(message);
    }

    static BigDecimal rate(int affected,int eligible) {
        if (eligible==0) return null;
        return BigDecimal.valueOf(affected)
            .divide(BigDecimal.valueOf(eligible),MC);
    }

    static List<Rule> rules() {
        return List.of(
            new Rule("orders_core","completeness_missing","completeness","dq-orders-v7",false),
            new Rule("customer_profiles","timeliness_late","timeliness","dq-customers-v3",false),
            new Rule("payments_settlement","accuracy_amount_mismatch","accuracy","dq-payments-v4",true),
            new Rule("inventory_stream","validity_unknown_sku","validity","dq-inventory-v2",false),
            new Rule("orders_core","uniqueness_duplicate","uniqueness","dq-orders-v7",false),
            new Rule("customer_profiles","consistency_cross_field","consistency","dq-customers-v3",false),
            new Rule("inventory_stream","timeliness_late","timeliness","dq-inventory-v2",false),
            new Rule("customer_profiles","completeness_missing","completeness","dq-customers-v3",false),
            new Rule("orders_core","validity_bad_enum","validity","dq-orders-v7",false),
            new Rule("inventory_stream","validity_bad_qty","validity","dq-inventory-v2",false),
            new Rule("customer_profiles","uniqueness_duplicate","uniqueness","dq-customers-v3",false),
            new Rule("orders_core","validity_missing_zip","validity","dq-orders-v7",false),
            new Rule("inventory_stream","validity_missing_attr","validity","dq-inventory-v2",false),
            new Rule("inventory_stream","consistency_missing_fk","consistency","dq-inventory-v2",false)
        );
    }

    static List<Finding> findings() {
        return List.of(
            new Finding("F01","orders_core","completeness_missing","dq-orders-v7","NORTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),8,1000,"FINAL","source-F01","manifest-F01"),
            new Finding("F02","orders_core","completeness_missing","dq-orders-v7","SOUTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),7,1000,"FINAL","source-F02","manifest-F02"),
            new Finding("F03","customer_profiles","timeliness_late","dq-customers-v3","SOUTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),12,1000,"FINAL","source-F03","manifest-F03"),
            new Finding("F04","payments_settlement","accuracy_amount_mismatch","dq-payments-v4","ALL","financial_settlement",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),1,500,"FINAL","source-F04","manifest-F04"),
            new Finding("F05","inventory_stream","validity_unknown_sku","dq-inventory-v2","SOUTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),4,1000,"FINAL","source-F05","manifest-F05"),
            new Finding("F06","orders_core","uniqueness_duplicate","dq-orders-v7","SOUTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),6,1000,"FINAL","source-F06","manifest-F06"),
            new Finding("F07","customer_profiles","consistency_cross_field","dq-customers-v3","NORTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),2,1000,"FINAL","source-F07","manifest-F07"),
            new Finding("F08","inventory_stream","timeliness_late","dq-inventory-v2","NORTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),7,1000,"FINAL","source-F08","manifest-F08"),
            new Finding("F09","customer_profiles","completeness_missing","dq-customers-v3","NORTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),4,1000,"FINAL","source-F09","manifest-F09"),
            new Finding("F10","orders_core","validity_bad_enum","dq-orders-v7","NORTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),1,1000,"FINAL","source-F10","manifest-F10"),
            new Finding("F11","inventory_stream","validity_bad_qty","dq-inventory-v2","SOUTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),2,1000,"PENDING","source-F11","manifest-F11"),
            new Finding("F12","customer_profiles","uniqueness_duplicate","dq-customers-v3","SOUTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),2,1000,"FINAL","source-F12","manifest-F12"),
            new Finding("F13","orders_core","validity_missing_zip","dq-orders-v7","EAST","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),1,1000,"FINAL","source-F13","manifest-F13"),
            new Finding("F14","inventory_stream","validity_missing_attr","dq-inventory-v2","EAST","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),5,1000,"FINAL","source-F14","manifest-F14"),
            new Finding("F15","inventory_stream","consistency_missing_fk","dq-inventory-v2","EAST","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),2,1000,"FINAL","source-F15","manifest-F15")
        );
    }

    static List<Policy> policies() {
        return List.of(
            new Policy("EX001","orders_core","completeness_missing","dq-orders-v7","NORTH","internal_operations","team_orders","APPROVED","team_orders","team_sales_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-12 00:00:00+00"),null,null,10,new BigDecimal("0.01"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX001"),
            new Policy("EX002","customer_profiles","timeliness_late","dq-customers-v3","SOUTH","internal_operations","team_crm_platform","APPROVED","team_crm_platform","team_crm_governance",utc("2026-12-06 09:00:00+00"),utc("2026-12-06 11:00:00+00"),utc("2026-12-07 00:00:00+00"),utc("2026-12-10 10:00:00+00"),null,null,20,new BigDecimal("0.02"),true,utc("2026-12-09 12:00:00+00"),24,"RISK-EX002"),
            new Policy("EX003","payments_settlement","accuracy_amount_mismatch","dq-payments-v4","ALL","financial_settlement","team_finance_ops","SUBMITTED","team_finance_ops","team_finance_governance",utc("2026-12-09 09:00:00+00"),null,utc("2026-12-10 00:00:00+00"),utc("2026-12-12 00:00:00+00"),null,null,2,new BigDecimal("0.01"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX003"),
            new Policy("EX004","inventory_stream","validity_unknown_sku","dq-inventory-v2","SOUTH","internal_operations","team_inventory_ops","APPROVED","team_inventory_ops","team_inventory_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-13 00:00:00+00"),utc("2026-12-10 11:00:00+00"),null,5,new BigDecimal("0.01"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX004"),
            new Policy("EX005","orders_core","uniqueness_duplicate","dq-orders-v7","SOUTH","internal_operations","team_orders","APPROVED","team_orders","team_sales_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-11 00:00:00+00"),null,null,5,new BigDecimal("0.005"),true,utc("2026-12-10 12:00:00+00"),24,"RISK-EX005"),
            new Policy("EX006","customer_profiles","consistency_cross_field","dq-customers-v3","NORTH","internal_operations","team_crm_platform","APPROVED","team_crm_platform","team_crm_governance",utc("2026-12-09 09:00:00+00"),utc("2026-12-09 11:00:00+00"),utc("2026-12-11 00:00:00+00"),utc("2026-12-18 00:00:00+00"),null,null,4,new BigDecimal("0.01"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX006"),
            new Policy("EX007","inventory_stream","timeliness_late","dq-inventory-v2","NORTH","internal_operations","team_inventory_ops","APPROVED","team_inventory_ops","team_inventory_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-13 00:00:00+00"),null,null,10,new BigDecimal("0.008"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX007"),
            new Policy("EX008","orders_core","validity_bad_enum","dq-orders-v7","NORTH","internal_operations","team_orders","APPROVED","team_orders","team_sales_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-13 00:00:00+00"),null,null,3,new BigDecimal("0.002"),false,utc("2026-12-11 12:00:00+00"),24,"RISK-EX008"),
            new Policy("EX009","inventory_stream","validity_bad_qty","dq-inventory-v2","SOUTH","internal_operations","team_inventory_ops","APPROVED","team_inventory_ops","team_inventory_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-13 00:00:00+00"),null,null,3,new BigDecimal("0.003"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX009"),
            new Policy("EX010","customer_profiles","uniqueness_duplicate","dq-customers-v3","SOUTH","internal_operations","team_crm_platform","APPROVED","team_customer_data","team_crm_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-13 00:00:00+00"),null,null,3,new BigDecimal("0.003"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX010"),
            new Policy("EX011","orders_core","validity_missing_zip","dq-orders-v7","EAST","internal_operations","team_orders","APPROVED","team_orders","team_sales_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-10 12:00:00+00"),null,null,3,new BigDecimal("0.003"),true,utc("2026-12-10 06:00:00+00"),24,"RISK-EX011"),
            new Policy("EX012","inventory_stream","validity_missing_attr","dq-inventory-v2","EAST","internal_operations","team_inventory_ops","APPROVED","team_inventory_ops","team_inventory_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-13 00:00:00+00"),null,null,5,new BigDecimal("0.005"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX012"),
            new Policy("EX013","inventory_stream","consistency_missing_fk","dq-inventory-v2","EAST","internal_operations","team_inventory_ops","SUBMITTED","team_inventory_ops","team_inventory_governance",utc("2026-12-09 09:00:00+00"),null,utc("2026-12-10 00:00:00+00"),utc("2026-12-12 00:00:00+00"),null,null,3,new BigDecimal("0.003"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX013")
        );
    }

    static List<Owner> owners() {
        return List.of(
            new Owner("orders_core",
                utc("2026-01-01 00:00:00+00"),null,
                "team_orders","team_data_ops"),
            new Owner("customer_profiles",
                utc("2026-01-01 00:00:00+00"),
                utc("2026-12-09 00:00:00+00"),
                "team_customer_data","team_data_ops"),
            new Owner("customer_profiles",
                utc("2026-12-09 00:00:00+00"),null,
                "team_crm_platform","team_data_ops"),
            new Owner("payments_settlement",
                utc("2026-01-01 00:00:00+00"),null,
                "team_finance_ops","team_payments_sre"),
            new Owner("inventory_stream",
                utc("2026-01-01 00:00:00+00"),null,
                "team_inventory_ops","team_data_ops")
        );
    }

    static Map<String,Rule> catalog(List<Rule> rules) {
        Map<String,Rule> index=new HashMap<>();
        for (Rule r:rules) {
            Rule previous=index.put(
                r.dataset()+"|"+r.id(),r);
            check(previous==null,
                "Duplicate catalog key: "+r.id());
        }
        return index;
    }

    static void validateFinding(Finding f) {
        check(f.eligible()>0 && f.affected()>0
            && f.affected()<=f.eligible(),
            "Invalid numerator/denominator "+f.id());
        check(f.windowEnd().isAfter(f.windowStart())
            && !f.evaluatedAt().isBefore(f.windowEnd()),
            "Invalid window/evaluation time "+f.id());
    }

    static void validatePolicy(Policy p) {
        check(p.expiresAt().isAfter(p.validFrom())
            && !p.expiresAt().isAfter(
                p.validFrom().plus(Duration.ofDays(14))),
            "Invalid exception TTL "+p.id());
        check(p.maxCount()>=0
            && p.maxFraction().compareTo(BigDecimal.ZERO)>=0
            && p.maxFraction().compareTo(BigDecimal.ONE)<=0,
            "Invalid impact cap "+p.id());
        check(!p.accountableOwner().equals(p.riskApprover()),
            "Invalid SoD "+p.id());
        check(p.reviewHours()>=1 && p.reviewHours()<=168,
            "Invalid review cadence "+p.id());
        check(!p.remediationDueAt().isBefore(p.validFrom())
            && !p.remediationDueAt().isAfter(p.expiresAt()),
            "Invalid remediation due "+p.id());
        check(p.submittedAt().isBefore(p.expiresAt()),
            "Submission after expiration "+p.id());
        if (p.workflow().equals("APPROVED")) {
            check(p.approvedAt()!=null
                && !p.approvedAt().isBefore(p.submittedAt())
                && !p.approvedAt().isAfter(p.validFrom()),
                "Invalid approval time "+p.id());
        } else {
            check(p.approvedAt()==null,
                "Non-approved case has approval "+p.id());
        }
        if (p.revokedAt()!=null) {
            check(!p.revokedAt().isBefore(p.validFrom())
                && p.revokedAt().isBefore(p.expiresAt()),
                "Invalid revoke interval "+p.id());
        }
    }

    static Decision decide(
        Finding f,Map<String,Rule> catalog,
        List<Policy> policies,List<Owner> owners,
        Instant asOf
    ) {
        validateFinding(f);
        check(!asOf.isBefore(f.evaluatedAt()),
            "Deciding before evidence evaluated "+f.id());
        Rule rule=catalog.get(f.dataset()+"|"+f.rule());
        check(rule!=null,"Missing rule catalog "+f.id());

        List<Policy> candidates=policies.stream()
            .filter(p -> p.dataset().equals(f.dataset())
                && p.rule().equals(f.rule())
                && p.version().equals(f.version())
                && p.region().equals(f.region())
                && p.purpose().equals(f.purpose()))
            .toList();
        Policy p=candidates.size()==1?candidates.get(0):null;
        List<Owner> matchedOwners=owners.stream()
            .filter(o -> o.active(f.dataset(),asOf))
            .toList();
        String currentOwner=matchedOwners.size()==1
            ?matchedOwners.get(0).primary():null;

        String reason;
        if (rule.hardGate()) {
            reason="HARD_GATE_UNWAIVABLE";
        } else if (!f.evidence().equals("FINAL")) {
            reason="EVIDENCE_NOT_FINAL";
        } else if (!f.version().equals(rule.version())) {
            reason="RULE_VERSION_MISMATCH";
        } else if (candidates.size()>1) {
            reason="POLICY_OVERLAP";
        } else if (candidates.isEmpty()) {
            reason="NO_EXCEPTION_SCOPE";
        } else if (!p.workflow().equals("APPROVED")
                || p.approvedAt()==null
                || p.approvedAt().isAfter(asOf)) {
            reason="DECISION_NOT_APPROVED";
        } else if (matchedOwners.size()!=1
                || !p.accountableOwner().equals(currentOwner)) {
            reason="OWNER_INVALID";
        } else if (asOf.isBefore(p.validFrom())
                || f.windowStart().isBefore(p.validFrom())) {
            reason="NOT_YET_EFFECTIVE";
        } else if (!asOf.isBefore(p.expiresAt())
                || !f.windowStart().isBefore(p.expiresAt())) {
            reason="EXPIRED";
        } else if (p.revokedAt()!=null
                && !p.revokedAt().isAfter(asOf)) {
            reason="REVOKED";
        } else if (p.closedAt()!=null
                && !p.closedAt().isAfter(asOf)) {
            reason="CLOSED";
        } else if (!p.controlVerified()) {
            reason="CONTROL_NOT_VERIFIED";
        } else if (f.affected()>p.maxCount()
                || rate(f.affected(),f.eligible())
                    .compareTo(p.maxFraction())>0) {
            reason="IMPACT_CAP_EXCEEDED";
        } else {
            reason="ACCEPTED_WITH_EXCEPTION";
        }
        return new Decision(
            f.id(),p==null?null:p.id(),
            currentOwner,candidates.size(),reason);
    }

    static Map<String,String> expected() {
        return Map.ofEntries(
            Map.entry("F01","ACCEPTED_WITH_EXCEPTION"),
            Map.entry("F02","NO_EXCEPTION_SCOPE"),
            Map.entry("F03","EXPIRED"),
            Map.entry("F04","HARD_GATE_UNWAIVABLE"),
            Map.entry("F05","REVOKED"),
            Map.entry("F06","IMPACT_CAP_EXCEEDED"),
            Map.entry("F07","NOT_YET_EFFECTIVE"),
            Map.entry("F08","ACCEPTED_WITH_EXCEPTION"),
            Map.entry("F09","NO_EXCEPTION_SCOPE"),
            Map.entry("F10","CONTROL_NOT_VERIFIED"),
            Map.entry("F11","EVIDENCE_NOT_FINAL"),
            Map.entry("F12","OWNER_INVALID"),
            Map.entry("F13","EXPIRED"),
            Map.entry("F14","ACCEPTED_WITH_EXCEPTION"),
            Map.entry("F15","DECISION_NOT_APPROVED")
        );
    }

    static void golden(
        List<Rule> rules,List<Finding> findings,
        List<Policy> policies,List<Owner> owners,
        Map<String,Decision> actual
    ) {
        check(rules.size()==14 && findings.size()==15
            && policies.size()==13 && actual.size()==15,
            "Fixture count mismatch");
        long accepted=0;
        Set<String> findingIds=new HashSet<>();
        Set<String> policyIds=new HashSet<>();
        for (Finding f:findings) {
            check(findingIds.add(f.id()),
                "Duplicate finding ID");
            Decision d=actual.get(f.id());
            check(d!=null && d.reason().equals(
                expected().get(f.id())),
                "Golden decision mismatch "+f.id());
            if (d.reason().equals(
                "ACCEPTED_WITH_EXCEPTION")) accepted++;
        }
        for (Policy p:policies) {
            validatePolicy(p);
            check(policyIds.add(p.id()),
                "Duplicate policy ID");
        }
        check(accepted==3 && actual.size()-accepted==12,
            "Expected 3 eligible and 12 ineligible");

        Finding f14=findings.stream().filter(
            f -> f.id().equals("F14"))
            .findFirst().orElseThrow();
        Policy ex12=policies.stream().filter(
            p -> p.id().equals("EX012"))
            .findFirst().orElseThrow();
        check(f14.affected()==ex12.maxCount()
            && rate(f14.affected(),f14.eligible())
                .compareTo(ex12.maxFraction())==0,
            "Boundary at max count and rate must be inclusive");

        Policy ex11=policies.stream().filter(
            p -> p.id().equals("EX011"))
            .findFirst().orElseThrow();
        check(ex11.expiresAt().equals(AS_OF)
            && AS_OF.minusNanos(1).isBefore(
                ex11.expiresAt())
            && !AS_OF.isBefore(ex11.expiresAt()),
            "Exclusive expiration boundary");

        // Two candidates for one scope must be rejected.
        List<Policy> duplicated=new ArrayList<>(policies);
        duplicated.add(policies.stream().filter(
            p -> p.id().equals("EX001"))
            .findFirst().orElseThrow());
        Finding f01=findings.stream().filter(
            f -> f.id().equals("F01"))
            .findFirst().orElseThrow();
        check(decide(f01,catalog(rules),duplicated,owners,AS_OF)
            .reason().equals("POLICY_OVERLAP"),
            "Policy overlap must fail closed");

        // No accountable owner at decision time must not pass.
        List<Owner> missingOwner=owners.stream()
            .filter(o -> !o.dataset().equals("orders_core"))
            .toList();
        check(decide(f01,catalog(rules),policies,missingOwner,AS_OF)
            .reason().equals("OWNER_INVALID"),
            "Missing owner must fail closed");

        Finding capPlusOne=new Finding(
            f14.id(),f14.dataset(),f14.rule(),
            f14.version(),f14.region(),f14.purpose(),
            f14.windowStart(),f14.windowEnd(),
            f14.evaluatedAt(),f14.affected()+1,
            f14.eligible(),f14.evidence(),
            f14.sourceSnapshot(),f14.manifestSnapshot());
        check(decide(capPlusOne,catalog(rules),policies,owners,AS_OF)
            .reason().equals("IMPACT_CAP_EXCEEDED"),
            "Count/rate limit breach must reject");

        // Reminders are not automatic renewals.
        Instant deadline=AS_OF.plus(Duration.ofHours(48));
        Set<String> expiring=new HashSet<>();
        for (Policy p:policies) {
            if (p.workflow().equals("APPROVED")
                && p.approvedAt()!=null
                && !p.approvedAt().isAfter(AS_OF)
                && p.expiresAt().isAfter(AS_OF)
                && !p.expiresAt().isAfter(deadline)
                && (p.revokedAt()==null
                    || p.revokedAt().isAfter(AS_OF))
                && (p.closedAt()==null
                    || p.closedAt().isAfter(AS_OF))) {
                expiring.add(p.id());
            }
        }
        check(expiring.equals(Set.of("EX001","EX005")),
            "48-hour warning fixture mismatch");
        check(actual.get("F04").reason()
            .equals("HARD_GATE_UNWAIVABLE"),
            "Financial hard gate cannot be waived");
    }

    public static void main(String[] args) {
        List<Rule> rules=rules();
        List<Finding> findings=findings();
        List<Policy> policies=policies();
        List<Owner> owners=owners();
        Map<String,Rule> catalog=catalog(rules);
        Map<String,Decision> actual=new HashMap<>();
        for (Finding f:findings) {
            Decision d=decide(f,catalog,policies,owners,AS_OF);
            check(actual.put(f.id(),d)==null,
                "Duplicate finding decision");
        }
        golden(rules,findings,policies,owners,actual);

        int eligible=0;
        for (Finding f:findings) {
            Decision d=actual.get(f.id());
            System.out.printf(
                "%s %s policy=%s owner=%s%n",
                f.id(),d.reason(),d.exceptionId(),d.currentOwner());
            if (d.reason().equals("ACCEPTED_WITH_EXCEPTION"))
                eligible++;
        }
        System.out.printf(
            "findings=%d accepted=%d not_accepted=%d%n",
            findings.size(),eligible,
            findings.size()-eligible);
        System.out.println("Golden tests PASS");
    }
}
~~~

### 16.3. Kết quả mong đợi

~~~text
F01 ACCEPTED_WITH_EXCEPTION policy=EX001
F02 NO_EXCEPTION_SCOPE policy=null
F03 EXPIRED policy=EX002
F04 HARD_GATE_UNWAIVABLE policy=EX003
F05 REVOKED policy=EX004
F06 IMPACT_CAP_EXCEEDED policy=EX005
F07 NOT_YET_EFFECTIVE policy=EX006
F08 ACCEPTED_WITH_EXCEPTION policy=EX007
F09 NO_EXCEPTION_SCOPE policy=null
F10 CONTROL_NOT_VERIFIED policy=EX008
F11 EVIDENCE_NOT_FINAL policy=EX009
F12 OWNER_INVALID policy=EX010
F13 EXPIRED policy=EX011
F14 ACCEPTED_WITH_EXCEPTION policy=EX012
F15 DECISION_NOT_APPROVED policy=EX013
findings=15 accepted=3 not_accepted=12
Golden tests PASS
~~~

Chương trình cũng in owner hiện hành ở mỗi dòng; phần minh họa rút gọn cột đó. Hai trạng thái phải vẫn tách biệt: **finding vẫn là FAIL của dữ liệu**, còn **accepted** chỉ cho phép một phạm vi sử dụng tạm thời.

### 16.4. Giới hạn cần nhớ

- Java nhận synthetic counters/policies; **không chạy profiling hoặc kết nối PostgreSQL/Kafka/HTTP**.
- Demo chưa xác thực chữ ký/role, SoD ở cấp cá nhân, approver revocation, data access rights hay regulatory restrictions.
- Boolean `controlVerified` cần được thay bằng attestation có owner/version/validity và phép đo monitoring.
- Không có DB transaction, event-driven revoke, concurrency, idempotent publication/outbox hoặc policy cache.
- Không xử lý automatic historical reapproval/restatement, không tự gia hạn.
- Mã Java trong tài liệu dành cho người học chạy; bước soạn bài **không thực thi compiler hay STEP 6 content QA**.

## 17. Runbook: xử lý ngoại lệ từ phát hiện đến kết thúc

### 17.1. Bước 1 — Ghi nhận và xác minh finding gốc

Khi một rule FAIL, trước khi mở ngoại lệ phải xác minh:

1. `dataset_id, rule_id, rule_version, source_snapshot_id` có đúng không.
2. Population được đánh giá là **expected keys, physical deliveries, eligible business records** hay một tập khác.
3. Numerator/denominator có không âm, sample count phù hợp và không bị duplicate bởi JOIN/replay.
4. Manifest/reference có đủ và đã FINAL theo cutoff không.
5. Lỗi thuộc **sáu chiều nào**, có CDE/business criticality không.
6. Tác động downstream: consumer, số bản, số tiền, partition, thời gian đã phát hành.
7. Root cause đang nghi ngờ và việc sửa nguồn đã có owner/deadline chưa.
8. Có rule hard gate hoặc yêu cầu pháp lý **không thể miễn theo quy trình chuẩn** không.

Nếu monitor trả UNKNOWN/ERROR, ưu tiên **khôi phục evidence** chứ không xin ngoại lệ để biến sensor outage thành PASS.

### 17.2. Bước 2 — Đề xuất phạm vi hẹp và kiểm soát bù trừ

Request hợp lệ phải nêu:
- **Vì sao nguồn chưa khắc phục ngay?** Dependency, lịch sửa source, giải pháp tạm thay thế.
- **Phạm vi:** dataset/rule/version/region/business purpose; không wildcard ngoài policy.
- **Thời hạn:** valid_from, expires_at, remediation_due_at, review frequency.
- **Trần:** số impacted records/keys và fraction trên population khai báo.
- **Owner:** accountable owner, deputy, steward, source owner, current assignee.
- **Approver:** người được ủy quyền độc lập, quy trình SoD.
- **Compensating controls:** ví dụ đối soát manifest độc lập, hold financial outputs, cảnh báo downstream, sampling thủ công định kỳ.
- **Bằng chứng:** source counts, manifest/reference versions, risk case, runbook, test records.
- **Exit criteria:** những chỉ số và hard gates phải đạt để đóng ngoại lệ.

Không nhận yêu cầu chỉ ghi “chấp nhận vì gấp”. Emergency exception có thể có workflow rút gọn theo governance nhưng vẫn phải có **thẩm quyền, thời hạn rất ngắn, phạm vi, evidence và retrospective review**; không dùng sự khẩn cấp để tự vượt qua luật/hard gates.

### 17.3. Bước 3 — Phê duyệt, không chỉ nhấn một nút

Risk approver kiểm:
- Rule có được phép ngoại lệ không; critical hard gates có cơ chế riêng nếu được phép.
- Owner/producer/steward có xác nhận trạng thái nguồn không.
- Business purpose và consumer có nằm trong thẩm quyền quyết định không.
- Số liệu có FINAL và các controls thực sự vận hành không.
- TTL/caps có tương xứng rủi ro không.
- Đã tồn tại policy overlap/ngoại lệ trước đó chưa; có lịch gia hạn nhiều lần đáng ngại không.
- Kế hoạch correction, due_at và deadline escalation rõ không.
- Approver có độc lập với requester/owner theo chính sách SoD không.

Khi phê duyệt, tạo **decision/audit event bất biến**, có policy version và scope hash. Nếu REJECTED, giữ lý do từ chối. Không cho request APPROVED thiếu `approved_at`.

### 17.4. Bước 4 — Giám sát liên tục trong thời hạn

Một APPROVED không có nghĩa có thể dừng đánh giá. Trong mỗi window:
1. Re-evaluate tất cả DQ rules và ghi raw numerator/denominator.
2. Xác định owner hiện hành/handovers và control attestation.
3. Tính eligibility tại **decision_asof**.
4. Nếu rule hard, thiếu evidence, scope sai, expiry/revoke, cap exceeded: **ngừng chấp nhận ngay**.
5. Tạo notification có severity, owner, incident ID, due_at, reason và link evidence.
6. Tiếp tục ghi trend, số lỗi và thời gian còn lại. Không ẩn lỗi khỏi dashboard.
7. Nếu kiểm soát bù trừ bị gián đoạn, tạm dừng quyền dùng theo ngoại lệ tới khi được xác minh lại.

Một **phép đo mới** không tự nâng cap của ngoại lệ cũ. Khi affected_count tăng vượt trần, cần action/approval mới, không update numerator cho đủ ngưỡng.

### 17.5. Bước 5 — Cảnh báo sắp hết hạn và escalations

Gợi ý policy minh họa:
- **T−48 giờ:** owner và deputy nhận nhắc review remediation, report evidence.
- **T−24 giờ:** nếu chưa đạt exit criteria, thông báo approver và consumer, lên kế hoạch hold/correction.
- **T−0:** runtime tự không còn áp dụng ngoại lệ; đổi disposition EXPIRED theo clock.
- **Quá remediation due_at:** tạo/escalate issue theo SLA, dù exception chưa hết hạn.
- **Bị REVOKED:** dừng áp dụng ngay tại effective revoke time, gửi event cho publication pipeline và rà consumers có quyết định dùng trong khoảng chuyển tiếp.
- **Vượt cap:** chặn ngoại lệ tức thì trong finding/window bị ảnh hưởng; điều tra root cause và impacted scope.

Lưu ý đối với EX005: **sắp hết hạn** và **đã vượt trần** cùng tồn tại. Không dùng một reminder “còn 12 giờ” để che lý do xử lý nghiêm trọng hơn là cap exceeded.

### 17.6. Bước 6 — Khắc phục, xác minh và đóng

Đóng ngoại lệ chỉ khi:
1. Source correction/backfill/replay có source ID, revision và owner.
2. Rule/metric được đánh giá lại với evidence FINAL, giữ snapshot gốc.
3. Manifest/reference reconciliation đạt theo contract.
4. Những consumers đã dùng bản có vấn đề được thông báo và restate nếu cần.
5. Compensating control không còn cần thiết hoặc được thay bằng kiểm soát bền vững.
6. Critical gates và publication policy được phê duyệt.
7. Owner, steward và approver xác nhận exit criteria; lưu actor/time/evidence.
8. Audit ghi CLOSED, link correction snapshot, không xóa findings và policy cũ.

Không coi `close incident` là `rule PASS`; và không coi `rule PASS` trong một snapshot mới là tự động quyết định **mọi** dữ liệu quá khứ đủ điều kiện công bố.

## 18. Phân tích những tình huống khó từ bộ dữ liệu

### 18.1. F01 — ACCEPTED không làm completeness thành 100%

- Dữ liệu orders_core NORTH thiếu **8/1.000 expected keys**.
- EX001 được duyệt, đúng region, đúng rule, owner team_orders, thời hạn còn hiệu lực.
- Control được xác nhận; cap10 và1% đều không vượt.
- Kết quả: **ACCEPTED_WITH_EXCEPTION** cho internal operations.
- Metric nguồn: completeness=**992/1.000=99,2%**, rule vẫn FAIL.
- Publication/cấu hình consumer phải đánh dấu có ngoại lệ, snapshot/risk case và phạm vi; không dùng ngầm cho settlement.

### 18.2. F02 — Scope SOUTH không được mượn ngoại lệ NORTH

- Finding orders_core completeness_missing ở SOUTH, affected7/1000.
- EX001 chỉ áp cho NORTH.
- Dù số lỗi dưới giới hạn EX001, F02 là **NO_EXCEPTION_SCOPE**.
- Không thêm wildcard region để “giảm số cảnh báo” khi chưa có risk assessment và approval mới.

### 18.3. F03 — Một APPROVED đã quá hạn

- EX002 đã được phê duyệt trước kỳ hiệu lực, nhưng kết thúc lúc **10:00 ngày 10/12**.
- Finding F03 của cửa sổ11:00–12:00 và decision as-of12:00.
- Kết quả: **EXPIRED**, không tự renew.
- Owner cần remediation hoặc submit hồ sơ mới, approver phải xem xét residual risk hiện tại.

### 18.4. F04 — Sự cố tài chính không được miễn qua workflow thường

- Payments có **một amount mismatch trên 500 bản eligible**.
- Rule catalog đánh dấu critical hard gate.
- EX003 chỉ mới SUBMITTED; kể cả được APPROVED bởi người không có quyền đặc biệt thì vẫn **không được dùng cơ chế ngoại lệ chuẩn để bỏ gate**.
- Kết quả: **HARD_GATE_UNWAIVABLE**.
- Hành động: đối soát ledger/source-of-truth, quarantine/hold publication, tìm affected keys và approver có thẩm quyền nếu có quy trình riêng phù hợp.

### 18.5. F05 — Thu hồi sớm có hiệu lực ngay

- EX004 có hạn đến13/12 nhưng bị REVOKED lúc11:00 ngày10/12.
- Finding/window và decision as-of thuộc thời điểm sau revoke.
- Kết quả: **REVOKED** dù thời hạn expiry chưa tới.
- Publication worker phải thấy revocation event, không dựa trên cache APPROVED cũ.

### 18.6. F06 — Vượt cap có thể xảy ra trước expiry

- Orders uniqueness_duplicate SOUTH affected **6/1.000=0,6%**.
- EX005 cap5 và0,5%, còn hiệu lực thời gian nhưng **không đủ giới hạn**.
- Kết quả: **IMPACT_CAP_EXCEEDED**.
- Không tăng cap trong database bằng update trực tiếp. Mở remediation và đánh giá lại với owner/approver.

### 18.7. F07 — Đã được duyệt nhưng chưa tới ngày bắt đầu

- EX006 có valid_from lúc00:00 ngày **11/12**.
- Decision đang là12:00 ngày **10/12**.
- Kết quả: **NOT_YET_EFFECTIVE**, không áp dụng hồi tố.

### 18.8. F08 — Ngoại lệ hợp lệ cho trễ dữ liệu

- Inventory NORTH có 7/1000 late, cap10/0,8%.
- EX007 APPROVED, owner/controls/evidence hợp lệ và còn thời hạn.
- Kết quả: **ACCEPTED_WITH_EXCEPTION**, nhưng timeliness thực vẫn giảm và consumer phải thấy cảnh báo/trend.

### 18.9. F09 — Không có hồ sơ theo rule

- Customer completeness_missing NORTH không có policy.
- Kết quả: **NO_EXCEPTION_SCOPE**.
- Không suy “customer_profiles có một ngoại lệ khác” rồi tự miễn mọi lỗi dataset.

### 18.10. F10 — Controls chưa xác minh

- EX008 APPROVED, đúng scope và count1/1000 dưới cap.
- `compensating_control_verified=FALSE`.
- Kết quả: **CONTROL_NOT_VERIFIED**.
- Để áp dụng phải có bằng chứng control hợp lệ trong thời gian yêu cầu, không chỉ đổi boolean bằng tay.

### 18.11. F11 — Evidence PENDING

- Inventory validity_bad_qty SOUTH affected2/1000.
- EX009 đúng rule/region, cap và thời hạn.
- Finding evidence_state=PENDING, chưa có manifest/đánh giá FINAL.
- Kết quả: **EVIDENCE_NOT_FINAL**, không biến PENDING thành “không có lỗi”.

### 18.12. F12 — Chuyển owner làm ngoại lệ cần recertify

- EX010 được chấp thuận khi customer_profiles do team_customer_data quản lý.
- Từ09/12, owner dataset là **team_crm_platform**.
- Ngày10/12, EX010 vẫn gắn owner cũ → **OWNER_INVALID**.
- Hành động: ghi handover, business/steward review, tạo approval/exception version mới nếu còn cần; giữ nguyên lịch sử owner.

### 18.13. F13 — Ranh giới hết hạn chính xác

- EX011 hết hạn **12:00:00** và decision as-of đúng **12:00:00**.
- Vì [valid_from,expires_at), điều kiện `asof < expires_at` là FALSE.
- Kết quả: **EXPIRED**, không được cho phép thêm một millisecond/giây theo mặc định.

### 18.14. F14 — Chạm đúng hai trần vẫn hợp lệ

- EX012 cap count5 và affected rate0,5%.
- F14 có **5/1000=0,5%**; cả hai bằng trần.
- Kết quả: **ACCEPTED_WITH_EXCEPTION** do dùng so sánh `<=`.
- Nếu lên6/1000 thì **IMPACT_CAP_EXCEEDED**, không được làm tròn0,6 thành0,5%.

### 18.15. F15 — Chưa có phê duyệt

- EX013 workflow SUBMITTED, chưa có approved_at.
- F15 rule có thể được cân nhắc ngoại lệ nhưng hồ sơ **chưa được duyệt**.
- Kết quả: **DECISION_NOT_APPROVED**.
- Không dùng thời gian valid_from đã nhập trên form như bằng chứng phê duyệt.

## 19. Chỉ số và SLO cho quản trị ngoại lệ

### 19.1. Không chỉ đếm số ngoại lệ đang APPROVED

| Chỉ số | Grain và công thức | Vì sao cần |
|---|---|---|
| `exception_application_rate` | Số findings có ACCEPTED_WITH_EXCEPTION / findings eligible được đánh giá | Phạm vi tạm chấp nhận, **không phải data pass rate** |
| `findings_without_valid_exception` | Findings thiếu quyền sử dụng / total findings | Công việc và publication risk |
| `unwaivable_violation_count` | Critical hard-gate findings đã xác nhận | Ưu tiên sửa ngay |
| `exceptions_expiring_48h` | Policies approved chưa revoke/close, hết hạn trong48h | Nhắc review và hành động |
| `expired_still_used_count` | Publication decisions dùng policy hết hạn | Chỉ báo vi phạm kiểm soát |
| `revocation_propagation_lag` | Thời điểm consumer chặn−thời điểm revoke có hiệu lực | Chống stale cached approval |
| `owner_recognition_rate` | Exceptions có đúng một current accountable owner / exceptions cần giám sát | Tránh ngoại lệ mồ côi |
| `SoD_violation_count` | Approval do requester/owner không độc lập theo policy | Phân quyền |
| `compensating_control_pass_rate` | Control attestations hợp lệ / controls required | Hiệu lực mitigation |
| `affected_cap_breach_count` | Findings vượt count/fraction cap | Ngừng áp dụng ngoại lệ |
| `renewal_count_per_root_cause` | Số hồ sơ kế nhiệm cùng root cause trong cửa sổ | Phát hiện workaround kéo dài |
| `median_exception_duration` | Duration of effective approved exceptions | Kiểm soát TTL |
| `remediation_overdue_count` | Open remediation với due_at < as-of | Trách nhiệm khắc phục |
| `time_to_correct_source` | Verified correction time−first confirmed finding | Năng lực xử lý |
| `reopened_after_close_rate` | Lỗi tái phát sau closure / closed cases đủ quan sát | Chất lượng closure |
| `exception_registry_availability` | Reads consistent/successful / reads required | Bảo đảm fail-closed runtime |
| `DQ_measurement_coverage` | Final comparable evaluations / expected evaluations | Phát hiện điểm mù |
| `consumer_notice_compliance` | Consumers đã được thông báo đúng hạn / consumers cần báo | Hạn chế tác động |

Một SLO quản trị tốt **không nên thưởng việc tạo nhiều ngoại lệ**. Ví dụ “tỷ lệ ngoại lệ được APPROVED càng cao càng tốt” dễ thúc đẩy miễn kiểm soát để đạt KPI. Nên theo dõi **giảm debt, giảm lỗi gốc, hạn TTL ngắn và bảo vệ hard gates**.

### 19.2. Ví dụ mục tiêu vận hành

Các con số sau chỉ minh họa, cần xác định theo risk appetite và mức độ criticality:

- **100% ngoại lệ APPROVED** có owner, risk approver độc lập và thời hạn xác định.
- **0 ngoại lệ standard** áp lên rule không được miễn của financial CDE.
- **0 publication decision** sử dụng ngoại lệ đã hết hạn/thu hồi/vượt cap.
- **100% ngoại lệ sắp hết hạn** được nhắc trước 48 giờ và có người nhận.
- **100% ngoại lệ có owner change** được recertify hoặc chấm dứt trước lần sử dụng mới.
- **100% compensating controls critical** có evidence/attestation còn hiệu lực.
- **100% việc gia hạn** có ID/quyết định mới, không ghi đè TTL cũ.
- **P95 thời gian từ cap breach đến cảnh báo** trong ngưỡng được doanh nghiệp phê duyệt.
- **100% closed exceptions** có verified correction và source reference.

Không coi missing denominator là 0% hay 100% cho tỷ lệ điều hành. Mọi SLO đều cần owner, thời gian đo, population và cách xử lý unknown.

### 19.3. Báo cáo lãnh đạo không được che rủi ro

Dashboard nên có bốn phần:
1. **Raw DQ health:** các chiều chất lượng và evidence coverage, không “loại trừ” findings đã được waiver.
2. **Exception lifecycle:** submitted/approved/expiring/expired/revoked/closed, days remaining, caps, risk cases.
3. **Action/ownership:** current owner, deputy, approver, blocked findings, overdue remediation và handover.
4. **Consumer publication:** bản nào dùng ngoại lệ, business purpose, thời gian, affected scope, approvals và restatements.

Mỗi thẻ “temporarily accepted” có tooltip: **tạm chấp nhận sai lệch theo điều kiện**, không đồng nghĩa **dữ liệu đã hợp lệ/chính xác**.

## 20. Giao diện quản lý và API quyết định ngoại lệ

### 20.1. Bảng danh sách và trang chi tiết

Cột cần thiết:
- Exception ID/version, dataset, rule, dimension, CDE flag, source/region và business purpose.
- Owner hiện hành, owner khi approval, deputy, requester, approver authority.
- Workflow và runtime eligibility **tách riêng**.
- Valid_from, expires_at, time remaining, revoked_at, remediation_due_at.
- Max count/fraction vs observed numerator/denominator gốc.
- Evidence FINAL/UNKNOWN, control attestation, policy/build version.
- Linked incidents, correction status, last review, consumer notices.
- Tác vụ có quyền: **approve, reject, revoke, request review, close, propose renewal**, không bật lại expired bằng tay.

Lọc theo owner có hai chế độ: **owner lịch sử khi phê duyệt** và **current accountable owner/assignee**. Không biến bộ lọc owner hiện hành thành công cụ xóa lịch sử accountability.

### 20.2. Payload API minh họa cho finding đã có ngoại lệ

~~~json
{
  "finding_id": "F01",
  "dataset_id": "orders_core",
  "rule_id": "completeness_missing",
  "rule_version": "dq-orders-v7",
  "region": "NORTH",
  "business_purpose": "internal_operations",
  "window_start_utc": "2026-12-10T11:00:00Z",
  "decision_asof_utc": "2026-12-10T12:00:00Z",
  "quality_rule_result": "FAIL",
  "affected_count": 8,
  "eligible_count": 1000,
  "exception": {
    "id": "EX001",
    "workflow": "APPROVED",
    "disposition": "ACCEPTED_WITH_EXCEPTION",
    "accountable_owner": "team_orders",
    "risk_approver": "team_sales_governance",
    "expires_at_utc": "2026-12-12T00:00:00Z",
    "max_affected_count": 10,
    "max_affected_fraction": 0.01,
    "compensating_control_verified": true
  },
  "publication_state": "REQUIRES_CONSUMER_SCOPE_CHECK"
}
~~~

Không nên truyền một boolean `is_quality_pass=true` trong payload này. Nếu consumer yêu cầu mục đích khác `internal_operations`, engine phải **đánh giá lại scope và publication policy**, không tái dùng decision F01 một cách vô điều kiện.

### 20.3. Phân biệt nguồn sự thật và cache

Nguồn authority cho quyết định:
- Policy/approval ledger có audit.
- Finding data từ evaluator đã FINAL.
- Owner/approver registry hiệu lực thời gian.
- Control attestation và remediation state.
- Publication/consumer access policy.

Cache hoặc search index chỉ là **bản sao có version**. Quyết định sensitive/financial không được fail-open nếu registry unreachable hoặc có revocation chưa đồng bộ. Ghi `policy_etag, decided_at, evidence_snapshot_id` để truy vết.

## 21. Những sai lầm thường gặp trong quản trị ngoại lệ

| Anti-pattern | Nguy cơ | Thiết kế đúng |
|---|---|---|
| Tắt DQ rule sau khi APPROVED | Mất phát hiện lỗi mới | Rule vẫn chạy, lưu raw findings |
| Sửa numerator thành 0 khi có ngoại lệ | Score chất lượng bị giả tạo | Exception disposition tách biệt |
| Dùng exception của NORTH cho SOUTH | Scope creep | Match dataset/rule/version/region/purpose |
| Dùng policy của cùng dataset cho mọi rule | Sai semantics và impact | Khóa rule ID cụ thể |
| Có APPROVED thì coi ACTIVE mãi | Áp dụng sau hết hạn/thu hồi | Tính hiệu lực từ timestamps |
| Để `expires_at=NULL` cho ngoại lệ tạm | Không có điểm chấm dứt | Hạn hữu hạn bắt buộc |
| Dùng `<=expires_at` | Đúng lúc hết hạn vẫn áp | [valid_from,expires_at) |
| Tự gia hạn bằng cron | Risk acceptance vô thời hạn | New request/new approval/new ID |
| UPDATE ngày hết hạn của quyết định cũ | Không tái lập được audit | Bitemporal versions và supersedes |
| Approval có thể backdate tùy ý | Hợp thức hóa sử dụng sai | Approval effective controls và event ledger |
| Dùng submitted_at làm approval | Chưa duyệt nhưng đã dùng | State, approver, approved_at |
| Requester tự duyệt bằng vai trò khác | Vi phạm SoD | Authorized independent reviewer |
| Chỉ check approver team khác owner | Hai nhãn team có thể cùng cá nhân | Kiểm actor và authority ở server |
| Ngầm cho critical hard gate waiver | Bỏ kiểm soát dữ liệu trọng yếu | Unwaivable gating/escalation riêng |
| Lấy quality score bù tài chính mismatch | Gây sai báo cáo tiền | Không bù trừ hard gates |
| Dùng reference timeout làm finding pass | Thiếu bằng chứng | UNKNOWN/ERROR riêng |
| Compensating control chỉ là checkbox | Không biết control còn chạy | Evidence/attestation có thời hạn |
| Không đặt trần count/rate | Ngoại lệ phình vô hạn | Cả max count **AND** max fraction |
| Dùng OR cho hai giới hạn | Vượt một trần vẫn được miễn | Bắt buộc thỏa cả hai |
| So phần trăm đã ROUND | Sai ở sát ngưỡng | BigDecimal/NUMERIC gốc |
| Thấy count5/max5 rồi cho6 | Off-by-one | Test boundary inclusive/exclusive |
| Không lưu mẫu số | Không tái lập impact | Numerator, denominator, grain |
| Cộng affected records nhiều rules | Double count | Distinct stable keys nếu đo union |
| Không lưu source manifest/reference version | Evidence không thể tái lập | Immutable snapshot IDs |
| Không lưu mục đích sử dụng | Ngoại lệ được dùng cho consumer sai | Purpose-specific acceptance |
| Lấy owner hiện tại ghi đè owner cũ | Xóa trách nhiệm lịch sử | Effective-dated owner + handover |
| Gắn owner cũ sau tái cơ cấu mà không review | Người hiện hành không nhận risk | Recertification hoặc stop |
| Chọn MIN(policy_id) khi có overlap | Policy scope xung đột bị che | POLICY_OVERLAP fail closed |
| Coi hai chính sách kế nhiệm không giao thời gian là overlap | Chặn renewal hợp lệ | Temporal candidate resolution |
| Một policy approved nhưng không có remediation due | Không ai chịu trách nhiệm sửa | Accountable owner + due + escalation |
| Đồng nhất remediation due với expiry | Gia hạn sửa bằng gia hạn miễn trừ | Hai clocks riêng |
| Chỉ cảnh báo khi đã hết hạn | Không có thời gian xử lý | Nhắc T−48h/T−24h |
| Chỉ xem những policy APPROVED | Bỏ qua expired, revoked, submitted debt | Lifecycle dashboard đầy đủ |
| Đếm APPROVED như số lỗi đã xử lý | Chất lượng ảo | Raw DQ vs exception vs correction |
| Một lần được ngoại lệ thì cache mãi | Revocation không có tác dụng | Policy version, invalidation, TOCTOU |
| Nếu registry lỗi thì coi last-known approval đủ | Fail-open | Conservative staleness/fail-closed |
| Chỉ lưu `updated_at` | Không biết ai đã duyệt/thu hồi | Append-only audit events |
| Đóng ticket khi dashboard chuyển xanh | Source có thể chưa reconcile | Re-evaluation, audit, approval |
| Không thông báo consumer đã dùng bản lỗi | Downstream tiếp tục sai | Consumer notice và restatement |
| Cấp dashboard viewer quyền đọc raw PII | Rủi ro riêng tư | Aggregate, RBAC/ABAC, audit |
| Đo tỷ lệ “approved càng nhiều càng tốt” | Khuyến khích waiver debt | DQ improvement và remediation |
| Dùng thông tin ngoại lệ chưa duyệt làm policy | Governance bị bypass | Chỉ decision authority cấp quyền |
| Mất actor/change history khi handover | Không điều tra được trách nhiệm | Bitemporal audit/signed events |

Những sai lầm này cho thấy ngoại lệ là **một cơ chế quản trị rủi ro trong môi trường dữ liệu còn sai**, không phải cách thay đổi kết luận đo lường để đạt chỉ số đẹp.

## 22. Bài tập thực hành có lời giải

### Bài tập A — Ngoại lệ có làm dữ liệu thành PASS không?

Orders NORTH thiếu 8/1.000 expected keys, nhưng EX001 được duyệt.

**Lời giải:** **Không.** Completeness thực là 992/1.000=99,2% và rule vẫn FAIL. Chỉ có **ACCEPTED_WITH_EXCEPTION** cho phạm vi internal operations theo cap/time/control đã duyệt.

### Bài tập B — Hai giới hạn phải đồng thời đạt

EX001 cho tối đa10 affected và tối đa1%. F01 có8/1.000.

**Lời giải:** 8≤10 và 8/1000=0,8%≤1%, nên **đạt cả hai trần**. Kết quả cuối còn cần approval, owner, evidence, thời hạn và business purpose.

### Bài tập C — Ngoại lệ NORTH dùng cho SOUTH?

EX001 áp cho orders_core/completeness_missing/NORTH; F02 giống rule nhưng region SOUTH và7/1000.

**Lời giải:** **NO_EXCEPTION_SCOPE**. Region là một phần scope; không mượn cap của NORTH dù số lỗi thấp.

### Bài tập D — Đúng thời gian hết hạn

EX011 có expires_at 12:00:00, decision_asof cũng 12:00:00. Có còn hiệu lực không?

**Lời giải:** **Không**. Khoảng [valid_from,expires_at) loại bỏ đúng điểm hết hạn; F13 là **EXPIRED**.

### Bài tập E — Một nanosecond trước expiry

EX011 tại `11:59:59.999999999 UTC` còn thỏa điều kiện thời gian không?

**Lời giải:** **Có** về mặt khoảng thời gian nếu đã approved, không revoked, finding hợp lệ và các gates khác đạt. Nhưng đây chỉ là điều kiện thời gian, không tự có nghĩa finding chưa FINAL đã đủ quyền sử dụng.

### Bài tập F — Trần count đúng bằng ảnh hưởng

F14 affected5 trên cap5; fraction0,5% trên cap0,5%.

**Lời giải:** Cả hai điều kiện dùng `<=` nên đạt; F14 **ACCEPTED_WITH_EXCEPTION** nếu các điều kiện khác đạt (trong fixture đều đạt).

### Bài tập G — Một bản nhiều hơn cap

F14 tăng thành6/1000, giữ EX012 max5 và0,5%.

**Lời giải:** 6>5 và0,6%>0,5%; **IMPACT_CAP_EXCEEDED**. Không làm tròn về0,5% rồi chấp nhận.

### Bài tập H — Approved nhưng chưa hiệu lực

EX006 APPROVED nhưng valid_from ngày11/12, as-of ngày10/12.

**Lời giải:** **NOT_YET_EFFECTIVE**, không áp hồi tố. Approval state và runtime eligibility là hai khái niệm khác nhau.

### Bài tập I — Đã hết hạn nhưng còn remediation chưa xong

EX002 hết hạn10:00, F03 đánh giá12:00; source chưa được sửa.

**Lời giải:** **EXPIRED**. Remediation chưa hoàn thành không tự kéo dài TTL; cần hold/đánh giá request mới theo thẩm quyền.

### Bài tập J — Thu hồi sớm

EX004 dự kiến hết13/12 nhưng bị revoke lúc11:00 ngày10/12.

**Lời giải:** Tại as-of12:00, **REVOKED**. Publication worker phải dừng áp dụng dù expiry còn xa; cache APPROVED cũ không đủ.

### Bài tập K — Vượt cap khi vẫn còn thời hạn

EX005 hết hạn11/12 nhưng F06 có6/1000, cap5/0,5%.

**Lời giải:** **IMPACT_CAP_EXCEEDED**, không thể dùng lý do “còn thời gian” để vượt giới hạn.

### Bài tập L — Chưa đủ bằng chứng

F11 validity_bad_qty SOUTH có evidence_state=PENDING, dù EX009 được phê duyệt và cap đủ.

**Lời giải:** **EVIDENCE_NOT_FINAL**. Ngoại lệ không được dùng để đánh giá trước khi window/manifest đủ chứng cứ.

### Bài tập M — Control chưa hoạt động

EX008 còn thời hạn, đúng scope và count1/1000 nhưng `compensating_control_verified=FALSE`.

**Lời giải:** **CONTROL_NOT_VERIFIED**; cần xác nhận control thực tế rồi đánh giá lại, không tự click checkbox.

### Bài tập N — Owner cũ sau chuyển giao

EX010 còn gắn team_customer_data, nhưng owner customer_profiles hiện là team_crm_platform.

**Lời giải:** **OWNER_INVALID**. Phải handover/recertify theo policy; không đổi tên người chịu trách nhiệm trên quyết định lịch sử.

### Bài tập O — Cùng dataset có ngoại lệ ở rule khác

Customer_profiles có EX006 cho consistency_cross_field. Có dùng nó cho completeness_missing F09 không?

**Lời giải:** **Không**. Rule ID không khớp, nên F09 **NO_EXCEPTION_SCOPE**.

### Bài tập P — Hồ sơ chỉ SUBMITTED

EX013 đã nộp, có valid_from và expires_at nhưng approved_at=NULL.

**Lời giải:** **DECISION_NOT_APPROVED**. Thời hạn trên form là đề xuất, không phải bằng chứng đã được cấp quyền.

### Bài tập Q — Critical hard gate

F04 payments_settlement có một accuracy mismatch trên500 bản; EX003 mới SUBMITTED. Lý do ưu tiên là gì?

**Lời giải:** **HARD_GATE_UNWAIVABLE**. Đây là rule critical tài chính không được miễn bằng cơ chế ngoại lệ chuẩn; vấn đề chưa APPROVED là một trở ngại thêm, nhưng không thay thứ tự reason chính.

### Bài tập R — Đếm disposition chính xác

Bộ fixture có 15 findings, trong đó F01,F08,F14 được áp ngoại lệ.

**Lời giải:** **3 ACCEPTED_WITH_EXCEPTION, 12 không được áp ngoại lệ**. Đây không phải “3 records chất lượng tốt” hay “12 incidents”; một finding có thể bao nhiều records.

### Bài tập S — Tỷ lệ application

Dùng tổng findings15, accepted3. Tỷ lệ áp dụng ngoại lệ là bao nhiêu?

**Lời giải:** 3/15=**20%** của **findings trong fixture**. Tỷ lệ này không phải validity, completeness hay DQ pass rate; không dùng làm KPI “càng cao càng tốt”.

### Bài tập T — Hai owner active cùng lúc

Registry gắn hai primary owners cho customer_profiles tại as-of. Có được chọn MIN(owner_team) để xử lý request không?

**Lời giải:** **Không**. Phải phát hiện `owner_count=2` và trả **OWNER_INVALID**, chờ governance xử lý giao khoảng hiệu lực.

### Bài tập U — Hai chính sách cùng phạm vi

Tạo EX001-DUP cùng dataset/rule/version/region/purpose và thời hạn giao với EX001.

**Lời giải:** **POLICY_OVERLAP**. Không chọn ngoại lệ có cap cao hơn hoặc exception_id nhỏ hơn; phải xử lý policy conflict bằng cơ chế được phê duyệt.

### Bài tập V — Hai ngoại lệ kế nhiệm không giao nhau

Ngoại lệ A [01/12,08/12), ngoại lệ B [08/12,15/12) cùng scope. Có phải overlap thực không?

**Lời giải:** **Không**; các khoảng nửa mở chạm tại 08/12 nhưng **không giao nhau**. Production cần temporal candidate resolution; truy vấn demo đếm cùng scope xuyên thời gian nên chưa đủ để phân biệt trường hợp này.

### Bài tập W — Gia hạn như thế nào?

EX001 sắp hết hạn nhưng nguồn chưa sửa. Có thể chạy job UPDATE expires_at thêm7 ngày không?

**Lời giải:** **Không**. Cần request và risk assessment mới, approver xác thực, TTL/caps/controls/owner được xét lại, lưu ID/version mới với `supersedes_exception_id` và audit.

### Bài tập X — Nhắc trước 48 giờ

Tại ngày10/12 12:00, EX005 hết hạn11/12 00:00 và EX001 hết hạn12/12 00:00; hai hồ sơ đều APPROVED, chưa revoke.

**Lời giải:** **Cả hai** cần nhắc review trong48 giờ; thứ tự hết hạn là EX005 trước EX001. EX005 vẫn phải bị chặn trên F06 do vượt cap, không được nhầm “sắp hết hạn” là trạng thái duy nhất.

### Bài tập Y — SoD với hai nhãn team khác nhau

Một người có quyền trong cả team_orders và team_sales_governance, tự tạo request và tự ký với nhãn team khác. SQL `accountable_owner<>risk_approver` có đủ bảo vệ không?

**Lời giải:** **Không**. Cần kiểm actor identity, delegated authority, reporting line, dual approval/policy trong service; check khác chuỗi team chỉ là bước tối thiểu.

### Bài tập Z — Thay đổi business purpose

F01 được tạm chấp nhận cho `internal_operations`. Một consumer muốn dùng lại cùng snapshot để làm báo cáo settlement.

**Lời giải:** **Không được tự tái sử dụng** quyết định. Business purpose khác, risk classification và hard gates có thể khác; cần đánh giá lại/policy riêng có thẩm quyền.

### Bài tập AA — Registry ngoại lệ không truy cập được

Publication worker không đọc được revocation ledger; cache cũ cho EX004 còn APPROVED.

**Lời giải:** **Không được fail open** trên một policy critical đã quá max staleness. Phải trả missing-policy-evidence/hold, retry và route cho custodian; ghi decision reason và audit.

### Bài tập AB — Dữ liệu lỗi đã được correction

Sau correction, source snapshot mới có 0 missing orders. Có thể xóa finding F01 và EX001 không?

**Lời giải:** **Không**. Giữ bản as-was-known, source revision, approved exception và decision history; tạo re-evaluation mới, đối soát manifest/consumer, đóng ngoại lệ có evidence.

### Bài tập AC — Hai lỗi trên một bản

Một physical record vừa late vừa invalid; hai rule findings đều cộng affected1.

**Lời giải:** Tổng affected-rule observations là2, nhưng **distinct physical records ảnh hưởng chỉ1**. Phải union stable record IDs khi cần số unique affected; không cộng không điều kiện.

### Bài tập AD — Khi nào được đóng hồ sơ?

Owner báo đã rollback, nhưng chưa có evidence FINAL cho reference và business approver chưa đồng ý phát hành lại.

**Lời giải:** **Chưa đủ** để đóng và công bố. Cần verify correction theo rule, reference/manifest, downstream reconciliation, approvals và audit exit criteria; approval của ngoại lệ cũ không tự thay thế verification mới.

## 23. Golden test matrix và tiêu chí nghiệm thu

### 23.1. Ma trận trường hợp vàng G01–G50

| ID | Điều kiện kiểm | Expected result |
|---|---|---|
| G01 | Dataset catalog | **4 datasets** |
| G02 | Rule catalog | **14 rules** |
| G03 | Finding fixtures | **15 findings** |
| G04 | Exception policy fixtures | **13 policies** |
| G05 | Finding raw DQ result | **15 rule FAIL**, không đổi thành PASS |
| G06 | Temporarily accepted findings | **3** |
| G07 | Findings không có ngoại lệ hợp lệ | **12** |
| G08 | F01 orders NORTH completeness | **ACCEPTED_WITH_EXCEPTION** |
| G09 | F02 orders SOUTH không khớp EX001 | **NO_EXCEPTION_SCOPE** |
| G10 | F03 expired at10:00 | **EXPIRED** |
| G11 | F04 financial accuracy hard gate | **HARD_GATE_UNWAIVABLE** |
| G12 | F05 revoked at11:00 | **REVOKED** |
| G13 | F06 6/1000 trên cap5/0,5% | **IMPACT_CAP_EXCEEDED** |
| G14 | F07 future valid_from ngày11/12 | **NOT_YET_EFFECTIVE** |
| G15 | F08 inventory NORTH timeliness | **ACCEPTED_WITH_EXCEPTION** |
| G16 | F09 không có policy theo rule | **NO_EXCEPTION_SCOPE** |
| G17 | F10 control_verified FALSE | **CONTROL_NOT_VERIFIED** |
| G18 | F11 evidence_state PENDING | **EVIDENCE_NOT_FINAL** |
| G19 | F12 owner cũ | **OWNER_INVALID** |
| G20 | F13 expires_at=decision_asof | **EXPIRED** |
| G21 | F14 cap count/rate bằng nhau | **ACCEPTED_WITH_EXCEPTION** |
| G22 | F15 workflow SUBMITTED | **DECISION_NOT_APPROVED** |
| G23 | F01 affected fraction | **8/1000=0,008** |
| G24 | F14 affected fraction | **5/1000=0,005**, đúng ngưỡng |
| G25 | F14 đổi affected từ5 lên6 | **IMPACT_CAP_EXCEEDED** |
| G26 | EX011 đúng thời điểm expiry | Không còn hiệu lực |
| G27 | EX004 có expiry tương lai nhưng revoked | Không còn hiệu lực |
| G28 | EX006 đã APPROVED nhưng start tương lai | Chưa áp dụng |
| G29 | Customer owner từ09/12 | **team_crm_platform** |
| G30 | SUBMITTED policies | **EX003 và EX013** |
| G31 | APPROVED policy cho rule hard-gate | **0** |
| G32 | Scope cần khớp business purpose | Không dùng ngoại lệ purpose khác |
| G33 | Max count và max fraction | Cả hai cùng đạt, **AND** |
| G34 | Nonfinal evidence findings | **1: F11** |
| G35 | NO_EXCEPTION_SCOPE findings | **2: F02,F09** |
| G36 | EXPIRED findings | **2: F03,F13** |
| G37 | APPROVED chưa revoked, hết hạn trong48h | **EX005 và EX001** |
| G38 | EX005 remediation_due_at đúng as-of | **REMEDIATION_DUE_NOW** |
| G39 | EX002 và EX011 remediation overdue theo mốc mẫu | **REMEDIATION_OVERDUE** |
| G40 | EX010 approval owner vs current owner | **team_customer_data → team_crm_platform** |
| G41 | Thêm một duplicate candidate của EX001 | **POLICY_OVERLAP** |
| G42 | Bỏ owner history của orders | **OWNER_INVALID** |
| G43 | Intervals [start,end) chạm nhau | Không tự overlap nếu chỉ chạm end/start |
| G44 | Approved_at của approved cases | Có thời điểm, không sau valid_from |
| G45 | SoD tối thiểu | Owner team khác risk approver team |
| G46 | SQL/Java fixture alignment | **14 rules, 15 findings, 13 policies đồng nhất** |
| G47 | Raw customer profile access | Tách quyền summary và raw |
| G48 | Gia hạn | New ID/approval/supersedes, không overwrite |
| G49 | Exception eligibility và raw metric | Hai phép đo/decision khác nhau |
| G50 | Registry/evidence unavailable | Không tự fail-open để áp ngoại lệ |

**Quan trọng:** G01–G50 là **tiêu chí/golden vectors để người học kiểm chứng khi triển khai**, không phải báo cáo rằng hệ thống production đã chạy 50 test hay rằng STEP 6 học thuật đã hoàn tất.

### 23.2. SQL so sánh từng finding với expected disposition

~~~sql
WITH expected (
    finding_id,expected_reason
) AS (
 VALUES
 ('F01','ACCEPTED_WITH_EXCEPTION'),
 ('F02','NO_EXCEPTION_SCOPE'),
 ('F03','EXPIRED'),
 ('F04','HARD_GATE_UNWAIVABLE'),
 ('F05','REVOKED'),
 ('F06','IMPACT_CAP_EXCEEDED'),
 ('F07','NOT_YET_EFFECTIVE'),
 ('F08','ACCEPTED_WITH_EXCEPTION'),
 ('F09','NO_EXCEPTION_SCOPE'),
 ('F10','CONTROL_NOT_VERIFIED'),
 ('F11','EVIDENCE_NOT_FINAL'),
 ('F12','OWNER_INVALID'),
 ('F13','EXPIRED'),
 ('F14','ACCEPTED_WITH_EXCEPTION'),
 ('F15','DECISION_NOT_APPROVED')
)
SELECT
    e.finding_id,
    e.expected_reason,
    d.exception_disposition AS actual_reason
FROM expected AS e
LEFT JOIN dq_exc_decisions AS d
  ON d.finding_id=e.finding_id
WHERE d.finding_id IS NULL
   OR e.expected_reason
      IS DISTINCT FROM d.exception_disposition
ORDER BY e.finding_id;
~~~

Kỳ vọng **0 hàng**. Đây là truy vấn tìm **mismatch**, không phải câu lệnh hiển thị cả 15 quyết định. Nếu lệch, xem rule criticality, scope/owner/version, finalized evidence, caps, expiry/revocation và source fixtures; không đổi golden label theo output để “làm xanh”.

### 23.3. Golden summary query

~~~sql
WITH counts AS (
    SELECT
      COUNT(*) AS total,
      COUNT(*) FILTER (
        WHERE exception_disposition=
          'ACCEPTED_WITH_EXCEPTION'
      ) AS accepted,
      COUNT(*) FILTER (
        WHERE exception_disposition<>
          'ACCEPTED_WITH_EXCEPTION'
      ) AS not_accepted
    FROM dq_exc_decisions
)
SELECT
    *,
    total=15 AND accepted=3 AND not_accepted=12
      AS golden_pass
FROM counts;
~~~

Kỳ vọng `golden_pass=TRUE`. **Tổng đúng không đảm bảo từng finding đúng** — ví dụ tráo hai lý do có thể vẫn giữ 3/12. Phải chạy cả query expected-by-ID ở mục 23.2 và negative tests cho một owner, expiry, cap, evidence.

### 23.4. Các ca kiểm thử nâng cao cần bổ sung khi triển khai thật

| Tình huống | Tiêu chí |
|---|---|
| Two APPROVED policy intervals giao nhau cùng scope | Block overlap, không chọn ngẫu nhiên |
| Hai renewal versions chạm nhau, không giao | Chọn đúng temporal candidate, không false overlap |
| Owner effective interval có gap | Fail closed, route governance |
| Owner effective interval overlap | Fail closed, báo owner ambiguity |
| Approver là requester với hai team aliases | Reject SoD nếu cùng principal |
| Approval ghi hồi tố | Không hợp thức hóa quá khứ ngoài workflow đặc biệt |
| Revoke xảy ra đồng thời với publication | Transactional decision có version |
| Policy registry timeout | Reject/hold theo staleness contract |
| Control attestation expired | CONTROL_NOT_VERIFIED |
| Unknown/ERROR rule evaluation | Không coi evidence FINAL |
| Denominator bằng 0 | UNKNOWN/ERROR, không 0% hay 100% tùy ý |
| Cap chính xác bằng count/fraction | Inclusive pass nếu mọi gate khác đạt |
| Hơn count cap một bản | Reject |
| Rate vượt cap nhưng count chưa vượt | Reject |
| Count vượt cap nhưng rate chưa vượt | Reject |
| Business purpose thay đổi | NO_EXCEPTION_SCOPE |
| Rule binary đổi nhưng label giống | Detect checksum/version conflict |
| Policy renewal liên tục nhiều kỳ | Escalate risk debt |
| Closing khi remediation chưa verified | Reject closure |
| Consumer dùng bản trước revoke | Truy được evidence và điều kiện tại lúc đó |
| Consumer dùng bản sau revoke | Detect control violation |
| Sensitive raw access | RBAC/ABAC, masking và audit |
| Correction/backfill của dữ liệu lỗi | New snapshot/restatement, giữ history |
| Financial critical mismatch | Hard gate bất kể waiver request |
| Notifications phát lại | Idempotent outbox và dedup |

## 24. Checklist triển khai quản trị ngoại lệ

- [ ] Mỗi finding có dataset/rule/version/scope và source snapshot.
- [ ] Cả sáu chiều DQ có numerator/denominator đúng grain và evidence coverage.
- [ ] Raw quality result và exception disposition là hai cột khác nhau.
- [ ] Publication/consumer approval là lớp quyết định riêng.
- [ ] Rule catalog xác định critical hard gates theo policy đã ban hành.
- [ ] Không có cơ chế standard waiver cho rule bị cấm miễn.
- [ ] Request ghi rõ business purpose, reason và impacted consumer.
- [ ] Scope cố định dataset, rule, version, region/source/partition và time window.
- [ ] Ngoại lệ có max affected count và max fraction, cả hai cùng được kiểm.
- [ ] Numerator/denominator/ratio được so bằng NUMERIC/BigDecimal chưa ROUND.
- [ ] Các tỷ lệ có zero denominator trả UNKNOWN/ERROR, không tự 100%.
- [ ] Requester, dataset owner, approver, steward, deputy, source owner có RACI.
- [ ] SoD kiểm theo principal/role/authority, không chỉ chuỗi team.
- [ ] Owner history có hiệu lực thời gian và không overlap/gap trong scope.
- [ ] Khi owner đổi, exception phải được handover/recertify nếu policy yêu cầu.
- [ ] APPROVED có signed actor và approved_at, SUBMITTED không có quyền.
- [ ] Không duyệt hồi tố ngoại lệ mà thiếu workflow đặc biệt/approval.
- [ ] Bắt buộc valid_from và expires_at trong khoảng nửa mở.
- [ ] Đúng expires_at phải EXPIRED, không gia hạn ngầm.
- [ ] Có revoked_at và closed_at độc lập với expiry.
- [ ] Compensating controls có evidence, owner và hiệu lực rõ.
- [ ] Remediation due và expiry được theo dõi bằng hai SLA riêng.
- [ ] Cảnh báo trước hạn T−48h/T−24h có owner nhận và ACK.
- [ ] Vượt cap làm ngừng áp ngoại lệ dù chưa hết hạn.
- [ ] Evidence PENDING/ERROR không được áp exception.
- [ ] Rule hard gate và SoD kiểm server-side/transaction, không tin frontend.
- [ ] SQL/ngôn ngữ ứng dụng có cùng thứ tự reason priority.
- [ ] Candidate resolution hỗ trợ temporal nonoverlap renewals và phát hiện overlap thật.
- [ ] Gia hạn dùng new ID/version/approval, không sửa hàng lịch sử.
- [ ] Có append-only audit đủ submit/approve/revoke/close/handover.
- [ ] Publication decision lưu decision_asof, policy version và evidence snapshot.
- [ ] Dùng policy cache có version/invalidations và fail-closed staleness.
- [ ] Có transaction/TOCTOU control cho concurrent revoke/publication.
- [ ] Có consumer notification, idempotent correction và restatement.
- [ ] Dashboard hiển thị raw DQ health, coverage, exception state và owner worklist.
- [ ] Thông tin PII/nhạy cảm chỉ truy cập qua RBAC/ABAC/masking/audit.
- [ ] Gold: 15 findings, 13 policies, 3 accepted/12 not accepted.
- [ ] Gold: 50 test IDs, bao gồm expiry boundary, owner change, pending/control/cap.
- [ ] Không biến số exception approvals thành một KPI “càng nhiều càng tốt”.
- [ ] Quyết định có thể tái lập từ time, owner, rule, source và approval history.
- [ ] Các hạn chế demo (quyền, bitemporal renewals, execution tests) được ghi rõ.

## 25. Tóm tắt

1. **Ngoại lệ chất lượng là một quyền chấp nhận rủi ro tạm thời, theo phạm vi và mục đích sử dụng**, không phải sửa kết quả rule FAIL hoặc làm đẹp chỉ số chất lượng.
2. **Thời hạn có ý nghĩa chặt:** khoảng [valid_from,expires_at) và revoked/closed events phải được kiểm ở thời điểm dùng dữ liệu. Hết hạn đúng giờ là hết quyền, không có grace ngầm.
3. **Trách nhiệm rõ ràng:** requester, accountable owner, deputy, steward, source custodian và risk approver phải tách vai trò/authority; owner change cần lịch sử và recertification.
4. **Các giới hạn chỉ có tác dụng nếu được kiểm liên tục:** scope (dataset/rule/version/region/purpose), count cap, fraction cap, finality, control evidence và critical hard gates.
5. **Approval không tự tạo publication permission:** một dataset còn quality FAIL có thể chỉ được sử dụng trong trường hợp cụ thể, không được tái sử dụng cho mục đích nhạy cảm khác.
6. **Gia hạn đòi quyết định mới**, append-only audit và suppression/expiry/remediation workflows có người nhận; không sửa TTL cũ hay dùng cached approval sau revoke.
7. Bộ dữ liệu mẫu **15 findings × 13 policies** cho **3 ACCEPTED_WITH_EXCEPTION và 12 không đủ điều kiện**, minh họa cả hết hạn, thu hồi, thiếu approval, thiếu owner/control/evidence và hard gate tài chính.
8. Mục tiêu cuối cùng của **DATA_QUALITY** vẫn là **khắc phục root cause và bảo vệ quyền sử dụng dữ liệu có chứng cứ**, trên đầy đủ các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** — không phải tích lũy ngoại lệ để che vấn đề.
















