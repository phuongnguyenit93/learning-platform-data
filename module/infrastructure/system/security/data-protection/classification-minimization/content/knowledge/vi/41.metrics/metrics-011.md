# Policy exception count – Đo lường ngoại lệ chính sách bảo vệ dữ liệu đúng phạm vi và thời điểm

**Policy exception count** là chỉ số thống kê số **ngoại lệ đối với một yêu cầu chính sách đã được ghi nhận**, với định nghĩa rõ về **đơn vị đếm, trạng thái, phạm vi được miễn trừ, thời điểm hiệu lực và bằng chứng phê duyệt**. Trong quản trị phân loại và tối thiểu hóa dữ liệu, ngoại lệ có thể liên quan tới **một field chưa masking kịp, quyền export rộng tạm thời, retention lâu hơn policy, gửi dữ liệu tới vendor chưa hoàn tất một control, sử dụng production-derived test fixture hoặc giữ một log chứa dữ liệu nhạy cảm**.

Ví dụ, chính sách mặc định cấm xuất **CONTACT** ngoài use case hỗ trợ khách hàng. Một integration được phê duyệt **tạm thời** gửi ba trường liên hệ cho một vendor hỗ trợ ticket theo một **approved purpose, tenant/workspace, recipient, expiry và compensating controls**. Đó có thể là **một exception record** dù nó ảnh hưởng nhiều data objects. Nếu vendor mở thêm AI feature hoặc thêm một recipient chưa được phê duyệt, phần mới **không mặc nhiên nằm trong ngoại lệ cũ**. Việc đếm chỉ số đúng phải nhận ra cả giới hạn hiệu lực lẫn drift đó.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Metrics**, bài **Policy exception count** chuyển cách quản lý ngoại lệ từ “có bao nhiêu ticket trong bảng” sang **định nghĩa đo lường có thể kiểm toán**. Người học sẽ biết cách phân biệt **requested, approved, active, expired, revoked, closed, overdue và unauthorized deviations**, tính **snapshot count, new approvals, time-at-risk, concentration và aging**, kết nối ngoại lệ với **data classification, purpose, minimization, IAM, masking, retention, deletion, logging, backup, test fixtures và third-party sharing**, rồi xây **event schema, SQL, policy, dashboard và kiểm thử chất lượng metric**.

> **Quy tắc cốt lõi:** **Ngoại lệ không phải quyền vĩnh viễn, không đồng nghĩa incident, và không làm dữ liệu ít nhạy cảm hơn.** Một chỉ số đẹp không chứng minh kiểm soát tốt nếu **nguồn phát hiện không đầy đủ, các ngoại lệ đã hết hạn vẫn đang được sử dụng, hoặc một exception có phạm vi quá rộng**. Mỗi con số phải đi kèm **định nghĩa, mẫu số, time window, scope, độ bao phủ và dữ liệu chưa biết**.

## 1. Policy exception count là gì?

Một **policy exception** là quyết định **có thẩm quyền, có phạm vi và điều kiện** cho phép một hệ thống hoặc workflow **tạm thời lệch khỏi yêu cầu policy baseline đã được xác định**, thường đi kèm **rationale, risk evaluation, owner, expiry/review trigger, compensating controls và closure plan**.

| Câu hỏi | Trả lời cần xác định trước khi đếm |
| --- | --- |
| Đếm **cái gì**? | Exception record, approval version, data-flow scope hay affected control? |
| Đếm **trạng thái nào**? | Requested, approved, active, expired, revoked, closed, unresolved? |
| Đếm **khi nào**? | Snapshot tại thời điểm T, trong kỳ P, hay exposure trong khoảng [T1, T2)? |
| Đếm **ở đâu**? | Service, tenant, policy, recipient/vendor, region, environment, data category? |
| Một exception có nhiều controls | Đếm một exception hay nhiều control findings? |
| Một exception được gia hạn | Là một exception tồn tại tiếp hay một approval event mới? |
| Có ngoại lệ không được phát hiện | Có đo **coverage/unknown** hay chỉ đếm records trong registry? |
| Tại sao metric quan trọng | Cảnh báo scope creep, nợ cải thiện controls, rủi ro tồn dư và governance drift. |

**Không nên trả lời “12 exceptions” nếu người đọc không biết đó là 12 yêu cầu, 12 ngoại lệ đang có hiệu lực, 12 policy violations hay 12 dòng duplicate từ hệ thống tickets.**

## 2. Vì sao cần đo ngoại lệ trong phân loại và tối thiểu hóa dữ liệu?

Baseline bảo vệ dữ liệu thường quy định **thu thập field tối thiểu, gắn nhãn và giới hạn recipient, giới hạn retention, masking/logging, access theo purpose và xóa khi hết điều kiện**. Khi ngoại lệ tăng hoặc kéo dài, rủi ro có thể phát sinh theo nhiều hướng:

| Tín hiệu | Ví dụ | Điều cần điều tra |
| --- | --- | --- |
| **Nhiều ngoại lệ mới** | Các team liên tục xin full customer export | Baseline policy khó dùng, thiếu data projection hay thiếu training? |
| **Ngoại lệ tồn tại quá lâu** | Temporary raw log capture chưa tắt | Owner/expiry, remediation bị trễ? |
| **Ngoại lệ tập trung ở vendor** | Một SaaS cần nhiều waived controls | Supplier fit, integration design, onward sharing và lock-in? |
| **Ngoại lệ bị dùng vượt scope** | Approved internal QA nhưng copy sang external AI | Vi phạm thực tế; không được tính là approved use. |
| **Ngoại lệ có rủi ro cao** | Access raw IDENTITY_DOCUMENT | Quantity nhỏ vẫn đáng quan tâm hơn nhiều ngoại lệ metadata. |
| **Thiếu detection coverage** | Không quan sát được client SDK/logs | Low count có thể là false comfort. |
| **Rủi ro về deletion/retention** | Backup phục hồi record đã được xóa hợp lệ | Exception và current lifecycle restrictions phải được review. |

Chỉ số có ích khi nối được **policy exception → dữ liệu thực tế → risk owner → controls → hành động giảm ngoại lệ**, không chỉ gửi số liệu cho quản lý mỗi tháng.

## 3. Phân biệt exception, violation, finding, incident và legal hold

Các khái niệm này liên quan nhưng **không đồng nhất**. Trộn chúng vào một cột count làm méo báo cáo.

| Khái niệm | Ý nghĩa | Có tính vào approved exception count? |
| --- | --- | --- |
| **Exception request** | Đề nghị lệch baseline, chưa có approval | **Không**, theo dõi requested/pending riêng. |
| **Approved exception** | Decision đã phê duyệt với scope/điều kiện | **Có** cho metric approved; active còn phụ thuộc hiệu lực. |
| **Active exception** | Phê duyệt còn hiệu lực ở T, chưa revoked/closed và đúng scope | **Có** cho active snapshot. |
| **Expired exception** | Approval window đã hết; quyền không tự tiếp tục | **Không** trong active; theo dõi expired/overdue separately. |
| **Unauthorized deviation** | Hành vi ngoài baseline mà không có approval hợp lệ | **Không** là approved exception; phải đo violation/finding. |
| **Security/privacy finding** | Control gap phát hiện từ test/audit | Có thể có hoặc không có exception liên kết. |
| **Incident** | Sự kiện được xử lý theo quy trình incident | Không tự tạo approved exception. |
| **Risk acceptance** | Quyết định chấp nhận residual risk | Không tự cấp phép mọi action/data; cần policy scope. |
| **False-positive suppression** | Detector bị tắt/điều chỉnh theo rule | Chỉ là exception nếu governance định nghĩa và phê duyệt scope đó. |
| **Legal hold / mandated retention** | Quyết định giữ dữ liệu hợp lệ trong một scope | Không mặc định là exception; có thể là baseline policy branch. |
| **Emergency access** | Privileged use theo cơ chế khẩn cấp | Nếu đi ngoài baseline, cần approval/record phù hợp; không coi mọi break-glass là exception vĩnh viễn. |

### Tại sao phân loại chính xác quan trọng?

Một vendor dùng quá nhiều dữ liệu **trước khi xin phê duyệt** không trở thành “approved exception” chỉ vì ticket request được tạo sau đó. Tương tự, một exception cho masked data **không cấp quyền dùng raw source**. Hãy đo **unauthorized deviations** riêng và liên kết để tránh làm giảm số incident bằng cách đổi tên thành exception.

## 4. Lifecycle của một ngoại lệ

Ngoại lệ thường đi qua nhiều trạng thái. Không phải mọi organization dùng tên giống nhau, nhưng cần định nghĩa **hành vi chuyển trạng thái** và lưu lịch sử.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> REQUESTED
    REQUESTED --> UNDER_REVIEW
    UNDER_REVIEW --> REJECTED
    UNDER_REVIEW --> APPROVED
    APPROVED --> ACTIVE: effectiveFrom reached
    ACTIVE --> REMEDIATION_IN_PROGRESS
    REMEDIATION_IN_PROGRESS --> ACTIVE: still approved and in scope
    REMEDIATION_IN_PROGRESS --> CLOSED: baseline restored
    ACTIVE --> CLOSED: remediated or no longer used
    ACTIVE --> REVOKED: owner revokes
    ACTIVE --> EXPIRED: validity ends
    EXPIRED --> CLOSED: use disabled and disposition confirmed
    EXPIRED --> UNDER_REVIEW: new approval needed
    REVOKED --> CLOSED
    REJECTED --> [*]
    CLOSED --> [*]
~~~

### Cần lưu sự kiện, không chỉ final status

Một record hiển thị CLOSED hôm nay từng **ACTIVE trong kỳ trước**; report historical phải có thể tái dựng. Một extension phải có **approval event, version, scope và thời hạn mới**, không chỉ sửa ngày trong record rồi xóa dấu vết cũ.

### Không tự hồi sinh khi hết hạn

Tới expiry, ngoại lệ mất hiệu lực theo rule; hệ thống không được tiếp tục cho phép raw egress chỉ vì job đổi trạng thái chưa chạy. **Effective-time authorization** phải kiểm timestamp và current decision, trong khi dashboard có thể làm reconciliation bất đồng bộ.

## 5. Đơn vị đếm chuẩn: canonical exception record

Để tránh double-count, chọn **exceptionRef ổn định** đại diện cho một **quyết định ngoại lệ có scope cụ thể**. Một record có thể có nhiều **findingRefs, affected datasets, copyRefs, review events hoặc remediation tasks**; việc JOIN những bảng này có thể nhân số dòng.

~~~text
Canonical exception:
  exceptionRef = EXCEPTION-OPAQUE-042
  policyControlRef = NO_RAW_CONTACT_EXPORT
  policyVersionRef = DATA_SHARING@5
  scope = (service, action, purpose, recipient, tenant, data categories)
  approvalVersion = 3
  currentState = ACTIVE
  expiry = condition/time defined by approved policy

Related objects:
  3 associated data categories
  4 affected copy stores
  2 compensating controls
  5 remediation tasks
  8 audit events

Distinct exception count = 1
Control coverage count, affected copies and action items = measured separately
~~~

### Một exception quá rộng có nên chia?

Một approval cho “tất cả SaaS, mọi tenant, mọi category” có thể **không đáp ứng nguyên tắc scope tối thiểu**. Không chia artificial 1 record thành 1000 exceptions chỉ để làm số đẹp; thay vào đó **không chấp thuận scope mơ hồ**, yêu cầu **data-flow-specific exception** hoặc ghi **exposure breadth** như metric riêng. Một exception lớn có thể rủi ro hơn nhiều ngoại lệ nhỏ.

### Khi nào tạo exceptionRef mới?

Một **purpose/recipient/data category/control khác material** thường cần một decision mới hoặc version/review rõ, theo policy được duyệt. **Gia hạn cùng scope** có thể giữ canonical ref và tạo approvalVersion mới, nhưng không xóa lịch sử hoặc gộp những use cases không liên quan.

## 6. Các chỉ số count khác nhau: stock và flow

**Stock** đo số tại một thời điểm, **flow** đo các sự kiện trong một khoảng. Không cộng hai đại lượng này như thể chúng cùng đơn vị.

| Metric | Định nghĩa minh họa | Tránh nhầm |
| --- | --- | --- |
| **Active exception count at T** | DISTINCT exceptionRef có approval effective, chưa bị revoke/close tại T | Không gồm requests pending hoặc expired. |
| **Approved exceptions in period** | DISTINCT canonical exceptions lần đầu được approve trong kỳ | Không gồm gia hạn nếu đang đo first approval. |
| **Approval event count** | Số approval transitions/versions trong kỳ | Có thể nhiều lần trên cùng exceptionRef. |
| **New requests** | DISTINCT requestRefs được tạo trong kỳ | Không đồng nghĩa approved. |
| **Rejected requests** | Các decisions bị reject trong kỳ | Không có waiver hiệu lực. |
| **Expired exceptions** | Số exceptionRefs có effective expiry trong kỳ | Không được cộng như active cuối kỳ. |
| **Closed exceptions** | Số exceptions đóng do remediation/unused theo rule | Closure không chứng minh data copies đã được xóa nếu scope chưa verify. |
| **Open at start/end** | Snapshot tồn tại ở hai mốc | Có thể so trend theo cùng definition. |
| **Exception-days** | Tổng thời gian active của exceptions trong kỳ | Đo duration, khác count. |
| **Overdue remediation count** | Exceptions có milestone remediation trễ tại T | Một ngoại lệ có nhiều task: định nghĩa distinct exception/task riêng. |

### Cùng một tập record có nhiều câu trả lời hợp lệ

“Có bao nhiêu ngoại lệ đang hoạt động?” khác “Bao nhiêu ngoại lệ mới được duyệt tháng này?” và “Có bao nhiêu ngày ngoại lệ đã tồn tại?”. Dashboard phải ghi rõ từng tên, thay vì một KPI chung **Exceptions = 12**.

## 7. Scope là một chiều của metric, không phải chú thích tùy chọn

Một exception chỉ có hiệu lực với **đúng scope được phê duyệt**. Các dimension cần được đánh giá tùy loại policy:

| Dimension | Ví dụ | Tại sao phải giữ |
| --- | --- | --- |
| **Service/system** | customer-support-api, analytics-etl | Một service không đại diện cả organization. |
| **Environment** | production, restricted QA | Dev/QA không tự cho phép raw production. |
| **Tenant/data population** | tenant-A hoặc approved cohort | Ngăn áp exception cho tenant khác. |
| **Data category/label** | CONTACT/CONFIDENTIAL, IDENTITY/RESTRICTED | Độ nhạy và category khác nhau. |
| **Field/dataset** | customer.contactEmail, ticket.message | Full entity không thay field allowlist. |
| **Purpose/processing operation** | SUPPORT, EXPORT, AI_INFERENCE | Read không đồng nghĩa export/secondary use. |
| **Recipient/subprocessor** | Approved support SaaS | New AI provider không tự covered. |
| **Region/location** | Approved processing region | Backups/telemetry/remote access có thể khác. |
| **Policy/control version** | DATA_MINIMIZATION@5 | Baseline thay đổi có thể làm exception stale. |
| **Effective window** | start, end, revokedAt | Quyền có giới hạn thời gian. |
| **Owner/approver** | data owner, risk acceptor | Trách nhiệm và separation of duties. |

### “Scope mismatch” phải tách khỏi count

Nếu một approved exception cho **internal aggregation** đang được dùng để xuất **raw email** ra vendor, đó là **unauthorized deviation**, không phải “một active exception hợp lệ”. Test/monitoring phải so **actual action, recipient, fieldset, purpose** với contract được duyệt.

## 8. Thời điểm đo: event time, effective time và observation time

Ba thời điểm khác nhau dẫn đến số liệu khác:

| Thời điểm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Khi request/approval/revoke/closure thực xảy ra | Approval signed at 09:00 UTC. |
| **Effective time** | Khoảng ngoại lệ được phép áp dụng | Approved today but effective next week. |
| **Observation/ingestion time** | Khi metric pipeline nhận record | Event hôm qua được sync trễ hôm nay. |

