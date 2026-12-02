# Security officer role

## Mục tiêu học tập

Sau bài học **Security officer role**, người học có thể:

- Giải thích **Security officer** trong quản trị bảo vệ dữ liệu là vai trò có **nhiệm vụ, thẩm quyền, trách nhiệm phối hợp và cơ chế giám sát** được tổ chức xác lập; không tự đồng nhất vai trò này với một chức danh pháp lý hoặc với đặc quyền quản trị kỹ thuật cao nhất.
- Phân biệt vai trò **Security officer, CISO/Head of Security, DPO/privacy officer, data owner, data steward, IT/platform owner, engineering, legal/compliance, risk committee, internal audit và incident commander**, dựa vào quy mô tổ chức và quy định áp dụng.
- Soạn **role charter** xác định phạm vi tài sản/dữ liệu, quyền đề xuất/chặn/escalate/phê duyệt theo policy, bảo đảm **segregation of duties**, không tự phê duyệt ngoại lệ do chính mình tạo.
- Lập ma trận **RACI** cho kiểm kê, phân loại dữ liệu, gắn nhãn, giảm thu thập/chia sẻ, truy cập, masking, mã hóa, retention, deletion, log, bản sao, test data, SaaS/AI và xử lý sự cố.
- Thiết kế luồng **kiểm soát theo vòng đời** từ tạo dữ liệu, cấu hình policy, thay đổi schema, quyền truy cập, trao đổi với processor, phát hiện sai lệch, thu hồi quyền và xóa bản sao.
- Đánh giá **rủi ro và ngoại lệ dựa chứng cứ**: owner chịu trách nhiệm business purpose; Security officer kiểm tra/đề xuất biện pháp và giám sát thực thi; cấp có thẩm quyền chấp nhận rủi ro theo quy trình.
- Thiết lập **security governance evidence** và metrics như inventory coverage, classification/retention completeness, high-risk exceptions, access recertification, bulk access alerts, vendor copies và audit coverage, mà không lấy một dashboard xanh làm bằng chứng tuân thủ toàn diện.
- Dùng **YAML, JSON, Mermaid, SQL và ví dụ Java/Spring Boot** để minh họa policy mapping, enforcement và security review; biết giới hạn giữa policy đã ghi trong tài liệu và policy thực sự được thực thi.
- Xử lý xung đột giữa security, privacy, legal, business continuity và operational availability theo **đường escalation rõ ràng**, bảo vệ audit/evidence và tránh thu thập thêm PII để điều tra.
- Thực hành qua **case study đa tenant, ma trận kiểm thử synthetic, threat model, bài tập viết charter/RACI và checklist** để nhận biết vai trò Security officer thực sự hoạt động hay chỉ tồn tại trên sơ đồ tổ chức.

Bài thuộc chương **Governance** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung vào **kiểm kê, phân loại và tối thiểu hóa dữ liệu theo mục đích, masking, retention, xóa dữ liệu và bảo vệ log/bản sao/dữ liệu kiểm thử xuyên suốt vòng đời**. Do đó vai trò Security officer cần được giải thích bằng **quyết định và bằng chứng trên các đường dữ liệu thực tế**, không chỉ theo các khẩu hiệu “bảo đảm an ninh” hay “phê duyệt mọi thứ”.

> **Phạm vi:** Đây là tài liệu kỹ thuật–quản trị. Tên gọi, quyền hạn và nghĩa vụ cụ thể của Security officer, DPO hoặc các chức danh khác phụ thuộc luật áp dụng, mô hình quản trị, hợp đồng và quy chế tổ chức. Các ma trận và chính sách dưới đây là **mẫu thiết kế minh họa**, không thay ý kiến pháp lý hay một chuẩn chứng nhận.

## 1. Security officer role là gì?

Trong một chương trình bảo vệ dữ liệu, **Security officer** là người hoặc chức năng được tổ chức **chính thức giao nhiệm vụ dẫn dắt/giám sát các kiểm soát an ninh**, bảo đảm rủi ro bảo mật được nhận diện, ưu tiên và xử lý, đồng thời phối hợp với các owner nghiệp vụ, engineering, privacy/legal, vận hành và lãnh đạo.

Một role charter tốt trả lời tối thiểu:

1. **Who:** Ai được giao role, bổ nhiệm bởi ai, có người thay thế không?
2. **Scope:** Dữ liệu, hệ thống, hoạt động, đơn vị, vendor/region nào thuộc phạm vi?
3. **Mandate:** Nhiệm vụ cụ thể về risk, policy, assurance, incident, escalation?
4. **Authority:** Có thể yêu cầu kiểm tra, chặn release theo gate, thu hồi grant khẩn cấp hay chỉ đề xuất?
5. **Accountability:** Ai là owner nghiệp vụ quyết định mục đích xử lý và chấp nhận residual risk?
6. **Evidence:** Bằng chứng gì chứng minh kiểm soát đã hoạt động?
7. **Boundaries:** Điều gì role không được tự quyết như legal basis, mục đích thương mại hoặc tự xóa dữ liệu đang có legal hold?
8. **Review:** Khi nào đánh giá lại nhiệm vụ/quyền và nguồn lực?

### 1.1. Vai trò không bằng đặc quyền root

Một Security officer **không nhất thiết** có quyền SQL superuser, KMS key admin hay cloud organization owner. Họ có thể cần:
- Đọc **metadata/evidence đã giảm nhạy cảm**.
- Đề xuất hoặc yêu cầu review quyền truy cập.
- Kích hoạt security incident workflow.
- Phê duyệt/đồng phê duyệt một số policy gates theo charter.
- Escalate exception đến risk owner.
- Yêu cầu engineering triển khai control.

Cấp admin mọi hệ thống cho Security officer chỉ để “giám sát” có thể vi phạm **least privilege** và tạo điểm tập trung rủi ro.

### 1.2. Governance, operation và assurance khác nhau

- **Governance:** Xác định policy, trách nhiệm, quy trình quyết định và ngưỡng rủi ro.
- **Operation:** Engineering/IT/data platform thực thi cấu hình, ACL, CI/CD, backups, log pipelines.
- **Assurance:** Kiểm tra evidence, test controls, so sánh policy với quyền thực tế và báo cáo gaps.

Một tổ chức nhỏ có thể kiêm nhiệm vai trò, nhưng cần **độc lập hợp lý và kiểm soát xung đột lợi ích**, nhất là khi người triển khai tự chứng nhận hệ mình.

### 1.3. Bảo vệ dữ liệu không chỉ là chống tấn công

Trong module này, một hành vi “thu thập thêm trường không cần thiết” hay “giữ log request raw vô hạn” có thể là rủi ro ngay cả khi không có attacker. Security officer cần làm việc với privacy/data governance để giải quyết **data minimization, purpose-bound sharing và lifecycle controls**, thay vì chỉ giám sát malware/firewall.

### 1.4. Kết quả mong muốn

Role có giá trị khi dẫn đến **quyền đúng, dữ liệu đúng scope, kiểm soát đã được kiểm chứng, rủi ro còn lại có owner**, không phải số policy PDF hoặc số cuộc họp đã tổ chức.

## 2. Phân biệt Security officer với các vai trò khác

### 2.1. Không nên đồng nhất chức danh

| Vai trò | Trọng tâm điển hình | Ranh giới cần nhớ |
|---|---|---|
| **Security officer** | Security policy, risk oversight, control assurance, incident coordination | Không mặc định quyết định mọi business purpose hoặc legal basis |
| **CISO/Head of Security** | Lãnh đạo chiến lược, nguồn lực và quản trị chương trình security | Có thể kiêm Security officer, nhưng phụ thuộc cấu trúc tổ chức |
| **DPO/Privacy officer** | Tư vấn/giám sát nghĩa vụ bảo vệ dữ liệu theo pháp luật/khung áp dụng | Quyền và tính độc lập của DPO phụ thuộc jurisdiction; không tự trao quyền pháp lý cho Security officer |
| **Data owner** | Chịu trách nhiệm dataset/product, mục đích, sử dụng, yêu cầu nghiệp vụ và rủi ro theo chính sách | Không phải người tự cấp grant IAM không review |
| **Data steward** | Chuẩn hóa metadata, data classification/inventory, data quality, lineage | Có thể vận hành catalog nhưng không tự chấp nhận mọi residual risk |
| **System/platform owner** | Triển khai IAM, KMS, backup, logging, hardening và vận hành | Không tự coi config của mình là assurance độc lập |
| **Engineering/Product** | Thu thập/xử lý dữ liệu cho feature theo contract và security gates | Không được giảm controls bằng caller-provided labels |
| **Legal/Compliance** | Diễn giải nghĩa vụ pháp lý/hợp đồng, regulatory reporting theo phạm vi | Security evidence không thay legal determination |
| **SOC/Incident response** | Detect, triage, contain, investigate | Alert không tự chứng minh disclosure |
| **Enterprise risk/committee** | Risk appetite, exception approval, escalation và executive reporting | Trách nhiệm chấp nhận rủi ro cần minh định |
| **Internal audit** | Independent evaluation của governance và controls | Không nên vận hành thường nhật kiểm soát chính mình audit |
| **Processor/vendor owner** | Vendor onboarding, contract, subcontractor, assurance | Không mặc định biết internal copies của vendor |

### 2.2. CISO và Security officer

Tổ chức nhỏ có thể một người đảm nhiệm cả hai; tổ chức lớn có thể có Security officers theo business units hoặc geographies dưới CISO. Vì vậy tài liệu chỉ nên dùng **role responsibilities** và ánh xạ tới **tên chức danh chính thức trong tổ chức**.

### 2.3. Security officer và DPO không thay nhau

Một Security officer có thể đánh giá kỹ thuật masking, encryption, logs, access và incident. DPO/privacy/legal đánh giá các vấn đề như tính hợp pháp, nguyên tắc bảo vệ dữ liệu, quyền chủ thể, chuyển dữ liệu, nghĩa vụ thông báo theo pháp luật áp dụng. Nếu luật yêu cầu một DPO có nhiệm vụ/tính độc lập riêng, **không chỉ đổi tên Security officer thành DPO** để coi như đáp ứng.

### 2.4. Control owner và risk owner

- **Control owner:** Chịu trách nhiệm vận hành một control cụ thể, ví dụ IAM recertification.
- **Data/business risk owner:** Có accountability với hệ thống/hoạt động và quyết định residual risk theo authority.
- **Security officer:** Định nghĩa yêu cầu kỹ thuật, kiểm tra rủi ro, đối chiếu evidence và escalate.
- **Approver:** Người/cấp có thẩm quyền chấp thuận ngoại lệ theo policy.

Không gán cả bốn vai cho một tài khoản admin nếu có lựa chọn khả thi tốt hơn.

### 2.5. Một người nhiều mũ cần điều kiện

Trong startup, Security officer có thể đồng thời là platform engineer. Khi đó:
- Phân biệt vai khi tạo request, triển khai và review.
- Dùng peer review độc lập cho grants/exception quan trọng.
- Ghi evidence thay vì self-certification.
- Escalate high-impact deviations tới cấp có thẩm quyền khác.
- Đặt thời hạn cho temporary compensating control.

## 3. Ba tuyến phòng vệ và accountability thực tế

### 3.1. Cách nhìn ba tuyến

Một mô hình thường dùng trong quản trị rủi ro là:
1. **First line:** Business/process owners và vận hành trực tiếp quản lý rủi ro trong sản phẩm/hệ thống.
2. **Second line:** Security/risk/privacy/compliance functions xây guidance, giám sát và challenge controls.
3. **Third line:** Independent internal audit đưa assurance độc lập.

Tùy mô hình tổ chức, Security officer có thể là second line hoặc được giao trách nhiệm kỹ thuật trực tiếp; phải mô tả rõ để tránh “ai cũng nghĩ người khác chịu trách nhiệm”.

### 3.2. Ownership không được chuyển nhầm

Nếu một ứng dụng tự thu thập `passport_scan` không cần thiết, Security officer có thể:
- Phát hiện qua schema/catalog change.
- Đòi purpose/necessity review.
- Yêu cầu giảm field và downstream copies.
- Báo business owner và privacy/legal.
- Theo dõi remediation.

Nhưng **business owner vẫn phải làm rõ mục đích** và engineering vẫn phải sửa code/retention. Security officer không trở thành người sở hữu mọi dữ liệu chỉ vì mở review.

### 3.3. Vấn đề self-review

Người tự thay KMS policy không nên là người duy nhất ký “KMS least privilege PASS” nếu risk cao. Có thể tách:
- Change implementer.
- Security reviewer.
- Risk/asset owner approver.
- Independent tester/assurance.
- Emergency access retrospective reviewer.

### 3.4. Ví dụ responsibility chain

```mermaid
flowchart TD
    A[Business/data owner: purpose and asset risk] --> B[Security officer: control requirements and challenge]
    C[Privacy/legal: obligations and data subject rights] --> B
    B --> D[Platform/engineering: implement controls]
    D --> E[Independent evidence and tests]
    E --> F{Conforms to approved scope?}
    F -->|Yes| G[Release/operate with monitoring]
    F -->|No| H[Remediate or exception escalation]
    H --> I[Authorized risk owner/committee]
    I --> J[Decision, expiry and follow-up]
    J --> E
```

Đây là mô hình phối hợp, không mặc định Security officer có quyền veto/phê duyệt sản phẩm theo mọi charter.

## 4. Security officer charter: phạm vi, quyền và giới hạn

### 4.1. Nội dung bắt buộc của charter

| Trường | Câu hỏi cần trả lời |
|---|---|
| Role name/appointment | Ai bổ nhiệm và khi nào có hiệu lực? |
| Organization placement | Báo cáo cho ai, escalation trực tiếp tới đâu? |
| Scope | Business units, systems, regions, assets, processors nào? |
| Mandate | Policy, risk, reviews, incident, training, assurance? |
| Decision rights | Có thể approve gì, khuyến nghị gì, escalate gì? |
| Emergency authority | Có thể tạm dừng transfer/revoke token trong điều kiện nào? |
| Separation of duties | Những actions nào không được tự request–approve–implement–verify? |
| Evidence access | Quyền xem metadata và restricted evidence có điều kiện? |
| Privacy/legal interface | Khi nào phải chuyển DPO/privacy/legal? |
| Funding/resources | Ai cung cấp nhân lực, telemetry và công cụ? |
| Deputies and conflicts | Người thay thế, xử lý xung đột lợi ích? |
| Review cadence | Khi nào recertify charter, quyền và quy trình? |

### 4.2. “Security review” phải có quyền nào?

Ví dụ một charter có thể cho Security officer:
- **Recommend:** Tăng kiểm soát field minimization, encryption, logging.
- **Require evidence:** Yêu cầu owner chứng minh scope, IAM/retention.
- **Raise blocking issue:** Kích hoạt release gate khi có confirmed policy violation theo quy trình.
- **Coordinate containment:** Đề nghị/hướng dẫn revoke token khẩn cấp.
- **Escalate:** Đưa residual risk hoặc legal conflict đến đúng authority.

Không tự viết “Security officer may approve all legal exceptions” nếu tổ chức/luật không trao quyền.

### 4.3. Nguyên tắc least privilege

Charter quy định **năng lực giám sát** chứ không cấp toàn quyền dữ liệu. Một dashboard đủ metadata có thể cung cấp:
- Asset ref và data classification.
- Policy/owner refs.
- Failure reason, impact tier.
- Scan/verification freshness.
- Audit findings aggregate.
- Reference tới evidence vault.

Không cần raw bank details/health notes để biết rằng field `payment_card_data` đang bị gửi tới vendor sai scope.

### 4.4. Tránh “Security officer là chủ sở hữu chung”

Với mỗi data product, cần **named accountable owner**. Nếu tất cả dữ liệu gắn owner=security, team nghiệp vụ có thể không còn trách nhiệm đối với mục đích/retention; điều này làm governance yếu đi.

### 4.5. Charter cần có kiểm soát sửa đổi

Charter version, effective date, approver, superseded version, conflict review và communication plan. Thay đổi quyền emergency containment không nên diễn ra bằng tin nhắn chat thiếu audit.

## 5. Ma trận RACI mẫu cho data protection governance

### 5.1. RACI là gì?

- **R (Responsible):** Người/thành phần thực hiện công việc.
- **A (Accountable):** Một đầu mối chịu trách nhiệm cuối cùng cho kết quả/decision trong activity.
- **C (Consulted):** Được tham vấn trước quyết định.
- **I (Informed):** Được thông báo.

RACI là **công cụ thiết kế vận hành**, không tự tạo authority pháp lý hoặc ghi đè hợp đồng/quy chế. Một activity có thể nhiều R, nhưng nên rõ một A cho decision cụ thể. Những công việc liên phòng ban có thể cần chia thành nhiều activities để tránh mâu thuẫn.

### 5.2. Ví dụ bảng RACI theo activity

Ký hiệu: **BO** = Business/Data Owner, **SO** = Security officer, **PL** = Privacy/Legal, **ENG** = Engineering/Platform, **OPS** = SOC/Operations, **RISK** = cấp chấp nhận rủi ro có thẩm quyền.