Một active snapshot nên dựa trên **effective interval** và các transitions có hiệu lực, không đơn thuần status cuối trong ticket UI. Với analytical periods, dùng mô hình **half-open interval [start, end)** và timezone chuẩn cho storage, hiển thị timezone phù hợp rõ ràng.

### Không thay dữ liệu quá khứ bằng cập nhật hiện tại

Nếu exception E được approve ngày 01, revoke ngày 10, **active-at-day-05** vẫn là 1, **active-at-day-12** là 0. Nếu record chỉ giữ state=REVOKED mà bỏ event history, không còn tái dựng được trend trung thực.

### Late events và correction

Một approval hoặc revocation được nhận trễ có thể thay đổi **historical snapshots**. Dashboard nên ghi **data freshness, as-of timestamp, backfill/revision flags**, không âm thầm ghi đè số đã báo cáo mà không có change log.

## 9. Công thức cơ bản và mẫu số của tỷ lệ

Ký hiệu \(E\) là tập **canonical exceptions**, \(T\) là thời điểm đo. Một ngoại lệ active nếu nó có **approval hợp lệ đúng scope**, \(effectiveFrom \leq T < effectiveUntil\), chưa revoke/close trước T, và điều kiện bắt buộc không fail theo quyết định.

\[
\mathrm{ActiveCount}(T)=\left|\left\{e\in E:\mathrm{EffectiveApproved}(e,T)\land \neg\mathrm{RevokedOrClosed}(e,T)\right\}\right|
\]

**New approvals** trong kỳ \(P\) nên được định nghĩa riêng là số unique exceptions có **first-approval event** thuộc kỳ (hoặc approval events nếu metric muốn đo workload phê duyệt, nhưng phải đổi tên).

\[
\mathrm{NewApproved}(P)=\left|\left\{e\in E:\mathrm{FirstApprovalTime}(e)\in P\right\}\right|
\]

**Exception-days** cho kỳ \(P\) là tổng **độ dài giao của các effective active intervals với kỳ**, đổi ra đơn vị ngày:

\[
\mathrm{ExceptionDays}(P)=\sum_{e\in E}\frac{\mathrm{Duration}(\mathrm{ActiveIntervals}(e)\cap P)}{24\ \mathrm{hours}}
\]

**Exception coverage rate** có thể định nghĩa theo **số data flows hoặc controls được đo**:

\[
\mathrm{ExceptionFlowRate}(P)=\frac{\mathrm{DistinctApprovedExceptionFlows}(P)}{\mathrm{DistinctEligibleObservedFlows}(P)}
\]

**Chỉ số trên không phải tỷ lệ vi phạm hoặc compliance**. Mẫu số cần bao gồm **những flows trong policy scope có thể quan sát, được xác định identity và thời gian**. Không tính denominator=0 thành 0%; hiển thị **N/A hoặc INSUFFICIENT_COVERAGE**.

### Đừng so counts từ populations khác nhau

Một team quản lý 20 flows và có 3 exceptions khác team quản lý 2000 flows và có 5 exceptions. **Raw count, normalized rate, exception-days và severity** cung cấp các góc nhìn khác nhau; không dùng một tỷ lệ để bỏ qua impact của một exception critical.

## 10. Ví dụ số học: đếm đúng requests, approvals, active và expiry

Giả sử audit đang xét **ngày D** (múi giờ đã chuẩn hóa), với bảy record giả lập:

| Ref | Trạng thái tại D | Effective window | Diễn giải |
| --- | --- | --- | --- |
| **EX-01** | ACTIVE | D−7 đến D+7 | Approved masking delay cho một field. |
| **EX-02** | ACTIVE | D−2 đến D+1 | Approved vendor log collection trong scope hẹp. |
| **EX-03** | EXPIRED | D−20 đến D−1 | Không còn được phép dù team chưa sửa system. |
| **EX-04** | REQUESTED | Chưa approve | Chỉ là request pending. |
| **EX-05** | CLOSED | D−30 đến D−5; closed tại D−6 | Không còn active tại D. |
| **EX-06** | APPROVED_FUTURE | D+3 đến D+10 | Approved nhưng chưa effective. |
| **EX-07** | REVOKED | D−9 đến D+9; revoke D−2 | Không active do revoked sớm. |

Với quy ước đã nêu: **active snapshot tại D = 2**, **expired status = 1**, **pending request = 1**, **future-approved = 1**, **closed = 1**, **revoked = 1**. Không cộng tất cả thành “7 active policy exceptions”.

Nếu EX-01 được gia hạn lần thứ hai trong tháng nhưng vẫn giữ **một canonical scope/ref**, active snapshot vẫn đếm **1**. Một metric về **approval events** có thể đếm nhiều hơn vì đó là đơn vị khác.

### Ví dụ tránh double-count từ JOIN

EX-01 gắn ba data category và hai remedial tasks. Query JOIN exception + category + task tạo **3 × 2 = 6 dòng**. Nếu COUNT(*) sẽ báo 6 exceptions; đúng theo metric canonical là **COUNT(DISTINCT exception_ref)=1**, hoặc dùng bảng scope/bridge và aggregate cẩn thận.

## 11. Coverage, denominator và ngoại lệ chưa được phát hiện

**Policy exception count** là metric về **các ngoại lệ đã được ghi nhận**. Không có nghĩa tất cả các hoạt động sai baseline đã được ghi nhận. Nếu data-flow registry bỏ sót một SaaS hoặc local CSV export, số active exceptions thấp có thể do **thiếu quan sát**, không phải hệ thống an toàn.

### Ba population cần phân biệt

| Population | Ví dụ | Dùng để |
| --- | --- | --- |
| **Registered exceptions** | Approved exceptionRef trong governance registry | Active/new/expired count. |
| **Observed policy-governed assets/flows** | API outputs, tables, ETL jobs, vendor integrations đã được discover | Denominator cho rates và coverage. |
| **Unknown or unobserved assets/flows** | SaaS shadow integration, developer exports, unsupported scanner formats | Data quality/coverage gaps, không suy count=0. |

### Coverage có thể đo bằng các thành phần

- **Policy inventory coverage:** tỷ lệ chính sách bắt buộc có controlRef ổn định, owner và mapping tới flows.
- **Flow discovery coverage:** data flows đã so khớp với API schemas, event topics, cloud exports, vendor registry và observed egress.
- **Exception matching coverage:** active flows có deviation được phân loại thành **approved-in-scope, violation, false positive hoặc unknown**.
- **Evidence coverage:** exception records có current approval, conditions, compensating-control proof, owner và expiry.
- **Temporal coverage:** dữ liệu có đầy đủ approval/extension/revoke/closure events để tái dựng quá khứ.

### Không tạo tỷ lệ nếu không biết mẫu số

Một dashboard có **2 exception / 20 flows** không thể gọi là “10% coverage risk” nếu 20 chỉ là các flows tự khai. Khi có thêm discovery, denominator và numerator có thể cùng thay; biểu diễn **discovered population count, unseen estimates nếu có phương pháp, coverage flag và as-of**.

## 12. Risk-weighted counts và exposure breadth: bổ sung cho raw count

Hai exception không nhất thiết có rủi ro bằng nhau. Một exception cho **INTERNAL status metadata** với deadline gần khác hẳn exception cho **raw identity documents** được export bulk qua vendor.

| Chiều exposure | Câu hỏi |
| --- | --- |
| **Sensitivity/data category** | CONTACT, IDENTITY, PAYMENT, FREE_TEXT, AUTH_SECRET hay operational metadata? |
| **Population** | Bao nhiêu subjects/tenants/records có thể chịu tác động? |
| **Access/action** | Read-only, full export, delete, share, AI process, backup restore? |
| **Recipient count/breadth** | Internal service, multiple vendors, subprocessors, anonymous link? |
| **Duration** | Mấy ngày đang active, còn tới khi nào, gia hạn bao nhiêu lần? |
| **Control effectiveness** | Masking, least privilege, monitoring và egress restrictions có được verify? |
| **Evidence confidence** | Direct test, independent assessment, vendor attestation hay unknown? |
| **Reversibility** | Có thể revoke/export purge, rotate secret hay không? |
| **Data lifecycle** | Copies/backup/AI summaries và deletion/restore capability? |
| **Business criticality** | Dependency quan trọng hay có phương án thay? |

### Ba phép đo nên hiển thị song song

1. **Raw active count**: số canonical exceptions còn hiệu lực.
2. **Count by risk tier/category**: HIGH/CRITICAL hoặc data category được phân tổ theo model đã duyệt.
3. **Exposure score/time**: risk-weighted count hoặc exception-days, có **score model version và calibration**.

Nếu tổ chức dùng score, công thức minh họa có thể là:

\[
\mathrm{RiskWeightedCount}(T)=\sum_{e\in \mathrm{Active}(T)}w_{\mathrm{approved\ risk\ model}}(e)
\]

**Không nên gán weight tùy ý rồi trình bày như số đo objective.** Weight, risk tier và thresholds cần được risk owner phê duyệt, kiểm sensitivity và tránh **double-count** exposure khi hai exceptions ảnh hưởng cùng một bản dữ liệu. Báo cáo nên giữ raw counts để kiểm tra được.

### Một exception high impact có thể lớn hơn 20 low-risk

Do đó **mục tiêu “giảm tổng count” không được khuyến khích bỏ qua critical findings**. Phải xem **severity distribution, breach scope, exception duration, controls proof và affected recipients**.

## 13. Ngoại lệ hợp lệ và hành vi ngoài phạm vi được phép

Metric count không được trở thành **cơ chế hợp thức hóa retrospectively** các hành vi trái policy. Cần kiểm hành vi runtime trong **phạm vi approval**.

~~~text
Policy baseline:
  External export of raw contactEmail = DENY

Exception EX-001:
  action = SEND_CONTACT_RELAY
  recipient = supportVendorA
  purpose = CUSTOMER_SUPPORT
  tenantScope = approved workspaces
  effective window = [start, end)
  compensating control = scoped token + audit + no bulk export

Observed:
  A. send contact relay to approved support recipient -> WITHIN_EXCEPTION_SCOPE
  B. bulk export raw contactEmail to supportVendorA -> UNAUTHORIZED_DEVIATION
  C. send contact relay to new AI subprocessor -> NEW_RECIPIENT_NOT_APPROVED
  D. perform A after expiry -> EXPIRED_EXCEPTION_BYPASS
~~~

### Hai metrics phải tách

**Approved exception count** đo formal authorization; **unauthorized deviation count** đo runtime policy failures. Một hệ thống có 0 approved exceptions nhưng nhiều unsanctioned exports **không thể được coi là ít rủi ro**. Trong trường hợp vi phạm được phát hiện, cần **contain, investigate, assign finding/incident process** và đánh giá exception riêng nếu tương lai có nhu cầu hợp lệ.

### Exception không nâng quyền actor

Approval cho data flow không tự cấp **IAM/tenant-level authorization**. Nếu token vendor bị cấp read-all dù exception chỉ cho một tenant, đó vẫn là control failure. Test required: **approval scope ∩ actor permissions ∩ purpose/recipient policy ∩ actual fields**.

## 14. Minimum exception record schema: dữ liệu phải có để đếm

Một canonical record cần đủ để tái dựng trạng thái, owner và scope:

| Field | Vai trò |
| --- | --- |
| **exceptionRef** | Stable canonical identity, dùng DISTINCT. |
| **requestRef** | Truy vết yêu cầu ban đầu; có thể nhiều requests/renewals. |
| **policyRef, controlRef, policyVersionRef** | Baseline nào bị lệch, version nào tại approval. |
| **scopeRef / scope hash / scope version** | Data flow, tenant, fieldset, operation, purpose và recipient. |
| **dataCategoryRefs và sensitivity** | Tầng phân loại nguồn; không tự đổi khi approve. |
| **sourceAssetRefs / copyRefs** | Tài sản, derived copies và stores có thể chịu impact. |
| **businessOwnerRef, dataOwnerRef, riskOwnerRef** | Trách nhiệm thực thi/kiểm soát/chấp nhận tồn dư. |
| **approverRef / approvalDecisionRef** | Người có thẩm quyền và quyết định có chứng cứ. |
| **riskAssessmentRef/version** | Inherent/residual, không để giá trị mơ hồ. |
| **compensatingControlRefs** | Controls bắt buộc và trạng thái hiệu lực. |
| **effectiveFrom/effectiveUntil** | Half-open interval chính xác. |
| **currentState + event history** | Snapshot và báo cáo history. |
| **reviewDueAt/expiryActionRef** | Nhắc rà soát, revoke/close, không gia hạn ngầm. |
| **remediationPlanRef/milestoneRefs** | Kế hoạch quay về baseline. |
| **closureEvidenceRefs** | Cơ sở đóng sau xử lý copy/access/runtime drift. |
| **createdAt/lastReconciledAt/sourceSystemRef** | Dòng thời gian và data lineage của metric. |

**Không lưu raw PII, API credentials hoặc payload samples** trong exception registry để đếm. Subject/tenant/copyRefs có thể linkable và vẫn cần classification/IAM, nhưng không nên tạo một “meta database” chứa full hồ sơ khách hàng.

### Exception record khác event record

Một exceptionRef có nhiều **approval_version, scope revisions, review checks, evidence refreshes, revoke/close events**. Cần event history **immutable hoặc append-only theo thiết kế phù hợp**; currentState là projection phục vụ truy vấn, không thay log quyết định.

## 15. Evidence: làm sao biết count có đáng tin?

Chỉ dựa vào một trường trạng thái do ticket operator nhập có thể tạo false positives và false negatives. Evidence nên được **map claim → scope → period → control/approval**.

| Evidence | Độ tin cậy cho điều gì? | Hạn chế |
| --- | --- | --- |
| **Approval record có signature/authority** | Ngoại lệ đã được phê duyệt đúng workflow | Không chứng minh runtime tuân scope. |
| **Policy/field contract** | Baseline và allowed field/recipient paths | Không tự chứng minh code đang serialize đúng. |
| **Access/egress configuration** | IAM/feature flags tại một thời điểm | Có thể stale hoặc bị bypass. |
| **Synthetic integration test** | Action/recipient/field paths trong test scope | Không bao phủ vendor internal backups. |
| **Runtime event metadata** | Observed action/decisionRef và timestamp | Có thể thiếu data sources hoặc logger bị tắt. |
| **Independent audit report** | Controls trong service/period được đánh giá | Không tự xác nhận từng exception được enforce. |
| **Vendor attestation** | Vendor tuyên bố controls/delete processes | Không tương đương direct physical verification. |
| **Expiry/revoke enforcement test** | Sau expiry/revoke API bị deny ở paths đã thử | Không đảm bảo mọi private exports đã xóa. |

### Evidence grade

Có thể ghi **VERIFIED_IN_SCOPE, OBSERVED, CONFIGURED_NOT_TESTED, PROVIDER_ATTESTED, PARTIAL_COVERAGE, NOT_VERIFIED, UNKNOWN**. Không gộp một exception có chứng cứ yếu thành **effective risk mitigation verified** chỉ vì approval paperwork hợp lệ.

### Cần kiểm scope phù hợp thời điểm

Một approved exception cho **SaaS core feature** chưa chắc bao gồm **AI add-on** bật tuần sau. Hãy gắn evidence với **policy version, integration version, service/region, dataCategory/recipient, effective window**.

## 16. Approval authority, separation of duties và chống tự cấp ngoại lệ

Không nên để cùng một người **tạo policy gap, tự đặt scope, tự ký approval, tự xác nhận compensating controls và tự close finding** trong rủi ro đáng kể. Mức review phù hợp tùy governance và tier; nguyên tắc là **quyền phê duyệt có thẩm quyền và có thể kiểm toán**.

| Vai trò | Trách nhiệm |
| --- | --- |
| **Exception requester** | Mô tả lý do nghiệp vụ, scope, duration và alternative options. |
| **Data owner** | Định nghĩa data category, field necessity, purpose/recipient, impact. |
| **Policy/control owner** | Chứng minh baseline bị lệch và required compensating controls. |
| **Privacy/legal** | Xem xét obligations/rights khi có dữ liệu cá nhân hoặc chuyển vùng. |
| **Security/risk reviewer** | Threat model, residual risk, evidence limits, conditions. |
| **Authorized approver/risk acceptor** | Quyết định có thời hạn, phạm vi, điều kiện, lý do. |
| **Integration/platform owner** | Enforce scope/time/credentials/egress, đưa ra runtime evidence. |
| **Independent verifier** | Kiểm tra đúng policy/risk, closure & auditability khi cần. |

### Việc phê duyệt không hợp thức hóa mục đích không được phép

Một dashboard ghi APPROVED không tạo **legal basis** hoặc sửa nghĩa vụ pháp lý. Nếu action không được phép theo applicable requirements, không có ngoại lệ rủi ro nội bộ nào thay thế được điều đó. Ghi **DENIED/REQUIRES_SEPARATE_LEGAL_REVIEW**, không cộng vào approved count.

### Authoritative source

Chỉ **approved registry decision** hoặc workflow có ủy quyền mới làm ngoại lệ có hiệu lực. Comment trên pull request hay chat “đồng ý cho nhanh” có thể là bối cảnh, nhưng không tự trở thành waiver.

## 17. Expiry, renewal, extension và policy debt

Ngoại lệ **có thời hạn** để thúc đẩy xử lý nguyên nhân, không phải làm chính sách vĩnh viễn yếu đi. Cần metric riêng cho **age, review overdue, extensions và time since planned remediation date**.

### Ba mốc không được nhập nhằng

- **effectiveUntil**: thời điểm ngoại lệ mất quyền áp dụng.
- **reviewDueAt**: thời điểm bắt buộc rà soát/renewal evidence trước khi chấp nhận rủi ro tiếp.
- **remediationTargetAt**: mục tiêu kỹ thuật/ nghiệp vụ để quay về baseline.

Một exception có **remediation overdue nhưng effective approval chưa hết hạn** có thể vẫn ACTIVE (nếu conditions còn đúng) và đồng thời **OVERDUE_REMEDIATION**. Ngược lại, **effectiveUntil đã qua** thì không active dù remediation chưa xong.

### Extensions là quyết định mới, không phải sửa ngày âm thầm

Quá trình gia hạn cần đánh giá **risk, scope, controls, alternatives, actual data volume và new copies**; lưu approvalVersion mới. Metric **extension count** nên dựa trên **renewal events**; metric **unique exceptions repeatedly extended** đếm DISTINCT exceptionRef đã có ít nhất một extension.

### Sau expiry

Nếu runtime tiếp tục sử dụng waiver sau expiry, đó là **unauthorized exposure** cần finding/containment. Không tự tạo “grace period” nếu policy không có một điều kiện được duyệt rõ. Khi close, cần **revoke broad rights, stop unapproved egress, remediate copies, verify necessary controls** theo scope.

## 18. Compensating controls phải được đo về hiệu lực, không chỉ ghi tên

Một exception có thể được chấp thuận với điều kiện **masking, tokenization, network restriction, least privilege, enhanced monitoring, field allowlist hoặc retention cap**. Nếu control không hoạt động, ngoại lệ có thể không còn đáp ứng điều kiện dù thời hạn chưa hết.

| Control | Bằng chứng cần | Test failure |
| --- | --- | --- |
| **Masking trước vendor egress** | Serialized fieldset trong synthetic test | Raw contact xuất qua nested field/log. |
| **Scoped IAM/SSO** | Principal/action/tenant authorization probes | Token read-all hoặc cross-tenant read. |
| **Restricted retention** | Config + lifecycle test/attestation | Backup/AI index giữ ngoài policy. |
| **Audit & anomaly detection** | Event metadata và alert coverage | Export không có trace/alert. |
| **Rate/volume limit** | Runtime export volume and bounds | Bulk data có thể tải ra với nhiều calls. |
| **Encryption/KMS** | Decrypt grants, key scope, backups | Approved ciphertext nhưng plaintext copy ở telemetry. |
| **Temporary feature flag** | Effective-time disabling after expiry | Flag vẫn bật khi exception hết hạn. |
| **Vendor contract restrictions** | DPA/terms + feature/recipient mapping | New subprocessor không nằm scope. |

### Hai loại counts khác nhau

**Exceptions with compensating controls recorded** khác **exceptions with effective controls verified**. Không báo tỷ lệ coverage 100% chỉ vì mọi record chứa string “MFA enabled” hoặc “encryption=true”.

### Không dùng exception để thay controls yếu lâu dài

Nếu nhiều teams xin cùng loại exception do **API luôn full-serialize CustomerEntity**, đó là dấu hiệu cần **sửa nguồn và thiết kế field-level projection**, không phải tăng thời hạn exceptions.

## 19. Ngoại lệ liên quan data classification và label propagation

Ví dụ một field mới chưa hoàn tất classification review nhưng hệ thống phải giữ flow nội bộ trong một thời gian ngắn. Ngoại lệ có thể cho phép **quarantine/ restricted processing**, nhưng không nên mặc định cho **public export hoặc hạ nhãn**.

### Các dạng ngoại lệ cần nhận biết

| Scenario | Điều cần đo |
| --- | --- |
| Source label thiếu do schema evolution | Time-to-classify, unknown fields, restricted fallback. |
| Dynamic JSON field chưa có vocabulary mapping | New fieldpaths, review owner, no fail-open. |
| Legacy event mất label metadata | Consumer scope, old schema version, replay restrictions. |
| JOIN tạo inferred sensitive output | Reclassification approval, purpose/recipient limits. |
| Masking transform chưa đạt declassification assurance | Không coi output anonymous, giữ protection floor. |
| Label downgrade được phép theo transform đã review | Count theo exact authorized decision/version, không blanket waiver. |

**Nhãn gốc không tự hạ** vì một waiver được approve. Một derived output có thể được phân loại khác khi có **biến đổi và đánh giá hợp lệ**, còn raw source, history, log và backup giữ classification theo nội dung/khả năng truy cập.

### Metric bổ sung

Theo dõi **active classification exceptions**, **unknown label count**, **average unclassified field age**, **downgrade attempts without approval**, và **percentage with observed restricted fallback**. Không biến số UNKNOWN_FIELDS=0 thành bằng chứng mọi field đã discover.

## 20. Data minimization, purpose và sharing exceptions

Các ngoại lệ phổ biến xuất hiện khi **bộ dữ liệu gửi ra rộng hơn nhu cầu**, bên nhận muốn nhiều fields hơn, hoặc analytics cần dữ liệu chi tiết vượt mục đích đã duyệt.

### Ma trận xử lý

| Ngoại lệ yêu cầu | Câu hỏi bắt buộc | Phương án trước khi chấp thuận |
| --- | --- | --- |
| Full customer profile export | Vendor cần từng field cho action nào? | Narrow DTO, server-side projection, token relay. |
| Giữ raw address trong analytics | Có thể dùng region/time buckets? | Aggregate/reduce precision với privacy review. |
| CRM đọc tất cả contacts | Có thể scope assigned tickets? | Row filters, least privilege OAuth, purpose limits. |
| AI dùng raw support transcripts | Recipient/model/subprocessor và retention nào? | Redact/field project, disable feature, separate approval. |
| Share data với vendor mới | Contract/purpose/copy location ra sao? | Risk review + minimization trước onboarding. |
| Long-running dataset replay | Old labels/consent/deletion quyết định nào hiện hành? | Replay suppression và data map alignment. |

### Count không cho biết dữ liệu thực được gửi bao nhiêu

Một ngoại lệ cho phép **một thousand contact records** khác ngoại lệ cho **tens of millions**; ví dụ quy mô phải được đo bằng **authorized scope/observed volume**, không nhúng subject IDs vào dashboard. Nếu scope lớn hơn approval, đó là **deviation**, không phải “rủi ro đã được chấp nhận” theo count.

### Thay waiver bằng giải pháp thiết kế

Khi các request lặp lại do thiếu **consumer-specific projection**, ưu tiên sửa API/event contract hoặc tokenization và **đóng ngoại lệ bằng bằng chứng egress**, hơn là gia hạn định kỳ.

## 21. IAM, masking, tokenization và quyền truy cập ngoại lệ

Một số chính sách yêu cầu **least privilege, field masking, dedicated service account, JIT elevation và MFA**. Exception count cần tránh gộp cả quyền truy cập rộng với ngoại lệ nhãn thông tin.

| Trường hợp | Rủi ro | Cách ghi exception |
| --- | --- | --- |
| **Service account tạm read-all** | Có thể đọc contact ngoài workflow | Exact principal, API scopes, tenant, purpose, expiry. |
| **Unmasked support view** | Agents xem raw identity/contact | Specific role/fields/cases, JIT, audit và reviewer. |
| **Temporary export permission** | Bulk disclosure, external copies | Export action riêng với volume/recipient limits. |
| **Shared admin account migration** | Không truy được actor, blast radius rộng | Narrow migration window, emergency controls, close plan. |
| **Tokenization mapping access** | Token có thể reverse/link | Mapping vault scope, keys, audience, access controls. |
| **Break-glass support access** | Privileged access trong incident | Authorized reason, session logging, timebound revocation. |

### Không áp ngoại lệ lên người không có quyền nền tảng

Exception không được biến **unauthenticated user** thành người có quyền xóa dữ liệu, hoặc cho actor khác tenant đọc records vì “risk đã được accept”. Test phải chứng minh **IAM/tenant/record scope** trong runtime; tổng count không thay test quyền.

### Monitoring gắn effective privilege

Ngoài exceptionRef, theo dõi **credentials thực có quyền**, lần sử dụng gần nhất, open sessions, downloads và expiry enforcement. Một exception CLOSED nhưng OAuth token vẫn có CONTACT_READ_ALL phải thành **finding**, không phải tự bỏ rủi ro khỏi dashboard.

## 22. Retention, deletion, valid holds và ngoại lệ theo vòng đời

Retention/deletion exceptions cần đặc biệt cẩn trọng: **không phải mọi thời hạn giữ dài hơn baseline đều là policy waiver**, và **legal hold hợp lệ không phải một exception mặc định**.

| Scenario | Phân tích | Metric phù hợp |
| --- | --- | --- |
| **Valid record-class retention** | Có mục đích/nghĩa vụ được duyệt trong baseline | Không tính exception nếu nằm đúng policy branch. |
| **Valid scoped hold** | Giữ data cho case cụ thể, restricted access | Hold count/review separately, trừ khi tổ chức định nghĩa waiver riêng. |
| **Requested extended retention** | Muốn giữ analytics raw thêm vì debugging | Pending exception request trước approval. |
| **Approved temporary extension** | Có scope, compensation, expiry, remediation | Active retention exception count. |
| **Expired extension vẫn lưu data** | Tiếp tục xử lý ngoài effective approval | Unauthorized deviation/retention finding. |
| **Vendor không hỗ trợ granular deletion** | Service limitation ảnh hưởng data lifecycle | Exception chỉ nếu được phép/approved; có thể phải RESTRICT service. |
| **Backup expiry chưa tới** | Theo approved backup lifecycle | Không mặc định là exception. |
| **Restore từ backup cũ** | Có thể hồi sinh deleted data | Required restore suppression verification, không chỉ exception count. |

### Tách retention decision và physical deletion

Một ngoại lệ cho phép giữ **security incident evidence trong scope** không cho phép tiếp tục dùng raw incident logs cho analytics/marketing. Count phải gắn **record class và allowed purpose**; khi đóng exception, cần bằng chứng **ngừng xử lý và disposition những copies đủ điều kiện**, không chỉ sửa status.

### Không bịa giới hạn thời gian phổ quát

Độ dài expiry, thời gian xóa và thủ tục legal hold phụ thuộc **policy, lawful obligations và contract** của tổ chức. Các ví dụ thời gian ở bài chỉ minh họa phép đếm, không tự là mức giới hạn luật định.

## 23. Logs, backups, QA và test fixtures: những ngoại lệ dễ bị bỏ sót

Một ngoại lệ cho “debug logs đầy đủ trong 48 giờ” có thể tạo **nhiều copies ở APM, vendor error tracker, container stdout, CI artifact và backup**. Ở góc nhìn đếm, đây có thể là một exceptionRef; ở góc nhìn risk, **scope/copy exposure** lớn hơn nhiều.

| Use case | Scope cần kiểm và đếm |
| --- | --- |
| **Raw API body logging** | Endpoints/fields, sinks, access, retention, auto-disable, vendor recipients. |
| **SQL bind debug** | Queries/params, persistence in logs, masking/redaction hiệu lực. |
| **Performance trace chứa customerRef** | Identifier linkability, metrics labels, APM region/TTL. |
| **QA production-derived fixture** | Provenance, field transformations, masking, test environment, run TTL. |
| **Backup clone for recovery test** | Restricted staging, copy ownership, restore/cleanup plan. |
| **CI screenshots/JUnit reports** | Raw PII/secret in errors, publish gates, artifact storage. |
| **Security incident evidence** | Valid preservation purposes, hold/review, restricted access. |

### Ngoại lệ trong dev không làm hạ phân loại

Dữ liệu production copy sang QA có thể vẫn chứa CONFIDENTIAL/RESTRICTED content dù thư mục có chữ test. Chỉ đánh giá masked/synthetic output theo **actual content, provenance và linkability risk**. Không ghi exception “allow real data for testing” theo scope chung và vô hạn.

### Exposure time khác approval time

Nếu raw log capture bật ba ngày nhưng log được giữ ở vendor thêm hai tháng, **approval window của capture** không đồng nghĩa **copy retention window**. Metrics cần theo dõi **outstanding copies/disposition** sau khi exception đóng.

## 24. Vendor, SaaS và AI exception concentration

Một vendor có thể có assurance reports và contract nhưng integration cụ thể vẫn dùng **thêm fields, new subprocessor, AI summary feature hoặc region khác** ngoài scope. Ngoại lệ cần gắn chính xác **service + feature + recipient + data categories + action**.

| Ngoại lệ | Bằng chứng cần |
| --- | --- |
| Core SaaS được dùng trước khi hoàn thành optional assurance | Required critical controls vẫn đáp ứng; agreed conditions/expiry. |
| Tạm gửi contact qua vendor | Narrow field contract, purpose, workspace, tenant và copy lifecycle. |
| AI inference dùng support free text | Model provider, prompts/tool payload, training/retention options, data location. |
| New subprocessor được thêm | Review recipients, transfer/backup/remote access. |
| Vendor không hỗ trợ immediate deletion | Restore-suppression, expiry and legal/privacy acceptance nếu hợp lệ. |
| Vendor remote support access | JIT, session controls, region/cross-border policy. |

### Hợp đồng không tự là runtime proof

Approved DPA có thể chỉ bao phủ core product; AI add-on hoặc observability subprocessor mới cần review. Exception count theo vendorRef giúp thấy **concentration**, nhưng cần drill-down tới **specific data flows/controls**, không chỉ bảng xếp hạng vendor.

### Ngăn scope creep khi gia hạn

Approval cho **CONTACT_RELAY** không mở quyền cho **RAW_CONTACT_EXPORT** hoặc **AI_TRAINING**. Khi vendor đổi plan/feature hoặc upload path, test exact fields/recipient/processing purpose và tạo decision mới khi cần.

## 25. Khi policy baseline thay đổi: migrate exceptions thế nào?

Không thể đánh giá ngoại lệ độc lập với **policyVersion**. Baseline mới có thể:

- **Siết** quyền egress và yêu cầu masking mới.
- **Đổi** field label vocabulary hoặc data category mapping.
- **Tách** record class/retention theo mục đích.
- **Cấm** một processing action trước đây được ngoại lệ.
- **Chuẩn hóa** một workflow để không còn cần ngoại lệ, nhưng phải có approval và test.

### Đừng xóa ngoại lệ lịch sử khi đổi policy

Nếu DATA_SHARING@4 chuyển sang @5, ngoại lệ approved với policy @4 phải được **re-assess/migrate theo quy tắc chuyển đổi có thẩm quyền**. Đừng tự coi mọi @4 là hợp lệ với @5, cũng không rewrite history thành “chưa từng có exception”.

### Metrics theo policyVersion