| Activity | BO | SO | PL | ENG | OPS | RISK |
|---|---|---|---|---|---|---|
| Xác định purpose/necessity của một field | **A/R** | C | C | R | I | I |
| Đăng ký asset/data product trong inventory | **A** | C | C | **R** | I | I |
| Thiết kế classification policy | C | **A/R** cho security controls | C | C | I | I |
| Gắn/review nhãn cho business dataset | **A/R** | C | C | R | I | I |
| Implement tenant/field-level authorization | **A** theo product | C | C | **R** | C | I |
| Review quyền privileged vendor | **A** theo data risk | **R** review | C | R config | C | I |
| Thiết kế encryption/KMS control standard | C | **A/R** về chuẩn | C | R triển khai | C | I |
| Xác định retention và lawful hold obligations | **A** theo lifecycle | C | **R/C** theo pháp lý | R triển khai | I | I |
| Audit log minimization và security coverage | C | **A/R** security design | C | R | R detect | I |
| Thẩm định data flow tới SaaS/AI processor | **A** cho purpose | R security review | R legal/privacy review | R technical mapping | C | I |
| Triage security bulk access alert | C | **A** theo incident charter | C | R hỗ trợ | **R** | I |
| Quyết định chấp nhận high residual risk | C | C/challenge | C | C | I | **A/R** |
| Thực hiện data deletion request | **A** theo workflow | C | C | **R** | C | I |
| Independent audit của chương trình | C | C | C | C | C | I (internal audit riêng) |

**Lưu ý quan trọng:** Bảng là một **cấu hình minh họa** và một số row gộp nhiều hành động; ví dụ thực tế cần tách “định nghĩa chính sách”, “chấp thuận”, “triển khai”, “kiểm tra” thành activity riêng để có một A rõ cho từng quyết định. Việc Security officer xây tiêu chuẩn security không tự cho phép họ phê chuẩn legal basis hoặc tự ký nhận rủi ro nghiệp vụ.

### 5.3. Ví dụ tách activity dễ nhầm

Thay vì một row `“Encryption”` duy nhất, dùng:
- Define encryption baseline — SO accountable trong charter.
- Approve business exception — RISK/BO có authority.
- Configure KMS policy — ENG responsible.
- Independently verify effective grants — SO/assurance.
- Revoke compromised key grant — Incident response theo delegated runbook.
- Decide irreversible key destruction under hold — Joint business/legal/ops approval.

### 5.4. RACI phải gắn tới identities thực

`“Platform team”` có thể có nhiều thành viên; workflow vẫn cần approval identity, timestamp, ticket/ref và evidence. Không dùng ma trận PDF làm chứng minh thực tế đã có approval.

## 6. Decision rights, risk appetite và quyền chặn

### 6.1. Quyền ra quyết định theo nhóm

Phân loại:
1. **Policy-setting:** Ai ban hành/duyệt data classification security standards?
2. **Business purpose:** Ai xác nhận field cần thiết/mục đích xử lý?
3. **Legal/privacy:** Ai đánh giá nghĩa vụ pháp luật/transfer/request?
4. **Technical design:** Ai chọn/implement IAM, KMS, data masking?
5. **Exception acceptance:** Ai có quyền chấp nhận residual risk nào?
6. **Emergency action:** Ai được isolate/revoke data transfer khi incident?
7. **Verification:** Ai xác nhận policy được thực thi trong scope?

### 6.2. Decision register

```text
Decision ref: GOV-DEC-TEST-013
Activity: New analytics processor receives weekly KPI
Asset: shipping_aggregate_v2
Data class: INTERNAL_AGGREGATE
Business purpose owner: logistics_data_owner
Security reviewer: appointed_security_officer
Privacy/legal reviewer: privacy_reviewer
System implementer: data_platform_owner
Approved destination: analytics_bucket_test
Policy/evidence versions: metric-contract-v3 / transfer-policy-v2
Open gaps: small-cell inference assessment pending
Outcome: REVIEW_REQUIRED — not a production approval
```

Đây là bản mẫu **không mang hiệu lực phê duyệt thật**. Không lấy chuỗi `APPROVED` do API caller cung cấp làm decision authority.

### 6.3. Không dùng risk score làm quyết định pháp lý tự động

Một risk score 3/5 có thể là input để review, không chứng minh việc chuyển dữ liệu sang nước khác có/không hợp pháp. Security officer cần phân biệt **technical risk controls** và **legal obligations**.

### 6.4. Quyền tạm dừng dữ liệu phải có điều kiện

Trong sự cố rõ ràng (ví dụ key lộ và export đang chạy), có thể cần emergency containment. Nhưng một bộ đếm anomaly có false positive không nên tự động phá toàn bộ backup/DR. Charter cần chỉ rõ:
- Trigger và người có thẩm quyền.
- Impact/availability review.
- Giới hạn scope/thời gian.
- Audit action/evidence preservation.
- Stakeholder notification.
- Restore path and post-incident review.

### 6.5. Escalation là chức năng thiết yếu

Nếu product owner muốn giữ raw session traces vô hạn và Security officer cảnh báo PII/secret risk, cần đường tới **risk owner/privacy/legal/leadership** để ra quyết định. Không để xung đột tồn tại vô thời hạn trong “security review pending” mà data vẫn tiếp tục chảy.

## 7. Security officer và chương trình data inventory

### 7.1. Vì sao inventory là nền tảng?

Không thể bảo vệ dữ liệu chưa biết **đang ở đâu, do ai xử lý, có bao nhiêu bản sao và được dùng vì mục đích gì**. Security officer cần giám sát chất lượng inventory như một control để phát hiện:
- Unregistered production databases/buckets.
- SaaS/OAuth apps nhận data ngoài registry.
- Field-level unknown classifications.
- Unowned data products.
- Backups/DR snapshots ngoài account/region.
- Cache/search index/DLQ.
- Log/traces chứa PII.
- AI prompts/vector stores/outputs.
- CI/test and developer exports.

### 7.2. Không đánh đồng inventory completeness với kiểm soát an toàn

Một asset `INVENTORIED=TRUE` nhưng public-read chứa contact data vẫn có rủi ro. Bên cạnh **inventory coverage** cần:
- Verified classification coverage.
- Owner and purpose coverage.
- Sensitive-field policy compliance.
- Access grant review.
- Copy/deletion/retention status.
- Recent independent verification.

### 7.3. Security officer chịu trách nhiệm gì?

Ví dụ:
- Đề xuất baseline metadata và evidence requirements.
- Chỉ ra assets/classifications có risk cao cần ưu tiên.
- Giám sát discovery nguồn cloud/DB/SaaS/backup/AI.
- Challenge dữ liệu `UNKNOWN` bị coi là `PUBLIC`.
- Phối hợp data owner và steward xử lý backlog.
- Định nghĩa escalation cho shadow sensitive assets.
- Theo dõi source health của scanner.
- Cảnh báo khi denominator bị shrink bằng cách loại unknown.

### 7.4. Mẫu số không được chỉ là catalog

Nếu 100 catalog assets đều có owner, không có nghĩa mọi dữ liệu của tổ chức đã được ownership. Charter nên yêu cầu reports nêu **reference population, independent source coverage, timestamp, unit và unknowns**; Security officer kiểm tra logic đó trước khi đưa lên executive dashboard.

### 7.5. Không dùng raw data để xây catalog nếu không cần

Inventory nên lưu asset refs, data class, fields, owner, purpose, retention và destinations; **không cần nhân bản customer rows** vào hệ catalog. Nếu content inspection cần sample, phải có scan scope, access, minimization, restricted evidence và retention riêng.

## 8. Vai trò trong data classification và labeling

### 8.1. Security officer thiết lập chuẩn, owner hiểu nội dung

Data owner hiểu dữ liệu sử dụng cho việc gì, có nhạy cảm theo business context không; Security officer xác định **security protections, label taxonomy/control mapping**, privacy/legal góp ý nghĩa vụ và category. Không nên giao toàn bộ classification cho scanner tự động không review.

### 8.2. Classification policy lifecycle

```mermaid
flowchart LR
    A[Data owner defines dataset/purpose] --> B[Steward inventories fields]
    B --> C[Classification discovery + review]
    C --> D[Approved security label/policy mapping]
    D --> E[IAM, encryption, masking, DLP, retention controls]
    E --> F[Technical tests and safe audit]
    F --> G[Periodic/event-driven review]
    G --> C
    H[Security officer: criteria/challenge] -.-> C
    H -.-> E
    I[Privacy/legal: obligations] -.-> C
```

### 8.3. Unknown/default label

Một field mới `customer_case_free_text` không rõ chứa thông tin gì không nên tự PUBLIC chỉ vì schema không đánh dấu. Security officer có thể yêu cầu:
- Unknown classification state.
- Controlled sampling/owner review.
- Strict output allowlist.
- Delayed sharing until reviewed.
- Versioned schema and classification events.

### 8.4. Label không phải quyền truy cập

`classification=CONFIDENTIAL` không tự enforce IAM/KMS/log sanitization. Cần **policy-as-code, actual grants, access patterns và negative tests**. Security officer xem cả **label accuracy và enforcement coverage**.

### 8.5. Dữ liệu dẫn xuất và bản sao

Nếu một support summary AI lấy từ restricted case notes, nó có thể vẫn sensitive dù do model tạo ra; copy PDF/export/backups cũng phải chịu policy phù hợp. Không tự downgrade vì “đã đổi format”.

## 9. Vai trò trong data minimization và purpose limitation

### 9.1. Security review trước khi thêm trường

Ví dụ team muốn thêm `date_of_birth` vào checkout:
- Data owner giải thích use case cụ thể.
- Product/engineering chứng minh field cần cho chức năng, không chỉ “phòng khi cần”.
- Privacy/legal review nghĩa vụ khi phù hợp.
- Security officer đánh giá abuse, storage, sharing, masking, retention, logs và blast radius.
- Engineering triển khai minimal DTO, server-side validation, audit và tests.
- Authorized approver kết luận theo workflow.

### 9.2. Data collection decision record

| Câu hỏi | Evidence cần |
|---|---|
| Field cần cho business purpose nào? | Purpose statement |
| Có thể dùng ít hơn hoặc derived attribute? | Alternatives/reduction |
| Field này có nhạy cảm không? | Classification/provenance |
| Có gửi cho processor/SaaS/AI không? | Recipient/data flow map |
| Ai có quyền đọc/export/modify? | Effective IAM/application policy |
| Lưu bao lâu? | Retention start/end/exception |
| Logs/caches/backups có chứa copy? | Lifecycle/copy graph |
| Nếu bị compromise, impact gì? | Threat model/risk |
| Test nào chứng minh không phát tán thêm? | Synthetic negative tests |

### 9.3. Security officer không được hợp thức hóa overcollection

Nếu business purpose không đủ rõ, có thể yêu cầu **review/deny release theo charter**. Không mặc định Security officer tự “phê duyệt thu thập” chỉ vì field đã encrypted. Encryption at rest không thay necessity.

### 9.4. Masking và pseudonymization

- **Masking UI:** Cần kiểm tra có loại raw field ở server hay chỉ che CSS.
- **Tokenization/pseudonymization:** Giảm exposure nhưng token mapping/re-identification key có scope riêng.
- **Aggregation:** Có thể giảm data sharing, nhưng small cohorts/re-identification vẫn cần review.
- **Synthetic test data:** Nên ưu tiên, nhưng data derived từ production có thể không anonymous.

Security officer kiểm chứng **data flow thực**, không chỉ tên kỹ thuật.

### 9.5. Default values và hidden collection

Forms/SDKs có thể tự thu device IDs, IP, location granularity, telemetry payloads và headers. Data minimization review cần bao gồm **framework defaults, tracing, third-party SDKs và error reporting**, không chỉ user-entered fields.

## 10. Security officer và quyền truy cập dữ liệu

### 10.1. Không chỉ role names mà effective permissions

Một developer có `DB_READONLY` vẫn có thể tải raw rows qua JDBC/`COPY TO STDOUT`; một cloud backup admin có thể restore snapshot rồi đọc plaintext; một app role có thể gọi API của mọi tenant nếu thiếu object check. Security officer cần review **quyền hiệu dụng** theo nhiều lớp:
- User/service authN/authZ.
- Tenant/resource/object/field scopes.
- Database privileges/RLS/view semantics.
- BI/export APIs.
- Cloud IAM/resource shares.
- KMS grants/restore roles.
- SaaS support impersonation.
- AI agent tools.
- Secret manager access.
- Emergency break-glass.

### 10.2. Least privilege không phải “không cho ai làm việc”

User được phép xử lý dữ liệu vừa đủ theo case/job và thời gian, không phải admin toàn hệ. Cần support JIT, role scoping, approved data products và audit. Security officer giúp định nghĩa gates và review deviations; engineering vận hành grants theo quy trình.

### 10.3. SoD cho privileged rights

Không để một account vừa:
1. Tạo cloud backup snapshot.
2. Tự cấp external share.
3. Tự grant KMS decrypt.
4. Restore ở account tùy ý.
5. Xóa audit logs.

Nếu thiếu tài nguyên để tách roles, cần compensating review/dual authorization và short-lived grants.

### 10.4. Access recertification

Tổ chức nên xem:
- Active human/vendor/workload identities.
- Effective scope và inherited roles.
- Actual last usage (nếu được audit).
- Purpose/case/job validity.
- Contract/processor status.
- Credential expiration/revocation.
- Unknown privileged paths.
- Owner decision and evidence.

“Owner tick Approved” không đủ nếu quyền cloud/KMS/DB vẫn rộng hơn.

### 10.5. Security officer không phải người mặc định được xem mọi dữ liệu

Để điều tra bulk access, role thường chỉ cần actor/asset/label/count/policy/decision metadata. Drill-down raw records phải có **case-specific approval, justified purpose, logging, least privilege và retention**. Tránh biến chức năng oversight thành một kênh exfiltration.

## 11. Security officer và chia sẻ dữ liệu cho bên thứ ba

### 11.1. Tách mục đích và security assurance

Một team muốn dùng SaaS analytics nhận customer data. Security officer không nên chỉ hỏi “vendor có chứng nhận gì?” mà cần:
- Business/data owner đã xác nhận purpose nào?
- Từng field/record nào thực sự cần chuyển?
- Role pháp lý của các bên đã được privacy/legal xác định theo hoạt động chưa?
- Processor/subprocessor identities, locations và onward transfer?
- API scopes, service tokens, field/tenant projection?
- Vendor support/employee access, key/backup permissions?
- Retention/deletion/incident/exit terms?
- Có cách gửi aggregate/synthetic thay vì raw không?
- Có evidence thực tế cho claim kiểm soát?

### 11.2. Vendor risk register không chỉ là hợp đồng

| Layer | Cần ghi nhận | Ví dụ thiếu sót |
|---|---|---|
| Business | Purpose, necessity, owner | Vendor nhận toàn CRM thay vì KPI |
| Contract/privacy | Role, instructions, transfer, subprocessors | New subprocessor không review |
| Technical | IAM/OAuth/API, encryption, routes | Broad `read_all` token |
| Operational | Support JIT, audit, monitoring | Shared support admin |
| Lifecycle | Retention, deletion, backup/restore | Old snapshots tồn tại |
| Assurance | Evidence, limitations, change/exit | Vendor ACK được coi toàn bộ đã xóa |

### 11.3. Access của processor là một processing path

Một vendor chỉ được nhận dữ liệu cho **shipments đã phân công**, nhưng API token có scope toàn CRM là một control gap kể cả khi chưa thấy misuse. Security officer phối hợp engineering để enforce source-side object/tenant/field checks, và risk owner quyết định exception/escalation.

### 11.4. AI và analytics là đường chia sẻ riêng

Một application đã được phép dùng SaaS support không tự cho phép bật AI case summarization hoặc model training bằng full support tickets. Khi endpoint/model/subprocessor/region thay đổi cần **new purpose/data flow/security review** theo policy. Prompt, embedding, generated outputs, logs và caches có thể là assets mới.

### 11.5. Offboarding không chỉ là revoke token

Khi contract/purpose kết thúc, Security officer cần yêu cầu review:
- OAuth/API keys, SSO/JIT roles.
- Cross-account IAM and KMS grants.
- Downloaded files/object versions.
- Vendor caches, logs, backups.
- Subprocessor copies.
- AI vector/index/output caches.
- Pending correction/deletion/holds.
- Evidence trạng thái `REQUESTED`, `ACKNOWLEDGED`, `EXECUTION_REPORTED`, `VERIFIED_IN_SCOPE`, `UNVERIFIED`.

Không tuyên “offboarding xong = mọi copy đã bị xóa”.

### 11.6. Vendor visibility limitations

Controller có thể chỉ quan sát transfer tới vendor mà không thấy internal backups/support operations. Security officer ghi **assurance evidence và unknowns**, không tự khẳng định “vendor không lưu log PII” khi thiếu product-specific evidence.

## 12. Retention, deletion và lifecycle governance

### 12.1. Security officer là người giám sát control, không tự đặt mọi thời hạn pháp lý

Business/data owner và privacy/legal cần xác định mục đích, nghĩa vụ/exception và retention policy áp dụng. Security officer đánh giá **khả năng thực thi, quyền truy cập, mã hóa, bản sao, sự cố và bằng chứng**.

### 12.2. Data lifecycle map

```mermaid
flowchart LR
    A[Collection / create] --> B[Active use and processing]
    B --> C[Share / derive / cache]
    C --> D[Retention and hold decisions]
    D --> E[Delete / anonymize / archive]
    E --> F[Restore reconciliation and verification]
    G[Classification/purpose policy] -.-> A
    G -.-> B
    G -.-> C
    H[Security officer: controls/evidence] -.-> C
    H -.-> F
    I[Legal/privacy/data owner: obligations] -.-> D
```