Để so sánh trend, ghi **policyRef/version at event**, **policyRef/version at observation**, và phân biệt **baseline scope change** với **thực sự giảm ngoại lệ**. Ví dụ một exception biến mất vì policy được nới lỏng khác với biến mất vì API đã được sửa để bỏ raw contact. Dashboard cần reasonCode.

### Không dùng policy update để hợp thức hóa vi phạm quá khứ

Việc sửa policy hôm nay không biến hành vi trái baseline hôm qua thành approved retroactively. Audit history cần giữ **effective-time facts và active controls tại thời điểm action**.

## 26. Quyền riêng tư của chính exception metrics

Exception records chứa **policy weaknesses, security control gaps, vendor names, tenant scope, fields nhạy cảm và owner identities**. Chính dashboard về privacy có thể gây lộ dữ liệu nếu gắn **email/phone/identityDocRef** vào labels hay public reports.

### Data minimization cho metrics

| Cần đo | Nên lưu | Tránh lưu |
| --- | --- | --- |
| Exception identity | Opaque exceptionRef, policyRef, version | Raw subject email/identity number. |
| Scope | ScopeRef và controlled mapping | Full payload hoặc public presigned URLs. |
| Exposure | Buckets/aggregates theo category/tier | Danh sách hàng triệu customerRefs trong metrics. |
| Approvals | Authorized approverRef/decisionRef | Chat screenshots có PII/secrets. |
| Evidence | Restricted evidenceRef và state | Raw vendor SOC report trong shared dashboard. |
| Remediation | TaskRef, owner, due policy, result | Raw before/after records trong Jira ticket. |

### Small group risks

Một dashboard theo vendor x tenant x category đôi khi để lộ **một khách hàng hoặc một security incident** nếu phân nhóm quá chi tiết. Kiểm **audience, group suppression/aggregation, row-level dashboard access, linkability**; không mặc định bảng metrics là PUBLIC.

### Data governance applies recursively

Registry, event stream, SQL reports, dashboard caches, BI exports và báo cáo tuần cũng cần **classification, retention, access, deletion/correction khi phù hợp**. Không biến việc đo privacy thành công cụ thu thập thêm personal data.

## 27. Overlapping exceptions và deduplication giữa tools/teams

Một exception có thể được thể hiện trong **Jira ticket, GRC system, risk register, IAM approval, CI exception file và SaaS admin console**. Nếu ingestion từng nguồn tạo một record riêng, dashboard sẽ **double-count**.

### Quy tắc dedupe

1. **Canonical ID** từ authoritative exception registry là khóa gốc; source-system IDs là aliases.
2. **Approval decision version** và effective interval được lưu riêng, không merge mù các renewal events.
3. Hai requests **cùng title** chưa chắc là một exception; scope hoặc policyControl khác có thể yêu cầu quyết định khác.
4. Hai dòng cùng exceptionRef nhưng **khác current states** phải được reconcile theo event order/authority, không lấy latest ingestion vô điều kiện.
5. Một exception liên kết nhiều **policies/categories** cần count distinct trong tổng chung, và khi phân tổ có thể **được tính ở nhiều nhóm**.
6. Một **umbrella approval** quá rộng phải được governance review thay vì ép tách hoặc gộp artificial để ảnh hưởng KPI.

### Roll-up và non-additivity

Nếu EX-100 liên quan **CONTACT** và **LOCATION**, dashboard count by category hiển thị **1 + 1**, nhưng organization total vẫn là **1**. Tổng các nhóm **không nhất thiết bằng grand total** khi dimension many-to-many. Cần giải thích rõ ở UI.

### Dedup theo business scope không phải fuzzy title

Không dùng Levenshtein trên ticket name để tự hợp nhất risk acceptance decisions; có thể gộp nhầm các quyết định có **data owner/recipient/tenant/expiry khác**. Auto-suggest duplicates chỉ hỗ trợ reviewer, **canonical merge event** cần trace.

## 28. Event sourcing, correction và tái dựng historical counts

Một count lịch sử đúng cần có thể tái dựng từ **các event thay đổi state/approval**, không chỉ currentState.

~~~text
Exception EX-042:
  2026-11-01 REQUESTED
  2026-11-02 APPROVED version 1, effective [Nov 03, Nov 10)
  2026-11-03 EFFECTIVE_ACTIVE
  2026-11-08 EXTENSION_REQUESTED
  2026-11-09 APPROVED_EXTENSION version 2, effective until Nov 20
  2026-11-16 REVOKED (effective immediately)
  2026-11-17 REMEDIATION_VERIFIED
  2026-11-17 CLOSED

Active at Nov 05? yes
Active at Nov 18? no
Approval events in November? 2
Distinct first-approved exceptions in November? 1
Distinct extension events in November? 1
~~~

### Xử lý out-of-order và duplicate

Event broker có thể gửi **same approval event twice** hoặc **revocation arrives late**. Ingestion cần **eventId idempotency, authority/source validation, effectiveAt và sequencing/version rules**. Đừng nhận event cũ làm current approval vì nó vào hệ thống mới nhất.

### Corrected events và audit trail

Nếu người vận hành nhập nhầm expiry, dùng **correction event có lý do/authority**, không sửa lịch sử và làm biến mất bản cũ. Dashboard có thể phát hành **restated historical series** với revision metadata và as-of watermark.

## 29. Reference architecture: từ governance events tới dashboard

~~~mermaid
flowchart TD
    A["Policy/control registry + classification"] --> S["Canonical exception and scope registry"]
    B["Approval/renewal/revoke/close events"] --> S
    C["IAM, API, DLP and vendor runtime observations"] --> D["Scope/condition verifier"]
    S --> D
    D --> F["Findings: violations, ineffective controls, unknown copies"]
    S --> E["Event-sourced metric builder"]
    D --> E
    G["Asset/flow coverage and copy inventory"] --> E
    E --> H["Historical snapshots + approval flow metrics"]
    E --> I["Expiration, aging and risk exposure"]
    E --> J["Data quality, unknowns, evidence freshness"]
    H --> K["Restricted dashboard and alerts"]
    I --> K
    J --> K
    F --> K
    K --> L["Owners: remediate, review, close or investigate"]
    L --> B
~~~

### Bốn cách lỗi thường gặp

- **Data omission:** chỉ nhận records từ một ticket system, bỏ IAM temporary grants hoặc vendor configuration.
- **Policy drift:** scope approval tại @4, runtime đang áp @5, nhưng dashboard không cảnh báo.
- **Temporal drift:** count bằng current state, mất historical active-time.
- **False assurance:** exception có approval record nhưng compensating controls/expiration gate chưa được test.

### Thiết kế vận hành

Luồng nên cung cấp **canonical events, event-time ordering, dedup, quality checks, review calendar, historical snapshots và controlled drill-down**, không xuất full security findings ra public metrics dashboard.

## 30. Data quality tests cho policy exception metrics

Một KPI đáng tin phải có **data contract và kiểm thử dữ liệu**, không chỉ SQL chạy không lỗi.

| Quality dimension | Test |
| --- | --- |
| **Completeness** | Every active exception has owner, scope, policy, effective window, approval decision. |
| **Uniqueness** | Canonical exceptionRef không bị duplicate; eventId/idempotency. |
| **Validity** | effectiveUntil > effectiveFrom; state transitions hợp lệ. |
| **Referential integrity** | policyRef/controlRef, approverRef, scopeRef, evidenceRef tồn tại trong trusted registries. |
| **Timeliness** | Late/missing approvals hoặc revokes được phát hiện qua watermark/lag. |
| **Consistency** | Runtime scope/permissions khớp approval version/current policy. |
| **Accuracy** | Synthetic truth table cho active/new/expired/renewed counts khớp. |
| **Temporal correctness** | Reconstruct historical snapshot từ event effective times. |
| **Coverage** | Inventory diff: discovered flows vs registered governance entities. |
| **Auditability** | Từ aggregate có thể truy lại IDs/evidence trong ACL phù hợp. |
| **Confidentiality** | Metric labels và outputs không chứa raw PII/secrets. |

### Kiểm tra source freshness

Nếu last sync của GRC registry cách ngày báo cáo một khoảng vượt **freshness objective** được duyệt, hiển thị **STALE_DATA** thay vì coi 0 new exceptions là tín hiệu tốt. Những ngưỡng này phải do organization chọn theo risk/operations, không tự là chuẩn luật.

### N/A không phải zero

Khi một tenant không có data-flow inventory, tỷ lệ exceptions per 100 flows là **không xác định**; biểu diễn N/A/NO_DENOMINATOR, không bằng 0. Khi không có evidence bắt buộc, state **UNKNOWN** không phải PASS.

## 31. Metric contract YAML: định nghĩa chính xác từng phép đếm

Một KPI cần có **tên, grain, event time, unit, filters, denominator, quality gates và owner**, thay vì chỉ biểu thức COUNT(*). Dưới đây là ví dụ **metric contract khái niệm**; không phải cấu hình tự chạy của Prometheus, Grafana, Spring Boot hay một GRC platform cụ thể.

~~~yaml
policyExceptionMetrics:
  contractRef: POLICY_EXCEPTION_METRICS
  version: "4.0"
  approvalState: APPROVED
  metricOwnerRole: data_protection_governance
  dataOwnerRole: data_catalog_owner
  controlOwnerRole: security_risk_manager
  authoritativeExceptionRegistryRef: CANONICAL_EXCEPTION_REGISTRY
  policyRegistryRef: DATA_PROTECTION_POLICY_CATALOG
  dataFlowInventoryRef: APPROVED_AND_DISCOVERED_DATA_FLOWS
  evidenceRegistryRef: CONTROL_ASSURANCE_EVIDENCE

  countingGrain:
    uniqueExceptionKey: exceptionRef
    scopeVersionKey: approvedScopeRef
    approvalEventKey: eventRef
    timeZoneForStorage: UTC
    effectiveWindowConvention: HALF_OPEN_START_INCLUSIVE_END_EXCLUSIVE
    useApprovedEffectiveIntervals: true
    deduplicateAliasesAcrossSourceTools: true
    preserveManyToManyGroupNonAdditivity: true

  metrics:
    activeApprovedCount:
      unit: DISTINCT_CANONICAL_EXCEPTIONS
      mode: SNAPSHOT_AT_TIME_T
      requireApprovedAuthority: true
      excludeBeforeEffectiveStart: true
      excludeAtOrAfterEffectiveEnd: true
      excludeRevokedAndClosed: true
      includeEvidenceConditionsDimension: true
    newApprovedCount:
      unit: DISTINCT_CANONICAL_EXCEPTIONS
      mode: FIRST_APPROVAL_IN_PERIOD
    renewalEvents:
      unit: APPROVED_EXTENSION_EVENTS
      mode: EVENT_TIME_IN_PERIOD
    pendingRequestCount:
      unit: DISTINCT_REQUESTS
      mode: SNAPSHOT_AT_TIME_T
    expiredWithUseCount:
      unit: DISTINCT_CANONICAL_EXCEPTIONS
      mode: OBSERVED_ACTION_AFTER_EXPIRY
      separateFromApprovedExceptions: true
    overdueRemediationCount:
      unit: DISTINCT_CANONICAL_EXCEPTIONS
      mode: REMEDIATION_DEADLINE_BEFORE_T
      requireUnresolvedTaskOrFinding: true
    exceptionDays:
      unit: EXCEPTION_DAYS
      mode: INTERSECTION_OF_APPROVED_ACTIVE_INTERVALS
      prohibitOverlappingSegmentsPerException: true
    highRiskActiveCount:
      unit: DISTINCT_CANONICAL_EXCEPTIONS
      mode: SNAPSHOT_AT_TIME_T
      riskTierRegistryRef: APPROVED_RISK_TAXONOMY

  grouping:
    allowedDimensions:
      - policyRef
      - controlRef
      - serviceRef
      - environmentRef
      - categoryRef
      - vendorRef
      - purposeRef
      - riskTierRef
      - authorizedOwnerRef
    rawPersonalIdentifiersAllowed: false
    clarifyMultiCategoryNonAdditivity: true
    requireAccessControlOnSensitiveSlices: true

  coverage:
    requireObservedFlowDenominator: true
    requireUnknownOrUnobservedFlowCount: true
    denominatorZeroBehavior: NOT_APPLICABLE
    staleInputBehavior: MARK_STALE_OR_INCOMPLETE
    prohibitEquatingZeroExceptionsWithCompliance: true

  integrity:
    requireApprovalPolicyAndScopeReferences: true
    requireAuthorizedApprover: true
    requireEffectiveFromBeforeEffectiveUntil: true
    requireNoOverlappingEffectiveSegments: true
    requireCompensatingControlEvidenceState: true
    requireEventIdempotencyAndVersionOrdering: true
    prohibitRetroactiveSilentApprovalOrDeletion: true
    preserveHistoricalSnapshotsWithRevisionMetadata: true

  enforcementAndMonitoring:
    compareObservedActionsWithApprovedScope: true
    monitorPrivilegeAndFeatureFlagDrift: true
    blockHighRiskUseWhenApprovalInvalid: true
    alertOnExpiredExceptionStillUsed: true
    alertOnMissingOwnerOrCriticalEvidence: true
    alertOnNewSensitiveRecipientOrField: true
    alertOnRepeatedRenewalsAndOverdueRemediation: true
    keepApprovedExceptionsSeparateFromViolations: true

  reviewTriggers:
    - new_sensitive_data_category
    - new_vendor_or_ai_subprocessor
    - policy_baseline_version_change
    - extension_or_revocation
    - effectiveness_test_failure
    - incident_related_to_exception
    - retention_or_deletion_policy_change
    - unregistered_flow_detected
~~~

### Metric contract phải được version hóa

Nếu đổi “active” từ **approved interval** sang **approved interval with every compensating control verified**, KPI giảm dù không có exception nào được remediation. Cần **đổi metric name/version hoặc báo restatement**, để người xem không tưởng controls đã cải thiện do thay định nghĩa.

### Hai hướng nhìn vào active count

Nên hiển thị **nominally active approved exceptions** và **active exceptions with verified effective conditions** riêng. Một ngoại lệ vẫn còn approval record nhưng control bắt buộc đã FAIL cần bị **REVIEW/RESTRICT** và được theo dõi trong **condition-failure count**, không được biến mất khỏi governance inventory.

## 32. JSON event và snapshot evidence

Một event nên mang **canonical identity, approval/decision version, effective time, actor authority, policy/scope references**; không chứa raw PII hay toàn customer payload.

~~~json
{
  "eventRef": "exception-event-opaque-205",
  "eventType": "APPROVAL_GRANTED",
  "exceptionRef": "exception-opaque-42",
  "requestRef": "request-opaque-17",
  "eventVersion": 3,
  "eventAt": "2026-11-30T09:00:00Z",
  "recordedAt": "2026-11-30T09:00:06Z",
  "policyRef": "NO_RAW_CONTACT_EXPORT@5",
  "controlRef": "DATA_EGRESS_FIELD_ALLOWLIST",
  "scopeRef": "support-saas-tenant-a-fields-v3",
  "dataCategoryRefs": ["CONTACT", "LINKABLE_IDENTIFIER"],
  "actionRefs": ["SEND_APPROVED_CONTACT_RELAY"],
  "purposeRef": "CUSTOMER_SUPPORT",
  "recipientRef": "approved-support-vendor",
  "effectiveFrom": "2026-12-01T00:00:00Z",
  "effectiveUntil": "2026-12-15T00:00:00Z",
  "approverRef": "authorized-risk-acceptor",
  "riskAssessmentRef": "residual-risk-opaque-6",
  "compensatingControlRefs": [
    "TOKEN_RELAY_ENFORCED",
    "EGRESS_AUDIT_ACTIVE"
  ],
  "remediationPlanRef": "replace-direct-contact-export-v2",
  "assuranceState": "APPROVED_WITH_CONDITIONS"
}
~~~

### Sample snapshot record