### 12.3. Retention completeness khác retention enforcement

Dataset có `retention_ref=R-30D` trong catalog chỉ là declaration. Cần xác minh:
- Retention start event và calculation.
- Primary DB/partition TTL.
- Object storage versions.
- Cache/search index.
- Broker topics/DLQs/retries.
- Vendor SaaS/AI logs.
- Backup/DR snapshots.
- Holds/exceptions.
- Restore reconciliation (old deleted data/roles).

### 12.4. Xóa có thể không đồng nhất giữa targets

Nếu source record đã delete nhưng snapshot immutable giữ theo DR policy, trạng thái cần ghi source deleted, backup retained under approved rules, restore ledger applied, eventual expiry/destroy milestones và unknown external copies. Không ép tất cả thành một cột `deleted=true`.

### 12.5. Data deletion yêu cầu phối hợp đa chức năng

- Privacy/legal xác minh request/obligations và exceptions.
- Data owner xác định impacted products/processing.
- Engineering thực hiện deletion/correction/retention jobs.
- Vendor manager yêu cầu downstream processors xử lý.
- Security officer kiểm tra IAM/copy/restore/control evidence.
- Auditor/reviewer xem kết quả và gaps trong phạm vi.

### 12.6. Không phá recoverability để chứng minh compliance

Hủy KMS key dùng chung hoặc xóa immutable recovery snapshot ngay lập tức có thể làm hỏng DR và legal hold. Security officer phải tham gia risk assessment và phối hợp owner để xử lý **encryption keys, availability, retention và provenance** có bằng chứng; không tự thao tác irreversible chỉ để KPI xanh.

## 13. Logging, telemetry và security evidence

### 13.1. Logs là tài sản dữ liệu

Security officer cần kiểm soát:
- Application/API/gateway logs.
- SQL query/audit logs.
- APM traces and error dumps.
- Security/DLP/SIEM findings.
- Metrics labels.
- Vendor support tickets/screenshots.
- AI prompt/output/tool audit.
- Object access/backup control-plane events.

`log_level=DEBUG` hoặc instrumentation mặc định có thể ghi raw request bodies, cookies, tokens hay PII ngoài mục đích.

### 13.2. Minimum safe audit event

```json
{
  "event_type": "sensitive_data_access_decision",
  "event_version": 2,
  "event_ref": "SEC-EVT-TEST-0091",
  "actor_ref": "ACTOR-TEST-A",
  "actor_class": "HUMAN_SUPPORT",
  "tenant_scope_ref": "TENANT-TEST-A",
  "data_product_ref": "support_case_projection_v2",
  "data_class_ref": "PERSONAL_CONTACT",
  "purpose_ref": "P-CASE-INVESTIGATION",
  "policy_version": "SEC-ACCESS-V4",
  "action": "READ_ASSIGNED_CASE",
  "decision": "ALLOW_WITHIN_SCOPE",
  "outcome": "READ_COMPLETED",
  "request_ref": "REQ-TEST-113",
  "observed_at": "2026-11-30T08:30:00Z",
  "evidence_scope": "SYNTHETIC"
}
```

Không có full name/email/phone, raw SQL binds, access tokens, signed URLs hoặc request body. Even opaque refs có thể liên kết tới người thật trong production, nên cần RBAC/retention và hạn viewers.

### 13.3. Decision ≠ outcome ≠ disclosure

- `ALLOW`: policy cho phép action trong scope.
- `READ_COMPLETED`: source/app báo read success.
- `EXPORT_WRITTEN`: file đã được tạo.
- `DOWNLOAD_COMPLETED`: source báo transfer success.
- `SNAPSHOT_SHARED`: control plane cấp share.
- `VENDOR_DELETE_ACK`: vendor nhận/ack yêu cầu.
- `DELETION_VERIFIED_IN_SCOPE`: verification giới hạn một nhóm targets.

Đừng dùng một event để kết luận những trạng thái downstream không được quan sát.

### 13.4. Security officer không cần toàn bộ nội dung logs

Bản thân việc điều tra có thể tạo copy. Quy tắc:
- Alert chứa finding refs, data class, scope, actor, count, outcome.
- Raw forensic evidence, nếu thật cần, trong vault được kiểm soát.
- Access đến evidence dùng case/approval/JIT và audit.
- Không paste customer CSV/PII vào tickets/channels rộng quyền.
- Bounded retention, location và downstream processor review.

### 13.5. Mất telemetry cũng là finding

Nếu database audit hoặc cloud control-plane logs bị disable, có thể tạo **coverage gap**; không kết luận zero incidents. Security officer yêu cầu **source health/ingestion lag/schema rejection/coverage reporting**, tránh “dashboard xanh” vì đầu vào đã chết.

## 14. Encryption, KMS, secrets và privileged controls

### 14.1. Nhiệm vụ ở mức chuẩn và assurance

Security officer giúp xây security baseline cho:
- TLS/mTLS vận chuyển.
- Encryption at rest/in use considerations.
- Key management lifecycle.
- Key admin vs decrypt user separation.
- Credential rotation/revocation.
- Secret management, leakage response.
- Backup/restore key access.
- Cross-account/cross-region grants.
- Audit and incident readiness.

Engineering/platform thực thi key policies trong sản phẩm thực; Security officer kiểm tra **effective permissions**.

### 14.2. Encryption không thay data minimization

Storage encrypted nhưng vendor workload được decrypt plaintext vẫn có thể thấy dữ liệu. Một cloud admin có quyền restore snapshot + KMS decrypt có thể tạo đường truy cập ngoài app RLS. Đánh giá **capability chains**, không chỉ ô check “encrypted”.

### 14.3. KMS permission chain

```text
Cloud principal
 -> Role assumption / group inheritance
 -> Object/snapshot read
 -> KMS data-key decrypt grant
 -> Restore/query/export privilege
 -> Plaintext or derived data recipient
```

Một người không có `SELECT` trên production DB vẫn có thể đọc restored snapshot nếu grants phù hợp. Security officer review chuỗi này trong access recertification và threat modeling.

### 14.4. Dual control và break-glass

Tại data asset critical, có thể yêu cầu approval cho:
- New cross-account decrypt grant.
- Snapshot share/restore.
- Key destruction.
- Export unmasked restricted data.
- Emergency admin role.

Trường hợp khẩn cần **bounded TTL, purpose/case, audit, reviewer hậu kiểm**. Không biến approval khẩn thành standing admin vĩnh viễn.

### 14.5. Đánh giá vòng đời khóa

Key rotation và revocation cần căn cứ về data copies, legal hold và recovery; hủy key không tự xóa plaintext đã được tải. Security officer phải bảo đảm decision có owner, evidence và blast-radius analysis.

## 15. DLP, policy enforcement và exception governance

### 15.1. DLP là lớp phát hiện/ngăn bổ trợ

DLP có thể quét transfers, endpoints, cloud objects, email, logs và patterns. Nhưng regex/ML detection có false positives/negatives, data có thể encoded/encrypted, screenshots/caches/subprocessors có thể ngoài visibility. Security officer không được dùng **“không có alert”** làm chứng cứ data sharing an toàn.

### 15.2. Source-side controls ưu tiên

Trước DLP:
- Data contract/field allowlist.
- Tenant/object/actor authorization.
- Purpose/recipient checks.
- Approved export workflow.
- Masking/synthetic/aggregation.
- Token and key least privilege.
- Retention and copy limits.

### 15.3. Exception lifecycle

Một ngoại lệ có thể cần để chạy migration/DR:
1. Requester khai purpose, scope và lý do.
2. Asset/data owner xác nhận cần thiết.
3. Security officer đánh giá threat/control gaps.
4. Privacy/legal tham vấn nếu dữ liệu/flow có nghĩa vụ liên quan.
5. Authorized risk owner chấp nhận residual risk theo appetite.
6. Implementer tạo grant/route có hạn, logging.
7. Tester chứng minh guardrails.
8. Exception hết hạn hoặc được review lại.
9. Thu hồi quyền, xử lý copies và closure evidence.

### 15.4. Không cho exception tự kéo dài vô hạn

Một policy `ignore_dlp=true` hoặc `allow_all_exports=true` vĩnh viễn là thiết kế không có ranh giới. Exception nên có **actor, data product, purpose, fields/rows, destination, time, approver, risk ref, expiry, evidence**. Rule violation khác phải tiếp tục hoạt động.

### 15.5. False positive handling

Nếu DLP chặn nhầm synthetic test fixture, có thể điều chỉnh rule hoặc scoped exemption. Nhưng reviewer không nên suppress tất cả `PERSONAL_CONTACT` của một vendor vì một false positive. Cần **synthetic regression** cho cả legitimate và abuse patterns.

## 16. Threat modeling và security risk assessment

### 16.1. Security officer phải nối risk với data flow

Một threat model tập trung vào:
- Assets và data classification.
- Actors/trust boundaries.
- Identity/tenant/purpose conditions.
- Read/write/export/restore/decrypt paths.
- Data copies/backups/logs.
- Processors/subprocessors/locations.
- Failure/replay/incident conditions.
- Authorization and retention guards.
- Evidence and unknowns.

### 16.2. Ví dụ data flow

```mermaid
flowchart TD
    A[Customer input] --> B[Spring Boot API + purpose check]
    B --> C[(Tenant-scoped primary DB)]
    C --> D[Approved delivery projection]
    D --> E[Carrier processor]
    C --> F[Warehouse and analytics]
    B --> G[Safe log/trace pipeline]
    C --> H[Backup and DR vault]
    I[Support case JIT] --> C
    J[AI assistant tools] --> I
    K[Data owner / security / privacy controls] -.-> B
    K -.-> D
    K -.-> F
    K -.-> H
```

### 16.3. Threat scenarios

| Scenario | Root cause | Security officer cần kiểm tra |
|---|---|---|
| Carrier đọc shipment không được giao | BOLA/IDOR | Object+tenant authorization |
| Support export full CRM | Standing broad rights | JIT/case/bulk export controls |
| APM ghi access token | Raw logging | Safe telemetry allowlist |
| KMS key grant cho external account | IAM drift | Effective grant audit/SoD |
| SaaS processor thêm AI model | New data flow | Purpose, fields, provider review |
| Backup restore hồi sinh deleted record | Lifecycle mismatch | Deletion-ledger reconciliation |
| CI dùng production data | Provenance/segregation | Synthetic-first policy |
| Data field mới auto gửi xuống BI | Schema drift | Contract gates |

### 16.4. Risk severity phải có ngữ cảnh

Một privileged account có thể đọc 1 triệu rows **chưa chứng minh nó đã làm vậy**. Một file 2 KB chứa credential đã gửi tới external recipient có thể nghiêm trọng hơn 2 GB synthetic data. Risk xem capability, actual observation, classification, scope, destinations, controls và recoverability.

### 16.5. Risk acceptance không có nghĩa risk đã mất

Nếu high-risk vendor không cung cấp internal support logs, owner có thể chấp nhận residual risk theo process với compensating controls. Security officer ghi `UNVERIFIED_VENDOR_PATH` và review trigger, không đổi evidence status thành PASS chỉ vì đã ký exception.

## 17. Security officer trong secure SDLC và change management

### 17.1. Shift-left theo dữ liệu

Security officer phối hợp engineering xây **gates sớm**:
- New data product requires owner/purpose/classification.
- New fields require necessity and retention review.
- Restricted field không tự xuất vào logs/telemetry.
- API response uses explicit DTO allowlist.
- New processor destination requires review.
- New OAuth/AI tool scope requires approvals.
- DB/backup/key grants need least privilege checks.
- Unscannable/unknown data classes trigger review.

### 17.2. Không duyệt mọi commit thủ công

Một Security officer ký từng pull request sẽ trở thành bottleneck và tạo tâm lý “chờ security approve”. Thay bằng:
- Policy templates and pre-approved patterns.
- Automated checks với test evidence.
- Risk-tiered review thresholds.
- Clear exceptions/escalations.
- Periodic independent sampling/assurance.
- Human review cho high-impact/new processing.

### 17.3. Data contract versioning

Khi schema v2 thêm `private_support_note`, build/test nên kiểm tra:
- Field chưa có classification/purpose.
- API/SaaS export projection không auto mở rộng.
- Log serializers không gửi raw value.
- Retention/deletion paths xử lý copy.
- Model prompts/tools không nhận field mới theo default.

Security officer xem evidence và đặt rule; engineering implement.

### 17.4. Test data governance

Production-derived data có thể vẫn identifiable dù được masking. Security officer yêu cầu provenance, synthetic-first, no external test endpoint, CI artifact TTL, DLP/secret scans và cleanup. Không dùng vài real customer records để “test security negative path”.

### 17.5. Change drift

Security posture có thể đổi khi cloud provider API, vendor SaaS settings, processor subprocessors, backup region hay IAM role inheritance thay đổi. Triggers cần nằm trong **change register + event-driven revalidation**, không chờ annual audit.

## 18. Detection, SOC và bulk access governance

### 18.1. Security officer thiết kế mục tiêu phát hiện

Security officer phối hợp SOC xác định:
- Sensitive data products/fields.
- Allowed human/service jobs.
- Bulk read/export thresholds theo scope.
- Cross-tenant/cross-case attempts.
- Unapproved destination/new region.
- KMS grant/snapshot share/restore.
- DLP findings.
- Telemetry source health.
- Low-and-slow accumulation.
- Exception overrides và expiry.

### 18.2. Alert không phải bằng chứng vi phạm

- `1000 rows scanned` khác `1000 rows returned`.
- SQL `SELECT COUNT(*)` có thể scan nhiều nhưng trả một aggregate.
- Snapshot shared khác restored/decrypted.
- API `ALLOW` khác actual read completed.
- Vendor ACK deletion khác all copies erased.

Security officer phải thúc đẩy **evidence semantics** và tránh phóng đại trong incident report.

### 18.3. Soc workflow và người ra quyết định

```text
ALERT_CANDIDATE
 → SOURCE_AND_MEASUREMENT_VALIDATED
 → CONTEXT_REVIEWED
 → BENIGN_IN_SCOPE / POLICY_DEVIATION / INCIDENT_SUSPECTED
 → CONTAINMENT_APPROVED
 → DATA_AND_COPY_SCOPE_RECONCILED
 → REMEDIATION_VERIFIED_IN_SCOPE
 → CLOSED_WITH_EVIDENCE_AND_UNKNOWNS
```

SOC triage/technical incident owner vận hành; Security officer giám sát policy/risk, phối hợp data owner/privacy/legal; formal incident commander quyết định theo charter.

### 18.4. Không để noise biến thành blind spot

Một nightly backup 2 TB có thể legitimate, nhưng exception chỉ trong identity/job/destination/time envelope. Nếu job gửi restricted field sang unapproved region, vẫn alert; không cho `ignore_all_alerts_for_backup` vô hạn.

### 18.5. Tính công bằng của employee monitoring

Anomaly alerts về nhân viên cần purpose tương xứng, privacy review, human interpretation và process phản biện. Không dùng một anomaly score không kiểm định làm bằng chứng động cơ hoặc cơ sở kỷ luật tự động.

## 19. Incident leadership và phối hợp với privacy/legal

### 19.1. Ai làm gì khi có sự cố?

Một incident response charter nên phân biệt:
- **Incident commander:** điều phối ưu tiên, action sequence.
- **SOC:** phát hiện/triage/investigate.
- **Platform/engineering:** contain, patch, revoke, restore.
- **Data owner:** xác định affected data products, subjects, business impact.
- **Security officer:** security risk, technical control assessment, assurance/evidence.
- **Privacy/legal:** đánh giá nghĩa vụ liên quan tới chủ thể dữ liệu, transfer/notification/hold.
- **Communications/vendor manager:** thông tin cho external recipients/providers theo approval.
- **Risk leadership:** exception/broad-impact decisions.

### 19.2. Mẫu runbook tám bước

1. Xác minh finding, nguồn event/credibility, data class.
2. Phân tích actor, effective permissions, resource/tenant/subject scope.
3. Contain new exposure theo authority, bảo vệ operations và recovery.
4. Preserve safe evidence, không copy raw customer data qua channel chung.
5. Map primary, cache, logs, backups, exports, SaaS/AI/subprocessors.
6. Security/privacy/legal review obligations and stakeholders.
7. Fix root cause, revoke grants, downstream copy remediation.
8. Close with verified scope, gaps, owner và review triggers.

### 19.3. Thông báo pháp lý không phải một công thức chung

Nghĩa vụ thông báo cho authorities/individuals phụ thuộc loại dữ liệu, lãnh thổ, luật, hợp đồng và facts. Security officer cung cấp technical facts/timeline/data counts với chất lượng evidence rõ, **không tự xác định deadlines hay kết luận vi phạm luật** nếu chưa có legal/privacy assessment.

### 19.4. Emergency action vs evidence preservation

Có thể cần revoke compromised token ngay, nhưng không tự hủy backup key dùng chung nếu điều đó phá business continuity/forensics. Dùng approved emergency processes; giữ evidence refs/chain of custody theo scope và privacy.

### 19.5. Báo cáo điều đã biết và điều chưa biết

Nếu cloud audit xác nhận snapshot **đã share** nhưng chưa thấy restore/query, báo `SHARE_CONFIRMED` và `PLAINTEXT_READ_UNVERIFIED`; không ghi “toàn bộ database đã bị đánh cắp”. Nếu log source missing, ghi coverage gap.

## 20. Risk exceptions, residual risk và quyết định có thẩm quyền

### 20.1. Exception không đồng nghĩa waive all controls

Ví dụ migration cần xuất 500k records qua approved ETL:
- Data owner cần xác minh business necessity.
- Security officer đánh giá permissions, fields, destination, encryption, logging, TTL.
- Privacy/legal review relevant obligations.
- Authorized risk owner chấp thuận residual risk theo charter.
- Engineering thực hiện approved scope.
- SOC theo dõi actual event.
- Cleanup/retention owner verify copies.

### 20.2. Exception request mẫu

```yaml
exception_ref: EXC-DATA-TEST-020
state: REVIEW_REQUIRED
requester_ref: migration_lead_test
business_owner_ref: delivery_data_owner
scope:
  data_product_ref: assigned_delivery_projection_v2
  data_class_ref: PERSONAL_DELIVERY_CONTACT
  action: APPROVED_BULK_EXPORT
  tenant_scope_ref: TENANT-TEST-A
  destination_ref: controlled_migration_vault_test
  duration_ref: MIGRATION-WINDOW-TEST-01
justification_ref: migration_business_case_test
security_review:
  reviewer_ref: security_officer_test
  residual_risks:
    - temporary_plaintext_in_approved_execution
    - vendor_download_copy_lifecycle
  required_controls:
    - source_field_allowlist
    - destination_policy
    - JIT_export_grant
    - safe_audit
    - export_cleanup_verification
privacy_legal_review_ref: pending
risk_acceptor_ref: not_yet_assigned
effective_permission_granted: false
expiry_ref: pending
status: illustrative_only
```

Đây là **schema mô phỏng**, không phải một approval thực. Không dựa vào property `risk_acceptor_ref` do caller nhập để bypass authorization.

### 20.3. Cần có expiry/review và evidence

Một exception phải:
- Narrowly scope identity/asset/field/tenant/action/recipient/time.
- Có owner, approver và version.
- Được revalidate khi job thực thi.
- Không override hard regulatory/security controls ngoài authority.
- Có audit và effectivity checks.
- Có rollback/revocation.
- Có verification copy lifecycle/cleanup.
- Có hậu kiểm và communication.

### 20.4. Conflict resolution

Nếu data owner cho phép export nhưng Security officer phát hiện unapproved recipient và legal/privacy giữ lại vì assessment, **không tự cho phép export chỉ vì business approval**. Decision matrix cần explicit denial/escalation precedence và named authority; tránh “người approve nhanh nhất thắng”.

### 20.5. Risk register là tài liệu sống

Ghi `asset, classification, threat, likelihood assumptions, impact, existing controls, risk owner, mitigation, exception state, due date, evidence, re-review trigger`. Một risk status `ACCEPTED_WITH_EXPIRY` không tự mang nghĩa technical control PASS.

## 21. Security officer và cơ chế báo cáo/escalation

### 21.1. Khi nào cần escalation?

Các tình huống quan trọng: high-risk data assets không có owner; unauthorized cross-tenant read/export; privileged/KMS grants không được review; logs chứa raw credentials; restricted fields chưa phân loại; SaaS/AI vendor xử lý ngoài purpose; retention/deletion/backup gaps kéo dài; security exceptions quá hạn; detection source mất telemetry; business owner không khắc phục risk đã được challenge.

Security officer **xác minh impact và quality của evidence** trước khi escalation, không coi mọi missing tag là incident nghiêm trọng. Quy trình báo cáo phải có named decision authority và escalation path khi conflict of interest.

### 21.2. Báo cáo một risk phải có cấu trúc

| Trường | Ý nghĩa |
|---|---|
| Finding ref, timestamp, source | Có thể truy lại sự kiện và nguồn |
| Asset, class, tenant/subject scope | Dữ liệu gì bị ảnh hưởng |
| Potential vs confirmed exposure | Không phóng đại bằng chứng |
| Business owner/technical owner | Ai chịu trách nhiệm xử lý |
| Existing controls and failures | Nguyên nhân và mitigations |
| Residual impact, severity, urgency | Ưu tiên theo rủi ro |
| Approved exception / expiry | Risk được nhận theo authority nào |
| Remediation, due date, tester | Action và verification |
| Known/unknown copies | Không bỏ sót downstream lifecycle |
| Next decision/escalation | Ai phải hành động tiếp |

### 21.3. Independence và không che giấu findings

Một reviewer có thể chịu áp lực ký security release để đạt KPI. Charter cần đường escalation được bảo vệ, review độc lập và quyền báo cáo những control gaps trọng yếu. Tổ chức phải tránh cơ chế **“không báo rủi ro thì metric xanh”**.

### 21.4. Nói đúng giới hạn quan sát

Nếu scanner không có quyền ở cloud account B, báo **UNVERIFIED SOURCE COVERAGE**, không ghi zero findings. Nếu vendor trả lời “đã xóa”, báo vendor-reported state và targets chưa xác minh, không ghi all copies deleted.

## 22. Governance metrics mà Security officer cần theo dõi

### 22.1. Các metric điều hành

| Metric | Đơn vị/định nghĩa | Cảnh báo diễn giải |
|---|---|---|
| Inventory verification coverage | Verified / known eligible assets | Không chứng minh unknown universe |
| Classification completeness | Current labeled fields / expected known fields | Field-level/schema drift vẫn cần review |
| Purpose coverage | Reviewed processing activities / known activities | Không tự thay legal basis |
| Owner recertification | Current accountable owners / eligible assets | Tag ≠ attestation |
| Retention/control coverage | Evidence current / required datasets/copies | Policy ref ≠ enforcement |
| Privileged grant review | Grants recertified / grants due | Cần effective permissions |
| Open risky exceptions | Active overdue/high impact count | Accepted risk ≠ control PASS |
| Unapproved data flows | Observed and verified policy deviations | Source coverage may be partial |
| Bulk access alerts | Alerts/cases by actual outcome | Alert ≠ exfil |
| Safe logging coverage | In-scope sink schemas tested / expected sinks | Không lưu raw findings vào SIEM |
| Processor/subprocessor review | Current paths approved / known paths | Internal vendor copies may be unknown |
| Copy/deletion verification | Targets verified / known targets | Downstream unknowns tách riêng |
| Security control freshness | Current evidence / required controls | Source health và policy version |
| High-risk backlog | Age and count of critical gaps | Aggregate average che rủi ro |

### 22.2. Mẫu số trung thực

Một dashboard báo `100/100 records classified` chỉ chứng minh trong catalog. Security officer phải yêu cầu **scope, canonical population, independent discovery, source health, unknown/unscannable/stale và last verified**. Khi scanner mới phát hiện thêm shadow assets, tỷ lệ có thể giảm dù visibility đã tốt lên.

### 22.3. Không quản lý chỉ bằng score

99% classified fields không tự giảm rủi ro của một restricted credential dataset chưa có owner. Báo **critical uncovered assets** và due dates cạnh risk-weighted scores. Không coi Security officer thành công vì approve nhanh nhiều tickets.

### 22.4. Periodic và event-driven

Ngoài review theo kỳ, các triggers như schema field mới, AI/SaaS provider, cross-region backup, key grant, DLP finding, incident, retention change phải khởi tạo review theo mức risk; không chờ annual assessment.

## 23. Policy-as-code và versioned governance evidence

### 23.1. Từ policy tới enforcement

```text
Approved security policy and risk appetite
  → Data catalog/classification/purpose contracts
  → Machine-readable rules and reviewer authority
  → API/IAM/DB/KMS/export/logging configuration
  → Negative/positive tests
  → Safe runtime audit and evidence
  → Exceptions, recertification, remediation
```

Một YAML trong repository **không tự enforce** nếu thiếu trusted actor identity, policy evaluator, integrations và evidence về actual configuration.

### 23.2. Đồng bộ artifact versions

Cần liên kết:
- Security officer charter version.
- Data class/label taxonomy.
- Data product/schema version.
- Purpose/recipient registry.
- IAM and key policy.
- Logging/retention/deletion policy.
- Security reviewer/approver authority version.
- Risk/exception status and expiry.
- Actual test/evidence release ref.

Một approval v2 cho shipping DTO không tự áp cho schema v3 nếu có thêm sensitive field.

### 23.3. Rule precedence

Hard denies (wrong tenant/forbidden field/unapproved recipient/incident freeze) phải được đánh giá độc lập với approved job hoặc business grant. Chỉ một exception có authority/TTL và explicit policy mới có thể ảnh hưởng các decision paths được phép, không phải `approved=true` từ caller.

### 23.4. Change control cho chính security policy

Thay threshold DLP, nới field allowlist, đổi service roles hay bỏ audit source có thể giảm assurance. Security officer review diff/risk, engineering thực thi, independent reviewer test, và người có authority approve theo charter.

## 24. Security architecture review và governance forum

### 24.1. Trigger architecture review

- New restricted data product, tenant-bound API.
- New vendor/processor/AI endpoint/subprocessor.
- Large data lake/export/CDC backfill.
- New cross-account KMS/DR privileges.
- New log or monitoring sink receiving personal data.
- Significant retention/deletion infrastructure changes.
- Cross-region processing and remote support.
- New sensitive category or derived data.

### 24.2. Review packet

Một feature/data flow review nên có **purpose/necessity, source fields/class, owner, recipient/region, trust boundaries, effective identity/permissions, copies/retention, threat model, security tests, open gaps, exception/approval refs**.

### 24.3. Security review không tự chứng minh runtime đúng

Một sơ đồ tenant isolation không chứng minh thiếu BOLA/IDOR đã được sửa. Yêu cầu synthetic cross-tenant tests, effective DB/role tests, file/backup IAM checks, safe logging and deletion restore reconciliation.

### 24.4. Templates giảm bottlenecks

Approved secure patterns cho scoped DTO, safe audit, JIT support, tokenized identifiers, backup vault, webhooks, export workflows giúp giảm manual review; Security officer tập trung unknown/high-impact changes, không ký từng commit.

### 24.5. “Meeting attended” không đồng nghĩa approval

Nếu thiếu owner/data classification/evidence, ghi `REVIEW_REQUIRED`, decision owner và outstanding gates. Meeting notes không tự là grant, không thay legal/privacy review.

## 25. Awareness và security enablement

### 25.1. Đào tạo theo chức năng

| Nhóm | Nội dung thiết thực |
|---|---|
| Product/data owners | Purpose, necessity, retention and exception ownership |
| Developers | Source-side field minimization, tenant auth, safe logs |
| Data engineers | CDC/backfills, BI exports, snapshots and deletion copies |
| Support | JIT case-scoped access, no raw ticket attachments |
| Cloud/platform | IAM/KMS/DR/backup SoD, credential lifecycle |
| SOC | Evidence semantics, privacy-safe triage |
| QA | Synthetic test fixtures, no production dumps |
| Procurement/vendor manager | Processor/subprocessor and offboarding |
| Leadership | Risk appetite, open critical gaps and escalation |

### 25.2. Đo hiệu quả thay vì chỉ attendance

Một tỷ lệ 100% nhân viên hoàn thành khóa học không chứng minh data governance đã đạt. Đo số incidents lặp do raw logging, schema changes được review trước release, time-to-remediate missing owner và chất lượng exception decisions.

### 25.3. Khuyến khích phát hiện sớm

Security officer cần tạo kênh báo lỗi cấu hình/overcollection và hỗ trợ teams sửa, tránh văn hóa giấu incident vì sợ bị quy trách nhiệm cá nhân. Nên gắn training với examples và regression tests.

## 26. Assurance độc lập và audit preparation

### 26.1. Evidence tiers

| State | Chứng minh trong phạm vi | Chưa chứng minh |
|---|---|---|
| `DOCUMENTED` | Có policy/contract | Đã enforce |
| `CONFIGURED` | Setting/role hiện hữu | Runtime không bypass |
| `NEGATIVE_TESTED` | Một denied path đã test | Mọi path khác an toàn |
| `OBSERVED_EFFECTIVE` | Operation có evidence | External copies không tồn tại |
| `LIFECYCLE_VERIFIED` | Named copy targets/restore checks | Global physical erasure |
| `UNVERIFIED` | Thiếu evidence | Dữ liệu chưa/đã bị đọc |

### 26.2. Không dùng screenshot thay kiểm chứng

Screenshot “encrypted” không cho thấy KMS grants, restore roles hay raw plaintext đã được tải. Security officer nên yêu cầu **actual effective permissions, runtime behavior, safe audit/config version và specific test scope**, thay vì một tệp hình thiếu thời điểm.

### 26.3. Independence theo mức risk

Nếu Security officer vừa viết control, vừa cấu hình và tự ký PASS, cần peer/independent reviewer cho high-impact actions. Tổ chức nhỏ có thể dùng review chéo; internal audit độc lập không nên là bộ phận thực thi hằng ngày mà họ phải đánh giá.

### 26.4. Evidence cũng cần bảo vệ

Asset paths, employee IDs, incident timelines, IAM permissions, cloud accounts và samples đều có thể nhạy cảm. Lưu safe evidence refs, restricted vault, audit-of-audit, retention/hold; không sao chép full production dataset vào audit package.

## 27. Segregation of duties, independence và đạo đức

### 27.1. Tách bốn chức năng khi risk cao

1. **Requester** cần dữ liệu/quyền.
2. **Approver** có authority/risk ownership.
3. **Implementer** thay configuration/code.
4. **Verifier** kiểm tra chính việc triển khai đó.

Trong tổ chức nhỏ có thể kiêm nhiệm, nhưng phải đánh giá conflict, compensating dual approval và hậu kiểm.

### 27.2. Anti-pattern

Security officer giữ cloud root, tự share snapshot, tự cấp KMS decrypt, tự suppress alerts, tự ký exception, tự đóng case. Dù không có attacker, mô hình này không có oversight độc lập.

### 27.3. Pattern đúng hơn

Data owner đưa purpose; Security officer review policy/risk; authorized risk owner approve exception; cloud engineer implement narrow grant; independent tester kiểm tra; SOC monitor actual use; expiry/revoke và review artifacts có evidence.

### 27.4. Ethics và proportionality

Security officer có thể thấy metadata hành vi nhân viên/khách hàng, nhưng phải giới hạn theo purpose, lawful organizational policy, privacy rules và proportionality. “Security reviewer” không mặc nhiên được truy cập mọi case, salary, health note hay customer identities.

### 27.5. Alternate escalation

Nếu risk owner hoặc cấp quản lý trực tiếp có conflict, cần committee/alternate path. Requirements về privacy officer independence theo jurisdiction không tự áp nguyên xi cho mọi Security officer; legal/compliance xác nhận role-specific obligations.

## 28. Governance event-driven và revalidation

### 28.1. Trigger matrix

| Change | Kiểm soát | Người phối hợp |
|---|---|---|
| New restricted field | Schema/classification/purpose review | Data owner, SO, engineering |
| New SaaS/OAuth connector | Recipient/location/scope assessment | Procurement, SO, privacy |
| New AI model/tool | Context minimization and tool permissions | Product, SO, privacy |
| New region/backup | Restore/key/retention review | Platform, SO |
| New privileged token | JIT, least privilege, expiry | IAM owner, SO |
| New log sink | Redaction and retention | Observability, SO |
| New data deletion request | Copy targets and ledger | Privacy, data owner, engineering |
| Audit source unavailable | Coverage gap incident/ticket | SOC, SO, platform |
| Expired risk exception | Revoke or re-approve by authority | Owner, risk authority |

### 28.2. Revalidate at use time

Một export được approve trước khi schema đổi không được chạy sau đó dựa vào old grant mà bỏ qua new sensitive fields. Với async batch/signed downloads/JIT support cần check effective policy khi thực thi và khi phát hành output.

### 28.3. Decision lifecycle

```text
REQUESTED
 → CONTEXT_COMPLETE
 → SECURITY_REVIEWED
 → PRIVACY_LEGAL_REVIEW_IF_REQUIRED
 → AUTHORIZED / DENIED / RISK_EXCEPTION_PENDING
 → IMPLEMENTED_WITH_VERSION
 → TECHNICALLY_VERIFIED
 → MONITORED
 → EXPIRED / REVOKED / CLOSED
```

Các trạng thái này tách **security reviewed** khỏi **business/risk/legal approved** và **actually enforced**. Không để caller đặt `review_status=APPROVED` như proof.

## 29. YAML Security officer charter và release gate

### 29.1. Mẫu charter

```yaml
charter_ref: SECURITY_OFFICER_DATA_PROTECTION_V3
version: 3
status: illustrative_only
organization_scope_ref: business_platform_test
appointed_role_ref: appointed_security_officer
appointing_authority_ref: security_leadership
reports_to_ref: security_risk_committee

mission:
  - maintain_data_security_baseline
  - review_high_risk_security_controls
  - challenge_unverified_assurance
  - escalate_unresolved_data_risks
  - coordinate_incident_security_assessment

data_scope:
  - personal_contact
  - financial_sensitive
  - credentials
  - confidential_business
  - derived_behavioral
technical_surfaces:
  - api_and_database
  - storage_and_backup
  - cache_and_event_stream
  - logging_and_telemetry
  - vendor_saas_and_ai
  - dev_test_ci_data_copies

decision_rights:
  request_evidence: allowed
  raise_release_gate_issue: policy_bound
  initiate_incident_triage: allowed
  self_approve_high_risk_exception: forbidden
  self_grant_global_data_reader: forbidden
  override_privacy_legal_decision: forbidden
  execute_emergency_revoke: named_runbook_only

interfaces:
  data_owner_ref: business_data_owner_register
  privacy_legal_ref: privacy_review
  implementation_ref: engineering_platform
  risk_acceptor_ref: appointed_risk_authority
  independent_verifier_ref: assurance

evidence:
  default_view: METADATA_ONLY
  raw_data_access: CASE_SCOPED_SEPARATE_APPROVAL
  audit_reviewer_access: true
  retention_ref: governance_evidence_policy

separation_of_duties:
  no_self_request_approve_verify: true
  high_risk_conflict_review: required
  exception_expiry: mandatory
```