~~~json
{
  "metricSnapshotRef": "policy-exception-snapshot-test-87",
  "metricContractRef": "POLICY_EXCEPTION_METRICS@4.0",
  "asOf": "2026-12-05T00:00:00Z",
  "dataWatermarkAt": "2026-12-05T00:00:00Z",
  "scopeRef": "all-discovered-services",
  "activeApprovedCount": 3,
  "activeWithVerifiedConditionsCount": 2,
  "conditionFailureCount": 1,
  "expiredWithObservedUseCount": 1,
  "requestedPendingCount": 2,
  "evidenceCoverage": "PARTIAL",
  "unknownFlowCount": 1,
  "groupingDimensions": ["riskTierRef"],
  "sourceEvidenceRefs": ["exception-registry-revision-opaque-34"],
  "calculationVersion": "metrics-query-v4"
}
~~~

Các số trên **chỉ là fixture minh họa**, không đại diện tình hình của tổ chức thật. DataWatermark và coverage giúp người đọc biết **đã nhận đủ dữ liệu đến đâu**. ExceptionRef không phải secret nhưng có thể liên kết đến policy weaknesses nên vẫn cần ACL.

## 33. PostgreSQL schema: canonical exceptions, approvals, segments và events

Ví dụ schema minh họa cách tách **request/exception, approval event, effective-time intervals, scope mappings và evidence**. Đây là **governance metadata catalog**, không phải bảng customer data và không tự enforce IAM.

~~~sql
CREATE SCHEMA IF NOT EXISTS data_policy_metrics;

CREATE TABLE data_policy_metrics.policy_exception (
    exception_ref            text PRIMARY KEY,
    request_ref              text NOT NULL,
    policy_ref               text NOT NULL,
    control_ref              text NOT NULL,
    scope_ref                text NOT NULL,
    service_ref              text NOT NULL,
    environment_ref          text NOT NULL,
    risk_tier_ref            text NOT NULL,
    owner_ref                text NOT NULL,
    approver_authority_ref   text NOT NULL,
    remediation_plan_ref     text NOT NULL,
    created_at               timestamptz NOT NULL
);

-- Không cho effective segments của cùng exception overlap:
-- có thể enforce bằng exclusion constraint tstzrange/GiST trong production.
CREATE TABLE data_policy_metrics.exception_effective_segment (
    segment_ref              text PRIMARY KEY,
    exception_ref            text NOT NULL
        REFERENCES data_policy_metrics.policy_exception(exception_ref),
    approval_version         integer NOT NULL,
    approval_event_ref       text NOT NULL,
    approved_at              timestamptz NOT NULL,
    effective_from           timestamptz NOT NULL,
    effective_until          timestamptz NOT NULL,
    revoked_at               timestamptz,
    closed_at                timestamptz,
    assurance_state          text NOT NULL,
    CHECK (effective_until > effective_from),
    UNIQUE (exception_ref, approval_version)
);

CREATE TABLE data_policy_metrics.exception_event (
    event_ref                text PRIMARY KEY,
    exception_ref            text NOT NULL
        REFERENCES data_policy_metrics.policy_exception(exception_ref),
    event_type               text NOT NULL,
    event_version            integer NOT NULL,
    event_at                 timestamptz NOT NULL,
    recorded_at              timestamptz NOT NULL,
    decision_ref             text,
    authority_ref            text,
    reason_code              text,
    UNIQUE (exception_ref, event_version)
);

CREATE TABLE data_policy_metrics.exception_scope_category (
    exception_ref            text NOT NULL
        REFERENCES data_policy_metrics.policy_exception(exception_ref),
    category_ref             text NOT NULL,
    PRIMARY KEY (exception_ref, category_ref)
);

CREATE TABLE data_policy_metrics.exception_compensating_control (
    exception_ref            text NOT NULL
        REFERENCES data_policy_metrics.policy_exception(exception_ref),
    control_ref              text NOT NULL,
    proof_ref                text,
    assurance_state          text NOT NULL,
    last_verified_at         timestamptz,
    PRIMARY KEY (exception_ref, control_ref)
);

CREATE TABLE data_policy_metrics.exception_remediation (
    remediation_ref          text PRIMARY KEY,
    exception_ref            text NOT NULL
        REFERENCES data_policy_metrics.policy_exception(exception_ref),
    owner_ref                text NOT NULL,
    target_at                timestamptz,
    completed_at             timestamptz,
    closure_evidence_ref     text,
    task_state               text NOT NULL
);

CREATE TABLE data_policy_metrics.observed_policy_deviation (
    deviation_ref            text PRIMARY KEY,
    policy_ref               text NOT NULL,
    exception_ref            text,
    observed_action_ref      text NOT NULL,
    actual_scope_ref         text NOT NULL,
    observation_result       text NOT NULL,
    observed_at              timestamptz NOT NULL,
    evidence_ref             text NOT NULL
);
~~~

### Quan trọng: non-overlapping segments

Để phép tính **exception-days** không bị đếm lặp, các effective segments của một exception phải **không overlap trong representation được tính toán**. Khi gia hạn, giữ approval event history và tạo **segment kế tiếp không overlap**, hoặc chuẩn hóa thành **union of intervals** trước khi cộng duration. Cơ sở dữ liệu production nên có **transactional constraints/exclusion checks**; ví dụ schema trên mới ghi yêu cầu này bằng comment, chưa thực thi.

### Những thứ schema chưa mô tả

Một exception có thể bao gồm **nhiều purposes, recipients, tenants, policies và copies**. Production schema có thể cần **typed bridge tables, versioned scope registry, immutable approval snapshots, foreign keys, retention/IAM và effective-time history**. Ở đây dùng scope_ref để không làm lộ dữ liệu cá nhân và không biến code học thành mô hình triển khai duy nhất.

## 34. SQL: active count, requests, approvals, renewals và group breakdown

Các truy vấn sau giả định **segments không overlap**, approval đã được verified trong trusted process và **revoked_at/closed_at là effective timestamps**. Chúng minh họa SQL đếm, không thay kiểm runtime conditions.

~~~sql
-- Active nominal approved exceptions tại thời điểm :as_of.
SELECT COUNT(DISTINCT s.exception_ref) AS active_approved_count
FROM data_policy_metrics.exception_effective_segment AS s
WHERE s.approved_at <= :as_of
  AND s.effective_from <= :as_of
  AND :as_of < s.effective_until
  AND (s.revoked_at IS NULL OR :as_of < s.revoked_at)
  AND (s.closed_at IS NULL OR :as_of < s.closed_at);

-- Exceptions lần đầu được approve trong kỳ [from, to).
-- Approval event được ghi một lần theo canonical ref.
WITH first_approval AS (
    SELECT exception_ref, MIN(approved_at) AS first_approved_at
    FROM data_policy_metrics.exception_effective_segment
    GROUP BY exception_ref
)
SELECT COUNT(*) AS first_approved_exception_count
FROM first_approval
WHERE first_approved_at >= :period_from
  AND first_approved_at < :period_to;

-- Approval renewal events (đếm event, không phải số exceptions).
SELECT COUNT(*) AS renewal_event_count
FROM data_policy_metrics.exception_event
WHERE event_type = 'APPROVED_EXTENSION'
  AND event_at >= :period_from
  AND event_at < :period_to;

-- Distinct exceptions có ít nhất một extension trong kỳ.
SELECT COUNT(DISTINCT exception_ref) AS extended_exception_count
FROM data_policy_metrics.exception_event
WHERE event_type = 'APPROVED_EXTENSION'
  AND event_at >= :period_from
  AND event_at < :period_to;

-- Active count theo risk tier; cùng exception có 1 tier tại thời điểm đo.
SELECT
    e.risk_tier_ref,
    COUNT(DISTINCT e.exception_ref) AS active_exception_count
FROM data_policy_metrics.policy_exception AS e
JOIN data_policy_metrics.exception_effective_segment AS s
  ON s.exception_ref = e.exception_ref
WHERE s.approved_at <= :as_of
  AND s.effective_from <= :as_of
  AND :as_of < s.effective_until
  AND (s.revoked_at IS NULL OR :as_of < s.revoked_at)
  AND (s.closed_at IS NULL OR :as_of < s.closed_at)
GROUP BY e.risk_tier_ref
ORDER BY active_exception_count DESC, e.risk_tier_ref;
~~~

### Hạn chế cần ghi trong dashboard

Nếu risk tier của một exception thay đổi theo thời gian, cột **risk_tier_ref trong canonical table** chỉ cho biết hiện tại, không tái dựng được historical risk grouping chính xác. Production nên lưu **risk assessment version/effective intervals** và join với tier tại T. Tương tự, first-approved-from-segments chỉ hợp lệ khi lịch sử approval được nhập đầy đủ; thiếu event dữ liệu cũ sẽ làm số sai.

### Pending request không lấy từ bảng approved exceptions

Các requests chưa tạo exceptionRef hoặc chưa được approve phải lấy từ **request registry** với own status timeline. Không lấy tổng tất cả rows policy_exception trừ active để suy pending; còn **future-approved, expired, closed, revoked**.

## 35. SQL: exception-days, remediation overdue và denominator

Với **effective segments không overlap**, có thể tính tổng **thời lượng được phê duyệt thực sự** giao với period. Đoạn SQL bên dưới dùng **24 giờ cho một exception-day**; nếu governance muốn “số ngày lịch”, phải định nghĩa metric khác.

~~~sql
-- Tổng thời lượng nominally active trong kỳ, tính theo 24h.
WITH normalized AS (
    SELECT
        s.exception_ref,
        GREATEST(
            s.effective_from, s.approved_at,
            CAST(:period_from AS timestamptz)
        ) AS start_at,
        LEAST(
            s.effective_until,
            COALESCE(s.revoked_at, s.effective_until),
            COALESCE(s.closed_at, s.effective_until),
            CAST(:period_to AS timestamptz)
        ) AS end_at
    FROM data_policy_metrics.exception_effective_segment AS s
    WHERE s.effective_from < CAST(:period_to AS timestamptz)
      AND s.effective_until > CAST(:period_from AS timestamptz)
)
SELECT
    COALESCE(
        SUM(GREATEST(EXTRACT(EPOCH FROM (end_at - start_at)), 0)) / 86400.0,
        0
    ) AS exception_days
FROM normalized;

-- Distinct active exceptions có remediation task đã quá target.
WITH active AS (
    SELECT DISTINCT exception_ref
    FROM data_policy_metrics.exception_effective_segment
    WHERE approved_at <= :as_of
      AND effective_from <= :as_of
      AND :as_of < effective_until
      AND (revoked_at IS NULL OR :as_of < revoked_at)
      AND (closed_at IS NULL OR :as_of < closed_at)
)
SELECT COUNT(DISTINCT r.exception_ref) AS overdue_remediation_exceptions
FROM data_policy_metrics.exception_remediation AS r
JOIN active AS a ON a.exception_ref = r.exception_ref
WHERE r.target_at < :as_of
  AND r.completed_at IS NULL
  AND r.task_state NOT IN ('CANCELLED_WITH_APPROVAL', 'VERIFIED_CLOSED');

-- :eligible_observed_flows phải từ inventory đã kiểm.
-- Nếu mẫu số không hợp lệ, kết quả là NULL/N/A, không 0%.
SELECT CASE
    WHEN CAST(:eligible_observed_flows AS numeric) > 0
    THEN CAST(:active_distinct_exception_flows AS numeric)
         / CAST(:eligible_observed_flows AS numeric)
    ELSE NULL
END AS exception_flow_rate;
~~~

### Tại sao dùng GREATEST(start, approved_at)?

Một record **effectiveFrom=09:00** nhưng approval chỉ hoàn tất **10:00** không nên cộng một giờ chưa có authorization vào **approved exception-days**. Approval retroactive (nếu có reporting correction) phải được model riêng; không che deviation trước approval.

### Không tính lặp overlapping approvals

Nếu cùng exceptionRef có hai segments overlap do extension sai cách, SQL cộng duration sẽ **double-count**. Đảm bảo **no-overlap invariant** tại write path hoặc merge intervals trước khi cộng. DISTINCT exceptionRef **không sửa được** lỗi double-count duration.

### Denominator cần được định nghĩa riêng

Nếu active exceptions gắn nhiều flows, **active distinct exception flows** không bằng active exception count. Cần bridge **exceptionRef ↔ observed flowRef**, counted grain và verify denominator; query trên minh họa phép chia và zero-denominator handling.

## 36. SQL: điều kiện kiểm soát và scope violations

Một exception có thể **nominally active** nhưng control bắt buộc chưa verify hoặc runtime đã lệch scope. Dashboard phải hiện điều đó thay vì âm thầm loại record khỏi inventory.

~~~sql
-- Current view: active nominal count và control verification gap.
WITH active AS (
    SELECT DISTINCT exception_ref
    FROM data_policy_metrics.exception_effective_segment
    WHERE approved_at <= :as_of
      AND effective_from <= :as_of
      AND :as_of < effective_until
      AND (revoked_at IS NULL OR :as_of < revoked_at)
      AND (closed_at IS NULL OR :as_of < closed_at)
),
coverage AS (
    SELECT
        a.exception_ref,
        COUNT(c.control_ref) AS recorded_controls,
        COALESCE(
            BOOL_AND(c.assurance_state = 'VERIFIED_IN_SCOPE'),
            false
        ) AS all_recorded_controls_verified
    FROM active AS a
    LEFT JOIN data_policy_metrics.exception_compensating_control AS c
      ON c.exception_ref = a.exception_ref
    GROUP BY a.exception_ref
)
SELECT
    COUNT(*) AS nominal_active_count,
    COUNT(*) FILTER (
        WHERE recorded_controls > 0 AND all_recorded_controls_verified
    ) AS with_recorded_controls_verified,
    COUNT(*) FILTER (
        WHERE recorded_controls = 0 OR NOT all_recorded_controls_verified
    ) AS no_verified_control_coverage
FROM coverage;

-- Scope violations được verifier gắn trạng thái riêng, không tự thành exception.
SELECT
    policy_ref,
    observation_result,
    COUNT(DISTINCT deviation_ref) AS detected_deviation_events,
    COUNT(DISTINCT exception_ref) AS referenced_exceptions
FROM data_policy_metrics.observed_policy_deviation
WHERE observed_at >= :period_from
  AND observed_at < :period_to
  AND observation_result IN (
      'OUTSIDE_APPROVED_SCOPE',
      'USE_AFTER_EXPIRY',
      'NO_APPROVAL_FOUND',
      'COMPENSATING_CONTROL_FAILED'
  )
GROUP BY policy_ref, observation_result;

-- Many-to-many category: tổng các nhóm không nhất thiết bằng grand total.
SELECT
    c.category_ref,
    COUNT(DISTINCT c.exception_ref) AS exceptions_in_category
FROM data_policy_metrics.exception_scope_category AS c
GROUP BY c.category_ref
ORDER BY exceptions_in_category DESC, c.category_ref;
~~~

### Kiểm soát được ghi khác kiểm soát bắt buộc đầy đủ

Nếu một exception cần **hai controls** nhưng registry mới ghi một control VERIFIED, truy vấn coverage trên có thể vẫn gọi **all recorded controls verified**. Production phải so với **required-control set cho policy/scope/version**, dùng coverage flag và evidence freshness; không sử dụng query này để khẳng định compliance.

### Historical control effectiveness

Trạng thái hiện tại không đủ để tính “verified as of last month”. Cần **assurance event timeline hoặc effective-dated evidence**, vì test result có hiệu lực hôm nay không tự áp cho kỳ trước.

## 37. Pseudocode: đánh giá exception có được tính active và được dùng không

Metric builder tính **nominal active**, còn security gate xác minh **actor, purpose, fields, tenant, recipient, region và current controls**.

~~~text
function classifyExceptionAt(exceptionRef, atTime):
    exception = trustedExceptionRegistry.get(exceptionRef)
    if exception is null:
        return UNKNOWN("UNREGISTERED_EXCEPTION")
    timeline = trustedEventStore.history(exceptionRef, upTo = atTime)
    if timeline.hasMissingOrConflictingRequiredEvents:
        return INDETERMINATE("HISTORY_UNRELIABLE")
    decision = replayApprovedDecisionsAndRevocations(timeline)
    if decision.neverApproved:
        return REQUESTED_OR_REJECTED(decision.state)
    if decision.revokedOrClosedAt(atTime):
        return INACTIVE(decision.terminalReason)
    if atTime < decision.currentEffectiveFrom:
        return APPROVED_NOT_YET_EFFECTIVE
    if atTime >= decision.currentEffectiveUntil:
        return EXPIRED
    return NOMINALLY_ACTIVE(decision.scopeRef, decision.version)