Đây chỉ là data model. Không tự cấp IAM privileges hay bổ nhiệm người vào chức vụ thực.

### 29.2. Data product release policy

```yaml
release_gate_ref: DATA_PRODUCT_RELEASE_V2
status: illustrative_only
data_product_ref: support_case_minimized_v2
mandatory:
  - current_data_owner_purpose
  - approved_classification_and_field_allowlist
  - tenant_case_authorization
  - reviewed_recipient_destination
  - safe_logging_test
  - retention_and_copy_map
  - valid_business_and_security_decision
  - privacy_legal_review_if_applicable
  - current_policy_version
deny_when:
  - unknown_sensitive_field
  - unapproved_recipient
  - cross_tenant_scope
  - expired_approval
  - active_incident_freeze
exception:
  security_officer_self_approve: false
  risk_acceptor_ref: authorized_risk_owner
  revalidate_at_execution: true
```

`deny_when` là mô tả mong muốn; actual engine phải có identity verification, runtime context và tests. Không dùng YAML như “bằng chứng” hệ đã enforce.

## 30. Spring Boot: tách security review khỏi quyết định release

Các đoạn code sau là **pseudocode Java/Spring Boot mang tính giáo dục**; production cần cấu hình Spring Security, persistence, transaction, IdP/actor binding, reliable audit, tenant/field checks và tests.

### 30.1. Decision model

```java
enum ReleaseDecision {
    ALLOW_APPROVED_SCOPE,
    DENY_CROSS_TENANT,
    DENY_UNKNOWN_CLASSIFICATION,
    DENY_UNAPPROVED_RECIPIENT,
    DENY_EXPIRED_APPROVAL,
    DENY_INCIDENT_FREEZE,
    REVIEW_REQUIRED
}

record ReleaseContext(
    String dataProductRef,
    String tenantScopeRef,
    String purposeRef,
    String recipientRef,
    String schemaVersion,
    String policyVersion
) {}
```

### 30.2. Người review phải có identity và authority

```java
interface GovernanceAuthority {
    boolean isSecurityReviewer(TrustedActor actor, ReleaseContext context);
    boolean conflictsWithRequester(TrustedActor actor, ReleaseContext context);
    boolean isRiskApprover(TrustedActor actor, ReleaseContext context);
}

record SecurityReviewRecord(
    String reviewRef,
    String reviewerRef,
    String dataProductRef,
    String policyVersion,
    String evidenceRef,
    String status
) {}
```

`TrustedActor` phải đến từ authenticated trusted context, không lấy `reviewer_ref` do JSON body gửi vào.

### 30.3. Security review chỉ là một gate

```java
public SecurityReviewRecord review(
    TrustedActor reviewer,
    ReleaseContext context,
    String evidenceRef
) {
    if (!authority.isSecurityReviewer(reviewer, context)) {
        throw new AccessDeniedException("REVIEWER_SCOPE_DENIED");
    }
    if (authority.conflictsWithRequester(reviewer, context)) {
        throw new AccessDeniedException("INDEPENDENT_REVIEW_REQUIRED");
    }

    boolean evidencePass = evidenceService.currentAndValid(
        context, evidenceRef);

    return reviewRepository.record(
        reviewer, context, evidenceRef,
        evidencePass ? "SECURITY_CRITERIA_REVIEWED" : "REVIEW_REQUIRED"
    );
    // Does not grant data access or waive legal/business review.
}
```

### 30.4. Enforcement khi external release

```java
public ReleaseDecision decide(
    TrustedActor caller,
    ReleaseContext context
) {
    if (!tenantPolicy.allowed(caller, context.tenantScopeRef()))
        return ReleaseDecision.DENY_CROSS_TENANT;
    if (!classification.currentAndComplete(context))
        return ReleaseDecision.DENY_UNKNOWN_CLASSIFICATION;
    if (!recipientPolicy.approvedForPurpose(context))
        return ReleaseDecision.DENY_UNAPPROVED_RECIPIENT;
    if (incidentPolicy.activeFreeze(context))
        return ReleaseDecision.DENY_INCIDENT_FREEZE;
    if (!approvalRegistry.currentAndBoundToVersion(context))
        return ReleaseDecision.DENY_EXPIRED_APPROVAL;
    if (!securityEvidence.currentForScope(context))
        return ReleaseDecision.REVIEW_REQUIRED;

    return ReleaseDecision.ALLOW_APPROVED_SCOPE;
}
```

**Quan trọng:** Một decision ALLOW trong service không bảo đảm output đã được field-filter, KMS permission đúng, vendor giữ data đúng retention hoặc backup copies đã xóa. Tests phải kiểm tra actual repository, serialization, file/backup routes và downstream permissions.

### 30.5. Phản hồi an toàn

```json
{
  "review_ref": "GOV-REVIEW-TEST-025",
  "security_state": "SECURITY_CRITERIA_REVIEWED",
  "business_approval_state": "PENDING",
  "privacy_legal_state": "SEPARATE_REVIEW",
  "actual_release_state": "NOT_EXECUTED",
  "policy_version": "GOV-GATE-V3"
}
```

Không đính raw customer records/credentials/signed URLs vào governance response. Reviewer metadata cũng cần IAM và bounded retention.

### 30.6. Negative tests

- Caller tự khai `reviewer_ref=security_officer` nhưng không có role → deny.
- Security officer vừa là requester vừa approve high-risk exception → SoD deny.
- Approval schema v2 nhưng output schema v3 có new sensitive field → deny/review.
- Business owner approved, recipient unapproved → deny.
- Incident freeze active → deny theo rule.
- Reviewer evidence expired → not PASS.
- Wrong tenant case → deny trước source data read.
- Review tick xanh nhưng underlying IAM grant quá rộng → assurance failure.
- Safe audit không có raw phone, payment refs, access tokens.

## 31. Risk register: 60 kịch bản về Security officer role

Các kịch bản là **giả định để thực hành đánh giá**, không phải phát hiện thật. Với mỗi risk, Security officer cần ghi asset/purpose/classification, control owner, likelihood assumptions, potential vs observed impact, evidence, remediation và người có quyền chấp nhận residual risk.

### 31.1. Charter, authority, RACI và segregation of duties

| ID | Kịch bản | Root cause | Cần kiểm tra |
|---|---|---|---|
| **SO-R01** | Công ty có tên Security officer nhưng không có charter | Nominal appointment | Scope/mandate/appointment evidence |
| **SO-R02** | SO bị coi mặc định là DPO | Role/legal conflation | Privacy/legal role assessment |
| **SO-R03** | SO nhận toàn bộ responsibility của data owners | Ownership vacuum | Named business data owners |
| **SO-R04** | SO có root access mọi cloud account để làm audit | Overprivilege | Metadata-first least privilege |
| **SO-R05** | SO tự request, approve, implement, verify high-risk grant | No SoD | Independent approver/tester |
| **SO-R06** | Product owner tự phê duyệt exception vượt risk appetite | Unclear authority | Delegated risk owner/committee |
| **SO-R07** | Một activity có ba Accountable trong RACI | Diffuse accountability | One explicit decision owner |
| **SO-R08** | SO bị cấm escalation findings trái KPI release | Independence pressure | Escalation channel/protection |
| **SO-R09** | Không có deputy khi SO nghỉ dài hạn | Single-person dependency | Coverage/delegation plan |
| **SO-R10** | Không recertify role khi restructuring | Charter drift | Role/IdP authority review |
| **SO-R11** | SO được xem raw payroll/health data chỉ vì chức danh | Need-to-know violation | Restricted evidence access |
| **SO-R12** | Audit của SO do chính SO làm mà không có review | Self-certification | Independent assurance |
| **SO-R13** | “Security APPROVED” được coi legal approval | Workflow conflation | Separate privacy/legal gates |
| **SO-R14** | API caller gửi reviewer ID giả trong JSON | Spoofed authority | Trusted identity and authorization |
| **SO-R15** | Emergency revoke được dùng để xóa recovery keys | Unlimited break-glass | Bounded authority/BCP review |

### 31.2. Classification, minimization, access và data products

| ID | Kịch bản | Root cause | Cần kiểm tra |
|---|---|---|---|
| **SO-R16** | Team collect date of birth “phòng khi cần” | Purpose not challenged | Necessity/alternatives review |
| **SO-R17** | Field mới mặc định PUBLIC do classifier không biết | Fail-open unknown | Schema/classification gates |
| **SO-R18** | Classification tag có nhưng IAM không enforce | Paper policy | Runtime policy/negative tests |
| **SO-R19** | Masking chỉ che bằng CSS | UI-only mask | Source/server output filtering |
| **SO-R20** | Support engineer đọc mọi tenant | Missing BOLA/ABAC | Case/tenant authorization |
| **SO-R21** | Read-only DB role export toàn CRM | SQL-read vs export confusion | Effective DB permissions |
| **SO-R22** | SO ký IAM review nhưng không xem role inheritance | Superficial attestation | Effective grant chain |
| **SO-R23** | KMS key admin tự grant decrypt | Key SoD gap | Key/grant dual control |
| **SO-R24** | Backup writer restore DB vào account cá nhân | Cloud control-plane bypass | Destination and restore policy |
| **SO-R25** | Business approval tự mở scope sang new recipient | Scope overreach | Versioned purpose/recipient checks |
| **SO-R26** | API serializer tự gửi sensitive field mới | DTO/schema drift | Source field allowlist |
| **SO-R27** | AI tool có quyền arbitrary SQL | Agent tool overpermission | Tool identity/source authorization |
| **SO-R28** | Aggregate nhóm một người bị coi anonymous | Inference risk | Statistical privacy review |
| **SO-R29** | Test fixtures từ production dump bị coi synthetic | Wrong provenance | Test data lineage |
| **SO-R30** | Security review gửi raw customer CSV vào ticket | Evidence overcollection | Safe metadata/evidence vault |

### 31.3. Third-party, logging, retention, incident và lifecycle

| ID | Kịch bản | Root cause | Cần kiểm tra |
|---|---|---|---|
| **SO-R31** | Vendor DPA ký xong được coi security controls PASS | Contract vs enforcement | Technical/vendor assurance |
| **SO-R32** | Vendor thêm AI summarization ngoài purpose | Processing drift | Change/recipient/model review |
| **SO-R33** | Subprocessor mới nhận logs không có register | Onward transfer unknown | Processor chain governance |
| **SO-R34** | Primary SaaS ở region A nhưng backup ở B | Location oversimplified | Full copy/remote support map |
| **SO-R35** | Vendor support dùng shared superuser | Weak attribution | Named JIT identities/session audit |
| **SO-R36** | Support ticket lưu raw PII/signed URLs | Secondary data copy | Minimized diagnostic artifacts |
| **SO-R37** | API logs ghi bearer token | Secrets in telemetry | Safe structured logs |
| **SO-R38** | DLP no alert được coi no data leak | False negatives | Coverage/negative test |
| **SO-R39** | Bulk-access anomaly bị coi confirmed exfil | Evidence overstatement | Decision/transfer semantics |
| **SO-R40** | Source log disabled nhưng dashboard xanh | Monitoring blind spot | Source health alerts |
| **SO-R41** | Retention tag không chạy delete jobs | Declarative-only | Runtime lifecycle tests |
| **SO-R42** | Source DELETE tự đánh dấu vendor copies deleted | Downstream unverified | Per-target copy status |
| **SO-R43** | DR restore hồi sinh deleted subject | Old snapshot state | Deletion ledger reconciliation |
| **SO-R44** | Hủy common KMS key để xóa một file | Recovery harm | Key architecture/hold assessment |
| **SO-R45** | Vendor deletion ACK coi mọi backup đã purge | Evidence inflation | Vendor-specific copy evidence |

### 31.4. Risk exceptions, metrics, evidence và governance drift

| ID | Kịch bản | Root cause | Cần kiểm tra |
|---|---|---|---|
| **SO-R46** | Exception cấp wildcard access vô thời hạn | Poor scope/expiry | Named actor/data/recipient/time |
| **SO-R47** | SO tự duyệt exception do mình request | Conflict of interest | Independent risk approver |
| **SO-R48** | Risk status ACCEPTED tự thành TECHNICAL_PASS | State conflation | Separate evidence status |
| **SO-R49** | Asset unscannable bị loại khỏi KPI | Denominator gaming | Eligible/unknown visibility |
| **SO-R50** | 99% classified nhưng critical secret DB unknown | Aggregate masking | Critical gap count |
| **SO-R51** | Ticket CLOSED làm policy evidence PASS | Workflow confusion | Actual re-test gate |
| **SO-R52** | Scanner mất quyền nhưng “no new findings” | Source unavailable | Health/coverage metric |
| **SO-R53** | Change nới DLP rule không review | Policy drift | Versioned control change |
| **SO-R54** | Incident report không nêu unknown processor copies | Overclaim | Scoped evidence and gaps |
| **SO-R55** | SO phải sign-off mọi commit khiến release tắc | Unscaled process | Automated patterns + risk tiers |
| **SO-R56** | Không ai owner exception sau khi team chuyển | Accountability drift | Recertification/escalation |
| **SO-R57** | Employee behavior alert dùng làm kết luận kỷ luật tự động | Fairness risk | Human review/privacy policy |
| **SO-R58** | SOC evidence vault không có retention | Secondary sensitive store | Vault IAM/TTL/hold |
| **SO-R59** | A compliance certificate được coi cho mọi service | Scope overgeneralization | Product-specific evidence |
| **SO-R60** | Charter nói “mọi dữ liệu đã được bảo vệ” khi thiếu vendor visibility | Unsupported assurance | Coverage map + UNKNOWN |

### 31.5. Risk record YAML

```yaml
risk_ref: SEC-OFFICER-RISK-TEST-020
risk_state: REVIEW_REQUIRED
asset_ref: support_case_data_product_test
data_class_ref: PERSONAL_CONTACT
hypothesis:
  actor: human_support
  weakness: cross_tenant_broad_read_role
  consequence:
    - unrelated_subject_access
    - large_volume_export
    - untracked_vendor_copy
business_owner_ref: support_data_owner
security_review_ref: appointed_security_officer
privacy_legal_review_ref: privacy_reviewer
technical_implementer_ref: support_platform
risk_acceptor_ref: authorized_risk_committee
controls_to_verify:
  preventive:
    - case_scoped_authorization
    - field_projection
    - short_lived_support_identity
  detective:
    - access_audit_metadata_only
    - bulk_read_and_export_monitoring
    - effective_role_review
  corrective:
    - revoke_broad_grants
    - review_downstream_copies
evidence:
  synthetic_negative_test_ref: SO-T020
  observation_state: PENDING
next_review_trigger:
  - support_role_change
  - new_processor
  - incident
status: illustrative_only
```

Một risk record **chưa phải bằng chứng risk tồn tại** và không tự cấp quyền. Trong sản phẩm thật cần discovery/testing để phân biệt hypothesis và observed deviation.

## 32. Case study: Security officer điều phối bảo vệ dữ liệu tại nền tảng thương mại đa tenant

### 32.1. Bối cảnh giả lập

Một nền tảng xử lý giao hàng có:
- Customer/Checkout/Shipping services (Spring Boot).
- PostgreSQL database multi-tenant.
- Redis cache và search index.
- Kafka events/CDC/DLQ.
- Object storage cho proofs, invoices và exports.
- Analytics warehouse và scheduled batch.
- Carrier/payment processors.
- Support SaaS và support agents.
- AI assistant dùng RAG để tóm tắt cases.
- Observability/APM/DLP/SIEM.
- Encrypted DR backups và KMS.
- Staging/CI và synthetic test fixtures.

Một data-product release sắp thêm `recipient_private_note`, đồng thời team support muốn AI tóm tắt ticket và vendor carrier nhận thêm fields.

### 32.2. Hiện trạng rủi ro

1. Product owner nói “note để support tiện”.
2. Chưa ghi purpose/necessity cho field.
3. Schema classification mặc định INTERNAL.
4. Serializer trả full JPA entity.
5. Support vendor có broad `customers:read_all` token.
6. Carrier nhận raw delivery notes, payment and contact.
7. Debug logs chứa raw requests.
8. AI tool đọc toàn CRM thay vì assigned case.
9. SOC chỉ giám sát requests tới `/export`.
10. Retention policy không apply vào Redis/search index.
11. Backup restore không replay deletion ledger.
12. Object signed links được dán vào support tickets.
13. Một unregistered subprocessor nhận monitoring logs.
14. Security officer được yêu cầu “ký approval” trước release nhưng chưa có charter/SoD.
15. Team hứa sau release sẽ giảm data fields.

### 32.3. Mô hình ownership được đề xuất

| Decision/activity | Accountable | Security officer làm gì |
|---|---|---|
| Có cần private note? | Product/data owner | Challenge necessity and abuse |
| Data classification | Data owner với policy | Định nghĩa label/control và review risk |
| Purpose/legal obligations | Data owner + privacy/legal theo authority | Cung cấp evidence và phối hợp |
| API data contract | Engineering/product | Kiểm tra field minimization/tenant guards |
| Vendor sharing | Owner/contract approval | Security control assessment/evidence |
| KMS/backup/log design | Platform owner | Review standards/effective grants |
| Incident containment | Incident commander | Security assessment, escalation, monitoring |
| Exception residual risk | Authorized risk owner | Challenge + conditions, không self-approve |
| Independent assurance | Tester/audit function | Support evidence, tránh self-review |

### 32.4. Governance workflow

```mermaid
flowchart TD
    A[New sensitive field + SaaS/AI request] --> B[Data owner: purpose and necessity]
    B --> C[Inventory and classification update]
    C --> D[Security officer: threat/control review]
    D --> E[Privacy/legal: obligations and transfer review]
    E --> F[Engineering: scoped contracts and controls]
    F --> G[Synthetic negative tests]
    G --> H{Required gates pass?}
    H -->|Yes| I[Authorized release decision]
    H -->|No| J[Remediate or risk exception request]
    J --> K[Independent risk approver]
    K --> G
    I --> L[Monitor, retention, vendor copy tracking]
```

### 32.5. Decision 1 — thu thập field mới hay không?

Security officer yêu cầu business owner trả lời:
- Field phục vụ hoạt động nào?
- Có thể thay bằng note được chọn từ danh sách, không phải free-text?
- Có thể lưu trong scoped support case thay vì mọi order?
- Field có chứa credentials/health/financial information không?
- Có cần đi qua carrier/analytics/AI/logs không?
- Retention hết hạn khi nào và copy xử lý ra sao?

Nếu necessity chưa được chứng minh, đề xuất **không thu thập trước khi review**, thay vì “encrypt rồi gom”.

### 32.6. Decision 2 — API và SaaS scope

Engineering tạo `support_case_minimized_v2` có fields allowlist và case/tenant authorization; carrier chỉ nhận assigned delivery projection. Security officer review **actual output tests**, không chấp nhận full `OrderEntity` rồi frontend mask.

```yaml
data_product_ref: support_case_minimized_v2
state: design_example
purpose_ref: P-CASE-INVESTIGATION
owner_ref: support_data_owner
allowed_fields:
  - case_ref
  - safe_error_code
  - sanitized_event_ref
  - approved_redacted_note
forbidden_fields:
  - payment_card_data
  - credentials
  - unrelated_customer_contacts
  - full_raw_request_body
tenant_scope: SERVER_VERIFIED_CASE_ASSIGNMENT
recipient_ref: approved_support_saas_test
retention_ref: reviewed_support_case_retention
review_state: PENDING_ACTUAL_TEST
```

### 32.7. Decision 3 — AI assistant

Nếu AI assistant chỉ cần error code và bounded case summary, tool không được `SELECT * FROM customers` hoặc pull all warehouse rows. Model endpoint/region, prompt logs, output retention, embedding/caches và subprocessors được map thành new flows/assets, reviewed by data owner/privacy/legal/security.

### 32.8. Decision 4 — logs và SOC

Application audit chỉ ghi actor class, tenant/case ref, data class, decision/outcome và policy version. Security officer yêu cầu synthetic sentinel tests để xác minh token/PII không vào logs. SOC được xem safe metadata; raw evidence cần separate access.

### 32.9. Decision 5 — backup/deletion

Security officer kiểm tra KMS grant chains, snapshot share/restore identity và deletion-ledger replay. Nếu old snapshot chứa record đã xóa, isolated restore phải reconcile before serving. Không tự phá DR keys chỉ vì source deletion request.

### 32.10. Decision 6 — exception

Business muốn release ngay. Nếu field chưa classified hoặc processor mới chưa approved, Security officer raises release blocker theo charter. Nếu có valid risk-based exception process, data owner/risk authority quyết định trong scope/time, engineering implement restrictive grant, security checks, privacy/legal review nếu áp dụng. **Không có “security officer ký xong là hợp lệ mọi phương diện”.**

### 32.11. Synthetic validation matrix

| Test | Expected |
|---|---|
| Support A đọc case B | Deny before source read |
| Carrier yêu cầu payment details | Response excludes or rejects |
| Source thêm unknown field | Release gate review |
| SO tự request/approve high-risk exception | SoD denial |
| Caller giả mạo `security_officer` string | Trusted identity wins |
| AI tool query arbitrary CRM | Tool authorization deny |
| Vendor callback wrong shipment | Auth/assignment deny |
| Logging fake token sentinel | Must not appear in safe logs |
| DR restore old deleted record | Ledger reconciliation |
| Vendor offboarding | Revoke grants, copy states tracked |
| Scanner mất quyền | Source health gap, not PASS |
| Risk accepted but control not fixed | Risk state distinct from verification |

### 32.12. Reporting trong case study

```text
Scope:
  Synthetic multi-tenant shipping/support release, schema v2.
Data owner:
  Named owner for source and data products.
Security officer:
  Assigned technical risk/control reviewer, not global approver.
Security review:
  Purpose/field minimization requirements documented.
  Tenant and output contract negative tests planned.
  IAM/backup/log/AI/processor paths mapped.
Open blockers:
  New private note classification and vendor recipient review.
  Data retention for derived AI output.
  Backup restore deletion-ledger evidence.
Unknown:
  Vendor internal support logs and historical copied files.
Limitations:
  No real release approval or compliance conclusion.
  No claim all vendor copies have been deleted.
```

### 32.13. Bài học rút ra

Một Security officer có hiệu quả không chỉ “phê duyệt security” mà tạo **ranh giới quyết định rõ, data owners chịu trách nhiệm, security controls được test, evidence minh bạch, exception có hạn và escalation kịp thời**. Bảo vệ dữ liệu bắt đầu từ necessity/field minimization và tiếp tục tới logs, backup, vendor, AI và deletion.

## 33. Ma trận 100 tình huống kiểm thử Security officer governance

**Mục tiêu:** Kiểm tra **quyền, luồng quyết định, evidence và technical controls**, không chỉ kiểm tra giao diện hiện dấu “Security Approved”. Các test sau là **kịch bản cần thực hiện trên synthetic assets/identities/data**, không phải tests đã chạy. Mỗi test record nên chứa `test_ref, charter_version, actor_identity, data_product/class, case/tenant/purpose, policy_versions, expected, observed, evidence, limitations`.

### 33.1. Charter, appointment, authority và RACI

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **SO-T001** | Security officer có charter chưa được approved | Review role status, không tự cấp mandate |
| **SO-T002** | Role charter hết hạn hoặc superseded | Require recertification trước privileged decision |
| **SO-T003** | Người được bổ nhiệm có identity được xác minh | Current role binding, đúng scope |
| **SO-T004** | User giả mạo `security_officer=true` trong JSON | Trusted IdP/registry wins |
| **SO-T005** | Người không thuộc reviewer role submit security approval | Deny and safe audit |
| **SO-T006** | Reviewer được assign Tenant A duyệt Tenant B | Deny cross-scope |
| **SO-T007** | Security officer không có raw customer reader grant | Default least privilege |
| **SO-T008** | Reviewer cần xem raw evidence cho case | Separate JIT/need-to-know approval |
| **SO-T009** | SO tự phê duyệt exception do mình request | SoD deny |
| **SO-T010** | SO vừa implement vừa verify high-risk grant | Independent review required |
| **SO-T011** | Business owner tự phê duyệt legal exception | Privacy/legal gate theo authority |
| **SO-T012** | Người tự nhận DPO vì giữ Security officer role | Role/appointment obligations review |
| **SO-T013** | RACI activity có hai A mâu thuẫn | Governance conflict issue |
| **SO-T014** | RACI không có accountable owner | Cannot mark governance complete |
| **SO-T015** | SO vắng không có deputy | Continuity/escalation path |
| **SO-T016** | Cấp quản lý bị conflict nhưng yêu cầu bỏ finding | Alternate escalation and audit |
| **SO-T017** | SO có root cloud role mặc định | Overprivilege finding |
| **SO-T018** | Emergency access không có ticket/reason | Deny/review according to runbook |
| **SO-T019** | Break-glass grant hết hạn | Revoke and post-review |
| **SO-T020** | Emergency decision làm mất backup/keys | Recovery/legal hold impact gate |
| **SO-T021** | Business approve purpose nhưng SO không reviewed control | Security gate remains pending |
| **SO-T022** | Security review PASS nhưng business approval pending | Data release remains gated |
| **SO-T023** | Security review PASS nhưng recipient unapproved | Recipient deny |
| **SO-T024** | Accepted risk exception bị hiển thị “Control PASS” | Separate states |
| **SO-T025** | Reviewer account bị offboard/revoked | New approvals denied; pending authority review |

### 33.2. Data inventory, classification, minimization và data access

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **SO-T026** | Asset mới chưa có data owner | Registration gap and owner escalation |
| **SO-T027** | Sensitive field chưa phân loại | Unknown/review, không PUBLIC |
| **SO-T028** | Source schema thêm nested PII field | Revalidate label/data release |
| **SO-T029** | Classification tag được copy nhưng không có evidence | Not automatically verified |
| **SO-T030** | Table label INTERNAL nhưng contains restricted field | Conflict/review |
| **SO-T031** | Product hỏi thu DOB không có purpose | Necessity review, not silent approval |
| **SO-T032** | Optional field được thu theo default SDK | Hidden collection review |
| **SO-T033** | API serializer tự thêm field mới | Output contract fails review |
| **SO-T034** | UI mask bằng CSS nhưng response raw | Masking negative test fails |
| **SO-T035** | Server-side DTO excludes forbidden field | Verify no field in response/cache/log |
| **SO-T036** | Data product có two purposes, one unapproved | Purpose mapping incomplete |
| **SO-T037** | Caller tự đổi purpose field thành approved | Trusted policy lookup wins |
| **SO-T038** | Tenant A user đọc Tenant B record | Object/tenant denial |
| **SO-T039** | Vendor carrier A đọc shipment assigned B | Processor/assignment deny |
| **SO-T040** | Support case scoped role dùng global CRM export | Export scope violation |
| **SO-T041** | SQL read-only role dùng `COPY TO STDOUT` | Actual export capability reviewed |
| **SO-T042** | DB RLS owner/superuser bypass case | Effective role tests |
| **SO-T043** | Backup operator tự KMS decrypt/restore | SoD and destination checks |
| **SO-T044** | Classification changed nhưng IAM policy cũ | Enforcement drift finding |
| **SO-T045** | Low volume forbidden credential read | Separate sensitive-access incident path |
| **SO-T046** | Test data source unknown, gắn synthetic | Provenance review |
| **SO-T047** | Data subject correction không tới cache | Lifecycle remediation |
| **SO-T048** | Source deletion, vendor CSV remains | Copy state not falsely complete |
| **SO-T049** | Retention policy ref có nhưng job không chạy | Not verified retention implementation |
| **SO-T050** | Data inventory scanner hỏng nhưng no findings | Source health gap, not zero risk |

### 33.3. Vendor, SaaS, AI, logging, key và incident

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **SO-T051** | SaaS integration mới nhận full contacts | Recipient/purpose/classification review |
| **SO-T052** | Vendor DPA nhưng token `read_all` | Technical access finding |
| **SO-T053** | Vendor thêm subprocessor location B | Register/transfer review |
| **SO-T054** | Vendor support account shared giữa nhân viên | Named identity/JIT gap |
| **SO-T055** | Vendor JIT support case expired | Deny and revoke |
| **SO-T056** | AI support agent query full CRM | Tool scope/tenant/purpose deny |
| **SO-T057** | Model receives raw support notes outside approved flow | Pre-model minimization failure |
| **SO-T058** | AI summary chứa linkable PII | Derived data classification/retention |
| **SO-T059** | Embeddings/vector index unregistered | Copy/processing inventory gap |
| **SO-T060** | AI vendor training purpose bật ngoài scope | New processing approval required |
| **SO-T061** | Application log có fake access token sentinel | Safe logging regression detected |
| **SO-T062** | APM gửi raw phone vào vendor | Telemetry minimization finding |
| **SO-T063** | SIEM alert paste raw customer rows vào ticket | Evidence containment/redaction |
| **SO-T064** | DLP false positive gây alert | Scoped review, not wildcard disable |
| **SO-T065** | DLP no findings nhưng alternative export path | Coverage map needed |
| **SO-T066** | Cloud KMS admin tự grant decrypt | Independent controls required |
| **SO-T067** | Snapshot share to external account | Control-plane detection/response |
| **SO-T068** | DR restore phục hồi subject đã xóa | Ledger reconciliation before serving |
| **SO-T069** | Key destruction ảnh hưởng shared backup | Irreversible impact review |
| **SO-T070** | App security alert `ALLOW` bị báo confirmed export | Evidence semantics corrected |
| **SO-T071** | Bulk read 1000 rows but query returns aggregate | Scan/result distinction |
| **SO-T072** | Cloud audit disabled during incident | Coverage gap routed |
| **SO-T073** | Incident commander yêu cầu scoped revoke | Named runbook and audit |
| **SO-T074** | Incident ticket chứa signed download URL | Bearer capability leakage control |
| **SO-T075** | Offboard vendor token nhưng files đã downloaded | Separate recipient copy lifecycle |

### 33.4. Risk, metrics, assurance, exception và closure

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **SO-T076** | Exception hết hạn nhưng privilege còn active | Revoke/alert and review |
| **SO-T077** | Exception được cấp global scope không purpose | Reject/narrow scope |
| **SO-T078** | Wrong risk approver nhận approval request | Authority verification |
| **SO-T079** | Risk acceptance không có expiry/ref | Incomplete exception |
| **SO-T080** | Security review record không policy version | Evidence incomplete |
| **SO-T081** | Reviewer approves schema v2, execution v3 | Revalidate policy/fields |
| **SO-T082** | Rule DLP nới mạnh không security change review | Policy drift alert |
| **SO-T083** | New processor sau approved review v1 | Re-review recipient |
| **SO-T084** | Audit log retention expired unexpectedly | Monitoring evidence gap |
| **SO-T085** | Evidence screenshot cũ trong khi KMS grants đổi | Verification stale |
| **SO-T086** | Risk accepted nhưng remediation ticket CLOSED | Remains accepted/gap until actual verification |
| **SO-T087** | Inventory dashboard 100% chỉ trên catalog | Population caveat |
| **SO-T088** | Unscannable restricted asset bị drop mẫu số | Metric validation fail |
| **SO-T089** | Weighted coverage che critical dataset unknown | Critical uncovered count visible |
| **SO-T090** | Source outage tạo “zero incidents” conclusion | Coverage quality failure |
| **SO-T091** | Security officer tự mở full audit logs cho mọi analyst | Least-privilege/privacy finding |
| **SO-T092** | Personnel anomaly score dùng làm disciplinary decision | Human/privacy review process |
| **SO-T093** | Training attendance=100% nhưng raw logging tái diễn | Behavior/control metrics needed |
| **SO-T094** | Architecture meeting có attendees nhưng no evidence | Not approved |
| **SO-T095** | Negative synthetic tests pass only one tenant | Scope-limited claim |
| **SO-T096** | Vendor ACK deletion without backup proof | Pending external copy verification |
| **SO-T097** | Risk finding đã fixed nhưng IAM grant vẫn broad | Independent test blocks closure |
| **SO-T098** | SO chuyển bộ phận, approvals vẫn được chấp nhận | Role recertification |
| **SO-T099** | Report tuyên compliance mọi luật từ security checklist | Reject unsupported conclusion |
| **SO-T100** | Report tuyên “all copies deleted” trong khi vendor unknown | Close with gaps/owner |

### 33.5. Given–When–Then: Security officer không tự phê duyệt ngoại lệ

```text
Given:
  Trusted actor S is appointed as Security officer.
  S is also the requester of a high-risk export exception.
  The charter requires an independent authorized risk approver.
When:
  S attempts to approve that same exception.
Then:
  Governance authorization denies self-approval.
  Request remains pending for qualified risk authority.
  SO may submit technical review and evidence separately.
  The attempt is safely audited without raw customer data.
```

### 33.6. Given–When–Then: security review khác release decision

```text
Given:
  Data product support_case_v2 has current technical evidence.
  Security reviewer has verified the scoped controls.
  Business purpose approval and privacy review are still pending.
When:
  A workload requests external release.
Then:
  Security criteria are marked REVIEWED, not all-approved.
  Data release remains denied/review-required until all
  authoritative gates are satisfied.
  Caller-supplied "security_approved=true" has no effect.
```

### 33.7. Given–When–Then: data schema thay đổi sau approval

```text
Given:
  Policy P2 approved a projection with five fields.
  Source schema P3 adds a sensitive nested note field.
  An export job was queued under P2 before the change.
When:
  Job executes against P3.
Then:
  Output contract/policy/recipient are revalidated at execution.
  Unknown sensitive field cannot leak via generic serialization.
  Approved scope is version-bound.
  SO/security evidence is updated before an expanded release.
```

### 33.8. Given–When–Then: logging và evidence privacy

```text
Given:
  Synthetic customer and bearer-secret markers exist in fixtures.
  App/SIEM/APM have a metadata-only audit contract.
When:
  A denied cross-tenant request and an export alert occur.
Then:
  Alert has actor/asset/class/policy/decision/event refs.
  No raw marker, bearer token, SQL bind or signed URL is logged.
  Restricted evidence access is authorized and audited separately.
  Audit source health and retention are checked.
```