function isActionAllowedUnderException(exceptionRef, observedAction):
    t = observedAction.observedAt
    state = classifyExceptionAt(exceptionRef, t)
    if state is not NOMINALLY_ACTIVE:
        return DENY_AND_RECORD_DEVIATION("INVALID_EXCEPTION_AT_ACTION_TIME")

    scope = trustedScopeRegistry.getExactVersion(state.scopeRef)
    actorAuth = trustedAuthorization.check(
        observedAction.actor, observedAction.tenant,
        observedAction.resource, observedAction.action
    )
    if not actorAuth.allowed:
        return DENY_AND_RECORD_DEVIATION("ACTOR_NOT_AUTHORIZED")
    if not approvedScopeCovers(
        scope, observedAction.purpose, observedAction.fields,
        observedAction.recipient, observedAction.region,
        observedAction.environment
    ):
        return DENY_AND_RECORD_DEVIATION("SCOPE_MISMATCH")

    controls = trustedControlAssurance.requiredAndCurrentFor(
        exceptionRef, scope, observedAction
    )
    if controls.missingOrFailed:
        return RESTRICT_AND_REVIEW("COMPENSATING_CONTROL_NOT_EFFECTIVE")
    return ALLOW_ONLY_THIS_APPROVED_ACTION_WITH_METADATA_AUDIT
~~~

### Không tự authorize bằng metric

Dashboard active count=3 chỉ là **quan sát governance**, không phải quyền truy cập. Bất kỳ external egress hoặc destructive action nào vẫn cần **server-side policy checks**. Không tin client gửi exceptionRef và tự bypass.

### UNKNOWN phải khác zero

Event stream bị mất, registry hỏng hoặc policy version mâu thuẫn phải ra **INDETERMINATE**, không giảm count xuống 0 để mở access. Có thể tiếp tục internal restricted operation khi policy cho phép, nhưng không fail-open external sharing.

## 38. Java: reference model tính active-at-time

Ví dụ Java 17 sau chỉ tính **nominal approved effective interval**; không thực hiện identity authorization, scope matching, legal/policy check hoặc compensating-control verification. Nó là một **pure function phục vụ unit test phép đếm**, không phải permission engine.

~~~java
package com.example.dataprotection.metrics;

import java.time.Instant;
import java.util.List;
import java.util.Objects;

record ApprovedSegment(
    String exceptionRef,
    int approvalVersion,
    Instant approvedAt,
    Instant effectiveFrom,
    Instant effectiveUntil,
    Instant revokedAt,
    Instant closedAt
) {
    ApprovedSegment {
        Objects.requireNonNull(exceptionRef);
        Objects.requireNonNull(approvedAt);
        Objects.requireNonNull(effectiveFrom);
        Objects.requireNonNull(effectiveUntil);
        if (!effectiveFrom.isBefore(effectiveUntil)) {
            throw new IllegalArgumentException("Invalid effective interval");
        }
        if (approvalVersion <= 0) {
            throw new IllegalArgumentException("Invalid approval version");
        }
    }

    boolean activeAt(Instant at) {
        Objects.requireNonNull(at);
        return !at.isBefore(approvedAt)
            && !at.isBefore(effectiveFrom)
            && at.isBefore(effectiveUntil)
            && (revokedAt == null || at.isBefore(revokedAt))
            && (closedAt == null || at.isBefore(closedAt));
    }
}

final class PolicyExceptionCounter {
    private PolicyExceptionCounter() {}

    static long activeDistinct(List<ApprovedSegment> segments, Instant at) {
        Objects.requireNonNull(segments);
        Objects.requireNonNull(at);
        return segments.stream()
            .filter(segment -> segment.activeAt(at))
            .map(ApprovedSegment::exceptionRef)
            .distinct()
            .count();
    }

    static long renewalEvents(List<String> extensionEventRefs) {
        Objects.requireNonNull(extensionEventRefs);
        return extensionEventRefs.stream().distinct().count();
    }
}
~~~

### Giới hạn của Java snippet

Record này **không enforce segment non-overlap**, không biết authority của approval và không nhận ra missing event versions. Hàm activeDistinct chống double-count trong snapshot nhưng không sửa **data-quality defects**; production cần trusted event history, segment validation, policy/approval authority và control evidence.

### Vì sao dùng Instant?

Instant so sánh thời điểm tuyệt đối để tránh lỗi timezone. Nếu báo theo **calendar month tại Hà Nội hoặc UTC**, reporting layer phải xác định ZoneId và chuyển đúng interval boundary, không trộn local midnight với UTC một cách vô thức.

## 39. JUnit 5: boundary, dedup, future approval và revoke

Những tests dưới đây chỉ chứng minh **logic đếm trong model mục 38**. Chúng không chạy trong workspace này và không khẳng định pipeline GRC/DB production đã passing.

~~~java
package com.example.dataprotection.metrics;

import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PolicyExceptionCounterTest {
    private static Instant t(String value) {
        return Instant.parse(value);
    }

    @Test
    void countsOnlyApprovedCurrentlyEffectiveSegments() {
        ApprovedSegment active = new ApprovedSegment(
            "ex-A", 1, t("2026-11-01T00:00:00Z"),
            t("2026-11-02T00:00:00Z"),
            t("2026-12-20T00:00:00Z"),
            null, null
        );
        ApprovedSegment future = new ApprovedSegment(
            "ex-B", 1, t("2026-11-01T00:00:00Z"),
            t("2026-12-05T00:00:00Z"),
            t("2026-12-20T00:00:00Z"),
            null, null
        );
        assertEquals(
            1,
            PolicyExceptionCounter.activeDistinct(
                List.of(active, future), t("2026-12-01T00:00:00Z")
            )
        );
    }

    @Test
    void effectiveEndIsExclusive() {
        ApprovedSegment segment = new ApprovedSegment(
            "ex-A", 1, t("2026-11-01T00:00:00Z"),
            t("2026-11-02T00:00:00Z"),
            t("2026-12-01T00:00:00Z"), null, null
        );
        assertEquals(
            0,
            PolicyExceptionCounter.activeDistinct(
                List.of(segment), t("2026-12-01T00:00:00Z")
            )
        );
    }

    @Test
    void revokedBeforeExpiryIsInactive() {
        ApprovedSegment segment = new ApprovedSegment(
            "ex-A", 1, t("2026-11-01T00:00:00Z"),
            t("2026-11-02T00:00:00Z"),
            t("2026-12-20T00:00:00Z"),
            t("2026-11-18T00:00:00Z"), null
        );
        assertEquals(
            0,
            PolicyExceptionCounter.activeDistinct(
                List.of(segment), t("2026-12-01T00:00:00Z")
            )
        );
    }

    @Test
    void duplicateImportedSegmentDoesNotInflateDistinctSnapshot() {
        ApprovedSegment one = new ApprovedSegment(
            "ex-A", 1, t("2026-11-01T00:00:00Z"),
            t("2026-11-01T00:00:00Z"),
            t("2026-12-20T00:00:00Z"), null, null
        );
        ApprovedSegment duplicateArtifact = new ApprovedSegment(
            "ex-A", 2, t("2026-11-15T00:00:00Z"),
            t("2026-11-15T00:00:00Z"),
            t("2026-12-20T00:00:00Z"), null, null
        );
        // Dữ liệu overlap phải được data quality gate phát hiện riêng.
        assertEquals(
            1,
            PolicyExceptionCounter.activeDistinct(
                List.of(one, duplicateArtifact), t("2026-12-01T00:00:00Z")
            )
        );
    }

    @Test
    void sameRenewalEventIdIsCountedOnce() {
        assertEquals(
            2,
            PolicyExceptionCounter.renewalEvents(
                List.of("event-A", "event-A", "event-B")
            )
        );
    }
}
~~~

### Cần thêm tests cho dữ liệu thực và metrics contract

Đề nghị test **approvedAt sau effectiveFrom, revokedAt đúng boundary, closedAt, invalid interval, missing/duplicate event versions, late correction, category many-to-many, policyVersion migrations, zero denominator, effective-time snapshots, active control failure và cache/data freshness**. Có thể dùng property-based generator cho intervals và scopes nhưng phải có **known truth table** độc lập.

## 40. Dashboard: trình bày count mà không đánh lạc hướng

Một dashboard hữu ích chia theo **tình trạng hiệu lực, risk concentration, aging/expiry, quality/coverage và remediation**. Không trộn requests pending với active exceptions trong một KPI.

| Khối | Chỉ số | Lưu ý |
| --- | --- | --- |
| **Snapshot** | Active approved; active with verified controls; high-risk active | Effective time, as-of, coverage. |
| **Flow trong kỳ** | New approved, extension events, closed, revoked, rejected | Không cộng stock và flow. |
| **Aging/exposure** | Exception-days, median/percentile age, repeated renewals | Phân biệt age và delay sau target. |
| **Overdue** | Expired still observed in use, remediation overdue, missing review | Alerts theo approved policy. |
| **Scope/risk** | By control, category, service, vendor, owner, environment | Many-to-many groups không cộng ra grand total. |
| **Evidence** | Controls verified, attested-only, stale, missing | Paper approval khác controls effective. |
| **Inventory coverage** | Known/discovered flows, unknown sinks, source lag | Count thấp + coverage thấp không chứng minh tốt. |
| **Closure quality** | Baseline restored, privilege revoked, copy disposition pending | Closed record khác complete data deletion. |

### Controlled drill-down

Người xem tổng hợp có thể thấy **3 active high-risk exceptions**; người có quyền mới xem **policy control, service, exact scope, vendor, owner, evidence refs**. Không đưa personal data hoặc confidential vendor assurance reports vào dashboard toàn tổ chức.

### Ngữ cảnh bắt buộc ở mỗi biểu đồ

Ghi **metric contract version, as-of time/timezone, data freshness/watermark, scope/denominator, unknown paths, source limitations**. Nếu các nhóm có overlapping categories, nêu rõ **category totals không cộng trực tiếp ra grand total**.

## 41. Thresholds, alerts và cảnh báo có khả năng hành động

Không có một con số **“tối đa 5 exceptions”** phù hợp cho mọi tổ chức. Ngưỡng cần dựa trên **data sensitivity, risk appetite được phê duyệt, coverage, operational capacity, process criticality và baseline của service**.

### Ví dụ các loại alert

| Trigger | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| **Exception expires soon** | Owner cần review/remediate trước mốc hiệu lực | Kiểm current approval, controls và expiry enforcement. |
| **Expired exception still used** | Runtime action dựa trên waiver hết hạn | Restrict egress, investigate deviation và owner action. |
| **Critical control condition failed** | Compensation không còn hiệu lực | Reassess exception validity, gate sensitive actions. |
| **New high-risk exception approved** | Exposure mới trong scope nhạy cảm | Confirm correct authority/fields/recipient và telemetry. |
| **Repeated extensions** | Structural policy debt, remediation chưa xong | Escalate root-cause redesign/alternative. |
| **Age/exception-days rising** | Temporary deviations trở thành trạng thái lâu dài | Review aging, scope creep và milestones. |
| **No owner / review overdue** | Không có trách nhiệm cập nhật | Assign reviewer hoặc restrict theo governance policy. |
| **Policy or data-flow version drift** | Existing approval có thể không hợp lệ | Revalidate exact service/feature/fieldset/scope. |
| **Unregistered egress discovered** | Shadow data flow có thể ngoài baseline | Contain theo risk và lập finding, không tự auto-exception. |
| **Metric source stale** | Dashboard có nguy cơ báo thiếu exceptions | Mark stale, alert data owner, không coi 0 là tốt. |
| **Vendor copy unknown after closure** | Nghĩa vụ disposition chưa có evidence | Follow up per-copy owners, không report complete deletion. |

### Chống alert fatigue

Cảnh báo nên gắn **exceptionRef, conditionRef, owner, risk tier, scope, reasonCode và remediation action**; suppress duplicate notifications có **dedup key** chứ không tắt toàn bộ detector. Một exception có 20 failed telemetry events trong 5 phút có thể tạo **một incident thread + event count**, không nhất thiết 20 exception records.

### SLO và ngưỡng minh họa

Có thể đặt **review lead time, max allowed age, overdue escalation window hoặc unknown-copy budget** theo từng tier. Không trình bày các số ngày/giờ này là luật chung; chúng là **operating objectives do tổ chức phê duyệt**. Metric đếm và alert logic phải tham chiếu **thresholdPolicyVersion** để auditable.

## 42. Quy trình vận hành: ai xem count, bao lâu và làm gì?

Một metric chỉ có giá trị khi **biến thành quyết định và remediation có owner**, chứ không chỉ được đưa vào slide báo cáo.

### Chu trình vận hành minh họa

1. **Discover:** đồng bộ exception registry, policy/control catalog, observed flows và runtime findings.
2. **Validate:** kiểm idempotency, state transitions, effective windows, missing fields và coverage.
3. **Measure:** tính stock/flow/aging/risk/copy dispositions theo contract version.
4. **Review:** owner và independent reviewer (khi cần) xem high-risk/expiring/overdue cases.
5. **Treat:** loại field không cần, thu scopes, thêm masking, sửa event/retention/deletion và vendor integration.
6. **Verify:** test runtime effective action/recipient và copy lifecycle, không chỉ tự báo fixed.
7. **Close/revoke:** cập nhật event history và evidence; không xóa các dữ liệu audit cần lưu theo policy.
8. **Improve baseline:** tìm root causes lặp lại và chỉnh platform defaults hay documentation để giảm nhu cầu exceptions.

### Trách nhiệm khi count tăng

Count tăng không luôn xấu: có thể do **discovery tốt hơn** làm lộ những deviations trước đây không được ghi nhận. Cần hỏi **numerator tăng vì risk thật, policy đổi, inventory tốt hơn, hay process bớt shadow?**. Nếu count giảm, kiểm có phải **nới policy, bỏ logging hoặc chưa nhận data** trước khi khen cải tiến.

### Periodic và event-driven reviews

Kỳ rà soát (hàng tuần, hàng tháng hoặc theo risk tier) do vận hành chọn. Ngoài đó phải có **event-driven review** khi **new sensitive field, new vendor/subprocessor, policy change, incident, expiry, overdue milestone hoặc failed control**. Không chờ dashboard cuối kỳ khi runtime đang dùng waiver sai scope.

### Báo cáo cho cấp quản lý

Hiển thị **trend, top root causes, high-risk exception concentration, extension/aging, evidence coverage, unknown assets, remediation owners và actions đã kiểm chứng**. Không chỉ cung cấp danh sách người xin ngoại lệ; tránh tạo incentive giấu requests để số thấp.

## 43. Ma trận kiểm thử end-to-end cho Policy exception count

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Exception approved and currently effective | Active count +1 theo unique exceptionRef. |
| Request ở trạng thái DRAFT | Không tính vào active/approved. |
| Request REQUESTED/PENDING | Pending request count +1, active không đổi. |
| Request REJECTED | Rejected flow metric, không approved. |
| Approved today, effective next week | Future-approved, không active tại T. |
| Effective start đúng bằng T | Active nếu đã approved và chưa revoke/close. |
| Effective end đúng bằng T | Không active theo half-open interval. |
| Revoked trước effective end | Không active sau revokedAt. |
| Closed sau remediation | Không active sau closedAt. |
| Close event nhưng task/copy chưa verified | Governance status có thể closed sai; data quality/finding. |
| One exception has three categories | Grand total vẫn 1, group counts có thể overlap. |
| One exception with five remediation tasks | Active count vẫn 1; task count riêng. |
| Duplicate imported ticket IDs across systems | Canonical ID dedup, không double-count. |
| Identical title but different tenant/recipient | Không auto-merge decisions. |
| Renewal approved for same canonical scope | Renewal event tăng, active snapshot vẫn 1. |
| Two overlapping effective segments | Data quality gate FAIL; exception-days không double-count. |
| Late revoke event arrives after dashboard published | Historical restatement/versioned snapshots. |
| Same eventId delivered twice | Idempotent event ingestion. |
| Old approval event arrives after revoke | Không làm current exception active lại. |
| Approval event thiếu authorized approver | Not verified, không effective-approved. |
| Approval has purpose mismatched with runtime | Unauthorized deviation count, không covered. |
| Exception for CONTACT_RELAY used for raw export | Scope violation/contain, không approved count mới. |
| Exception for SaaS core used by AI subprocessor | New recipient needs review, existing scope không mở rộng. |
| Service account retains privilege after expiry | Expired-with-use/access finding. |
| Compensating control name exists but test missing | Not verified control coverage, không PASS. |
| Compensating control test fails during effective period | Condition-failure, restrict actions, follow-up. |
| Valid legal hold with no policy deviation | Not automatically counted as exception. |
| Extended retention beyond approved purpose | Exception only if authorized, else violation. |
| Backup exists under approved retention | Không tự ghi exception. |
| Restore from backup reactivates deleted data | Lifecycle failure, không chỉ count exception. |
| QA has production-derived data outside approved scope | Finding/deviation, không đổi nhãn dữ liệu. |
| APM captures raw PII unexpectedly | Violation; no retrospective auto-approval. |
| Vendor attestation only | Evidence state ATTESTED, not direct verified. |
| Source classification raised after approval | Trigger scope/risk re-evaluation. |
| Policy control version changed | Stale approval requires review; historical series preserved. |
| Unknown data-flow inventory | Coverage gap, zero count không có nghĩa safe. |
| Denominator of eligible flows = 0 | Rate N/A, không 0%. |
| Incorrect denominator counts only registered exceptions | Quality FAIL, compute from trusted flows. |
| Metrics field contains real customer email | Data minimization/control failure. |
| Group-by category totals exceed overall | Expected non-additivity explained in dashboard. |
| New source system imported without IDs | Quarantine/dedup review, không inflate headline. |
| Expiry timezone converted incorrectly | Effective-at boundary tests detect error. |
| Month boundary crosses timezone offset | Reporting uses explicit ZoneId/period rules. |
| Exception granted after effectiveFrom | Approved exposure starts no earlier than approval. |
| Exception with conditions failed but nominally approved | Show nominal active and condition failure separately. |
| Exception risk tier changed last week | Historical grouping uses effective risk version. |
| Data pipeline sync delayed | Dashboard STALE_DATA flag and source watermark. |
| Exception remediated via field projection | Closure requires observed payload/rights evidence. |
| Closure leaves vendor copies unmanaged | Copy disposition backlog remains; no all-data-gone claim. |
| Incident discovered from unapproved export | Count incident/violation separately from approved exceptions. |
| Business leader wants all exceptions removed from metric | Cannot hide history; record valid closure or correction. |
| New privacy purpose requires different legal review | Risk approval alone does not authorize new processing. |
| Metric definition changes between quarters | Version/annotation/restatement before comparison. |

### Bốn tầng kiểm thử

**Data contract tests** kiểm schema/IDs/intervals; **calculation tests** kiểm truth table active/count/rates; **runtime policy tests** kiểm actual egress và compensating controls; **operational tests** kiểm late events, coverage/freshness, dashboards, approvals và alerts. Một SQL unit test PASS không chứng minh nguồn GRC đã nhập đầy đủ.

### Data synthetic cho test matrix

Tạo **exceptionRefs, tenantRefs, fake services, policyRefs và timestamps** không có PII thật. Positive/negative tests cần cả **unauthorized action, false approval claim, duplicate/late events, invalid effective window và unknown vendor path**.

## 44. Runbook khi chỉ số bất thường hoặc một ngoại lệ bị dùng sai

Khi thấy **count giảm đột ngột, active exception dùng ngoài scope, expiry bypass hoặc high-risk controls không đạt**, cần điều tra cả **data quality** lẫn **runtime exposure**.

### Quy trình 10 bước

1. **Triage metric anomaly:** xác định metric contract version, as-of, source watermark, observed spike/drop, cohort/policy/owner.
2. **Check data pipeline:** ingestion lag, missing source events, duplicate aliases, failed joins, dropped owner IDs, policy version drift.
3. **Reconstruct event history:** approval/renewal/revoke/close, effective times, event versions, corrections và authority.
4. **Verify scope:** exact fields, tenant, purpose, action, recipient, environment, vendor/subprocessor, region và applicable policy.
5. **Inspect runtime:** OAuth grants, API payload, export/download, logs, AI tool calls, copy/backup lifecycle. Dùng synthetic probes khi có thể.
6. **Contain actual misuse:** disable affected egress/feature/privilege hoặc restricted fallback theo approved incident controls.
7. **Classify finding:** data-quality issue, ineffective control, unauthorized deviation, incident candidate hay legitimate new exception request.
8. **Correct measurement:** backfill/restate lịch sử với revision log; không âm thầm thay số kỳ trước.
9. **Remediate root cause:** remove excess fields, update policy enforcement, shorten scopes, revoke expired grants, resolve vendor copies.
10. **Verify and close:** source-to-sink tests/evidence, owners, current policy scope, follow-up alert/threshold review và outstanding limitations.

### Không sửa count bằng cách đổi tên finding thành exception

Nếu hành vi đã xảy ra **không có approval đúng thời điểm**, đó vẫn là **unauthorized deviation** trong historical record. Việc sau đó phê duyệt một workflow tương lai không đổi quá khứ; reporting phải giữ cả **historical incident/finding** và **new approved exception** nếu có.

### Kết luận kỹ thuật có giới hạn

Ghi **metric corrected/reconciled**, **approved scope restored**, **runtime egress verified**, **vendor provider-attested**, **copy disposition pending** như các kết quả riêng. Không khẳng định security/compliance hoàn chỉnh vì dashboard count trở lại dưới một ngưỡng tự đặt.

## 45. Bài tập tình huống: dashboard Policy exception count của nền tảng thương mại điện tử

Một doanh nghiệp vận hành hệ thống **Spring Boot + PostgreSQL + Kafka/CDC + Redis + warehouse + SaaS hỗ trợ khách hàng**. Team Data Protection thống nhất chính sách mặc định **field-level classification, approved purposes, narrow data sharing, masking, scoped IAM, retention/deletion theo record class và không dùng production PII trong untrusted QA**. Do một số hạn chế kỹ thuật tạm thời, các team xin exceptions qua risk governance.

### Bối cảnh và các nguồn dữ liệu

~~~text
Current audit setup:
  exception request system = internal ticketing
  approved exception registry = GRC service
  data flow inventory = field-level catalog + API/CDC discovery
  runtime observations = API gateway, IAM, DLP, vendor events
  vendor evidence = assurance reports and attestation
  metric asOf = 2026-12-01T12:00:00Z
  analysis period = [2026-11-01T00:00Z, 2026-12-01T00:00Z)

Observed eligible data flows:
  40 flows with stable discovered identities in coverage contract
  3 additional suspected sinks with incomplete discovery

Exception reporting:
  currently joins request tickets, data categories and remediation tasks
  dashboard shows COUNT(*) = 23 "exceptions"
  no event time reconstruction or compensating-control assurance filter
~~~

### Canonical records và timeline

Các ngày trong bảng tính theo **UTC 00:00** trừ khi nêu riêng; D1 nghĩa là ngày 01/12/2026 và snapshot đo lúc **12:00 UTC ngày D1**.

| Ref | First approved | Effective interval / event | State tại D1 12:00 | Scope/risk |
| --- | --- | --- | --- | --- |
| **EX-A** | 01/11 | [02/11, 10/12) | ACTIVE, controls verified | CONTACT relay, MODERATE |
| **EX-B** | 05/11 | [05/11, 30/11) | EXPIRED | Temporary raw log capture, MODERATE |
| **EX-C** | Chưa approve | REQUESTED từ 20/11 | PENDING | Future identity export request |
| **EX-D** | 06/11 | [05/12, 20/12) | APPROVED_FUTURE | QA migration, LOW |
| **EX-E** | 01/10 | [01/10, 15/12); REVOKED 25/11 | REVOKED | IAM temporary admin, HIGH |
| **EX-F** | 07/11 | [08/11, 08/12); control FAIL 27/11 | NOMINALLY_ACTIVE, CONDITION_FAILED | CONTACT raw view, HIGH |
| **EX-G** | 03/10 | [03/10, 01/01/2027); CLOSED 29/11 | CLOSED | Backup migration, MODERATE |
| **EX-H** | 15/11 | [16/11, 02/12); approved extension 29/11 for [02/12, 09/12) | ACTIVE; one renewal event | CONTACT + LOCATION, MODERATE |
| **EX-I** | 20/11 | [20/11, 28/11); raw export observed 30/11 | EXPIRED + USE_AFTER_EXPIRY | Third-party export, HIGH |
| **EX-J** | 15/10 | [15/10, 01/12) | EXPIRED | Monitoring exception, LOW |
| **EX-K** | 25/11 | [28/11, 18/12) | ACTIVE, controls verified | IDENTITY limited review, CRITICAL |

### Các dữ kiện bổ sung

1. EX-A có **hai remediation tasks và ba evidence records**; EX-H có **hai data categories và hai active flow mappings**. COUNT(*) sau JOIN tạo nhiều rows.
2. EX-F đang được GRC hiển thị ACTIVE, nhưng masking runtime test đã FAIL từ 27/11. IAM vẫn có thể đọc raw contacts.
3. EX-I vẫn được dùng để gửi raw customer export ngày 30/11 dù effectiveUntil 28/11.
4. EX-H đã được gia hạn, nhưng **extension segment bắt đầu 02/12**, không overlap segment đầu.
5. EX-K có evidence verified trong một use case cụ thể; label nguồn IDENTITY vẫn RESTRICTED.
6. Ba suspected sinks chưa có authoritative flowRef; một sink có thể là AI subprocessor mới.
7. Vendor assurance report là **PROVIDER_ATTESTED** cho backup disposal, không có direct physical erasure proof.
8. Team A đề xuất “đóng” EX-B bằng cách xóa ticket, trong khi raw logs vẫn ở vendor.
9. Security team muốn báo **active exceptions = 23**, bằng COUNT(*) từ bảng JOIN; business owner muốn giảm KPI bằng cách đổi EX-F sang CLOSED mà chưa sửa access.
10. Một request EX-C chưa được phê duyệt nhưng developer đã bật feature thử nghiệm sử dụng real production records.

### Yêu cầu bài tập

1. Xác định **canonical counting unit** và lý do COUNT(*)=23 không dùng làm active count.
2. Tính **active nominal approved count** tại 01/12 12:00 UTC.
3. Tính **active with verified effective conditions**, **condition-failed** và **active HIGH/CRITICAL**.
4. Tính **first-approved exceptions trong tháng 11**, **approved renewal events** và **pending requests**.
5. Tính **expired-status count**, **revoked count** và **closed count** tại snapshot.
6. Tính **exceptions có observed use-after-expiry** và phân biệt với expired count.
7. Tính **exception-days trong kỳ tháng 11**, với đơn vị 24 giờ, từ intervals/closure/revoke đã cho; không cộng thời gian trước first approval.
8. Tính **exception-flow rate** nếu 4 active exceptions trải trên tổng **5 distinct observed flows** trong 40 eligible flows.
9. Nêu vì sao **3 suspected sinks** ảnh hưởng confidence của tỷ lệ nhưng không tự thêm vào denominator.
10. Giải thích vì sao **CONTACT + LOCATION** theo nhóm có thể tổng lớn hơn total exceptions.
11. Đề xuất **metric contract/YAML và SQL** cho first approval, active, extension, exception-days, overdue và event-time reconstruction.
12. Phân loại **EX-C feature used before approval, EX-F control failure, EX-I after-expiry use** là violation/finding/incident candidate nào.
13. Thiết kế **runtime containment** cho EX-F và EX-I mà không cần lộ raw customer data.
14. Giải thích **EX-B raw logs còn ở vendor** ảnh hưởng closure và per-copy disposition thế nào.
15. Xác định **review authority** cho EX-K và tại sao một approval không hạ nhãn IDENTITY.
16. Đề xuất dashboard chứa **risk count, aging, owner, evidence freshness, unknown flows**, và hợp lý hóa mục tiêu giảm count.
17. Viết bộ **synthetic test fixtures** cho effective interval boundaries, revocation, overlapping segments, missing approval và late events.
18. Nêu các **limits of assurance** trước khi báo cáo cho quản lý.

## 46. Hướng giải tham khảo và tính toán chi tiết

### Bước 1 – Chốt counting grain

Đếm **DISTINCT canonical exceptionRef** cho active count; JOIN sang tasks/categories/evidence chỉ là enrichment. Dùng **approval event IDs** cho extension count, **requestRef** cho pending requests và **deviationRef** cho unauthorized runtime observations. Một EX-H liên quan hai category nhưng chỉ là **một exception ở tổng**.

### Bước 2 – Snapshot tại 01/12 12:00 UTC

| Nhóm | Thành viên | Kết quả |
| --- | --- | --- |
| **Nominally active** | EX-A, EX-F, EX-H, EX-K | **4** |
| **Active with verified controls** | EX-A, EX-H, EX-K | **3** |
| **Nominal active nhưng failed condition** | EX-F | **1** |
| **Active HIGH/CRITICAL** | EX-F (HIGH), EX-K (CRITICAL) | **2** |
| **Expired** | EX-B, EX-I, EX-J | **3** |
| **Revoked** | EX-E | **1** |
| **Closed** | EX-G | **1** |
| **Approved future** | EX-D | **1** |
| **Pending request** | EX-C | **1** |
| **Observed use after expiry** | EX-I | **1 exception**, observation riêng |

Không tính EX-D vào active dù đã approved, vì effective start chưa tới. EX-H vẫn active vào 01/12 theo segment đầu, còn extension chỉ có hiệu lực từ 02/12. EX-F vẫn xuất hiện trong **nominal active count** nhưng không thuộc **active with verified effective conditions**, đồng thời cần policy enforcement restrict.

### Bước 3 – Approval flow tháng 11

**First approvals** trong kỳ tháng 11 là **EX-A, EX-B, EX-D, EX-F, EX-H, EX-I, EX-K → 7 unique exceptions**. EX-E, EX-G, EX-J được approve lần đầu từ tháng 10. EX-C là request chưa approve. **EX-H có một approved extension event trong tháng 11 → renewal events = 1**, không cộng thành exception thứ 8.

### Bước 4 – Exception-days tháng 11

Với interval [01/11 00:00, 01/12 00:00) và mỗi ngày=24h:

| Ref | Nominal approved active overlap trong tháng 11 | Số exception-days |
| --- | --- | ---: |
| EX-A | 02/11 → 01/12 | 29 |
| EX-B | 05/11 → 30/11 | 25 |
| EX-C | Chưa approve | 0 |
| EX-D | Chưa effective | 0 |
| EX-E | 01/11 → revoke 25/11 | 24 |
| EX-F | 08/11 → 01/12 (nominal approval; condition FAIL riêng) | 23 |
| EX-G | 01/11 → close 29/11 | 28 |
| EX-H | 16/11 → 01/12 | 15 |
| EX-I | 20/11 → 28/11 | 8 |
| EX-J | 01/11 → 01/12 | 30 |
| EX-K | 28/11 → 01/12 | 3 |
| **Tổng** | **Non-overlapping nominal intervals** | **185** |

**Kiểm tra phép cộng:** 29 + 25 + 24 + 23 + 28 + 15 + 8 + 30 + 3 = **185 exception-days**. Trong hệ thống thật, nên đối chiếu phép tính bằng SQL và independent oracle để phát hiện sai lệch ở interval boundaries, không chỉ tin vào bảng tính thủ công.

EX-F vẫn được tính **23 nominal exception-days**, song các ngày sau control FAIL phải xuất hiện trong **condition-failed exposure**. EX-I thực hiện raw export sau expiry là **unauthorized use**, không cộng giờ trái phép vào **approved exception-days**.

### Bước 5 – Normalize theo observed flows

Giả sử 4 active exceptions ảnh hưởng **5 distinct observed flows** trong 40 eligible observed flows:

\[
\mathrm{ExceptionFlowRate}=\frac{5}{40}=0.125=12.5\%
\]

Đây là **tỷ lệ flows nằm trong approved exception scopes**, không phải tỷ lệ incidents hay data breach. **3 suspected sinks** là **unknown inventory coverage**; cần điều tra trước khi khẳng định phần trăm toàn hệ thống. Nếu thêm flows, mẫu số và việc đối chiếu approved scope phải được cập nhật có version.

### Bước 6 – Action với EX-C, EX-F, EX-I

- **EX-C:** yêu cầu chưa được approve nhưng real production records đã xử lý: **unauthorized deviation/possible incident**. Contain feature, inventory recipients/copies, xác minh affected data và không retrospective-approve.
- **EX-F:** approval còn thời gian nhưng **mandatory masking control failed**. Restrict raw contact access/egress, phối hợp security/owner và retest source-to-sink; ghi **condition-failure** riêng, không hide record khỏi active count.
- **EX-I:** use-after-expiry trong raw export. Revoke feature/credentials, investigate exposure/copies, ghi **expired-with-use violation** và follow up recipient; không tự tăng approved exception count.

### Bước 7 – Closure evidence cho EX-B và EX-K

EX-B hết hạn không đồng nghĩa **vendor đã xóa raw logs**. Cần map stores/copies, retention/valid holds, provider evidence, no-serving/test/attestation limitations; **không xóa ticket để giấu lịch sử**. EX-K là exception liên quan dữ liệu IDENTITY với scope hẹp: phải có **data owner, privacy/security/risk authority** phù hợp và controls verified; source classification vẫn giữ RESTRICTED.

### Bước 8 – Dashboard và kết luận

Hiển thị **active=4, condition-verified=3, high/critical-active=2, expired=3, after-expiry-use=1, pending requests=1, first-approved-in-Nov=7, renewal-events=1, exception-days=185, observed-flow rate=12.5%**, kèm **3 suspected unknown sinks** và vendor evidence limits. Dashboard phải ghi **as-of, time zone, contract version, data freshness và source coverage**.

**Không coi count giảm là thành công** nếu giảm do xóa record GRC, đổi policy không được phê duyệt, thiếu ingest hoặc chuyển một active exception thành CLOSED trong khi quyền runtime vẫn mở. Chỉ closure có **effective control remediated + verification + disposition/copy review** mới hỗ trợ kết luận cải thiện rủi ro.

## 47. Anti-pattern và sai lầm phổ biến khi đo Policy exception count

| Anti-pattern | Vì sao gây sai hoặc che rủi ro | Cách cải thiện |
| --- | --- | --- |
| Đếm mọi Jira ticket là exception | Request/review/rejected có thể chưa được approve | Canonical exception identity và state filter. |
| Đếm COUNT(*) sau JOIN nhiều bảng | Nhiều categories/tasks nhân số dòng | DISTINCT đúng grain và bridge tables. |
| Một approval chứa nhiều controls thành nhiều exceptions | Lẫn số control với quyết định scope | Count unique exceptionRef, đo controls riêng. |
| Một exception nhiều tenants được xem là ít rủi ro vì count=1 | Scope rộng ảnh hưởng lớn | Breadth/population/recipient metrics. |
| Gộp tất cả dưới “waiver” | Incident/violation/hold khác approved exception | Tách taxonomy, giữ liên kết. |
| Duyệt ngoại lệ sau sự cố rồi sửa lịch sử | Hợp thức hóa hành vi trái policy hồi tố | Effective-time events, deviation history. |
| Request pending được tính active | Chưa có authorization | Pending request metric riêng. |
| Approved future được tính active | Approval chưa effective | Time window predicate. |
| Expired vẫn tính active vì UI ghi APPROVED | Không xét effectiveUntil | [start,end) và revoke/close timestamps. |
| Revoke bị bỏ qua do event đến trễ | Historical/current snapshot sai | Event-time ordering và reconciliation. |
| Renewal tạo thêm một active exception | Lẫn approval event với canonical record | Extension event count riêng. |
| Sửa expiry trong row mà không lưu approval version | Mất audit trail/khó xác minh | Versioned decision và immutable event. |
| Chồng lấn intervals rồi cộng exception-days | Duration bị double-count | No-overlap hoặc union intervals. |
| Đếm calendar days như 24-hour durations | Timezone/DST làm sai | Định nghĩa duration vs calendar-day riêng. |
| Dùng metric currentState cho lịch sử | Không thấy lúc đã active trước revoke | Historical event replay. |
| Lấy date ingestion thay event effective time | Late events dịch sai kỳ | EventAt/effectiveAt/recordedAt riêng. |
| Không ghi timezone ở reporting period | Day/month boundaries sai | UTC storage + explicit ZoneId. |
| 0 records = 0 risk | Nguồn metrics có thể thiếu | Coverage, freshness, unknown flows. |
| Denominator từ số tickets | Sai đối tượng population | Eligible observed flows/control inventory. |
| Mẫu số 0 trả 0% | Hiểu lầm không có exception | N/A và insufficient coverage. |
| Đếm exceptions theo số records affected | Nhân số theo volume | Count và exposure/volume metrics riêng. |
| Sum category subgroup = grand total | Một exception có nhiều categories | Non-additivity annotation. |
| Count thấp vì scope approval quá rộng | Rủi ro lớn bị che | Scope validation, risk tiers, breadth. |
| Trộn HIGH với LOW rồi target giảm 10% | Một HIGH có thể impact lớn | Risk distribution/conditions/aging. |
| Risk score được xem như khách quan tuyệt đối | Weights/model có thể tùy ý | Versioned approved risk model và raw counts. |
| Count tăng là kết luận governance tệ đi | Discovery tốt hơn có thể tìm thêm cases | Context source coverage và new flows. |
| Count giảm do nới policy được gọi remediation | Không sửa controls thực tế | Closure reason và policy version diff. |
| Nhãn CONFIDENTIAL bị hạ vì exception approved | Waiver không đổi content classification | Preserve source labels và output review. |
| Waiver IAM được coi là actor authorization | Vẫn có tenant/action restrictions | Runtime IAM/action/tenant tests. |
| Exception READ được áp cho EXPORT | Actions có rủi ro khác | Exact action/field/recipient matching. |
| Approved internal use tự áp cho vendor AI | Recipient/subprocessor mới | New scope/feature review. |
| Vendor có ISO/SOC nên compensation PASS | Report có scope/period/exceptions | Claim-to-evidence mapping. |
| Config hiện “masking enabled” = verified | Serializer/logs có thể bypass | Synthetic payload egress tests. |
| Expiry date ghi trong ticket là control hiệu lực | Runtime feature/credential có thể còn bật | Automatic restriction + verification. |
| Closed exception nhưng OAuth read-all còn | Access vẫn vượt baseline | Closure gate kiểm effective privileges. |
| Closed exception là data copies đã xóa hết | Vendor/backup/exports còn lưu | Per-copy disposition evidence. |
| Legal hold mặc định là exception | Hold có thể thuộc chính sách bình thường | Track valid holds riêng. |
| Retention lâu = luôn exception | Có thể là record-class requirement | Policy-specific classification. |
| Dùng production PII trong dashboard | Metric tự tạo data-leak mới | Opaque IDs, aggregated dimensions. |
| Export SOC report công khai để giải thích KPI | Lộ security posture/vendor confidential | Restricted evidence store/ref. |
| Bỏ qua small-group disclosure | Một cohort có một subject/incident | Access/suppression và privacy review. |
| Tắt alert do false positives | Có thể bỏ sót real data disclosure | Scoped suppression + detector tuning. |
| Dùng exceptionRef do client gửi để bypass | Client tự claim permission | Server-side trusted policy/actor checks. |
| Không xử lý policy version change | Approval không còn đúng baseline | Trigger reassessment và historical preservation. |
| Dùng SQL COUNT mà không test truth table | Query chạy thành công vẫn có logic sai | Synthetic fixtures + independent oracle. |
| Một provider letter được gọi verified physical purge | Attestation khác observation | Assurance states/limitations. |
| Gia hạn vô hạn để giữ KPI active ổn định | Technical debt kéo dài | Escalate repeated renewals/root cause. |
| Chỉ báo số lượng mà không có owner/action | Không ai giảm rủi ro | Review cadence, remediation và closure proof. |

## 48. Checklist tự đánh giá và kết quả học tập

### Định nghĩa và phạm vi metric

- Tôi phân biệt **exception request, approval, active exception, waiver, violation, incident, finding, risk acceptance và valid hold**?
- Tôi xác định **canonical exceptionRef** thay vì đếm ticket rows?
- Tôi phân biệt **exception count** với **data-flow count, approval event count, exception-days và affected record volume**?
- Tôi biết **stock snapshot tại T** khác **new approvals/revocations trong kỳ P**?
- Tôi định nghĩa **effective interval [start,end)** và sử dụng time zone nhất quán?
- Tôi không tính **approved future, pending hoặc expired** vào active count?
- Tôi giữ **approvalVersion, eventAt, recordedAt, effectiveAt**, không rewrite history?
- Tôi có **current policy/control version** và lịch sử approval đối chiếu?
- Tôi kiểm nhiều approvals/segments cùng exception không làm double-count?
- Tôi có validation **no-overlap intervals** khi tính exception-days?
- Tôi biết group-by many-to-many categories/recipients **không cộng trực tiếp ra grand total**?
- Tôi có **test truth table** với boundary thời gian, revokedAt, closedAt, renewal và event đến trễ?

### Governance, risk và evidence

- Mỗi exception có **policy/control, scope, data owner, risk owner, approver authority, business reason**?
- Scope có **service, environment, tenant, data category/fieldset, purpose, action, recipient/vendor, region**?
- Tôi kiểm **approved scope không tự cấp IAM quyền vượt actor/tenant**?
- Tôi không dùng exception để **hợp thức hóa hành vi trái baseline ở quá khứ**?
- Tôi phân biệt **nominal approved active** và **active with verified effective conditions**?
- Tôi có bằng chứng **compensating controls đang hoạt động**, không chỉ mô tả tên controls?
- Tôi biết **self-attestation, independent assurance và scoped runtime tests** hỗ trợ claim khác nhau?
- Tôi có **risk tier, impact/breadth/exposure time** song song với raw count?
- Tôi không coi **0 exception** là compliance nếu inventory coverage thấp?
- Tôi ghi **unknown flows, data freshness/watermark và denominator**?
- Tôi không tự đặt một ngưỡng exception tối đa rồi gọi là nghĩa vụ pháp lý?
- Gia hạn có **decision version mới, review reason, updated risk/control proof**?
- Tôi kiểm **expiry/revoke thực sự chặn feature/permission** chứ không chỉ đổi status?
- Tôi có remediation plan, target milestones, owner và closure evidence?
- Tôi biết **policy baseline nới lỏng** có thể làm count giảm mà risk không giảm?
- Tôi có separation of duties phù hợp giữa requester, approver, implementer và verifier?

### Nội dung bảo vệ dữ liệu

- Tôi kiểm các ngoại lệ **classification/label propagation**, không tự hạ source label?
- Tôi kiểm ngoại lệ **full field sharing, raw export, purpose reuse và AI features** theo recipient/action cụ thể?
- Tôi kiểm các ngoại lệ **masking, tokenization, privileged access, OAuth scopes và bulk export**?
- Tôi phân biệt **retention extension** với **valid record-class retention/legal hold**?
- Tôi theo dõi **deletion/correction/restore restrictions** dù exception đã đóng?
- Tôi có kiểm **logs, APM, CI, QA, production-derived fixtures và cloud backups** là các bản sao?
- Tôi review **third-party SaaS/subprocessors/region/training/retention** theo feature/version thực?
- Tôi không cho **vùng kiểm thử** tự hạ nhãn dữ liệu từ production?
- Tôi không coi **provider deletion letter** là bằng chứng mọi physical copies đã bị xóa?
- Tôi phân biệt **approved deviation** với **unapproved runtime action**?
- Tôi có thực hiện **negative tenant/recipient/action tests** khi điều kiện exception yêu cầu?

### Đo lường, SQL và vận hành

- Tôi có **metric contract versioned** ghi grain, filters, time window, denominator và quality checks?
- Tôi có **canonical registry** và aliases để tránh double-count giữa GRC/IAM/Jira/SaaS?
- Tôi có event history cho **approval, extension, revoke, close và correction**?
- Tôi dùng **COUNT(DISTINCT canonical exceptionRef)** đúng nơi; không dùng COUNT(*) sau JOIN?
- Tôi tính **exception-days** theo merged/non-overlapping approved effective intervals?
- Tôi xử lý **approvalAt sau effectiveFrom** đúng, không tự retroactive?
- Tôi có **SQL queries** để tìm overdue remediation, condition failures, after-expiry-use, duplicate events?
- Tôi kiểm **source identity, scope, no-overlap, referential integrity, event idempotency và late arrival**?
- Tôi có tests **Java/JUnit hoặc tương đương** cho boundary, duplicate và renewal?
- Tôi biết dashboard cần **as-of, timezone, contract version, freshness, coverage và limitations**?
- Tôi có **risk/category/service/vendor breakdown** mà không làm lộ PII?
- Tôi có alert cho **expired-with-use, control failure, repeated renewal, unknown flow và stale metrics**?
- Tôi có review cadence và **event-driven trigger** cho new field/vendor/AI/retention/incident?
- Khi count bất thường, tôi biết **check pipeline → reconstruct history → inspect runtime → contain → reconcile → verify**?
- Tôi không xóa/correct số lịch sử một cách âm thầm; restatement có **revision record**?
- Tôi có thể giải thích vì sao **ít exceptions** đôi khi là do **detection coverage kém**?
- Tôi có thể chỉ ra **mỗi con số bắt nguồn từ những exceptionRefs và evidence nào** trong đúng quyền truy cập?

### Bốn nhóm artifact tối thiểu

1. **Exception inventory và policy scope:** canonical IDs, baseline/control versions, source classification, owner/approver, action/purpose/recipient/tenant, effective windows và risk tiers.
2. **Event/evidence ledger:** request/approval/renewal/revoke/closure history, compensating controls, risk reviews, test results và limits của provider attestations.
3. **Measurement implementation:** metric contract YAML, JSON events/snapshots, SQL catalog/queries, Java/JUnit reference tests, quality/denominator/time definitions và controlled dashboard.
4. **Operational response:** alerts, remediation backlog, expiry/renewal governance, runtime deviation/incident handling, copy lifecycle verification, unknowns và periodic/event-driven reviews.

Nếu thiếu **(1)**, không biết đúng đơn vị đếm hay scope. Nếu thiếu **(2)**, không tái dựng được historical counts hoặc chứng minh approval. Nếu thiếu **(3)**, SQL COUNT có thể cho con số sai mà không phát hiện. Nếu thiếu **(4)**, báo cáo ngoại lệ trở thành hoạt động thống kê mà không giảm actual exposure.

**Kết quả học tập mong đợi:** người học có thể **thiết kế Policy exception count đáng tin**, phân biệt **approved request/active status/renewal/expiry/revoke/violation**, chuẩn hóa **canonical exception grain và effective-time intervals**, tính **COUNT DISTINCT, exception-days, risk-weighted exposure, overdue, normalized rates và evidence coverage**; kết nối exceptions với **classification, minimization, access/masking, retention/deletion, logs/QA, backups và third-party/AI**; triển khai **YAML metric contract, JSON event/snapshot, PostgreSQL queries, Java/JUnit, Mermaid flow, E2E matrix, dashboard, runbook và case study**.

**Kết luận:** **Policy exception count không phải số vé xin miễn chính sách**. Chỉ số có giá trị khi **đúng đối tượng đếm, đúng thời điểm, đúng approved scope, phân biệt trạng thái và hành vi trái phép, biết độ bao phủ và chứng cứ, đồng thời gắn với hành động giảm rủi ro thực tế**. Một báo cáo tốt nói rõ **bao nhiêu ngoại lệ còn hiệu lực, được áp cho dữ liệu nào, trong bao lâu, có kiểm soát bù trừ nào đã verify, những copies/flows nào còn UNKNOWN và ai chịu trách nhiệm khắc phục**.