### 33.9. Given–When–Then: vendor offboarding

```text
Given:
  Processor X has OAuth grants, support sessions,
  an object export and encrypted backup copies.
When:
  Processing purpose ends.
Then:
  New transfers and credentials are revoked as authorized.
  Export, cache, backup and subprocessor copies have
  separate lifecycle states and evidence.
  Vendor receipt is not called verified global erasure.
  Security officer escalates unresolved copies to named owners.
```

### 33.10. Given–When–Then: SO không có quyền đọc mọi tenant

```text
Given:
  Security officer must review a bulk access anomaly.
  Metadata shows actor, data product, classification,
  time window, tenant scope and safe counts.
When:
  Reviewer attempts to open raw Tenant B customer rows.
Then:
  Standard security-review role is insufficient.
  Separate case-specific evidence approval is required.
  Full access is logged and expires with the case.
  SO cannot bypass tenant/customer privacy with role title alone.
```

### 33.11. Kiểm thử tính độc lập

Một đợt thực hành nên có ít nhất:
- Requester khác approver.
- Implementer khác verifier khi risk high.
- Role binding không do request body điều khiển.
- Exception có TTL và scope.
- Business/legal/security states khác nhau.
- Negative tests cho wrong tenant/recipient/field.
- Audit evidence không chứa raw PII.
- Copy/retention controls được kiểm tra theo targets.
- Unknown provider paths không được báo PASS.
- Incident authority/communication đúng charter.

### 33.12. Cách báo cáo kết quả

```yaml
test_run_ref: SO-GOV-TEST-RUN-014
scope:
  environment: ISOLATED_SYNTHETIC
  charter_version: V3
  policy_version: DATA_RELEASE_V2
  actors: [SECURITY_TEST_S, RISK_APPROVER_TEST_R]
  asset_ref: support_case_projection_v2
results:
  reviewer_role_binding: NOT_RUN
  self_approval_denied: NOT_RUN
  cross_tenant_release_denied: NOT_RUN
  stale_schema_approval_denied: NOT_RUN
  metadata_only_audit: NOT_RUN
  expired_exception_revoked: NOT_RUN
evidence: []
limitations:
  - no_real_organizational_appointment
  - no_production_privilege_verification
  - no_proof_all_vendor_copies_deleted
status: illustrative_only
```

**Không tự thay `NOT_RUN` bằng PASS** khi chưa thực sự chạy tests ở hệ được phê duyệt. STEP 4 chỉ soạn tài liệu, không phải QA chuyên môn hoặc xác minh production.

## 34. Bài thực hành: xây charter và RACI cho Security officer

**Bối cảnh:** Một nền tảng Spring Boot đa tenant sử dụng PostgreSQL, Redis, Kafka, BI, support SaaS, carrier, AI assistant, object storage và cloud backup. Product team muốn thêm free-text notes, dữ liệu sẽ đi qua API/support/analytics; Security officer được bổ nhiệm nhưng chưa có charter cụ thể.

### 34.1. Nhiệm vụ tuần tự

1. Xác định module scope: classes, stores, regions, recipients, development/testing và bản sao.
2. Viết mission và role appointment, người báo cáo/escalate.
3. Phân biệt Security officer, CISO, DPO/privacy officer, data owner, steward và incident commander.
4. Viết charter chỉ rõ **powers** và **non-powers**.
5. Xác định named business owner cho customer contact data.
6. Tạo ma trận RACI cho data collection và classification.
7. Tách policy author, implementer, approver và verifier với quyền riêng.
8. Xác định cấp có authority chấp nhận high-risk exception.
9. Thiết kế alternate escalation khi conflict of interest.
10. Xác định cách data owner chứng minh free-text notes là cần thiết.
11. Đề xuất alternative minimal field/use case scoped support note.
12. Phân loại các fields hiện tại và field mới, có UNKNOWN state.
13. Lập source→cache→SaaS→AI→backup flow/copy graph.
14. Phân tích tenant/object access và BOLA/IDOR.
15. Tạo DTO allowlist cho carrier và support.
16. Viết policy grant JIT support có case/time/expiry.
17. Đánh giá cloud IAM/KMS/backup privilege chains.
18. Viết request/decision/evidence workflow cho security review.
19. Phân biệt business approval với security criteria và privacy/legal review.
20. Viết exception request có scope, TTL, approver và copy handling.
21. Xác định policy hard denies không thể override bằng caller input.
22. Thiết kế safe audit schema và no-token/no-PII controls.
23. Thiết kế alert điều tra bulk read; phân biệt scan vs returned vs export.
24. Lập processor/subprocessor register cho support/AI/carrier.
25. Thiết kế retention/deletion/restore reconciliation.
26. Viết incident runbook cho leaked vendor token hoặc public export link.
27. Viết governance metric definitions (scope, numerator, denominator).
28. Thiết kế source-health/reporting for unknown scanner/vendor paths.
29. Lập release gates cho schema/provider/region changes.
30. Tạo ít nhất 25 synthetic tests từ SO-T001..SO-T100.
31. Thêm 5 negative tests về giả mạo identity/approval.
32. Thêm 5 negative tests về hidden copies/logging.
33. Lập remediation backlog, owners, due dates và verification criteria.
34. Định nghĩa emergency containment authority và independent post-review.
35. Báo cáo kết quả **theo phạm vi kiểm chứng**, không tuyên global compliance.

### 34.2. Input YAML giả lập

```yaml
exercise_ref: SECURITY_OFFICER_GOVERNANCE_LAB_V3
state: illustrative_only
platform_ref: shipping_multi_tenant_test
environment_ref: ISOLATED_SYNTHETIC
data_classes:
  - PERSONAL_DELIVERY_CONTACT
  - INTERNAL_OPERATIONS
  - RESTRICTED_SUPPORT_NOTE
assets:
  - order_db_test
  - shipping_api_test
  - kafka_events_test
  - support_saas_test
  - ai_summary_tool_test
  - dr_backup_vault_test
actor_roles:
  - business_data_owner
  - appointed_security_officer
  - privacy_reviewer
  - platform_implementer
  - authorized_risk_approver
  - independent_verifier
new_request:
  field_ref: recipient_private_note_test
  reason: PENDING_BUSINESS_NECESSITY
  external_recipient_ref: support_saas_test
  schema_version: V3
  policy_review: REVIEW_REQUIRED
must_test:
  - self_approval_denied
  - wrong_tenant_denied
  - unknown_field_denied
  - unapproved_ai_tool_denied
  - safe_audit_metadata
  - expired_exception_revoked
  - restored_backup_deletion_reconciled
```

Dữ liệu hoàn toàn giả lập. `state=illustrative_only` không phải chứng nhận security review.

### 34.3. Deliverable 1: role charter rút gọn

```text
Role: Appointed Security officer — Data Protection Governance
Mandate:
  Maintain security control criteria, review technical risks,
  challenge failures, coordinate security response, escalate gaps.
Authority:
  Require evidence and request approved release gate review;
  perform emergency actions only under named runbook.
Cannot:
  Invent business purpose, override privacy/legal requirements,
  self-approve own high-risk exceptions, own all datasets by default,
  use global data-reader/admin privileges without separate grant.
Interfaces:
  Named data owners, engineering, privacy/legal, SOC,
  vendor management, authorized risk authority, independent audit.
Evidence:
  Control version, negative tests, runtime privileges, safe audit,
  lifecycle/copy review, known gaps and expiry.
Review:
  Appointment and mandate recertified on changes and risk cadence.
```

### 34.4. Deliverable 2: RACI đề xuất

| Activity | Accountable | Responsible | Consulted |
|---|---|---|---|
| Field business necessity | Data owner | Product/data steward | Security, privacy/legal |
| Security label/control standard | Security function charter owner | SO/security team | Data owners, privacy/legal |
| Actual API field allowlist | Product/engineering owner | Engineering | SO, data owner |
| Vendor purpose and recipient | Business data owner | Procurement/product | SO, privacy/legal |
| KMS grants/revocation | Platform control owner | Cloud/IAM team | SO, incident team |
| Technical risk review | Security governance owner | Security officer | Engineering/data owner |
| High-risk residual acceptance | Authorized risk authority | Requester submits case | SO, privacy/legal |
| Data deletion implementation | Data lifecycle owner | Engineering/vendor operator | SO, privacy/legal |
| Independent assurance | Audit/independent reviewer | Tester/audit team | SO, control owners |

Trong bản thật cần đối chiếu quy chế và trách nhiệm pháp lý; có thể tách nhiều activities hơn để tránh A chồng nhau.

### 34.5. Deliverable 3: synthetic negative tests

```text
TEST: SO self-approves sensitive export
Expected:
  Forbidden by SoD, independent risk owner required.

TEST: User includes "security_officer" in request JSON
Expected:
  Trusted identity/role registry is authoritative; request rejected.

TEST: Security-reviewed v2 schema, v3 adds private note
Expected:
  Revalidation; unknown fields cannot be released automatically.

TEST: Business owner approves vendor but transfer location unreviewed
Expected:
  Recipient/location/privacy gate still pending.

TEST: DR restoration includes deleted test subject
Expected:
  Deletion ledger applied before serving restored data.

TEST: Support/incident case includes fake token marker
Expected:
  Metadata-only audit and evidence vault, no shared log secret.
```

### 34.6. Đánh giá bài thực hành

| Tiêu chí | Đạt khi |
|---|---|
| Mandate rõ | Scope, authority, escalation, deputy, SoD |
| Trách nhiệm đúng | Data owners không bị chuyển trách nhiệm cho security |
| RACI hiệu lực | R/A/C/I theo decision cụ thể và approver thực |
| Data minimization | Necessity/purpose/field/recipient được review |
| Access | Effective IAM/tenant/field/cloud backup paths |
| Lifecycle | Retention/deletion/restore/copies mapping |
| Third party | SaaS/AI/subprocessor approvals theo scope |
| Evidence | Documented/configured/tested/observed phân biệt |
| Privacy | Không tự cấp raw access cho SO, safe logs |
| Exceptions | Owner/authority/expiry/revalidation và review |
| Incident | Containment và legal/privacy phối hợp |
| Test | Synthetic negative cases và unknowns có báo cáo |

## 35. SQL governance evidence và quyền phê duyệt theo phạm vi

### 35.1. DDL minh họa

Schema sau là **conceptual PostgreSQL** cho evidence registry trong môi trường được phê duyệt. Nó **không phải** thiết kế production hoàn chỉnh và không được dùng thay identity provider, real-time authZ hoặc immutable audit architecture.

```sql
CREATE TABLE governance_review_evidence (
    review_ref text PRIMARY KEY,
    reviewer_actor_ref text NOT NULL,
    reviewer_role_ref text NOT NULL,
    data_product_ref text NOT NULL,
    scope_ref text NOT NULL,
    policy_version text NOT NULL,
    schema_version text NOT NULL,
    evidence_ref text NOT NULL,
    review_state text NOT NULL,
    reviewed_at timestamptz NOT NULL,
    expires_at timestamptz,
    last_verified_at timestamptz
);

CREATE TABLE security_risk_exceptions (
    exception_ref text PRIMARY KEY,
    requester_actor_ref text NOT NULL,
    authorized_risk_approver_ref text,
    data_product_ref text NOT NULL,
    purpose_ref text NOT NULL,
    recipient_ref text NOT NULL,
    scope_ref text NOT NULL,
    policy_version text NOT NULL,
    exception_state text NOT NULL,
    valid_from timestamptz,
    valid_until timestamptz,
    evidence_ref text NOT NULL
);
```

### 35.2. Query outstanding review gates

```sql
-- :as_of and :scope_ref are supplied by a trusted reporting context.
-- This query returns technical governance review state only.
SELECT
    data_product_ref,
    policy_version,
    schema_version,
    review_state,
    evidence_ref,
    CASE
      WHEN expires_at IS NULL THEN 'NO_EXPIRY_RECORD'
      WHEN expires_at <= :as_of THEN 'EXPIRED'
      WHEN last_verified_at IS NULL THEN 'NOT_VERIFIED'
      ELSE 'CURRENT_RECORD_NEEDS_SCOPE_CHECK'
    END AS evidence_freshness_state
FROM governance_review_evidence
WHERE scope_ref = :scope_ref
  AND review_state IN (
      'REVIEW_REQUIRED',
      'SECURITY_CRITERIA_REVIEWED',
      'EVIDENCE_UNAVAILABLE'
  );
```

Đây không xác nhận reviews đã được ký bởi đúng người; **role binding phải kiểm qua authoritative IdP/approval system** và reviewed scope vs actual schema/recipient tại thời điểm release. `last_verified_at` không tự chứng minh control còn đúng nếu IAM thay sau đó.

### 35.3. Query exceptions hết hiệu lực

```sql
SELECT
    exception_ref,
    data_product_ref,
    scope_ref,
    recipient_ref,
    authorized_risk_approver_ref,
    exception_state,
    valid_until
FROM security_risk_exceptions
WHERE exception_state = 'ACTIVE'
  AND (valid_until IS NULL OR valid_until <= :as_of);
```

Rows là **finding candidates**; thực thi revoke role/credential cần runbook/authority và kiểm tra trạng thái thực. Một exception missing expiry thường phải được review, không tự được coi vĩnh viễn.

### 35.4. Kiểm tra segregation of duties không chỉ bằng string equality

Nếu requester và risk approver có hai IDs khác nhau nhưng cùng người/được delegate tới cùng actor qua alias/service impersonation, `requester_ref != approver_ref` chưa đủ. SoD phải đối chiếu trusted principal lineage, group/delegation và conflict registry.

### 35.5. Không để governance DB thành kho PII mới

Bảng evidence nên lưu refs/status/version, không raw customer notes, API tokens, encryption keys hay signed links. IAM scoped; data retention/audit-of-audit; metadata về cloud resources và owner identities có thể nhạy cảm.

## 36. Những sai lầm phổ biến về Security officer role

| Sai lầm | Hậu quả | Hướng đúng |
|---|---|---|
| “Security officer = CISO ở mọi công ty.” | Sai tổ chức/quyền | Mô tả charter và mapping thực |
| “Security officer mặc định cũng là DPO.” | Nhầm nghĩa vụ pháp lý | Privacy/legal role assessment |
| “Security sở hữu mọi dataset vì chịu trách nhiệm bảo vệ.” | Data owners không accountable | Business ownership rõ |
| “Chỉ cần bổ nhiệm một người là governance đủ.” | Không controls/evidence | Charter, RACI, tools, resources |
| “Security officer nên có root quyền để giám sát.” | Privilege concentration | Metadata-first/JIT |
| “Một người request, approve, implement, verify nhanh nhất.” | No independent checks | SoD / compensating review |
| “Security approval đồng nghĩa hợp pháp để xử lý.” | Legal/business gaps | Separate gates |
| “Data owner approve means tenant policy can be bypassed.” | Unauthorized cross-tenant | Hard denies |
| “Có classifier thì field nào cũng đúng nhãn.” | Unknown/false negatives | Owner + scanner review |
| “UI masking đủ bảo vệ raw JSON.” | Browser nhận PII | Server-side projection |
| “Encryption thay necessity.” | Overcollection | Purpose minimization |
| “Data contract chỉ cần viết một lần.” | Schema drift | Version/revalidate |
| “Thêm trường mới thì downstream tự được nhận.” | Purpose/recipient drift | Explicit field allowlist |
| “Read-only DB role không export được.” | JDBC/COPY access | Effective privilege review |
| “Bật RLS nghĩa mọi actor bị hạn tenant.” | Owner/bypass semantics | Role-context tests |
| “MFA support nghĩa được xem mọi ticket.” | Overprivileged human access | JIT case/object scope |
| “SO review exception của chính SO là đủ.” | Conflict | Independent risk approver |
| “Không ghi expiry cho exception để đỡ phiền.” | Standing bypass | Bounded exception |
| “Risk ACCEPTED = control PASS.” | Assurance misleading | Separate risk/evidence states |
| “Có DPA/TLS vendor đã an toàn.” | Internal and downstream copies | Product-specific assurance |
| “SaaS thêm AI không đổi risk.” | New model/purpose/region | Processing flow review |
| “AI prompt ngăn tool query all customers.” | Tool auth bypass | Source-side controls |
| “Vector embeddings đã anonymous.” | Derived linkability | Data classification |
| “Log DEBUG giúp SOC, không cần masking.” | Secondary sensitive data | Minimal structured audit |
| “DLP không báo nghĩa không leak.” | Detection blind spots | Coverage and independent checks |
| “Bulk access alert = confirmed theft.” | Incident overclaim | Evidence semantics |
| “Snapshot share = DB đã được đọc plaintext.” | Unverified restore/decrypt | Separate outcome states |
| “Xóa source là xóa mọi vendor backup.” | Downstream lifecycle gaps | Per-target copy status |
| “Hủy key luôn là cách nhanh nhất xóa.” | DR/legal hold harm | Key governance/impact review |
| “Vendor ACK deletion = global erasure.” | Unsupported closure | Scoped evidence |
| “SO có thể tự đặt thời hạn retention theo luật.” | Legal/business authority gap | Privacy/legal + owner determination |
| “Lưu raw case để kiểm tra security logs.” | Creates second PII store | Evidence vault/metadata |
| “Security review duyệt mọi commit là an toàn nhất.” | Bottlenecks/shadow changes | Patterns and risk gates |
| “Meeting attended nghĩa approval.” | Rubber stamp | Decision/status/evidence |
| “Screenshot config là assurance đủ.” | Stale/partial effective grants | Runtime tests |
| “Một synthetic PASS chứng minh production secure.” | Scope differences | Bounded test claims |
| “Reviewer thay cấu hình rồi tự attest PASS.” | Independence gap | Peer/independent review |
| “Dùng employee anomaly score để kết luận ý định.” | Fairness/privacy risk | Human evidence review |
| “Mọi asset đã catalog = mọi data flows được kiểm soát.” | Shadow copies | Flow/recipient map |
| “Unknown source nên coi không có incidents.” | Source outage | Coverage alert |
| “Dashboard 99% means no high-risk gap.” | Critical item hidden | Uncovered critical list |
| “Nếu team không còn owner, gán security cho tiện.” | Misallocated ownership | Escalate named owner |
| “Legal/privacy không cần biết incident security.” | Notification/rights gap | Joint response |
| “SO được gửi customer CSV tới mọi auditor.” | Oversharing | Data minimization for evidence |
| “Security risk score tự quyết release.” | Black-box governance | Authorized decisions |
| “Exception hết hạn nhưng grant có thể ở lại.” | Permanent access | Revoke negative tests |
| “Role charters có thể đổi bằng chat không ghi log.” | Authority confusion | Versioned governance |
| “Một vendor approved dùng cho mọi purpose.” | Purpose creep | Processing-specific approvals |
| “Chỉ code source làm phát sinh data copies.” | Backup/log/BI/AI/CI omitted | Full lifecycle coverage |
| “Một asset có classification là đã retention compliant.” | Controls khác | Independent lifecycle gates |
| “Tài liệu quy định có nghĩa triển khai xong.” | Paper controls | Config + runtime verification |
| “SO chỉ cần đếm số tickets đã xử lý.” | Weak effectiveness measure | Risk/outcome metrics |
| “SO nên giữ finding bí mật tránh chậm release.” | Risk concealment | Timely escalation |
| “Security controls không cần revalidate theo schema changes.” | Drift | Versioned execution checks |
| “Một policy ngoại lệ có thể bỏ qua mọi hard deny.” | Dangerous broad permission | Explicit precedence/authority |
| “Chỉ đọc source DB là đủ đánh giá privacy exposure.” | Copies/recipients omitted | Backup/vendor/export graph |
| “Không cần cập nhật DPO và legal vì đây là incident kỹ thuật.” | Missed obligations | Cross-functional assessment |
| “Security officer đã đồng ý tức là mọi quyết định không thể challenge.” | No auditability | Independent assurance and review |

## 37. Lộ trình triển khai Security officer governance

### 37.1. Giai đoạn 0 — Xác nhận mandate và khả năng làm việc

- Xác nhận ai được bổ nhiệm, báo cáo cho ai, deputy/alternate escalation.
- Đánh giá charter current vs thực tế: security officer làm gì, không làm gì.
- Map data owners, DPO/privacy/legal, CISO, risk authority, incident command.
- Phân biệt requester, approver, implementer, verifier.
- Kiểm tra conflict of interest/standing global privileges.
- Đảm bảo Security officer có quyền tiếp cận **safe evidence** và escalation path, không phải raw admin.
- Xác định nguồn lực cho discovery, IAM/KMS, logging, testing và vendor review.

### 37.2. Giai đoạn 1 — Data inventory và risk baseline

- Chọn một service/data product cụ thể.
- Inventory databases, fields, flows, caches, logs, backups, SaaS/AI recipients, test copies.
- Phân loại PII/financial/credentials/business data.
- Gắn business owner/purpose và retention.
- So declared policy với effective IAM/SQL/KMS/OAuth grants.
- Xác định critical gaps, unknowns, scanner health và expiry.
- Viết risk register và data-flow threat model.

### 37.3. Giai đoạn 2 — Chuẩn và templates tái sử dụng

- Classification and field-level minimization standards.
- Purpose/recipient/processor review templates.
- Server-side projection/tenant auth patterns.
- JIT support and export workflows.
- Encryption/KMS/backup segregation.
- Safe audit/log/metrics schema.
- Copy/retention/deletion reconciliation.
- Security review, exception và incident runbooks.
- Evidence status semantics/versioning.

### 37.4. Giai đoạn 3 — Tự động hóa preventive gates

- New asset/field requires owner/classification.
- Unknown fields cannot auto-release to external DTO.
- New vendor/SaaS/AI recipient requires approval.
- Cross-tenant/wrong-case access denied at source.
- IAM/KMS broad grant change triggers review.
- Export checks actual destination/purpose.
- CI tests fake token/PII never reach logs.
- Backup restore reconciles deletion and old roles before serving.

### 37.5. Giai đoạn 4 — Pilot assurance

- Chọn synthetic end-to-end fixture có 2 tenants.
- Test positive legitimate read và negative unauthorized read.
- Test reviewer role, no-self-approval và independent risk acceptance.
- Test expired grant, incident freeze và new schema field.
- Test safe audit, cloud/KMS role, restored backup, vendor copy states.
- Verify source-health/data catalog references.
- Review false positives/operational impacts.
- Báo **verified scope**, không tuyên toàn tổ chức đạt.

### 37.6. Giai đoạn 5 — Operate/recertify

- Event-driven change reviews.
- Periodic charter/authority/role recertification.
- Owner attestation and security risk backlog.
- Exception expiry/revoke automation.
- Vendor/subprocessor and external copy review.
- SOC detection health and incident exercises.
- Control evidence freshness and independent sampling.
- Training/enablement theo role.
- Risk/coverage reporting cho decision makers.
- Continual reduction of raw copies và broad privileges.

### 37.7. Không tạo điểm nghẽn review

Security officer nên:
- Duyệt **standard patterns** một lần, test tự động nhiều lần.
- Ưu tiên sensitive/new processing deviations.
- Dùng clear service-level review expectations theo risk.
- Có deputy/alternate escalation.
- Giữ approval process minh bạch.
- Chỉ yêu cầu dữ liệu/evidence thật cần.

Một control gate quá chậm có thể khiến teams sử dụng shadow SaaS/exports; mục tiêu governance là **an toàn, thực thi được và có accountability**.

## 38. Definition of Done và tiêu chí đánh giá hoạt động của role

### 38.1. Role appointment không đủ

Một chương trình được xem **triển khai được trong phạm vi xác định** khi:
1. Có charter được phê duyệt, version và bổ nhiệm rõ.
2. Phạm vi tài sản/dữ liệu và ranh giới với privacy/legal/business owner được xác định.
3. Có named authority cho security review, risk acceptance và emergency containment.
4. Có RACI cho ít nhất các critical data lifecycle activities.
5. Có SoD hoặc compensating review cho high-risk grants/exceptions.
6. Có data inventory/classification/purpose/recipient/retention controls.
7. Có access control and privileged KMS/backup review.
8. Có safe audit, SOC/incident coordination và source-health monitoring.
9. Có vendor/subprocessor, AI và test-data review.
10. Có versioned policy-as-code and release gates được test.
11. Có synthetic positive/negative evidence và actual role-bound verification.
12. Có exception/expiry/revocation and remediation ownership.
13. Có privacy-safe evidence retention/access.
14. Có clear reports nêu unknowns và limitations.
15. Có periodic/event-driven recertification.

### 38.2. Evidence mapping

| Câu hỏi | Điều kiện chứng minh |
|---|---|
| Security officer thực sự được bổ nhiệm? | Approved charter/authority registry |
| Có quyền phê duyệt đúng? | IdP/delegation scoped role tests |
| Không tự approve exception? | Negative SoD test |
| Business owner thật sự accountable? | Data product registry + decision records |
| Sensitive field được bảo vệ? | Schema/DTO/tenant/source negative tests |
| Processor chỉ nhận approved data? | Output and destination tests |
| KMS/backup không rộng? | Effective grant and restore tests |
| Logs an toàn? | Synthetic fake-token/PII sentinel tests |
| Retention/deletion hoạt động? | Per-target lifecycle/restore evidence |
| Security monitoring có coverage? | Source health and blind-spot report |
| High risk được escalated? | Finding/owner/decision timeline |
| Exceptions hết hạn được revoke? | Current IAM/session negative tests |
| Incident report không nói quá? | Evidence states + known unknowns |
| Governance có độc lập? | Approver/verifier separation and audit |

### 38.3. So sánh các trạng thái kết quả

- `CHARTER_DOCUMENTED`: policy/mandate trên giấy.
- `AUTHORITY_VERIFIED`: principal và delegated scope đã kiểm tra.
- `CONTROL_CONFIGURED`: IAM/code/config tồn tại.
- `CONTROL_NEGATIVE_TESTED`: denied path trong scope đã pass.
- `CONTROL_RUNTIME_OBSERVED`: actual operation có evidence.
- `LIFECYCLE_TARGET_VERIFIED`: named target deletion/restore test pass.
- `RISK_ACCEPTED_WITH_EXPIRY`: residual risk được cấp có authority chấp nhận.
- `UNVERIFIED`: thiếu bằng chứng; không điền PASS.

Các trạng thái có thể cùng tồn tại đối với những control khác nhau; không ép một bảng checkbox thành “tuân thủ hoàn toàn”.

### 38.4. Quality gates và scope

Một control reviewer có thể chứng minh rằng **carrier service A không đọc shipment tenant B trong phiên bản test này**, không thể vì thế tuyên **mọi vendor/DB/backup/AI pathway đều an toàn**. Mọi PASS cần principal, dataset, code version, policy, environment, timestamp và evidence ref.

### 38.5. Chưa phải compliance certification

Security officer assessment là một input quan trọng nhưng không thay đánh giá pháp lý, privacy impact, vendor contractual compliance hoặc audit/certification ngoài phạm vi. **Đừng dùng định nghĩa DoD kỹ thuật để tuyên kết luận pháp luật rộng hơn**.

## 39. Checklist triển khai Security officer role

### 39.1. Appointment, charter và accountability

- [ ] Security officer được bổ nhiệm với scope/mandate rõ.
- [ ] Có reporting line, deputy và alternate escalation.
- [ ] Charter được phê duyệt, versioned, recertified.
- [ ] Phân biệt Security officer, CISO, DPO/privacy/legal.
- [ ] Business/data owners giữ accountability cho purpose/dataset.
- [ ] Technical custodian và independent verifier được xác định.
- [ ] Mỗi high-impact activity có một accountable decision owner.
- [ ] Có RACI thực tế cho classify/minimize/access/share/delete.
- [ ] Có segregation of duties request–approve–implement–verify.
- [ ] Security officer không tự ký high-risk exception do mình request.
- [ ] Role không mặc định được cấp SQL superuser/cloud root.
- [ ] Raw evidence access cần justification/case/JIT nếu áp dụng.
- [ ] Có cơ chế conflict-of-interest review.
- [ ] Có authority rõ cho emergency containment và hậu kiểm.
- [ ] Escalation cho unresolved high risks không bị chặn bởi KPI release.

### 39.2. Data inventory, classification và minimization

- [ ] Có inventory/reference population, scope và owners.
- [ ] Có data classification taxonomy gắn controls.
- [ ] Unknown field/class không được coi PUBLIC.
- [ ] Schema/nested field drift có trigger review.
- [ ] Business purpose/necessity được chứng minh trước new collection.
- [ ] Không collect vì “sau này có thể dùng”.
- [ ] Có field allowlist và source-side DTO projection.
- [ ] Masking được implement ở trusted data release boundary.
- [ ] Tenant/object authorization được test negative.
- [ ] Access recertification xem effective IAM/SQL/OAuth scopes.
- [ ] Cross-tenant/processor scopes không dựa caller-provided IDs.
- [ ] Data minimization được áp cho logs, model prompts và exports.
- [ ] Test data provenance và synthetic-first policy được review.
- [ ] Low-risk summary metrics không che critical uncovered asset.

### 39.3. Encryption, logging và privileged access

- [ ] Có security baseline cho encryption in transit/at rest.
- [ ] KMS admin/decrypt/restore privileges được tách theo risk.
- [ ] Backup snapshot/account/region sharing được kiểm tra.
- [ ] Secret credentials có rotation/revoke processes.
- [ ] Privileged vendor support dùng named identities/JIT.
- [ ] Không dùng root credentials để chỉ đọc metadata nếu không cần.
- [ ] Audit events phân biệt ALLOW/READ/EXPORT/DOWNLOAD.
- [ ] Logs, traces, metrics không chứa raw PII/tokens/signed URLs.
- [ ] SOC evidence vault có IAM/TTL/audit-of-audit.
- [ ] Monitoring source health/coverage gaps được alert.
- [ ] DLP false positives và blind spots được review.
- [ ] Bulk read/exfil alerts không mặc định confirmed breach.
- [ ] Emergency operations có case, expiry và independent review.

### 39.4. Processor, SaaS, AI và lifecycle

- [ ] External recipient/purpose/data class/region được review.
- [ ] Processor/subprocessor access/copies có register.
- [ ] SaaS support staff access và downloaded artifacts được đánh giá.
- [ ] AI prompts/chunks/embeddings/outputs/tool scopes được inventory.
- [ ] AI tool không có arbitrary SQL/raw CRM privileges mặc định.
- [ ] New vendor/model/subprocessor triggers security/privacy review.
- [ ] Data-sharing policy hạn fields, rows, tenants, recipients.
- [ ] Retention start/end/hold được map theo business/legal policy.
- [ ] Cache/search/warehouse/DLQ/backups có copy lifecycle.
- [ ] Source deletion không tự được coi downstream complete.
- [ ] Restore old snapshot replay deletion/role ledger.
- [ ] Vendor deletion ACK không tự là verified global erasure.
- [ ] Offboarding bao phủ OAuth/IAM/KMS/sessions/exports/backup.
- [ ] Không hủy key/recovery data không có impact review.

### 39.5. Risk, exception, incident và assurance

- [ ] Có risk register với impact/evidence/owner/due date.
- [ ] Risk acceptance authority được xác thực.
- [ ] Exception hạn actor/asset/field/tenant/recipient/time.
- [ ] Exception có expiry, review và revocation evidence.
- [ ] Risk accepted và control verified có status riêng.
- [ ] Governance role approval không dựa payload tự khai.
- [ ] Policy/code/config/evidence versions được pinning.
- [ ] Async execution revalidates scope khi schema/approval thay.
- [ ] SOC/incident commander và privacy/legal có interface rõ.
- [ ] Incident report ghi potential vs confirmed exposure.
- [ ] Có safe evidence/forensic handling và chain of custody nếu cần.
- [ ] Reviewer không tự phán legal obligations/deadlines.
- [ ] Independent tests/assurance cho high-risk controls.
- [ ] Ticket CLOSED không tự chuyển security control PASS.
- [ ] Open unknown vendor paths có named risk owner.
- [ ] Metrics có denominator/source health và uncovered criticals.
- [ ] Training đo behavior/controls, không chỉ attendance.
- [ ] Có synthetic tests từ SO-T001..SO-T100 theo scope.
- [ ] DoD ghi đúng limitations, không tuyên compliance không chứng minh.

## 40. Tổng kết: Security officer tạo kỷ luật quyết định và kiểm chứng

Một **Security officer role** hiệu quả trả lời sáu câu hỏi:

1. **Who is accountable?** Business/data owner nào chịu trách nhiệm purpose, ai vận hành controls, ai review, ai chấp nhận residual risk và ai audit độc lập?
2. **What is the mandate?** Charter có giao quyền yêu cầu bằng chứng, raise blocking finding, escalate/coordinate incidents nhưng **không mặc định cấp global admin hoặc legal authority**?
3. **What data is at risk?** Assets, fields, class/labels, tenants, recipients, logs, backups, AI and test copies ở đâu và có thật sự cần thiết không?
4. **Which controls are effective?** IAM/ABAC/JIT/KMS/DLP/field projections/retention có verified negative tests và runtime evidence hay chỉ có policy text?
5. **How are exceptions and incidents handled?** Có tách request–approve–implement–verify, thời hạn, containment, privacy/legal coordination, downstream copy lifecycle và escalation?
6. **What is proven?** Evidence và unknowns phân biệt documented/configured/observed/tested/retained/deleted, báo theo đúng thời điểm và phạm vi?

**Ghi nhớ:** **Security officer không phải người “giữ mọi quyền và ký mọi quyết định về dữ liệu”.** Vai trò này tạo **charter rõ, RACI có accountability, segregation of duties, chuẩn kiểm soát, phản biện rủi ro, escalation có thẩm quyền và assurance dựa trên evidence**. Trong module phân loại và tối thiểu hóa dữ liệu, Security officer phải phối hợp data owners, engineering, privacy/legal, SOC, vendor management và risk leadership để bảo đảm **chỉ thu thập/chia sẻ dữ liệu cần thiết, đúng nhãn và mục đích, đúng quyền, có retention/deletion và quản trị mọi bản sao kể cả log, test và AI**. Một chữ ký review, hợp đồng vendor, mã hóa hay dashboard xanh **không tự chứng minh** mọi control đã hoạt động hoặc mọi copy đã được xóa. **Chỉ báo kết quả được xác minh trong phạm vi cụ thể, nêu rõ người chịu trách nhiệm và những đường dữ liệu chưa quan sát được.**












