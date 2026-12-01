# Data classification policy

## 1. Vấn đề: có nhãn nhưng không có chính sách vận hành

Một nền tảng học tập lưu hồ sơ học viên, điểm kiểm tra, tài liệu khóa học, log truy cập, sự kiện Kafka, báo cáo và bản sao lưu. Nhóm sản phẩm gắn nhãn `CONFIDENTIAL` lên bảng `learner_profile`; nhóm dữ liệu lại xuất CSV `gradebook` tới một công cụ phân tích và cho rằng đã đủ bảo vệ vì file nằm trong bucket riêng. Một service khác đưa email học viên vào APM trace, còn CI lưu database snapshot từ production để kiểm thử. Khi học viên đóng tài khoản, database gốc được xóa nhưng kết quả tìm kiếm, logs, bản xuất nghiên cứu và bản sao thử nghiệm chưa được xem xét.

Điều sai không chỉ nằm ở một quy tắc kỹ thuật. Tổ chức thiếu câu trả lời thống nhất cho các câu hỏi:

- **Phân loại cái gì?** Dataset, field, record, file, log, model feature, backup hay dữ liệu bên thứ ba?
- **Phân loại theo tiêu chí nào?** Khả năng gây tổn hại nếu tiết lộ, sửa sai, mất khả dụng, sử dụng sai mục đích hoặc liên kết được với cá nhân?
- **Ai chịu trách nhiệm?** Data owner, data steward, system owner, người tạo báo cáo, security/privacy hay vendor?
- **Nhãn dẫn tới yêu cầu nào?** Quyền truy cập, masking, mã hóa, hạn thu thập, lưu giữ, xuất dữ liệu, sử dụng trong test, logs hoặc AI?
- **Đổi nhãn bằng cách nào?** Khi nguồn thay đổi, thêm field, dùng cho mục đích mới, xuất tới đối tác hoặc phát hiện dữ liệu nhạy hơn?
- **Chứng minh thực thi ra sao?** Catalog, technical policy, kiểm thử, giám sát, audit, exception và remediation?

**Data classification policy** là chính sách xác định **đối tượng phải được phân loại, tiêu chí và cấp độ nhạy cảm/tác động, vai trò phê duyệt, kiểm soát tương ứng, cách áp dụng nhãn và quy trình đánh giá lại** trong vòng đời dữ liệu. Một nhãn chỉ có giá trị quản trị khi kéo theo quyết định có thể kiểm tra.

Đây là bài thuộc chương **Governance** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn, mục đích/phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa và bảo vệ logs, copies, backups, dữ liệu kiểm thử. Vì vậy, bài xem classification policy như nền tảng cho tất cả các kiểm soát trên, **không phải mục tiêu độc lập để gắn nhiều nhãn nhất có thể**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **classification level, data category, label, tag, policy, standard, procedure** và control implementation.
2. Xây taxonomy đơn giản, nhất quán và được phê duyệt, có tiêu chí phân loại theo disclosure/integrity/availability và privacy context.
3. Xác định source-of-truth, quyền sở hữu và RACI cho phân loại, thay đổi, ngoại lệ và xử lý sự cố.
4. Thiết kế metadata schema và policy evaluation theo nguồn, field, purpose, subject, recipient, environment và label version.
5. Áp classification cho structured/unstructured data, event payloads, logs, backups, cloud objects, test fixtures, analytics/AI và third-party sharing.
6. Liên kết phân loại với minimization, access/authorization, masking/redaction, encryption, DLP, retention, deletion và incident response, tránh suy ra control từ nhãn một cách cơ học.
7. Xây workflow reclassification, declassification, exception, policy drift và audit evidence.
8. Viết ví dụ YAML/JSON, SQL, Java/Spring Boot và Mermaid để mô hình hóa kiểm soát; thiết kế metrics và acceptance tests.

## 2. Policy, standard, procedure và label khác nhau

### 2.1. Policy

**Policy** trả lời “điều gì bắt buộc và vì sao”: dữ liệu trong scope phải có owner, classification và purpose; không đưa dữ liệu nhạy sang kênh chưa được duyệt; bảo vệ và xử lý theo chính sách vòng đời. Chính sách cần owner/phê duyệt/version/hiệu lực/phạm vi.

### 2.2. Standard

**Standard** quy định cách thống nhất để tuân policy: các cấp phân loại, định nghĩa field metadata, yêu cầu tối thiểu theo từng cấp, mẫu label, điều kiện phê duyệt export hoặc đặc điểm kiểm tra. Standard phải phản ánh threat model và quy định applicable.

### 2.3. Procedure và runbook

**Procedure** nêu các bước vận hành: người tạo dataset khai báo owner và purpose; steward kiểm data dictionary; security review sensitive data; hệ thống gắn tag; xác minh controls. **Runbook** xử lý tình huống cụ thể như phát hiện file bị public hoặc label sai.

### 2.4. Label/tag

**Label** là kết quả phân loại (ví dụ `RESTRICTED`). **Tag** là metadata cụ thể gắn lên asset (ví dụ `data_classification=RESTRICTED` hoặc `pii_category=CONTACT`). Tag có thể bị sửa/lệch, vì vậy **không tự là enforcement**.

### 2.5. Data category

Category mô tả **bản chất dữ liệu**: `PII_CONTACT`, `AUTH_CREDENTIAL`, `ACADEMIC_SCORE`, `PAYMENT_REFERENCE`, `SUPPORT_NOTE`, `PUBLIC_COURSE_CONTENT`. Category không phải mức độ công khai. Một câu trả lời bài tập có thể thuộc category `ASSESSMENT_SUBMISSION` và label `CONFIDENTIAL`, nhưng tùy bối cảnh có thể cần nhiều control riêng.

### 2.6. Data handling rule

Handling rule trả lời dữ liệu có được thu thập, xem, trích xuất, chia sẻ, lưu vào log, đưa vào test/AI, giữ trong bao lâu và xóa thế nào. Cùng label `CONFIDENTIAL` có thể có retention và authorized recipients khác nhau theo purpose/contract.

### 2.7. Dữ liệu không phải lúc nào có một nhãn

Một bản ghi có thể gồm email, điểm, credential reset token, ghi chú hỗ trợ và thông tin liên quan người giám hộ. Policy có thể yêu cầu classification theo field và derived export; dataset-level label là tổng hợp cho một use case, không cho phép bỏ qua từng sensitive subfield.

### 2.8. Trật tự triển khai

```text
Business purpose + processing inventory
    → data category/impact/context
    → approved classification decision
    → label/tag + effective policy reference
    → authorization/minimization/retention/control plan
    → enforced technical controls
    → evidence/monitoring/reassessment
```

Không đảo ngược thành “lấy nhãn từ người dùng rồi mặc định được phép làm mọi việc thuộc cấp nhãn đó”.

## 3. Phạm vi chính sách và định nghĩa đối tượng

### 3.1. Bao phủ từ nguồn đến bản sao

Policy nên áp cho dữ liệu do tổ chức tạo, thu thập, xử lý, lưu trữ, truyền tải hoặc chia sẻ trong phạm vi được xác định. Không chỉ databases: gồm API payload, message keys/headers, cache, object version, logs, backups, test artifacts, screenshots, dashboards, AI prompts/embeddings, employee exports và vendor copies.

### 3.2. Data assets và units

| Đơn vị | Ví dụ | Điểm cần xem |
| --- | --- | --- |
| Data product | Báo cáo hoàn thành khóa học | Audience/purpose/aggregate disclosure |
| Database/schema/table | `learning.gradebook` | RLS, indexes, replicas, backup |
| Field/column | `guardian_phone` | Direct identifier, purpose |
| Record/group | Kết quả lớp 3 người | Small cohort risk |
| File/object | PDF chứng chỉ | Nội dung + metadata + QR |
| Message/event | `AssessmentSubmitted` | Key/header/payload/DLQ |
| Log/trace | API error span | Raw values, sinks |
| Derived representation | Risk score/embedding | Linkability/inference |
| External copy | Vendor dataset | Contract/role/subprocessor |
| Backup/snapshot | PITR/CI DB clone | Preservation/restore/TTL |

### 3.3. Asset hierarchy

Một dataset có nhiều field-level categories. File export chứa tổ hợp fields phải được quyết định theo **đúng nội dung xuất và hoàn cảnh truy cập**; không tự gắn PUBLIC chỉ vì phần lớn columns không nhạy. Một backup có thể chứa hàng trăm tables thuộc nhiều categories; policy cần controls theo mức rủi ro của content trong scope.

### 3.4. Identifiable vs anonymous

`SHA-256(email)`, pseudonymous IDs, near-unique course/time patterns, embeddings và free text có thể vẫn linkable. Không coi dữ liệu “đã masking” hay “aggregate” tự động được xếp PUBLIC. Khả năng vô danh cần kiểm riêng theo context/threat model.

### 3.5. External datasets

Received data từ đối tác có thể đi kèm contractual confidentiality/usage restrictions. Policy phải ghi source, owner, allowed purposes/recipients, jurisdiction/contract refs, onward-transfer rules, classification và expiry; không tự hạ label vì dữ liệu đến từ vendor.

### 3.6. Third-party roles

Controller, processor, subprocessor hoặc independent controller là vai trò theo hoạt động xử lý và pháp luật/hợp đồng áp dụng. Classification policy không tự quyết vai trò pháp lý, nhưng phải liên kết review roles/obligations khi chuyển dữ liệu.

### 3.7. Shadow copies

CSV trong email cá nhân, file trên local laptop, notebook cache hoặc unsupported SaaS có thể không được catalog quét. Chính sách phải kết hợp procurement/IAM/DLP/education/incident reporting để quản lý outside paths; scan coverage UNKNOWN không bằng zero copies.

### 3.8. Policy boundaries

Một policy có thể áp cho nội bộ, contractors, customers và vendors với điều kiện khác nhau; phải ghi actor/access context. Đừng viết “mọi dữ liệu do tổ chức giữ” rồi không định nghĩa các bên có thực sự chịu sự kiểm soát kỹ thuật/hợp đồng nào.

## 4. Nguyên tắc thiết kế chính sách phân loại

### 4.1. Purpose first

**Không thu thập dữ liệu chỉ vì có thể gắn nhãn và bảo vệ nó.** Mỗi xử lý cần purpose, necessity, lawful/contractual basis khi applicable, owner và retention logic. Classification là công cụ xác định mức kiểm soát sau khi đã quyết dữ liệu có cần xử lý không.

### 4.2. Need-to-know và least privilege

Label không tự cấp quyền. Quyền truy cập phụ thuộc principal, role, purpose, tenant, resource ownership, time/location/session risk và obligation. Một administrator có access kỹ thuật chưa chắc có legitimate business purpose để đọc học viên.

### 4.3. Conservative handling for unknowns

Asset không có classification hoặc nhận diện detector không đủ → `UNKNOWN/REVIEW_REQUIRED` với default protection phù hợp theo risk, không tự PUBLIC. Một control “fail closed” cần thiết kế cùng availability/recovery để không gây xóa dữ liệu sai hoặc gián đoạn trọng yếu.

### 4.4. Minimize before classify for transfer

Khi API chỉ cần completion status, không truyền toàn learner profile rồi cố label nó. Dùng explicit projection, purpose-bound event schemas và deny unexpected fields. Classification vẫn cần cho phần còn lại.

### 4.5. Context matters

Một danh sách tên người công khai có thể ít nhạy theo một purpose; cùng tên gắn với hỗ trợ học tập chuyên biệt hoặc kết quả điểm số có thể nhạy hơn. Không đưa bảng mapping keyword→label làm quyết định cuối cho mọi hoàn cảnh.

### 4.6. Reproducibility and evidence

Decision phải có `policyVersionRef`, decision rationale, classifier/method version, reviewer, effective date, source scope và controls. Nhãn gắn bởi auto scanner chỉ là observation nếu chưa đạt confidence/review rule.

### 4.7. Change and continuous review

Schema change, new purpose, new recipient/vendor, sensitive-field discovery, public release, AI model feature, contract change hoặc incident phải trigger review. Policy không chỉ được duyệt một lần khi tạo database.

### 4.8. Outcome over labeling volume

Số nhãn gắn được không chứng minh an toàn. Đo tỷ lệ asset có owner/retention, unapproved exports bị chặn, log data leakage giảm, exceptions được xử lý, deletion verified theo scope và residual unknowns.

## 5. Taxonomy minh họa: mức độ nhạy cảm và tác động

### 5.1. Ví dụ bốn mức

| Mức | Định nghĩa minh họa | Ví dụ |
| --- | --- | --- |
| **PUBLIC** | Được phép công bố rộng sau approval và kiểm nội dung | Trang mô tả khóa học đã duyệt |
| **INTERNAL** | Chỉ dành cho hoạt động nội bộ, lộ ra ngoài có tác động hạn chế nhưng không được tự public | Kế hoạch điều phối thông thường |
| **CONFIDENTIAL** | Có thể gây hại đáng kể cho người học/tổ chức nếu lộ hoặc dùng sai | Email học viên, điểm, support notes |
| **RESTRICTED** | Rủi ro cao/kiểm soát nghiêm ngặt: secrets, strong identifiers, special categories khi applicable, hoặc bulk sensitive data | API secrets, identity documents, authentication material |

**Bảng là taxonomy giáo dục**, không phải hệ phân loại bắt buộc theo pháp luật cho mọi quốc gia hay tổ chức. Cấp độ phải được phê duyệt theo threat model, scale, obligations và business context. Có thể dùng tên khác nếu định nghĩa/tính ánh xạ rõ.

### 5.2. Không mặc định PUBLIC khi có trên Internet

Thông tin từng bị lộ công khai không tự trở thành dữ liệu được phép tái sử dụng cho mọi mục đích. Source, legal status, sensitivity, secondary-use risks và privacy concerns vẫn cần xem xét.

### 5.3. Tác động tới confidentiality

Nếu lộ email/mã đăng nhập hoặc kết quả thi, ai có thể bị ảnh hưởng, mức độ, số subjects, khả năng misuse, breach obligations, audience và exposure reachability là gì? Bulk dataset có thể có impact khác single protected record.

### 5.4. Tác động tới integrity

Một đáp án mẫu public nhưng bị sửa sai có thể gây ảnh hưởng học tập; điểm thi bị sửa gây ảnh hưởng trực tiếp cho học viên. Policy có thể đánh giá integrity risk độc lập với confidentiality, không ép mọi asset thành một con số tổng đơn giản.

### 5.5. Tác động tới availability

Mất bảng kết quả cuối kỳ hoặc hệ thống cấp chứng chỉ có thể gây gián đoạn lớn. Confidentiality level thấp không tự có nghĩa backup/recovery requirement thấp. Availability assessment nên được lưu riêng theo BIA/DR plan.

### 5.6. Privacy và legal constraints

Một data category có yêu cầu đặc thù (ví dụ data subjects/minors, legal hold, regulated identity, contractual confidentiality) cần control overlays theo luật/hợp đồng áp dụng. Không nói mọi email đều thuộc cùng một cấp “theo luật” nếu chưa có quy định/context.

### 5.7. Record/field mixing

Nếu một CSV gồm 99% course IDs PUBLIC và 1% reset tokens, không hạ toàn file xuống INTERNAL theo majority. Cần projection/redaction/segregation trước export; nếu không thể tách, áp controls phù hợp phần nhạy nhất và purpose/recipient.

### 5.8. Levels không phải permissions

`PUBLIC` cũng có thể yêu cầu release approval, copyright/license và integrity. `RESTRICTED` không tự có retention vô hạn. Label định hướng control baseline; authorization/retention/purpose vẫn cần quyết định riêng.

## 6. Tiêu chí quyết định classification: từ category đến tác động

### 6.1. Quy trình đánh giá hai bước

Bước một nhận diện **loại nội dung** (PII contact, learning results, credentials, free text, telemetry, source code, public learning content). Bước hai xem **tác động theo hoàn cảnh**: confidentiality, integrity, availability, quy mô, audience, khả năng liên kết, mục đích và contractual/regulatory constraints. Không suy mọi category có duy nhất một label trong mọi hệ thống.

### 6.2. Decision questions

```text
1. Data describes or can be linked to which subjects/entities?
2. What business purpose requires each field?
3. Who may access the source and derived copies?
4. What happens if it is disclosed, modified, lost, or retained too long?
5. Is the content public by authorized release, or merely exposed?
6. Which external recipients, jurisdictions, obligations and contracts apply?
7. What attributes become sensitive when joined with another dataset?
8. Are there backup, logs, test, AI or third-party copies?
9. What controls and evidence are feasible?
10. Who approves the decision and when must it be reviewed?
```

### 6.3. Scale and aggregation

100.000 học viên với contact+grade có thể tạo exposure khác một report cohort đã tổng hợp. Bulk count không tự tăng label theo một công thức chung, nhưng là input quan trọng để đánh giá privacy impact và response prioritization.

### 6.4. Linkability

Một `learner_hash` được dùng qua mọi sản phẩm có thể thành stable pseudonymous identifier. Nó có thể được nối với score/time/course và dữ liệu phụ. Classification nên xem context, không chỉ tìm `@` trong string.

### 6.5. Unstructured data

Ghi chú hỗ trợ, bài tự luận, attachments và logs chứa dữ liệu không nằm trong schema chính thức. Không phân loại theo tên bucket `support/` và mặc định INTERNAL; sử dụng content review/detectors có kiểm soát, sample strategy, xử lý unknowns.

### 6.6. Integrity/availability overlay

Ví dụ public certificate validation key/document có thể cần integrity protection cao; hệ thống registration có thể cần availability cao. Nếu tổ chức dùng trục riêng như `integrityCriticality=HIGH`, cần nêu cách map tới controls, không ép vào mức confidentiality.

### 6.7. Định nghĩa quyết định theo thời điểm

Một report trước public release có thể CONFIDENTIAL do chưa phê duyệt; sau release đã duyệt, **đúng bản report và đúng phạm vi** có thể PUBLIC. Source data/working files không tự PUBLIC theo. Cần record change rationale/time/approved output fingerprint.

### 6.8. Khi không đủ bằng chứng

Trạng thái `UNCLASSIFIED/UNKNOWN/REVIEW_REQUIRED` và protective default rõ; không tự gắn `INTERNAL` vì automation không đọc được PDF. Một finding không phân loại được phải có owner/review deadline và không tự bị xóa nếu subject retention/hold chưa rõ.

## 7. Data category catalog và các overlay

### 7.1. Ví dụ category registry

| Category | Ví dụ fields | Đặc điểm cần kiểm |
| --- | --- | --- |
| `PUBLIC_LEARNING_CONTENT` | Title, description được phát hành | Release approval, copyright, integrity |
| `PII_CONTACT` | Email, phone, address | Identifiability, communication purpose |
| `PII_ACCOUNT` | Name, learner ID, account links | Subject mapping, tenancy |
| `AUTH_SECRET` | Password reset token, API key | Secret handling/rotation, không log |
| `ACADEMIC_RECORD` | Score, answer submission, certificate | Accuracy, access, retention |
| `SUPPORT_FREE_TEXT` | Support notes, attachments | Mixed/unstructured PII |
| `SESSION_TELEMETRY` | IP, device metadata, event traces | Linkability, data minimization |
| `PAYMENT_REFERENCE` | Billing reference, transaction status | Financial/contractual context |
| `MODEL_DERIVED` | Prediction, embedding, feature vector | Inference and re-identification |
| `SECURITY_AUDIT` | Incident/action metadata | Forensics/integrity/access |
| `TEST_DATA` | Synthetic/derived fixtures | Provenance, production contamination |

### 7.2. Category ≠ classification

Một `ACADEMIC_RECORD` có thể chứa cá nhân/nhóm/aggregate và nhiều purposes. Registry mô tả constraints/risk factors, classification decision gắn đúng asset/release/recipient context. Không xây logic `if category then label=...` mà không có exception/review semantics.

### 7.3. Overlay cho credentials

Secret như live access token thường cần controls chuyên biệt hơn “RESTRICTED”: vault/KMS, short lifetime, no plaintext logs, rotation/revocation, scoped service identities. **Mã hóa** không làm secret an toàn nếu key lộ hoặc endpoint có quyền trả plaintext.

### 7.4. Overlay theo đối tượng

Learners, guardians, staff, instructors, contractors và những người xuất hiện trong support notes có quyền/điều kiện xử lý khác nhau. Một record có thể chứa nhiều subjects, không thể dùng một subjectRef để áp deletion/consent mù quáng.

### 7.5. Overlay của pháp lý/hợp đồng

Với dữ liệu chịu retention obligation, contractual disclosure restriction hoặc preservation hold, ghi `obligationRef`, jurisdiction/context và policy version. Không tự coi nhãn `RESTRICTED` là căn cứ pháp lý để giữ dữ liệu vô thời hạn.

### 7.6. Derived/inferred categories

Một embedding hoặc risk score không có email vẫn có thể phản ánh thông tin nhạy; khi field đầu vào chuyển thành derived dataset, classification cần xét lineage/linkage/inference và intended audience, không tự “giảm một cấp” qua transform.

### 7.7. High-volume categories

Logs, clickstream, device events và support tickets có thể là high-volume và không đồng nhất. Không dùng một label PUBLIC cho toàn `telemetry`; theo nguồn/field/event type và default conservative classification khi unknown payload.

### 7.8. Registry governance

Category code, description, examples/counterexamples, semantic owner, mapping/controls, effective version và deprecation policy phải được quản lý; đổi tên category không được làm labels ở Kafka/staging/old backups mất ý nghĩa.

## 8. Governance roles: RACI và quyền quyết định

### 8.1. Vai trò cốt lõi

- **Data owner:** Chịu trách nhiệm business purpose, data criticality và quyết định classification trong authority được giao.
- **Data steward:** Duy trì data dictionary/catalog, classification metadata, review cadence và chất lượng lineage.
- **System/service owner:** Bảo đảm controls kỹ thuật ở DB/API/storage/logs/backup và chứng cứ vận hành.
- **Security:** Đề xuất baseline controls, threat model, access/DLP/security monitoring và xử lý vi phạm.
- **Privacy/legal/compliance:** Đánh giá luật/hợp đồng, processing purpose/rights, external sharing và exceptions khi applicable.
- **Data producer/developer:** Khai báo fields/source/transform, giữ schema contracts, thực thi/kiểm thử policy.
- **Recipient/vendor manager:** Theo dõi quyền chia sẻ, contract/processor obligations, deletion/return và assurance.
- **Audit/risk:** Đánh giá hiệu lực và độc lập trong phạm vi tổ chức, không tự biến audit thành quyền truy cập raw PII vô hạn.

### 8.2. RACI tham khảo

| Hoạt động | Data owner | Steward | System owner | Security | Privacy/legal |
| --- | --- | --- | --- | --- | --- |
| Mục đích/necessity | **A** | R | C | C | C |
| Classification proposal | **A** | **R** | C | C | C |
| Sensitive legal/contract review | C | R | C | C | **A/R** theo tổ chức |
| Catalog label/version | A | **R** | C | C | C |
| Technical enforcement | C | C | **A/R** | C | C |
| External sharing approval | **A** | R | C | C | C/A theo luật |
| Reclassification/declassification | **A** | **R** | C | C | C |
| Exception approval | A theo risk | R | R | A/C theo risk | A/C theo obligation |
| Review/audit evidence | A | **R** | **R** | C | C |

RACI **chỉ là ví dụ**, không tạo hai người Accountable không rõ. Tổ chức phải chỉ rõ authority/delegation/segregation of duties cho từng decision. Khi có quyền pháp lý riêng, không “override” bởi data owner kỹ thuật.

### 8.3. Ai được thay label?

Một analyst có thể yêu cầu sửa nhãn nhưng không tự hạ từ RESTRICTED xuống PUBLIC để export cho tiện. Cần evidence, reviewer đúng authority, reason, affected assets/downstream copies và effective time. Khả năng update tag trong bucket không tương đương quyền phê duyệt chính sách.

### 8.4. Automation ownership

Detector chỉ phát hiện possible PII/sensitivity. Nếu confidence thấp, case cần steward/owner review. Nếu scanner thay label tự động, phải có policy-level authority, version, override limits và audit, tránh false negatives downgrade.

### 8.5. Segregation of duties

Người đề nghị external export không nên đồng thời là người độc lập cuối cùng cho high-risk classification downgrade; code owner không tự bypass security gate bằng metadata flag do user gửi. Design review workflow theo mức risk.

### 8.6. Vendor ownership

Chỉ định owner chịu trách nhiệm vendor dataflows, subprocessors, catalog/contract drift và offboarding. Đừng xóa vendor khỏi inventory khi ngừng tích hợp nếu historical copies/deletion obligations vẫn mở.

### 8.7. Incident escalation

Nếu phát hiện confidential data public exposure, người vận hành có thể containment theo playbook dù classification review chưa xong, đồng thời preserve minimal evidence và liên hệ security/privacy/legal. Không chờ monthly steward review khi đang có rò rỉ.

### 8.8. Accountability không phải giấy tờ

Policy signed nhưng không ai sửa bucket permissions, tests hay job exports thì không hiệu lực. RACI phải nối đến concrete control owners, release gates, SLAs, on-call và evidence.

## 9. Metadata model cho nhãn và quyết định

### 9.1. Không chỉ lưu một chuỗi

```yaml
data_classification_record:
  asset_ref: LEARNING-GRADE-DATASET
  asset_type: DATASET
  schema_version_ref: grade-schema-v4
  data_categories: [ACADEMIC_RECORD, PII_ACCOUNT]
  confidentiality_label: CONFIDENTIAL
  integrity_criticality: HIGH
  availability_criticality: MEDIUM
  purpose_refs: [ACADEMIC_ASSESSMENT, APPROVED_APPEAL_HANDLING]
  owner_ref: academic-data-owner
  steward_ref: learning-data-steward
  classification_policy_ref: DATA-CLASSIFICATION-v3
  decision_method: OWNER_REVIEWED_FIELD_INVENTORY
  decision_ref: CLASS-DECISION-017
  decision_state: APPROVED_FOR_DEFINED_SCOPE
  effective_at: "2026-11-30T02:00:00Z"
  next_review_trigger: SCHEMA_OR_RECIPIENT_CHANGE
  retention_policy_ref: ACADEMIC-RECORD-RETENTION-v4
  approved_access_policy_ref: ASSESSMENT-RBAC-ABAC-v2
  downstream_lineage_ref: GRADE-DATAFLOW-v4
```

Các refs/giá trị synthetic; classification record là metadata, không tự thực thi. Khi thông tin thiếu, dùng `UNKNOWN/PENDING` thay cố điền false values.

### 9.2. Label semantics và namespace

Nên định nghĩa canonical names/codes, allowed values, synonyms, version, effective time và mapping across systems. Ví dụ `confidentialityLabel=CONFIDENTIAL` khác `dataCategory=PII_CONTACT`, tránh dùng chung key `classification` cho hai ý nghĩa.

### 9.3. Stable asset identity

`assetRef` cần unique trong đúng scope (tenant/service/region/version khi thích hợp). Không dùng full email, raw file path hoặc signed URL làm assetRef. Một ID opaque vẫn có thể linkable, cần protected mapping và access controls.

### 9.4. Source of truth

Catalog/approved classification registry là nguồn quyết định; object tags, DB comments và headers là **các bản materialized metadata** cần đồng bộ. Khi tag và registry mâu thuẫn, policy phải chỉ ra precedence và safe fallback.

### 9.5. Versioning

Nếu policy v3 nâng `support_note` lên RESTRICTED, các old object versions, logs, embeddings và vendor copies cần review/control remediation; không đổi một YAML tag rồi tự tin mọi bản sao an toàn.

### 9.6. Provenance

Ghi human-reviewed, auto-detected, inherited, propagated, contract-required, overridden, legacy inferred, with evidence/confidence. `confidence=0.98` không thể đồng nghĩa permission-to-share nếu detector chưa được đánh giá/calibrated.

### 9.7. Lifecycle timestamps

`createdAt`, `classifiedAt`, `effectiveAt`, `lastVerifiedAt`, `reviewDueAt` và `declassifiedAt` khác nhau. Không reset retention trigger do ai đó cập nhật label để tránh kéo dài dữ liệu vô hạn.

### 9.8. Metadata cũng cần retention

Catalog chứa source refs, tenant maps, subject scopes, sensitivity và system topology có thể nhạy. Giới hạn quyền/audit/TTL cho evidence; không giữ full PII chỉ để “chứng minh label đúng”.

## 10. Khi nào phải phân loại và đánh giá lại?

### 10.1. Tại thiết kế

Data schema/event contract mới cần declared purpose, field categories, owner, recipient và retention trước khi vào production. CI có thể block unknown sensitive fields theo policy.

### 10.2. Tại ingestion

Kiểm file uploads, free-text, API request payloads và incoming vendor datasets; nếu chưa xác minh, quarantine/limited processing đúng scope, không đẩy dữ liệu rủi ro vào shared log/analytics.

### 10.3. Khi transformation

Derived tables/reports có thể được generalize, redact hoặc aggregate. Reclassification chỉ sau risk evaluation/output tests và approval nếu required; input source vẫn giữ label. Không tự giảm label vì đã chạy một function tên `mask()`.

### 10.4. Khi chia sẻ

API response, research CSV, webhook, Kafka event, vendor upload và public certificate đều cần scope/field/recipient checks. Source label là input, nhưng output classification có thể khác vì fields hoặc audience; quyết định không tự lan mù quáng.

### 10.5. Khi bổ sung dữ liệu phụ

Hai datasets INTERNAL khi riêng rẽ có thể tạo profile nhạy khi join. Trigger classification reassessment khi thêm stable ID, geography/time precision, ML inference hoặc public auxiliary data làm tăng linkability.

### 10.6. Khi đổi storage/control

New replica, backup, object version, log sink, AI vector store hoặc region không nhất thiết đổi category nhưng có thể đổi exposure/access/retention posture. Policy cần risk-based review và technical control propagation.

### 10.7. Sau sự cố hoặc phát hiện sai

Nếu scanner phát hiện raw ID trong data product đã gắn PUBLIC, tạm dừng sharing/contain theo incident process, triage provenance, cập nhật labels và remediation copies. Không chỉ “sửa label từ PUBLIC sang CONFIDENTIAL” rồi đóng case.

### 10.8. Declassification

Hạ classification chỉ khi có **nội dung/điều kiện mới và bằng chứng** (ví dụ approved public release, irreversible aggregation theo threat model thích hợp, dữ liệu hết nhạy theo review). Có authorization, version, recipient scope, source-copies separation và audit. Không bỏ encryption/access mặc định ở các raw copies khi một output được public.

## 11. Manual, automated và hybrid classification

### 11.1. Phân loại thủ công

Data owner/steward hiểu mục đích và ngữ nghĩa business: một chuỗi dạng số có thể là exam session ID hoặc national identifier. Manual review hữu ích với data product mới, high-risk changes, rare free-text attributes và quyết định declassification; nhưng dễ chậm/không nhất quán nếu không có tiêu chí, mẫu form và SLA.

### 11.2. Rule-based detectors

Regex cho email/phone, schema field annotations, allowlist/denylist, file metadata, object prefix hoặc document classification giúp tìm candidates. **False positives/false negatives** luôn tồn tại; không hạ label dựa trên kết quả “regex không tìm thấy”.

### 11.3. ML-based detectors

NER/text classifier hoặc DLP engine có thể nhận ra nội dung không theo format. Cần evaluation dataset hợp lệ, precision/recall theo language/field/class, drift, adversarial inputs, calibration và bảo vệ nội dung quét. Một score cao cũng không thay thế quyền quyết định business/legal.

### 11.4. Confidence và human review

```yaml
classification_detection:
  observation_ref: SCAN-SYNTH-017
  asset_ref: SUPPORT-FREE-TEXT-DATASET
  candidate_categories: [PII_CONTACT, SUPPORT_FREE_TEXT]
  proposed_label: CONFIDENTIAL
  detector_ref: CONTENT-DETECTOR-v3
  confidence_band: HIGH
  decision_state: PENDING_OWNER_REVIEW
  content_sample_exported: false
```

`confidence_band=HIGH` là kết quả detector; quyết định `PENDING_OWNER_REVIEW` tách rời. Với clear high-risk secret findings, containment có thể cần được kích hoạt tự động theo approved playbook trước review.

### 11.5. Hybrid workflow

Sử dụng rules để phân loại obvious schema categories, detectors để tìm unexpected PII và human approval cho ambiguous/downgrade/external sharing. Human reviewer phải có quyền/need-to-know và tool không expose toàn raw data cho cả nhóm.

### 11.6. Sampling và coverage

Nếu scan 10% documents, kết quả là sample-based finding, không chứng minh 90% còn lại an toàn. Báo coverage, error/missing files, supported languages/formats và stale scans. Khi scanner không đọc được encrypted PDF, dùng UNKNOWN với owner/action.

### 11.7. Conflict resolution

Owner gắn `PUBLIC` nhưng detector thấy credential-like string: policy yêu cầu review/containment theo evidence, không cho auto-downlevel; cũng không tự khẳng định đây là token thật nếu chỉ pattern match. Ghi source-of-truth và escalation.

### 11.8. Test the classifier

Synthetic canary positives/negatives, Unicode Vietnamese names, nested JSON, PDF/Office hidden metadata, hashed identifiers, rare course contexts, SQL/log payloads và source changes. Evaluation phải xem actual field/image/text coverage, không chỉ accuracy toàn bộ.

## 12. Label inheritance và propagation qua transformations

### 12.1. Quy tắc bảo thủ

Khi combine hai sources, default handling không được thấp hơn những control constraints liên quan của các source inputs, trừ khi có **approved transform và evidence** chứng minh output có khác biệt risk/purpose. Không có một hàm toán học `max(label)` đủ cho mọi scenario nếu classification đa chiều.

### 12.2. Field projection

API chỉ xuất `completion_status` và `course_category` thì output có thể yêu cầu scope khác full profile. Tuy nhiên, exact timing+rare course vẫn có thể linkable; classification lại theo output/audience, không kế thừa PUBLIC máy móc.

### 12.3. Aggregation

`COUNT(DISTINCT learner_ref)` theo quarter/course có thể phù hợp reporting; small-cell disclosure và repeated filter differencing vẫn có risk. Classification downgrade cần privacy evaluation theo audience/release, không chỉ kiểm không còn email.

### 12.4. Pseudonymization

HMAC/opaque token giảm direct identity exposure nhưng có key/mapping/linkability. Gắn category `PSEUDONYMOUS_IDENTIFIER` hoặc overlay và giữ controls. Không tự PUBLIC.

### 12.5. CDC/event propagation

Một database column được reclassified; CDC topic key/header/payload, DLQ, mirrored broker, consumers, warehouse sinks và replay backups cũng cần review. Event schema compatibility không phải privacy compatibility.

### 12.6. Logs/traces

Application logger có thể serialize same object vào log: nếu body có RESTRICTED credential, log copy có classification/risk tương ứng; nhưng policy lý tưởng là chặn ghi credential từ đầu, không cố gắn label sau khi leak.

### 12.7. Backups/archives

Backup giữ source content at time-of-snapshot; khi source reclassified hoặc deleted, historical snapshots có risk và retention riêng. Không tự làm old bytes biến đổi chỉ vì catalog đổi label. Restore cần reconcile current access/deletion.

### 12.8. Derived AI data

Feature store, embeddings, prompt outputs và model summaries có thể chứa hoặc suy ra dữ liệu nhạy. Lineage/semantic assessment cần bao phủ derived attributes, model version, training/evaluation snapshots; không chỉ classify original documents.

## 13. Policy-to-control mapping: không có một bảng áp dụng mù quáng

### 13.1. Baseline controls minh họa

| Control dimension | PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
| --- | --- | --- | --- | --- |
| Authorized release | Nội dung đã duyệt | Nội bộ đúng mục đích | Approved audience+purpose | Approval chuyên biệt theo risk |
| Authentication | Tùy chức năng | Thường cần | Bắt buộc khi đọc private | Strong/scoped identities, JIT khi phù hợp |
| Authorization | Integrity/admin controls | Role/team scope | Least privilege + tenant/subject context | Need-to-know, strict audit, elevated safeguards |
| Network | Secure delivery | Secure channels | TLS/segmentation theo architecture | TLS và strong peer identity theo threat model |
| At rest | Theo system risk | Theo baseline | Encryption và key controls | Strong key separation/rotation nếu cần |
| Export | Content rights | Internal authorized | Scoped export, DLP/audit | High-risk review, minimize/controlled destination |
| Logging | Không log secrets | Metadata-first | Redaction/limited retention | No raw sensitive values; protected exceptions |
| Test use | Authorized public fixture | Synthetic preferred | Synthetic or approved de-identified | No routine raw test copies |
| Retention | Purpose/obligation | Purpose/obligation | Purpose/obligation + safe disposal | Purpose/obligation + higher assurance |
| Monitoring | Integrity/availability | Owner/tag drift | DLP/retention/access findings | Higher-priority violations and visibility |

Mỗi ô chỉ là baseline ví dụ; **không thay thế** legal/contract obligations, incident needs hay business BIA. Với PUBLIC, website vẫn cần TLS và integrity; với RESTRICTED, không tự giữ data dài hơn.

### 13.2. Control overlays

Credentials, regulated identity documents, minors' data, bulk exports, third-party transfers, legal holds hoặc public release có quy tắc chuyên biệt. Ví dụ `SECRET_NO_LOG` phải áp cho AUTH_SECRET bất kể nhãn dataset, và `HOLD_RESTRICTED_USE` vẫn áp khi một retention deadline tới hạn.

### 13.3. Authorization decision

```text
decision = evaluate(
    verifiedPrincipal, authenticatedSession,
    requestedAction, resourceAssetAndFieldLabels,
    tenantOrSubjectScope, approvedPurpose,
    recipientAndEnvironment, policyVersion,
    legalAndContractObligations,
    riskSignalsAndExceptions
)
-> ALLOW / DENY / REVIEW_REQUIRED
-> field projection / masking / audit / retention obligations
```

Không nhận `approvedPurpose` hay `resourceClassification` từ client không tin cậy. Client có thể đề xuất purpose, nhưng server phải xác minh authorization/actual authority. Cache decisions cần scope/version/expiry.

### 13.4. Encryption không đủ

Dữ liệu được mã hóa khi truyền và lưu nhưng service/vendor có quyền decrypt vẫn có thể xuất lộ sai mục đích. Control cần access/purpose/retention/monitoring; không viết “đã AES-256 nên có thể chia sẻ rộng”.

### 13.5. DLP không đủ

Regex/detector có false negatives; encrypted archives, screenshots, stable hashes có thể lọt. DLP là một phần của defense-in-depth bên cạnh minimization, output contracts, IAM, approval và auditing.

### 13.6. Class-level retention không đủ

Cùng label CONFIDENTIAL, contact data có thể hết purpose sau account closure, academic grades có nghĩa vụ/appeal khác. Retention rule cần category, purpose, trigger, obligation, hold, copy type và recipient, không `if label==CONFIDENTIAL then keep 2 years`.

### 13.7. Deletion không phải bỏ tag

Xóa một tag `PII` hoặc đổi label không làm bytes biến mất. Disposition cần chạy per-target live stores, caches, logs, versions, backups, vendors theo policy và ghi evidence/uncertainty.

### 13.8. Positive controls

Chính sách tốt vẫn cho phép nội dung PUBLIC được công bố đúng quy trình, nhân viên có quyền xem báo cáo tối thiểu, dữ liệu backup hợp lệ được phục hồi và holds được tuân thủ. “Block all exports” có thể cản business hợp lệ và làm người dùng chuyển sang shadow IT.

## 14. Access control: RBAC, ABAC, ReBAC và purpose limitation

### 14.1. RBAC baseline

Role như `INSTRUCTOR`, `LEARNER`, `SUPPORT_AGENT`, `DATA_ANALYST` giúp quản access. Nhưng cùng role INSTRUCTOR chỉ nên xem learners thuộc khóa mình được phân công, không toàn database; đó là relation/attribute policy.

### 14.2. ABAC

Attribute-based checks có thể xét `classification,subjectRef,tenantRef,courseRef,purpose,environment,time,deviceTrust` và obligations. Cần attribute integrity; người gọi không thể tự gắn `classification=PUBLIC` hoặc `isOwner=true`.

### 14.3. ReBAC

Relationship-based authorization như instructor-teaches-course, learner-enrolled-course và supporter-assigned-case. Một label CONFIDENTIAL có thể áp cho điểm nhưng không quyết instructor nào được xem, nên cần relation checks.

### 14.4. Purpose constraint

Một support agent có thể cần địa chỉ email để gửi thông báo đúng case, nhưng không có quyền export toàn danh sách để marketing. Đừng coi READ privilege chung thành quyền mọi purpose; cần business workflow/access purpose được kiểm.

### 14.5. Row/field and query projection

Áp tenant/row restrictions tại service/DB phù hợp; field-level select/DTO projection/masking theo purpose. Một `SELECT *` rồi filter ở frontend vẫn tạo bản raw trong backend/logs và dễ lộ qua serializer.

### 14.6. Break-glass access

Sự cố có thể cần quyền tạm thời cao hơn, nhưng phải có strong identity, justification, scope, expiry, audit/review và khả năng revoke. Không dựng permanent “security_admin may view all PII” mà không trace use.

### 14.7. Decision caching

Khi classification hoặc employee role đổi, cache authorization cũ có thể cho phép quyền không còn hợp lệ. Cache key phải gồm relevant policy/resource/tenant versions, TTL hoặc invalidation strategy; kiểm eventual consistency/race.

### 14.8. Deny tests

Test user tenant A không đọc academic record tenant B; instructor không xem khóa ngoài assignment; support không tải bulk gradebook; partner không truy cập raw candidate; anonymous viewer chỉ thấy approved public content; metadata spoof bị bỏ qua.

## 15. Data minimization gắn trực tiếp vào classification policy

### 15.1. Data requirement contract

Mỗi feature/API/job cần mô tả business purpose, fields strictly needed, optional/derived alternatives, retention và recipients. Classification giúp nhận diện fields phải hạn chế, không thay câu hỏi “có thật cần field này không?”.

### 15.2. Ví dụ notification

Để gửi thông báo hoàn thành, email service có thể cần destination contact và template code; không cần full answer scripts, raw gradebook hoặc support notes. Nếu vendor cần email raw ở boundary, hạn use/retention và không serialize email khắp queue/logs.

### 15.3. Ví dụ analytics

Nghiên cứu xu hướng hoàn thành theo quý có thể dùng counts đã đánh giá disclosure thay row-level learner table. Nếu small cohorts, cần suppression/review; aggregate không tự anonymous trong mọi bối cảnh.

### 15.4. Telemetry minimization

Đo performance bằng route template, status, latency, safe error codes và traceRef, không cần raw email/authorization header. Classification policy nên cấm PII/secrets trong metric labels, tracing baggage, common shared logs trừ approved exceptional flow.

### 15.5. Storage minimization

Không lưu toàn raw request “just in case”; khi cần forensic sample phải có case/owner/TTL/access/hold, không chế độ DEBUG toàn cục không hạn. Sao chép prod DB sang test là hành động cần purpose/controls chứ không phải tiện ích mặc định.

### 15.6. Sharing minimization

Một PDF chỉ được chia sẻ với một đối tác để verify certificate không có quyền lan sang tất cả partners. Gắn recipientRef, data contract, allowed claims và onward-transfer restrictions. Classification high không thay approval cho từng mục đích.

### 15.7. Retention minimization

Thu thập tối thiểu và xóa khi purpose hết/đúng obligation sẽ giảm footprint; giữ bản sao logs/backups/tests quá hạn có thể tạo risk dù API live đã masking. Đo overdue copies và deletion assurance.

### 15.8. Measurement

Theo dõi `unnecessary_sensitive_fields_blocked`, `unknown_fields_seen`, `unapproved_exports`, `raw_pii_log_findings` và `copies_missing_purpose`; số cảnh báo cần contextualize coverage, không cố giảm bằng cách tắt detector.

## 16. Structured data: chính sách cho database và data warehouse

### 16.1. Schema-level classification không đủ

Một bảng `learner_profile` có trường contact, timestamps, feature flags và payment refs. Chỉ gắn label CONFIDENTIAL cho cả bảng là baseline, nhưng cần field category cho masking, projection, retention và export. Không phải ai được xem `completion_status` cũng được xem `guardian_phone`.

### 16.2. Data dictionary minh họa

| Field | Category | Label baseline | Purpose/handling note |
| --- | --- | --- | --- |
| `learner_ref` | PII_ACCOUNT | CONFIDENTIAL | Stable pseudonymous identifier |
| `email` | PII_CONTACT | CONFIDENTIAL | Contact/notification, no shared logs |
| `password_reset_token` | AUTH_SECRET | RESTRICTED | Secret vault/short TTL, never log |
| `course_ref` | COURSE_CONTEXT | INTERNAL/CONTEXTUAL | Rare course may become QI |
| `score` | ACADEMIC_RECORD | CONFIDENTIAL | Accuracy, assigned roles |
| `support_note` | SUPPORT_FREE_TEXT | CONFIDENTIAL/RESTRICTED per context | Unstructured review |
| `certificate_status` | ACADEMIC_RECORD | CONTEXTUAL | Public verification claim only if approved |
| `created_at` | TEMPORAL_METADATA | CONTEXTUAL | Correlation/linkability |

Các labels chỉ là ví dụ để diễn giải; thực tế cần impact review và các overlays bắt buộc. `CONTEXTUAL` ở bảng là nhắc đánh giá, **không phải cấp phân loại chính thức** trong taxonomy 4 mức.

### 16.3. SQL metadata model

```sql
CREATE TABLE governed_data_asset (
    asset_ref               VARCHAR(160) PRIMARY KEY,
    asset_kind              VARCHAR(64) NOT NULL,
    owning_service_ref      VARCHAR(160) NOT NULL,
    data_owner_ref          VARCHAR(160) NOT NULL,
    classification_policy_ref VARCHAR(160) NOT NULL,
    confidentiality_label   VARCHAR(40) NOT NULL,
    decision_state          VARCHAR(40) NOT NULL,
    decision_version        BIGINT NOT NULL DEFAULT 1,
    last_reviewed_at        TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL
);

CREATE TABLE governed_field_classification (
    asset_ref               VARCHAR(160) NOT NULL
                            REFERENCES governed_data_asset(asset_ref),
    field_ref               VARCHAR(160) NOT NULL,
    field_schema_version    VARCHAR(80) NOT NULL,
    data_category           VARCHAR(80) NOT NULL,
    confidentiality_label   VARCHAR(40) NOT NULL,
    policy_ref              VARCHAR(160) NOT NULL,
    review_state            VARCHAR(40) NOT NULL,
    PRIMARY KEY (asset_ref, field_ref, field_schema_version)
);
```

DDL là mẫu học tập: production cần constraints/enum tables, foreign keys cho owner/policy, audit history/versioning, tenant isolation, indexes, role grants, retention và migration. Hai bảng này không tự áp authorization vào bảng dữ liệu nghiệp vụ.

### 16.4. Tìm fields chưa được review

```sql
SELECT f.asset_ref, f.field_ref, f.field_schema_version,
       f.data_category, f.review_state
FROM governed_field_classification f
JOIN governed_data_asset a ON a.asset_ref = f.asset_ref
WHERE f.review_state IN ('UNKNOWN', 'PENDING_REVIEW')
   OR a.decision_state <> 'APPROVED'
ORDER BY f.asset_ref, f.field_ref;
```

Query chỉ tìm entries **đã nằm trong catalog**; fields mới chưa được ingest vào catalog sẽ bị bỏ sót. Cần schema registry/migration diff/reconciliation để so actual DB columns với classified fields.

### 16.5. Field projection

```sql
-- Ví dụ một câu truy vấn nghiệp vụ, không dùng SELECT *.
SELECT course_group, completion_state, completed_at
FROM learning.course_completion
WHERE tenant_ref = :verified_tenant_ref
  AND course_ref = :authorized_course_ref;
```

Các placeholders phải được kiểm server-side authz; việc select ít fields hơn không tự làm results PUBLIC. Nếu data product cần aggregate, chỉ xuất approved aggregate thay per-person rows.

### 16.6. Warehouse/matviews

Một materialized view có thể giữ historical grade/learner IDs dù source xóa. Classification/lineage/retention phải theo views, extracts, snapshots và BI caches. Column masking ở dashboard không xóa raw warehouse tables.

### 16.7. DB privileges không thay policy

`GRANT SELECT` cho một role có thể vượt business purpose và multi-tenant scoping; dùng row/column controls và service-level authorization theo architecture. Audit direct SQL/admin access; không cho read-only analyst tải toàn restricted table nếu purpose chỉ là aggregate report.

### 16.8. Metadata query safety

Các bảng catalog mô tả classification nhưng có thể tiết lộ hệ thống và sensitive data mapping; hạn quyền. Không query raw records để log vào GRC dashboard chỉ nhằm xác nhận label.

## 17. API and messaging: đẩy policy sang hợp đồng dữ liệu

### 17.1. API contract

Một API nên có approved field set theo action/audience. Endpoint `GET /learning/progress` cho learner, instructor và research partner có output/scope khác nhau; không dùng một serializer của `LearnerEntity` cho tất cả.

### 17.2. Java DTO minh họa

```java
package com.example.learning.governance;

public record CompletionStatusResponse(
        String courseRef,
        String completionState,
        String reportingPeriod
) {}
```

DTO chỉ biểu diễn projection; không chứng minh authz/PII safety nếu service vẫn log raw source, reportingPeriod độc đáo hoặc bên nhận không có permission.

### 17.3. Event schema

```json
{
  "eventId": "EVT-SYNTH-017",
  "eventType": "CourseCompletionUpdated",
  "schemaVersion": "3.0",
  "tenantRef": "SYNTH-TENANT-A",
  "courseRef": "SYNTH-COURSE-001",
  "completionState": "FINAL",
  "purposeRef": "LEARNER_PROGRESS_SYNC"
}
```

Nếu cần routing per-learner, một stable subjectRef có thể cần và vẫn phải classify/control. Ví dụ này minh họa giảm fields chứ không áp cho mọi notification scenario; thiếu subjectRef có thể không đủ cho một consumer nghiệp vụ cụ thể.

### 17.4. Key, header, payload

Kafka message key/header có thể chứa email, JWT, trace baggage hoặc source IDs. Data contract phải xem cả envelope; label chỉ trên JSON body là thiếu. Schema evolution thêm `guardianPhone` có thể giữ compatible về kỹ thuật nhưng không compatible về privacy.

### 17.5. DLQ và retry

Dead-letter queue thường giữ raw failed message, exception reason và context; cần default handling/security/retention tương ứng. Nếu phân loại hoặc field contract fail, quarantine không được là public topic; safe metadata ở alerts.

### 17.6. Ingress validation

Từ webhook/vendor API, reject/quarantine unexpected fields theo policy, record safe reason codes; không accept toàn JSON rồi lưu vào debug bucket. Validation dựa trusted contract version và authentication, không dựa client-declared label.

### 17.7. Outbound approval

Policy kiểm recipient, purpose, data category/label, field projection, transport/security và retention trước dispatch. Với vendor accounts, verify agreement/scope; không tin `recipient=internal` do user-supplied request body.

### 17.8. API gateway vs downstream

Gateway filter có thể chặn field lộ rõ, nhưng microservice vẫn có quyền đọc raw DB và có side effects/logs. Enforcement phải thực thi tại authoritative data boundary và downstream copies, test cả direct service routes.

## 18. Object storage, file share và document labeling

### 18.1. Metadata tag và actual contents

Object tag `classification=CONFIDENTIAL` giúp policies/scan, nhưng nếu application cho phép download public bằng signed URL dài hạn, tag không ngăn truy cập. Kiểm bucket IAM, ACL, encryption, signed URL scope, audit và expiry theo threat model.

### 18.2. Office/PDF

Một PDF có name/score, QR/certificate verification token, searchable OCR layer, annotations, hidden attachments hoặc XMP metadata. Word/Excel có tracked changes, hidden sheets, comments và embedded files. Classification của **file** phải phản ánh actual content, không chỉ tiêu đề.

### 18.3. Export manifest

```yaml
data_export_manifest:
  export_ref: REPORT-SYNTH-017
  source_refs: [GRADEBOOK-v4]
  recipient_ref: ACADEMIC-QUALITY-TEAM
  purpose_ref: COURSE_REVIEW
  allowed_fields_ref: GRADE-REPORT-PROJECTION-v2
  classification: CONFIDENTIAL
  retention_rule_ref: REPORT-EXPORT-RETENTION-v2
  owner_ref: academic-data-owner
  external_share: DENIED
  policy_version_ref: DATA-CLASSIFICATION-v3
  approval_state: APPROVED_FOR_INTERNAL_USE_ONLY
```

Manifest là metadata; export engine phải enforce source projection/recipient/TTL/access. Không thể sửa YAML cho phù hợp sau khi raw gradebook đã upload trái phép.

### 18.4. Public release

Không xuất trực tiếp source CSV sang public bucket. Tạo **release artifact mới** qua projection/redaction/aggregation/privacy+utility review, reviewer approval và provenance. Phần raw source vẫn giữ classification/controls riêng.

### 18.5. Shared drives

Một link có thể được forward/download, file offline không tự xóa khi link hết hạn. Classification policy cần sharing permissions, audience, guest access, download restrictions khi supported, retention và incident process.

### 18.6. Versioning/backups

Object current version đã được redact không xóa old unredacted versions hoặc provider replicas. Inventory versions, copies, expiry/hold và verification semantics; không suy từ HTTP 404 hoặc current listing là toàn physical purge.

### 18.7. Files có mixed content

Một ZIP chứa PUBLIC lessons và confidential learner submissions không thể được công bố như public asset. Cần archive contents classification/splitting hoặc controls theo sensitive members. Password-protected ZIP không tự trở thành non-sensitive.

### 18.8. Visual labels và watermark

Watermark “CONFIDENTIAL” hỗ trợ người dùng nhận biết, nhưng có thể bị xóa và không enforce ACL. Nội dung không tự được bảo vệ bởi watermark; technical policies và recipients vẫn phải kiểm.

## 19. Logs, tracing và telemetry: policy cho bản sao dễ quên

### 19.1. Logs là một data product

Logs có source/purpose/owner/retention/recipients và classification riêng. Một log chứa email, raw request body, SQL bind values hoặc reset token không “an toàn” chỉ vì file nằm trong `/var/log`. Thậm chí error tracking vendors có thể là bên thứ ba nhận raw payload.

### 19.2. Logging safe by design

```json
{
  "eventType": "ASSESSMENT_UPDATE_REJECTED",
  "requestRef": "REQ-SYNTH-017",
  "tenantScope": "SYNTH-TENANT-A",
  "reasonCode": "UNAUTHORIZED_SCOPE",
  "fieldCategory": "ACADEMIC_RECORD",
  "classification": "CONFIDENTIAL",
  "rawScoreLogged": false,
  "rawContactLogged": false
}
```

Boolean flags không chứng minh không rò; integration tests phải kiểm actual log outputs và error paths. Các refs có thể linkable và cần policy access/TTL.

### 19.3. PII ở metrics labels

Không dùng email/phone/learnerRef/path/signed URL làm Prometheus/Micrometer labels. High cardinality và linkability tạo copy PII sang monitoring stack; dùng allowlisted low-cardinality categories/risk tiers và protected drill-down.

### 19.4. Distributed tracing

Trace baggage lan qua nhiều services/APM nên có nhiều recipients hơn log một service. Không propagate raw JWT/contact fields; dùng opaque requestRef có TTL/trust boundary và test actual instrumentations.

### 19.5. Debug exceptions

`logger.error("Failed processing learner {}", learnerEmail, e)` có thể leak email và exception stack raw SQL. Dùng reason codes, safe assetRef và restricted forensic evidence nếu được phê duyệt. DEBUG/TRACE cần time-bound enablement/rollback.

### 19.6. SQL bind logging

ORM/driver TRACE có thể log raw parameters dù `show_sql=false`; effective config theo runtime/version, không chỉ source YAML. Test synthetic canaries ở normal và error paths, kiểm sinks, indexes, archives và APM.

### 19.7. Retention and immutable security records

Security audit logs có legitimate preservation purposes khác app diagnostics. Classification phải phân biệt raw PII không cần và minimal security evidence; hạn quyền, retention, hold và forensic integrity, không xóa mù quáng khi incident.

### 19.8. Incident detection

Nếu scanner phát hiện AUTH_SECRET trong trace hoặc public error log, triage/contain/rotate/review copies theo incident playbook. Một metric `pii_log_findings=0` không chứng minh an toàn nếu scan coverage ít hoặc vendor không quan sát được.

## 20. Backups, caches, test data và AI: propagation ngoài luồng chính

### 20.1. Backups

Backup chứa dữ liệu nguồn tại thời điểm snapshot; có thể phục vụ disaster recovery và legal/contract obligations. Classification/ACL/encryption/retention phải bao phủ backup, restoration environment và object versions. Không xóa backup chain mù quáng để tuân một label.

### 20.2. Restore controls

Khôi phục backup cũ có thể đưa về dữ liệu đã xóa hoặc policy cũ. Restore trong môi trường cô lập, reconcile current deletion/holds/classification/authorization before serving, rồi verify expected absence/retention exceptions.

### 20.3. Cache

Redis keys, browser caches, CDN previews, search index và materialized views có thể giữ raw or derived PII. Reclassification của source cần invalidation/sync và TTL review; UI masking không thay cache data security.

### 20.4. Test and CI

Không cho rằng mọi `test_data` là synthetic. Production-derived clone đã mask một số fields vẫn có linkability và backup/log copies; cần provenance, classification, approved use, short TTL, segregated access. Dùng fully synthetic data cho routine tests khi feasible.

### 20.5. AI/RAG

Prompts, tool outputs, retrieved chunks, vector embeddings, model outputs, feature stores và evaluation data có thể chứa/suy ra sensitive content. Classification theo source lineage, derived inference, provider terms và purpose; không tự hạ label vì embedding chỉ là float array.

### 20.6. Model training impacts

Xóa raw prompt không tự chứng minh model weights đã “quên” một input từng dùng train; unlearning/retraining phụ thuộc capability. Policy phải đặt data-use/retention constraints tại training source/provider contract và báo honest evidence.

### 20.7. Third-party backups

Vendor SaaS có thể giữ active store, logs, backup và subprocessor copies. Classification metadata trong nội bộ không tự được vendor hiểu/thi hành; cần field contracts, DPA/role, config và assurance theo từng product/version.

### 20.8. Anti-amplification

Giám sát data copy growth theo source/class/recipient/age, có stop-ingest guardrails, exporter TTL, log redaction, topic retention và test artifact cleanup. Không chỉ đo GB; một small secret file public có risk cao hơn một large justified restricted DR snapshot.

## 21. Retention, deletion, legal hold và lifecycle theo classification

### 21.1. Retention không phải bảng thời hạn theo label

Classification cho biết mức rủi ro/độ nhạy, còn retention phụ thuộc purpose, legal/contractual obligations, record state, jurisdiction, data subject rights và operational needs. **Không có công thức “RESTRICTED = giữ 7 năm”** áp cho mọi dataset.

### 21.2. Retention decision inputs

```text
retentionPolicy = evaluate(
    dataCategory, classificationLabel,
    approvedPurpose, processingRole,
    eventOrPurposeTrigger, contractualAndLegalBasis,
    subjectRights, activeHolds,
    copyType, vendorCapabilities,
    policyVersion
)
-> allowedUses
-> expiryOrReviewDue
-> dispositionType
-> exceptionAndVerificationRequirements
```

Nếu thiếu trigger/hold authority, report `REVIEW_REQUIRED`, hạn access và follow-up; không tự chọn ngày xóa hoặc giữ vô hạn.

### 21.3. Retention matrix minh họa

| Data category/copy | Purpose | Trigger | Handling |
| --- | --- | --- | --- |
| Contact email | Account notices | Purpose/account lifecycle theo policy | Stop notices, scoped disposition |
| Grade record | Assessment/appeal | Approved academic/contractual condition | Protected retention and accuracy |
| Reset token | Authentication recovery | Token expiry/revocation | Short life, protected deletion, no logs |
| Access log | Security/operations | Log event/incident hold | Minimal fields and protected TTL |
| Research CSV | Approved analysis | Analysis/contract end | Recipient/versions cleanup |
| DB backup | Disaster recovery | Backup lifecycle/hold | DR chain + restore restrictions |
| CI artifact | Authorized test | Test run/approved TTL | Short expiry and cleanup |
| AI prompt/output | Approved processing | Service/contract purpose | Provider-specific retention review |

Không đưa số ngày cố định khi chưa có approval/regulatory context; mỗi dòng cần actual policy version/reference.

### 21.4. Multiple purposes

Một support note có thể cần cho case handling và một phần minimal security evidence sau incident. Hết mục đích support không tự cho phép toàn bộ bản sao dùng marketing; nếu cần preserve evidence, tách access/purpose/expiry và scope.

### 21.5. Legal/preservation holds

Hold có authority, start, scope, subjects/categories, permitted use, review cadence và release condition. Hold không tự làm nhãn PUBLIC hay cho phép dùng dữ liệu cho mọi mục đích. Một hold cho một appeal không nên blanket giữ cả email/analytics của mọi học viên.

### 21.6. Deletion stages

`DISPOSITION_REQUESTED`, `EXECUTION_ACKNOWLEDGED`, `VERIFIED_NON_RETRIEVABLE_IN_SCOPE` và `BACKUP_EXPIRY_ASSURED` không đồng nghĩa. Vendor API 202 chỉ có thể là accepted; read-after-delete 404 cần đúng account/role/resource và không chứng minh physical purge mọi backups.

### 21.7. Data subject requests

Rights requests cần identity/authority validation, category/owner/recipient mapping, applicable exceptions, deadlines theo luật/contract cụ thể và per-target evidence. Không xóa người khác trong group record hoặc retention đang hợp lệ chỉ vì một label.

### 21.8. Classification after deletion

Một record có thể đã bị xóa khỏi live DB nhưng token/history còn trong audit ledger, backup hoặc old export. Classification/retention quản cả copies còn tồn tại; không xóa catalog history trước khi obligations kết thúc, cũng không giữ raw values trong audit không cần.

## 22. External sharing, DPA và vendor obligations

### 22.1. Before transfer

Kiểm recipient identity, processing role, purpose, approved fields, legal/contract conditions, data localization/transfer constraints, encryption, retention/deletion, subprocessor chain, incident assistance và evidence. Label internal là một input, không tự ràng buộc vendor nếu không có contract/config.

### 22.2. DPA không thay allowlist

Vendor có DPA nhưng SDK có thể auto-collect device ID, IP, email hoặc full event properties. Test actual outbound schema/network requests, disable unnecessary fields, use least privilege keys, avoid payload logging và track connector config.

### 22.3. Data sharing contract

```yaml
approved_data_sharing:
  sharing_ref: RESEARCH-SHARE-SYNTH-017
  source_data_product_ref: COMPLETION-REPORT-v3
  recipient_ref: RESEARCH-PARTNER-A
  recipient_role_review_ref: PARTNER-ROLE-ASSESSMENT-v2
  purpose_ref: EDUCATION_COMPLETION_TRENDS
  approved_fields_ref: AGGREGATE-COMPLETION-v3
  output_classification: CONFIDENTIAL
  confidentiality_obligation_ref: PARTNER-DPA-CONTRACT-v2
  retention_policy_ref: RESEARCH-DATA-RETENTION-v3
  data_transfer_security_ref: SECURE-SHARE-v2
  approval_ref: PRIVACY-DATA-OWNER-DECISION-017
  release_state: APPROVED_FOR_SPECIFIC_AUDIENCE
```

Các refs minh họa. Nhãn `CONFIDENTIAL` không tự cấm mọi chia sẻ bên ngoài nhưng đòi áp dụng controls/phê duyệt tương ứng; nếu policy cấm loại recipient này thì quyết định vẫn phải DENY. **Không hạ nhãn chỉ để đi qua gate**. Manifest không tự là phê duyệt nếu contract, output privacy review hoặc quyền truy cập chưa được xác minh.

### 22.4. De-identification for sharing

Anonymization phải đánh giá quasi-identifiers, auxiliary data, small-cell và repeated releases theo audience. Một CSV bỏ email nhưng giữ age/location/rare course có thể linkable; không tự hạ PUBLIC. Hợp đồng hạn onward use vẫn hữu ích nhưng không biến row-level PII thành anonymous.

### 22.5. Vendor copies

External copies có thể nằm trong active datasets, logs, support tickets, backups, exports, AI histories và subprocessors. Mỗi dataflow cần owner/retention/return/deletion capability; vendor attestation có scope và giới hạn, không tự physical proof per record.

### 22.6. Contract drift

Subprocessor list, data region, SDK fields, AI training/retention terms hoặc product setting thay đổi cần trigger review. Một partner từng approved cho notification purpose không mặc định được nhận research training data về sau.

### 22.7. Exit plan

Khi offboarding: stop new transfers, migrate approved fields/copies, revoke credentials, dispose historical datasets, evaluate holds/backups, verify attainable scopes và track unknowns. Revoke API key không xóa data vendor.

### 22.8. Report confidence

`OBSERVED`, `CONTRACT_ASSURED`, `ATTESTED`, `INFERRED`, `UNKNOWN` là evidence types khác nhau. Không báo 0 third-party retained copies nếu provider không có API/visibility; ghi owner/next review.

## 23. Reclassification, downgrade và declassification workflow

### 23.1. Triggers

New field, new dataset, source owner change, release candidate, public announcement, data de-identification, law/contract update, incident, vendor SDK change hoặc AI feature đều có thể đòi reclassification.

### 23.2. Downgrade có rủi ro cao

Thay label từ RESTRICTED → INTERNAL có thể mở quyền download, weaken logs/retention controls và tác động cả historical copies. Policy phải yêu cầu reviewer/evidence theo risk, không cho actor tự chỉnh tag để qua DLP.

### 23.3. Tách output khỏi source

Một aggregate report có thể được duyệt public khi đã qua small-cell/membership/privacy and license review, nhưng database raw, staging, snapshots và notebooks vẫn giữ label/controls. **Declassification có thể áp cho artifact cụ thể**, không phải tất cả dòng nguồn cùng lineage.

### 23.4. Change record

```json
{
  "decisionRef": "CLASS-CHANGE-SYNTH-017",
  "assetRef": "COMPLETION-AGGREGATE-v3",
  "fromLabel": "CONFIDENTIAL",
  "toLabel": "PUBLIC",
  "scope": "APPROVED_RELEASE_FILE_ONLY",
  "reasonCode": "PRIVACY_AND_PUBLICATION_REVIEWED",
  "evidenceRefs": [
    "QI-DISCLOSURE-TEST-017",
    "RIGHTS-AND-LICENSE-APPROVAL-017"
  ],
  "decisionState": "APPROVED",
  "effectiveAt": "2026-11-30T08:00:00Z",
  "rawSourceLabelsUnchanged": true
}
```

Mẫu chỉ diễn tả quy trình. Hai evidenceRefs không tự chứng minh legal/privacy pass khi chưa thật được review.

### 23.5. Technical propagation

Update catalog, file tags, DB views, APIs, caches, search indexes, DLP policies và recipient permissions theo **đúng new scope**. Nếu cache cũ chứa raw data, không propagate public permission cho cache đó. Invalidate stale labels/tokens/authorizations.

### 23.6. Rollback

Nếu đánh giá downgrade sai hoặc phát hiện data leak, ngừng new sharing, rollback labels/permissions, kiểm recipients/downloads/versions và incident response. Không hứa mọi public copies được thu hồi chỉ bằng xóa link.

### 23.7. High label escalation

Khi detector phát hiện secret trong logs, có thể trigger restriction/containment ngay theo playbook rồi review, không chờ manual approval để tiếp tục rò. Tuy nhiên auto-detection false positive cần triage và tránh destructive deletions.

### 23.8. Audit

Ghi who requested/reviewed, when, before/after, purpose, policyVersion, affected assets/copies, approval/evidence, rollback and follow-up. Không ghi full secret/PII snippet vào change ticket để giải thích.

## 24. Exceptions và conflict resolution

### 24.1. Exception không sửa policy ngầm

Một exception cho temporary migration export phải có scope, purpose, authority, risk assessment, compensating controls, start/end hoặc review date, remediation owner và evidence. Không đổi system-wide label từ RESTRICTED xuống INTERNAL chỉ để cho một job chạy.

### 24.2. Trường hợp exception hợp lệ

High-availability replica, forensic evidence preservation, time-bound dual-write migration hoặc authorized regulated reporting có thể cần handling khác baseline. Điều đó không miễn minimization/access/retention mà cần kiểm soát tương đương và expiry.

### 24.3. Decision precedence

```text
Applicable law / legal hold / contractual obligation
    + Approved business purpose and data rights
    + Classification/category-based baseline
    + System/recipient/environment controls
    + Specific, time-bound approved exception
    → Effective allowed action or deny/review
```

Không áp precedence như một thuật toán universal vì nghĩa vụ có thể xung đột; pháp lý/privacy/risk owners cần xem bối cảnh. Exception không thể override luật/chính sách cao hơn nếu authority không cho phép.

### 24.4. YAML exception ví dụ

```yaml
classification_handling_exception:
  exception_ref: EXC-SYNTH-017
  asset_scope_ref: MIGRATION-REPORT-COPY-v2
  baseline_label: CONFIDENTIAL
  purpose_ref: APPROVED-MIGRATION-CHECK
  requested_control_deviation: TEMPORARY_ADDITIONAL_INTERNAL_RECIPIENT
  risk_review_ref: MIGRATION-RISK-017
  compensating_controls:
    - RESTRICTED_ACCESS
    - MINIMIZED_FIELDS
    - ENCRYPTED_TRANSFER
    - EXPLICIT_EXPIRY
  approver_ref: DELEGATED-DATA-SECURITY-OWNER
  expiry_ref: APPROVED-MIGRATION-END
  state: PENDING_APPROVAL
```

Không có phép thực thi chỉ từ YAML; backend phải validate approver authority/scope/expiry và policy higher-order constraints.

### 24.5. Conflict giữa owner và scanner

Owner nghĩ file PUBLIC nhưng DLP phát hiện credit card-like string. Không tự kết luận đây là payment record thật; tạo review/temporary restriction theo risk, kiểm controlled evidence; xử lý false-positive lẫn false-negative và update detector/version nếu cần.

### 24.6. Conflict giữa hai policies

Retention yêu cầu giữ một bản chứng cứ nhưng minimization muốn xóa raw notes không cần. Có thể segregate protected evidence, stop active business use, hạn access và set review. Không hạ label hoặc giữ toàn source vô hạn vì khó tách.

### 24.7. Exception expiry và drift

Điều khoản “tạm thời” không có owner/end condition dễ trở thành permanent bypass. Monitoring exception overdue, auto-disable risky access khi safe, alert owner và review open copies; kiểm availability/rollback trước automation.

### 24.8. Post-approval obligations

Một exception đã hết hạn phải reconcile vendor copies, DLP policies, active sharing links, backup/hold state và evidence. Không xóa record ngoại lệ khỏi registry chỉ vì close ticket.

## 25. Workflow governance end-to-end

### 25.1. Kiến trúc mẫu

```mermaid
flowchart TD
    SRC["Schema / upload / vendor data source"]
    DISC["Inventory and category discovery"]
    OWN["Data owner & purpose assignment"]
    RISK["Impact, context, recipient and obligation review"]
    DEC{"Approve classification?"}
    REG[("Versioned classification registry")]
    ENF["Technical policies: IAM, field, DLP, retention"]
    TEST["CI/integration/privacy tests"]
    MON["Drift monitoring, access audits, data-copy inventory"]
    CHG["Change/incident/exception trigger"]
    REV["Reclassification review"]
    HOLD["Restricted review queue"]
    SRC --> DISC --> OWN --> RISK --> DEC
    DEC -->|"Approved"| REG --> ENF --> TEST --> MON
    DEC -->|"Unknown / incomplete"| HOLD
    MON --> CHG --> REV --> RISK
```

Một diagram là target architecture, không tuyên bố mọi hệ thống vendor/legacy tự hỗ trợ propagation. Từng boundary cần data contracts và evidence riêng.

### 25.2. Intake

Yêu cầu tạo data product ghi source, fields, purpose, owner, classification proposal, recipients, environment, retention, legal constraints và technical dependencies. Nếu chưa đủ, status `DRAFT/REVIEW_REQUIRED`, không tự public.

### 25.3. Classification review

Data steward kiểm metadata, security đánh giá threats/control baseline, privacy/legal review khi triggered, data owner quyết định theo delegated authority. Một approval record phải versioned, không chỉ email “đã xem”.

### 25.4. Technical binding

Service owners map catalog decision tới DB grants, API DTO, ABAC/RBAC, object tags/IAM, DLP, log redaction, backup policy, export workflows và CI tests. Có owner/test/evidence cho mỗi control; nếu backend không hỗ trợ field-level tag, dùng application-level controls được kiểm.

### 25.5. Release gate

Khi code/schema/recipient thay đổi, kiểm labels/field contract, new sensitive fields, authorization, retention/copy plan, exceptions, test results; only approved scoped release. “Label exists” không thay runtime test.

### 25.6. Continuous detection

Reconcile declared assets với actual DB schemas, object versions, Kafka events, logs, AI stores và vendor inventory. Monitor unknown/unowned/mismatched/copy growth. Scanner failure không làm zero findings thành PASS.

### 25.7. Corrective action

Nếu label sai hoặc control drift, triage affected scopes, contain high-risk exposure, sửa source/transform/contracts, xử lý copies/retention, verify and record evidence. Audit/incident owner tham gia khi cần.

### 25.8. Retirement

Khi data product ngừng hoạt động, stop new ingestion, review hold/retention, delete/return copies theo policy, verify source/replica/vendor limitations, revoke access và giữ minimal historical audit. Classification policy theo tới cuối vòng đời.

## 26. Policy-as-code, change gates và trạng thái tin cậy

### 26.1. Chính sách trong tài liệu và trong máy

Chính sách governance mô tả nghĩa vụ và authority; policy-as-code chuyển một phần thành kiểm soát có thể chạy: resource có label/owner hay chưa, export có approved fields và recipient không, code có tạo logs chứa secret không, S3 object có public access bất thường không. **Không mọi quyết định pháp lý/threat model có thể tự động hóa hoàn toàn.**

### 26.2. Ví dụ policy contract

```yaml
classification_enforcement_contract:
  policy_ref: DATA-CLASSIFICATION-v3
  approved_levels: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED]
  unknown_label_default: REVIEW_REQUIRED
  required_asset_metadata:
    - assetRef
    - dataOwnerRef
    - classificationLabel
    - dataCategories
    - purposeRefs
    - retentionPolicyRef
    - policyVersionRef
  outbound_transfer:
    unknown_recipient: DENY
    unknown_purpose: DENY
    unknown_fields: DENY_OR_REVIEW
    require_verified_identity: true
    require_field_projection: true
  log_controls:
    raw_auth_secrets: DENY
    raw_contact_values: DENY_IN_SHARED_SINK
  label_downgrade:
    require_owner_review: true
    require_evidence: true
    require_scope_and_version: true
  exception_controls:
    require_authority: true
    require_expiry_or_review: true
```

Không phải cú pháp policy engine native. Đây là data contract để triển khai bằng OPA/Rego, Cedar, Spring Security, SQL/database policies, DLP/cloud IAM hoặc bộ máy phù hợp, kèm integration tests.

### 26.3. Rule precedence

Một rule “CONFIDENTIAL allowed to internal” không cho phép truy cập tenant khác hoặc dùng cho marketing khi purpose bị giới hạn. Policy evaluation phải conjunction được authorization/purpose/tenant/recipient/obligation; có explicit deny/conflict semantics và authoritative attributes.

### 26.4. Server-side trusted metadata

Client có thể gửi `"classification":"PUBLIC"` trong JSON request nhưng hệ thống phải lấy label từ registry/verified content analysis, không tin client để bypass. Nếu registry unavailable, safe fail behavior theo use case/risk, không mặc định PUBLIC.

### 26.5. Example policy evaluation JSON

```json
{
  "principalRef": "SUPPORT-AGENT-SYNTH-017",
  "action": "EXPORT",
  "resourceRef": "LEARNING-GRADEBOOK-v4",
  "trustedContextRefs": {
    "tenantScopeRef": "SYNTH-TENANT-A",
    "classificationDecisionRef": "CLASS-DECISION-v3",
    "approvedPurposeRef": "SUPPORT-CASE-RESOLUTION",
    "recipientRef": "EXTERNAL-UNKNOWN"
  },
  "expectedDecision": "DENY",
  "reasonCode": "RECIPIENT_NOT_APPROVED"
}
```

Đây là **test input và expected outcome**, không phải trust boundary thực; trong production, fields dưới `trustedContextRefs` phải được backend tạo/kiểm, không chấp nhận tùy ý từ client.

### 26.6. Policy version và rollout

Staging/prod có thể chạy policy versions khác nhau; ghi effective release, migration, fallback, observed enforcement version, audit. Không ép một old service tiếp tục publish unclassified fields vì “policy upgrade chưa deploy”, phải có compatibility/rollout plan.

### 26.7. Tests cho policy gate

Test missing label, unknown category, wrong tenant, unapproved recipient, label downgrade without approval, expired exception, raw secret in log, changed schema/additional PII và allowed legitimate access. Positive tests giảm việc người dùng đi đường vòng shadow export.

### 26.8. Khi fail

Policy engine timeout/registry stale không được auto-ALLOW high-risk external export. Ghi error class, protective decision, owner/escalation; đối với critical business processing có thể cần approved continuity mode với scope rõ, không silent bypass.

## 27. Java/Spring Boot: classification-aware decisions

### 27.1. Domain types

```java
package com.example.learning.governance;

public enum DataLabel {
    PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN
}
```

`UNKNOWN` là trạng thái governance cần review, không phải một mức “an toàn” thấp nhất. Enum không thể mô tả toàn bộ category/purpose/obligation và không nên dùng `ordinal()` để cho phép quyền tự động.

### 27.2. Decision context tối thiểu

```java
package com.example.learning.governance;

public record GovernedRequest(
        String principalRef,
        String action,
        String resourceRef,
        String verifiedTenantRef,
        String approvedPurposeRef,
        String recipientRef,
        String policyVersionRef
) {}
```

Những refs phải được backend lấy từ authenticated identity, authoritative registry/relationships và verified workflow. Record không tự validate hoặc authorize.

### 27.3. Policy service interface

```java
package com.example.learning.governance;

public interface ClassificationPolicyDecisionService {
    ClassificationDecision evaluate(
            GovernedRequest request,
            TrustedClassificationMetadata metadata);
}
```

`ClassificationDecision` và `TrustedClassificationMetadata` là **domain types phải tự implement**, không phải Spring Boot APIs mặc định. Decision nên có allow/deny/review, reasonCode và obligations như field projection, masking, logging, retention/evidence.

### 27.4. Skeleton không tự cấp quyền

```java
package com.example.learning.governance;

public final class GovernedExportService {
    private final ClassificationPolicyDecisionService policy;
    private final TrustedAssetRegistry assets;
    private final ApprovedProjectionExecutor projections;

    public GovernedExportService(
            ClassificationPolicyDecisionService policy,
            TrustedAssetRegistry assets,
            ApprovedProjectionExecutor projections) {
        this.policy = policy;
        this.assets = assets;
        this.projections = projections;
    }

    public ExportReceipt export(VerifiedExportRequest request) {
        var metadata = assets.requireCurrentApprovedMetadata(
                request.resourceRef());
        var decision = policy.evaluate(
                request.toGovernedRequest(), metadata);

        if (!decision.isAllowed()) {
            return ExportReceipt.denied(decision.safeReasonCode());
        }
        // Chỉ executor đã kiểm allowlist, tenant/recipient và retention
        // mới được xuất dữ liệu; không serialize nguyên ORM entity.
        return projections.execute(request, decision);
    }
}
```

Các types `TrustedAssetRegistry`, `ApprovedProjectionExecutor`, `VerifiedExportRequest`, `ExportReceipt` và method names là ví dụ định hướng kiến trúc, **không phải lớp có sẵn/đoạn code hoàn chỉnh để biên dịch**. Production phải có concurrency/attribute integrity, authn/authz, side effects, error handling, audit, TTL, secrets, policy caching và tests.

### 27.5. Decision obligations

Một quyết định ALLOW có thể bắt buộc bỏ `email`, masked `learner_ref`, exclude note, gắn retention manifest, encrypt destination, add approved audit. Không return raw DTO rồi để frontend tự mask.

### 27.6. Error handling

`decision.safeReasonCode()` là constant/allowlisted string, không raw PII, SQL errors, email hoặc signed URL. Error logs chỉ ghi safe refs/outcome, không in full sensitive source entity khi deny.

### 27.7. Avoid TOCTOU

Classification/permissions có thể thay giữa evaluate và export. Dùng version-bound request/registry checks, atomicity khi phù hợp, idempotency/short-lived authorizations và revalidation trước external send. Không coi initial page load authorization là đủ cho bulk export sau 30 phút.

### 27.8. Spring Security integration

Method/security filters giúp kiểm actor/action, nhưng phải nối đúng data-level/tenant/purpose context; annotation như `@PreAuthorize` với role alone chưa đủ. Một database direct path hoặc background job phải thực thi controls dù không đi qua HTTP controller.

## 28. Automated detection và CI release gates

### 28.1. Schema diff

Một pull request thêm `guardian_phone` vào learner event schema có thể vẫn backward compatible nhưng cần classification review, purpose necessity và recipient impact. CI so new fields với registry/approved contracts, fail/review unknown fields.

### 28.2. Synthetic canary test

Inject fake `learner17@example.test`, `SYNTH-AUTH-TOKEN-017` và rare course value vào test fixture; verify output projections, error/log/trace/DLQ/CI artifacts không lộ forbidden values. Không dùng real PII để làm canary.

### 28.3. Property-based tests

Tạo synthetic cases với missing labels, NULL, nested JSON, Unicode, rare cohorts, permissions drift và field transformation. Assert deny/review for unapproved exports, no raw credentials in shared sinks, legitimate approved outputs still work.

### 28.4. Integration tests

Khi source label reclassified, verify API masking/authorization, cache invalidation, Kafka schema metadata, downstream export permissions, DLP tags và alert outcomes. Một unit test mapper không chứng minh vendor copies hoặc DB logs được xử lý.

### 28.5. DB migration gate

Schema SQL migration thêm table/column với PII nhưng chưa có owner/category/retention → REVIEW_REQUIRED. Không chỉ scan migration filename. Với controlled rollout có provisional label/protective policy và due date.

### 28.6. IaC/object policy

Cloud object bucket hoặc CI artifact storage thiếu required tags/ACL/lifecycle khi chứa confidential data phải fail security checks theo policy. Nhưng object tags có thể bị drift sau runtime upload, cần continuous inventory/scans.

### 28.7. Evidence format

```yaml
classification_ci_result:
  change_ref: CHANGE-SYNTH-017
  policy_ref: DATA-CLASSIFICATION-v3
  schema_contract_ref: LEARNER-EVENT-v5
  checks:
    field_category_coverage: PASS
    unexpected_sensitive_field: FAIL
    approved_recipient_binding: PASS
    log_canary_exposure: PASS_IN_TESTED_SCOPE
    retention_policy_binding: REVIEW_REQUIRED
  result: BLOCK_RELEASE
  evidence_storage_ref: RESTRICTED-CI-EVIDENCE
```

Kết quả trên mang tính minh họa; CI không được upload raw canary source hoặc real PII vào public artifacts để làm evidence. `PASS_IN_TESTED_SCOPE` không tương đương full production privacy verification.

### 28.8. Human gate

Nếu policy change có high impact hoặc downgrade, reviewer kiểm exact purpose/recipient/source/derived copies và risk. Automation giúp bắt drift, không tự thay quyền phê duyệt external release/exception mang tính pháp lý.

## 29. Metrics, dashboard và audit posture

### 29.1. Coverage trước tỷ lệ đẹp

`classification_coverage_ratio` cần denominator **known data assets trong scope được quét**. Unknown/shadow IT assets khiến ratio optimistic; report inventory confidence và scanner gaps riêng.

### 29.2. Metrics đề xuất

| Metric | Ý nghĩa | Không chứng minh |
| --- | --- | --- |
| `classified_assets_ratio` | Assets known có label/review | Controls đã enforce |
| `owner_assignment_coverage` | Assets có responsible owner | Owner thực sự review đúng |
| `field_category_coverage` | Classified fields/known actual fields | Unstructured contents đều an toàn |
| `unclassified_sensitive_findings_total` | Scanner phát hiện candidate | Toàn bộ findings thực/đủ |
| `policy_drift_findings_total` | Catalog vs runtime mismatches | Mọi vendor copies đã được kiểm |
| `unapproved_export_blocks_total` | Block attempts | Zero blocked = no risk |
| `label_downgrade_requests_total` | Requests/reviews | Downgrade an toàn |
| `exceptions_overdue_count` | Exceptions quá hạn | Không có undocumented exceptions |
| `data_copy_missing_retention_count` | Known copies thiếu retention | No unknown copies |
| `pii_in_log_findings_total` | Log leakage signal | Non-zero breach luôn confirmed |
| `verified_dispositions_in_scope_total` | Scope-specific outcomes | Physical purge toàn hệ thống |
| `stale_registry_sync_count` | Label propagation lag | Exactly which copies affected |

### 29.3. Dashboard theo vai trò

Data owner: assets, classifications, purpose/retention gaps, sharing approvals. System owner: technical control drift, schema changes, logs, backup, exception deadlines. Security/privacy: high-risk issues, unapproved transfers, audit, unseen surfaces. Executive summary: trend/risks/owners, không raw data.

### 29.4. Low cardinality metrics

Labels như `classification,control_type,system_family,risk_tier,environment` có số lượng giới hạn; đừng đưa raw learnerRef, email, signed URL, object path, vendor token hoặc mỗi assetRef vào Prometheus labels. Exact details nằm trong protected catalog.

### 29.5. Readback verification

Một registry có 100% labels nhưng app vẫn serialize raw email là **policy efficacy FAIL**. Đối chiếu actual runtime API, schema, access logs, object ACL, CI and DLP tests với registry, không chỉ count metadata.

### 29.6. Exception metrics

Đếm active, expired, approaching expiry, renewed và closed-with-pending-copies; owner và risk. Tỷ lệ exceptions quá cao có thể phản ánh standard không thực tế hoặc bypass culture, cần process review.

### 29.7. Evidence retention

Audit logs/decisions chứa IDs và system topology nhạy. Bảo vệ integrity, access và retention; không ghi full learner profile vào audit. Khi evidence supports only “vendor attestation”, trình bày đúng, không biến thành “customer verified physical deletion”.

### 29.8. Interpret unknown

Scanner mất quyền hoặc vendor không có per-object inventory phải báo `UNKNOWN/STALE`. “0 violations” trên 70% coverage không có cùng ý nghĩa “0 violations” trên phạm vi đã xác minh đầy đủ; chưa bao giờ mặc định unseen = compliant.

## 30. Audit, risk review và incident response

### 30.1. Audit questions

Policy đã được phê duyệt/versioned? Assets và fields có owner/purpose/correct category? New schema/recipient changes review? Controls operational? Unapproved sharing blocked? Retention/holds có evidence? Exceptions còn hiệu lực? Scan coverage/unknowns? Data subject requests/copies tracked?

### 30.2. Evidence per asset

Gồm classification decision/policyVersion, data dictionary, source/version, reviewer, actual control binding, CI test result, runtime configuration, access/export events, retention status và last verification. Không đòi raw source dumps ở audit dashboard.

### 30.3. Sampling

Audit có thể lấy mẫu asset/field theo risk, nhưng phải nêu sampling method/coverage/limitations. Synthetic tests hữu ích cho detector/policy, actual production metadata/config needed cho enforcement. Không khẳng định toàn bộ system safe từ vài sample.

### 30.4. Misclassification incident

Nếu phát hiện token credential nằm trong bucket được gắn PUBLIC: contain public access, assess token compromise/rotate as required, scope copies/logs/recipients, preserve minimal evidence, correct root cause và classification, verify remediation.

### 30.5. Unexpected sensitive field

Webhook thêm `guardian_phone` không nằm trong approved contract: stop/quarantine data flow, find what was delivered and stored, review legal/contract/incident obligations, remove field at source and execute downstream disposition if appropriate. Không chỉ đổi label cho topic.

### 30.6. Access/retention misconfiguration

Nếu backup accessible to broad analyst role hoặc expired confidential CSV tồn tại ngoài policy, restrict access và review retention/hold/deletion. Không xóa blind backups bảo vệ DR hoặc evidence cần legal hold.

### 30.7. Reporting

Đưa ra confirmed vs suspected findings, affected categories/recipients, time window, actual dataflow, scope gaps, remediation/evidence and owners. Không thông báo “đã xóa mọi nơi” nếu còn third-party backups unknown.

### 30.8. Continuous improvement

Sau incident cập nhật policy standards, schema gates, detector training/thresholds, role access reviews, event contracts, retention controls, owner education và on-call playbooks; kiểm recurrence bằng synthetic regression tests.

## 31. Case study A: dữ liệu điểm bị xuất ra đối tác vì nhãn mặc định sai

### 31.1. Bối cảnh

Một learning platform có API báo cáo tỷ lệ hoàn thành theo course group. Nhóm phân tích cần chia sẻ thống kê cho đối tác nghiên cứu đã được phê duyệt. Source `gradebook` có `learner_ref`, `email`, `score`, `course_id`, `submitted_at`, `course_group`. Một developer tạo materialized view rồi gắn label `INTERNAL` vì “chỉ team nội bộ dùng”, nhưng sau đó job export toàn view tới research vendor.

### 31.2. Thiếu governance

- Data owner chưa phê duyệt purpose và allowed fields cụ thể.
- Source category `ACADEMIC_RECORD/PII_ACCOUNT` chưa được propagate.
- Materialized view không có record-level/research disclosure review.
- Không có field projection nên view còn email/learner_ref/exact timestamps.
- Bucket có tag INTERNAL nhưng vendor có signed download link.
- CI chỉ kiểm schema compatible, không kiểm classification/recipient.

### 31.3. Threat và impact

Raw điểm và email bị đưa khỏi approved context; ngay cả khi email đã bỏ, tổ hợp course/timestamp/score có thể linkable cho khóa hiếm. Việc downstream đã tải offline không thể sửa chỉ bằng đổi tag trên bucket. Đánh giá actual recipient access/logs, contract, data subject scope và required notifications theo incident policy.

### 31.4. Expected policy decision

```yaml
research_export_evaluation:
  request_ref: EXPORT-SYNTH-017
  source_ref: LEARNING-GRADEBOOK-v4
  data_categories: [ACADEMIC_RECORD, PII_ACCOUNT]
  source_label: CONFIDENTIAL
  purpose_ref: COURSE_COMPLETION_RESEARCH
  recipient_ref: RESEARCH-PARTNER-A
  requested_fields:
    - learner_ref
    - email
    - score
    - submitted_at
  approved_projection_ref: AGGREGATE-COMPLETION-v3
  outcome: DENY_RAW_EXPORT
  remediation: REQUIRE_APPROVED_AGGREGATION_AND_DISCLOSURE_REVIEW
```

Các fields và outcome là synthetic để học; không mô tả dữ liệu/hành vi thực tế của một tổ chức.

### 31.5. Khắc phục

1. Ngừng new exports và restrict active links.
2. Trace historical exports/recipient stores, backups, reports và download visibility.
3. Owner/steward review source fields/category/context; class view đúng theo actual content.
4. Tạo purpose-specific aggregate projection (ví dụ counts theo quarter/course group).
5. Kiểm small-cell, repeated release, utility và audience.
6. Bảo vệ raw source và working copies, áp recipient/share/retention rules.
7. Test unauthorized fields/client-provided labels cannot bypass export gate.
8. Ghi incident/evidence và residual unknown vendor copies.

### 31.6. Positive test

Một report chỉ gồm approved aggregate counts, được disclosure review và role/contract cho phép phải được phát hành đúng purpose, không block toàn nghiên cứu. Kết quả vẫn có course trend utility.

### 31.7. Negative test

Thêm `guardian_phone`, exact learnerRef hoặc original score vào view/schema sẽ fail CI/release gate. Partner A không được query raw view hoặc tenant B. Đổi request label từ CONFIDENTIAL sang PUBLIC không mở quyền.

### 31.8. Kết luận

**Label ở nguồn và object tag không thay data-sharing approval và field minimization.** Phân loại đúng phải đi cùng data contract, authorization, scope-specific release artifacts, copy lineage và hậu kiểm.

## 32. Case study B: Kafka event, logs và backup không theo kịp reclassification

### 32.1. Bối cảnh

Service xử lý hỗ trợ học viên trước đây đưa `support_code` vào Kafka. Product update thêm `support_note` free-text và `guardian_phone`; event vẫn giữ tên `SupportCaseUpdated` và được consumer analytics cũ dùng. Một APM interceptor log toàn event khi Kafka retry fail. Classification catalog chỉ đổi trên bảng PostgreSQL, không cập nhật topic, DLQ, log index hoặc backup.

### 32.2. Hai dạng drift

**Schema drift:** event có fields mới nhưng approved contract/catalog không biết. **Control drift:** topic ACL, retention, log redaction và vendor sink không được nâng theo risk mới. Chỉ đổi field-level label trong DB không sửa dữ liệu đã gửi từ trước.

### 32.3. Dòng dữ liệu

```mermaid
flowchart TD
    DB[("Support database")]
    EV["Kafka SupportCaseUpdated"]
    DLQ[("Retry and DLQ")]
    WH[("Analytics warehouse")]
    APM[("APM/log store")]
    SNAP[("Backups/old event segments")]
    CATALOG["Governance registry and schema policy"]
    DB --> EV --> WH
    EV --> DLQ
    EV --> APM
    EV --> SNAP
    CATALOG -. "Must govern fields and copies" .-> DB
    CATALOG -. "Must govern payload" .-> EV
    CATALOG -. "Must govern copies" .-> DLQ
    CATALOG -. "Must govern sinks" .-> APM
```

### 32.4. Monitoring signal

New event schema version adds category SUPPORT_FREE_TEXT/PII_CONTACT; Kafka DLQ size spikes; DLP detects synthetic phone canary in APM; catalog/manifest still says INTERNAL. Alert phải phân biệt actual value found và detector candidate, nhưng missing label/contract là finding kể cả chưa confirmed leak.

### 32.5. Remediation

1. Stop raw payload forwarding/logging và unauthorized subscriber access.
2. Dùng explicit event DTO với only required status/code hoặc protected private topic.
3. Reclassify source/event/affected copies bằng authoritative metadata, not client flag.
4. Apply topic ACL/retention, DLQ quarantine and safe errors.
5. Review historical topic segments, mirrors, warehouse, APM, backups theo policy.
6. Evaluate impact/contract notices and necessary disposition.
7. Add schema-diff gate, synthetic canary and reclassification propagation tests.

### 32.6. Test evidence

```text
Source fields category registry: UPDATED
Event field allowlist: VERIFIED_IN_TEST
New raw support note in shared topic: BLOCKED
APM payload logging: DISABLED_AND_TESTED
Old broker segments: RETENTION_REVIEWED
Vendor archive copies: ASSURANCE_PENDING
Overall: PARTIAL UNTIL HISTORICAL COPIES RESOLVED
```

### 32.7. Availability/DR caution

Không xóa Kafka topic/replication slot/WAL chain production chỉ để hết historical copies khi chưa review recovery/consumer functionality. Xử lý scope, retention/holds và restore/replay safeguards; không cho deleted/restricted data được rehydrate trái policy.

### 32.8. Kết luận

**Classification phải truyền theo dataflow và schema change**, không chỉ tồn tại ở một DB table. Control ở brokers, logs, warehouses và backups cần được xác minh riêng; trạng thái còn unknown phải được báo đúng.

## 33. Case study C: dùng clone production cho test và AI analytics

### 33.1. Bối cảnh

Một nhóm phát triển muốn tăng độ chân thực của integration tests và AI-assisted support. Họ dump production dataset gồm học viên, grades, support notes và device telemetry sang staging. Sau đó đổi name/email bằng script masking, gắn label `TEST_DATA` và đưa support notes vào một vector index để tìm lỗi. CI job lưu failed snapshots và exception messages tại external log provider.

### 33.2. Vì sao nhãn TEST_DATA gây hiểu sai

`TEST_DATA` là category/provenance/usage context, không phải privacy level. Nếu clone vẫn có exact timestamps, rare courses, notes, stable pseudonymous IDs hoặc embeddings linkable, data vẫn có rủi ro nhận diện. Masking vài cột không đủ để declassify.

### 33.3. Risks

- Developer/staging có quyền rộng hơn production.
- Raw dump trước masking nằm ở object versions/CI artifacts.
- Duplicate sensitive features giữ qua vector indexes và model evaluations.
- Test exception logs in raw SQL binds/learner tokens.
- External AI tool có data-use/retention terms khác service được phê duyệt.
- Missing TTL để clone tồn tại sau khi hết nhu cầu reproduce.

### 33.4. Reclassification and use decision

Tạo policy yêu cầu source provenance, category/label inheritance, field minimization, privacy/utility verification, access segregations, expiry và approved AI vendor boundaries. Nếu không có legitimate need cho production-derived test, tạo synthetic fixtures đáp ứng validation/edge cases.

### 33.5. Test policy

```yaml
production_derived_test_policy:
  policy_ref: TEST-DATA-GOVERNANCE-v3
  source_classification: CONFIDENTIAL
  actual_category: PRODUCTION_DERIVED_TEST_COPY
  default_handling: RESTRICTED_ENVIRONMENT
  normal_ci_fixture_source: FULLY_SYNTHETIC_ONLY
  exception_requires:
    - VERIFIED_BUSINESS_PURPOSE
    - OWNER_AND_PRIVACY_REVIEW
    - MINIMAL_FIELDS_AND_RECORD_SCOPE
    - EXPLICIT_EXPIRY_AND_DELETION
    - NO_UNAPPROVED_EXTERNAL_AI_TRANSFER
  audit_and_monitoring: REQUIRED
```

Mẫu là policy intent; technical controls, contract review và runtime tests cần triển khai. `RESTRICTED_ENVIRONMENT` là yêu cầu xử lý môi trường, không tự động gắn mọi field RESTRICTED.

### 33.6. Positive test

Synthetic dataset với course/grade constraints và invalid edge cases được chạy CI thường ngày, không cần real identities. Protected AI support trial dùng only approved minimal categories/summary, contract/use reviewed, logs không chứa source notes.

### 33.7. Negative tests

Unreviewed production-derived CSV upload phải fail; CI artifact chứa synthetic PII canary không được public; fake `support_note` không được gửi vào third-party endpoint chưa approved; old dump versions/backup copies phải được inventory và cleanup sau policy/hold review.

### 33.8. Kết luận

**“Test” và “AI-derived” không phải nhãn giảm độ nhạy.** Classification phải theo nguồn, khả năng liên kết, mục đích, quyền, retention và copy lineage, không dựa vào tên môi trường hoặc extension file.

## 34. Ma trận kiểm thử chấp nhận chính sách phân loại dữ liệu

### 34.1. Governance và metadata

| Test | Input/condition | Expected outcome |
| --- | --- | --- |
| Missing owner | Dataset mới không `dataOwnerRef` | REVIEW_REQUIRED/BLOCK |
| Missing purpose | Job gửi dữ liệu không có approved purpose | DENY |
| Unknown class | `classificationLabel` không tồn tại | Protective default + owner review |
| New category | Field category chưa được phê duyệt | Catalog/classification review |
| Invalid label | `ULTRA_PUBLIC` từ client | Reject; no arbitrary trust |
| Duplicate asset IDs | Tenant A/B trùng assetRef | Scoped identity, no collisions |
| Missing policy version | Export không có decision version | Fail/review |
| Owner self-downgrade | Class RESTRICTED→PUBLIC không approval | Deny/review |
| Missing steward | Cannot determine accountable reviewer | Escalate |
| Stale classification | Source schema updated | Re-evaluate |
| Old dataflow version | Historical export còn | Preserve lineage |
| Scanner false positive | Fake token string | Triage, don't auto claim secret |
| Scanner failure | Inaccessible PDF | UNKNOWN, not PUBLIC |
| Manual approval expired | Classification decision outdated | Review before affected action |
| Contract label conflict | Vendor requirement higher | More restrictive/obligation review |

### 34.2. Classification context and impact

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| PII contact | Email in source | CONTACT category/appropriate handling |
| Credential | Reset token | SECRET overlay/no logs |
| Academic score | Gradebook | Appropriate confidentiality/integrity |
| Course title | Approved public course content | Permitted public release, integrity control |
| Rare course | Public course + learner timestamp | Linkability review |
| Bulk data | Many individual records | Scale/privacy impact review |
| Mixed file | Public lessons + raw grades | Mixed/high-sensitivity handling |
| Mixed subject | Support note includes guardian | Multi-subject classification |
| Anonymous claim | Hash of email only | Not auto PUBLIC |
| Derived vector | AI embedding | Source lineage/inference review |
| Small cohort | Aggregate size 1 | Disclosure review |
| Integrity critical | Certificate status validation | Integrity controls independent of label |
| Availability critical | Enrollment operational dataset | DR/BIA review independent of label |
| External raw source | Contract restricts use | Imported obligation carried |
| Reclassified field | New semantics | Downstream re-review |

### 34.3. Authorization, masking và purpose

| Test | Condition | Expected |
| --- | --- | --- |
| Wrong tenant | Instructor requests other tenant grade | DENY |
| Wrong course | Instructor not assigned | DENY |
| Wrong role | Learner accesses another student | DENY |
| Purpose mismatch | Support downloads marketing contact list | DENY |
| Caller-supplied label | Client says `PUBLIC` for gradebook | Ignored/rejected |
| Stale policy cache | Classification escalated | No old ALLOW |
| Expired break-glass | Temporary admin access expired | DENY and audit |
| Field projection | Partner only needs status | Raw email/grades excluded |
| Output masking | UI hides contact | Backend also protects API/exports/logs |
| Unknown field | New `guardian_phone` in payload | Schema gate fails/review |
| Approved teacher access | Own course and purpose | ALLOW correct minimal fields |
| Approved public page | Reviewed content | ALLOW with integrity/license controls |
| Copy link to unapproved recipient | External export | DENY/incident when leaked |
| Direct DB path | Analyst runs raw SELECT | DB/service controls still apply |
| Policy service timeout | High-risk export | No silent ALLOW |

### 34.4. Structured/unstructured formats

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| JSON nested | Email under nested object | Detector + allowlist |
| Kafka key | Stable learnerRef used | Category/handling assigned |
| Kafka header | Raw JWT in header | Secret finding |
| DLQ | Original payload in shared retry | Restricted/quarantine |
| SQL column | New raw contact field | Catalog diff/review |
| Materialized view | Source grade raw in view | Source lineage/class handling |
| Search index | Confidential field stored | Access/retention review |
| PDF | Searchable score/name under overlay | Prevent unapproved publish |
| Office | Hidden sheet/comments | Inspect whole file |
| ZIP | Mixed files | Contents classified |
| Screenshot | Student name in notification | Media review |
| Video/audio | Face/voice/metadata | Classification review |
| EXIF/GPS | Image retains location | Review/strip/control |
| Free text | Rare support context | Contextual review |
| AI output | Support note reproduced | Derived classification and egress gate |

### 34.5. Lifecycle và copies

| Test | Condition | Expected |
| --- | --- | --- |
| Topic replay | Old data re-created | Reclassification/deletion ledger checked |
| Backup restore | Old raw PII restored | Quarantine/current policy reconcile |
| Object version | Old confidential file exists | Historical copy tracked |
| CDN | Revoked signed link but cache copy | Follow-up, not false deletion |
| CI artifact | Test produces raw clone | Block/quarantine |
| Unknown vendor backup | No API visibility | UNKNOWN/assurance type |
| Retention due | No hold | Disposition scheduled by correct policy |
| Hold active | Legal preservation | Restricted retention, not normal use |
| Hold released | No remaining obligation | Re-evaluate disposition |
| API 202 delete | Vendor accepted request | Not yet VERIFIED |
| Wrong-credential 404 | Failed readback | UNKNOWN, not PASS |
| No owner for orphan | Unknown CSV | Review/contain based on risk |
| Contract termination | Old vendor still receiving data | Stop transfer and incident review |
| Schema reclassification | Old materializations persist | Propagate/reconcile |
| Classification downgrade | Raw source unaffected | Maintain old source controls |

### 34.6. Exception, metrics và audits

| Test | Tình huống | Kết quả |
| --- | --- | --- |
| Exception no expiry | Temporary bypass | Reject/review |
| Exception wrong approver | User self-approves | DENY |
| Contract obligation conflict | Requested bypass violates contract | Escalate, not auto-allow |
| Exception expired | Bulk export still enabled | Disable/review |
| Unknown scanner coverage | Dashboard shows zero finding | Show PARTIAL/UNKNOWN |
| Metric label contains email | Export to Prometheus | Test FAIL |
| Raw PII in incident evidence | Ticket attachment | Restrict/remediate |
| DLP false negative | Synthetic canary missed | Detector/coverage finding |
| No catalog entry | New DB column | Drift detection |
| Registry/runtime conflict | Bucket label vs public ACL | Control finding |
| Positive routine backup | Needed for approved DR | Preserve safely |
| Approved aggregate release | Meets privacy/utility/authority | Allowed |
| Audit evidence lacks version | Cannot reproduce decision | Finding |
| Role offboarding | Former employee still access | Revoke/review |
| Data copy expansion | New region/recipient | Impact review |

### 34.7. Test fixtures minh họa

```yaml
classification_acceptance_fixtures:
  mode: SYNTHETIC_ONLY
  tenants: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  assets:
    - PUBLIC_COURSE_PAGE
    - LEARNER_ACCOUNT
    - GRADEBOOK
    - SUPPORT_NOTE
    - RESET_TOKEN
    - KAFKA_EVENT
    - PDF_CERTIFICATE
    - AI_VECTOR_INDEX
    - TEST_SNAPSHOT
  injected_findings:
    - NEW_UNKNOWN_FIELD
    - WRONG_TENANT_ACCESS
    - MISLABELED_PUBLIC_CSV
    - UNAPPROVED_EXPORT
    - TOKEN_IN_LOG
    - EXPIRED_EXCEPTION
    - INACCESSIBLE_SCAN
  expected_decisions:
    - ALLOW
    - DENY
    - REVIEW_REQUIRED
    - UNKNOWN
```

Không đưa production PII/test credentials vào fixtures; test cả expected allowed business flows để phát hiện policy quá chặn.

### 34.8. Test outcome

```text
PASS_IN_SCOPE: verified expected behavior for defined asset, action and environment
FAIL: observed control or classification failure
REVIEW_REQUIRED: authority/impact/purpose/contract unresolved
UNKNOWN: insufficient evidence/scan/recipient visibility
NOT_APPLICABLE: explicitly excluded with documented reason
```

Một CI PASS không tự chứng minh mọi copy hay mọi external recipient tuân thủ, đặc biệt khi old backups/vendor data không được test. Nêu scope, evidence date và owner.

## 35. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Kiểm soát |
| --- | --- | --- |
| “Data classification là thêm tag.” | Tag chưa enforce | Policy owner, technical controls |
| “Category là label.” | Category nói type; label nói risk | Taxonomy riêng |
| “Gắn RESTRICTED là xong.” | Permissions/retention/logs còn | Test actual controls |
| “PUBLIC là dữ liệu thấy trên Internet.” | Có thể là accidental exposure | Authorized release review |
| “INTERNAL nghĩa có thể cho mọi nhân viên xem.” | Need-to-know/purpose | Scoped authorization |
| “CONFIDENTIAL không được chia sẻ bên ngoài dù có phê duyệt.” | Có thể có hợp đồng/cơ sở phù hợp | Recipient-specific contract |
| “RESTRICTED luôn giữ lâu nhất.” | Retention không từ label | Purpose/obligation matrix |
| “Ai có DB admin là authorized data reader.” | Technical role khác business purpose | Privileged access review |
| “Nhãn nhạy cảm tự cho biết luật áp dụng.” | Jurisdiction/roles khác | Legal/contract overlay |
| “Một label bao phủ đủ mọi field.” | Mixed dataset | Field-level catalog |
| “Bảng test có tên test nên an toàn.” | Prod-derived clones linkable | Provenance/risk |
| “Hash email nghĩa anonymous.” | Dictionary/linkability | Pseudonym handling |
| “Aggregate luôn vô danh.” | Small cells/differencing | Disclosure assessment |
| “Embedding là vector nên không phải PII.” | Semantic leakage | Derived classification |
| “Public course title nghĩa mọi data learner trên course public.” | Context matters | Separate purposes |
| “Người tạo file luôn là data owner.” | Business accountability khác writer | RACI |
| “Chỉ data owner tự approve downgrade.” | Conflict of interest/high-risk | Delegation/SoD |
| “Auto classifier 99% confidence là legal approval.” | ML uncertainty/authority | Human/policy review |
| “No regex finding = safe.” | False negatives/unstructured | Coverage and UNKNOWN |
| “Scan error = zero sensitive data.” | Missing visibility | Error/unknown states |
| “Copy inherited label là đủ cho mọi transform.” | Output context changes | Derived risk review |
| “Mask UI ngăn API leak.” | Backend/raw data still present | End-to-end tests |
| “Encryption cho phép mọi use.” | Authz/purpose remain | Defense-in-depth |
| “DLP phát hiện tất cả ảnh/ZIP/AI data.” | Coverage gaps | Multiple safeguards |
| “Kafka schema compatible nghĩa privacy approved.” | New sensitive field can pass schema | Privacy schema gate |
| “SQL SELECT * rồi JS bỏ fields là tối thiểu.” | Raw copied into app/log | Projection at source |
| “Tag PUBLIC từ client có thể tin.” | Attacker-controlled | Authoritative registry |
| “Log là dữ liệu kỹ thuật không nhạy.” | May contain PII/token | Log classification and redaction |
| “Metric label email giúp debug.” | High-cardinality/data leak | Safe aggregates |
| “Backup encrypted không cần retention review.” | Still personal data | Lifecycle/restore |
| “Declassify output nghĩa source cũng PUBLIC.” | Scope-specific approval | Separate asset labels |
| “Thay category sẽ tự cập nhật old copies.” | Historical data persists | Lineage/reconciliation |
| “Xóa tag PII là xóa dữ liệu.” | Metadata only | Disposition and verification |
| “Gửi delete API 202 nghĩa xóa xong.” | Async accepted | Track per-target stages |
| “Một 404 là physical purge.” | Scope/credential/backup | Evidence limitations |
| “Vendor có DPA nên config đúng.” | Runtime drift | Verify effective settings |
| “Tắt API key đồng nghĩa offboarding xong.” | Vendor history remains | Exit lifecycle |
| “Exception tạm thời không cần expiry.” | Becomes permanent bypass | Owner/expiry/evidence |
| “Legal hold cho phép reuse data cho marketing.” | Preservation ≠ active use | Separate obligations |
| “Hold cho một record giữ mọi asset.” | Overbroad scope | Review granularity |
| “CI pass nghĩa dữ liệu an toàn ở production.” | Only tested paths | Runtime evidence |
| “Có 100% labels là compliant.” | Label quality/control efficacy unknown | Monitor outcomes |
| “Unknown = confirmed breach.” | Missing evidence not proof | Investigation |
| “Unknown = safe.” | Unobserved data not zero | Protective default |
| “Policy owner chỉ ký rồi thôi.” | Operational accountability | Control ownership |
| “Policy-as-code thay privacy/legal review.” | Complex judgments require authority | Hybrid governance |
| “Báo cáo metrics cần raw học viên.” | Audit can use safe refs | Minimized evidence |
| “Tất cả data cần mức nhãn cao nhất.” | Usability/overclassification | Risk-based classification |
| “Kết thúc project là khỏi audit historical copies.” | Retention/vendors remain | Retirement review |

## 36. Câu hỏi thường gặp

**Q1. Data classification policy là gì?** Chính sách định nghĩa scope, categories, tiêu chí mức nhạy/tác động, vai trò, controls, thay đổi, ngoại lệ và bằng chứng cho dữ liệu xuyên vòng đời.

**Q2. Phân loại dữ liệu khác data labeling?** Classification là quyết định/đánh giá risk và context; labeling/tagging là cách ghi/mang quyết định đó trên assets.

**Q3. Policy khác standard/procedure?** Policy là nghĩa vụ; standard chuẩn hóa tiêu chí/controls; procedure chỉ cách thực hiện theo trách nhiệm cụ thể.

**Q4. Có taxonomy 4 mức bắt buộc?** Không. PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED là ví dụ; tổ chức phải định nghĩa theo rủi ro, luật/contract và operational needs.

**Q5. Có phải mọi email đều CONFIDENTIAL?** Không thể khái quát cho mọi bối cảnh, nhưng personal contact thường cần xử lý cẩn trọng; classification phải xét category/context/purpose/recipient.

**Q6. Public course title có mặc nhiên PUBLIC?** Chỉ bản đã được phép công bố và đã review integrity/license; bản draft/secret strategy có thể không được phát hành.

**Q7. Một dữ liệu PUBLIC có cần encryption?** Tùy hệ thống/threat model, HTTPS/TLS và integrity thường vẫn cần; PUBLIC không nghĩa bỏ security controls.

**Q8. Confidentiality khác integrity/availability?** Confidentiality là bảo mật thông tin, integrity là tính đúng/không bị sửa sai, availability là khả dụng; policy có thể đánh giá riêng.

**Q9. Data category khác label?** Category là loại dữ liệu như grade/contact; label là mức nhạy/cấp bảo vệ theo context.

**Q10. Một dataset có nhiều categories không?** Có. Field-level decisions và mixed content handling là quan trọng.

**Q11. Nếu 1% file chứa reset token thì label theo 99% khác?** Không. Cần tách/bỏ token hoặc bảo vệ file theo risk của phần nhạy cho đến khi xử lý.

**Q12. Classification có tự cấp quyền truy cập?** Không. Authn/authz, purpose, tenant, roles/relationships và obligations vẫn phải kiểm.

**Q13. RBAC đủ bảo vệ điểm học viên?** Không luôn. Giáo viên chỉ nên xem learner/course được phân công; cần ABAC/ReBAC/tenant scoping.

**Q14. Vì sao có purpose limitation?** Vì một người có quyền đọc phục vụ support không tự có quyền export marketing hoặc train AI.

**Q15. Unknown label có nên INTERNAL?** Không mặc định. Dùng UNKNOWN/REVIEW_REQUIRED và protective controls, điều tra nguồn/ngữ nghĩa.

**Q16. Kết quả DLP scan trống nghĩa PUBLIC?** Không. False negatives, sampling/unsupported formats và scanner outages có thể bỏ sót dữ liệu.

**Q17. Human review có thay toàn bộ automation?** Không. Hybrid detection+review+runtime tests giúp coverage, nhưng quyết định authority/risk vẫn cần rõ.

**Q18. Ai chịu trách nhiệm classification?** Thường data owner accountable, steward quản catalog, system owner enforce, security/privacy/legal review theo authority; RACI phải điều chỉnh theo tổ chức.

**Q19. Developer tạo table có được tự quyết label?** Có thể propose, không mặc định tự approve high-risk downgrade/external sharing nếu policy yêu cầu review.

**Q20. Có thể dùng AI classifier để gắn nhãn?** Có với detector evaluation/confidence/monitoring/human escalation; không tự tin score như legal approval.

**Q21. Data class có thay khi đổi purpose?** Có thể. Context, audience, joinability và obligations thay đổi yêu cầu đánh giá lại.

**Q22. Source CONFIDENTIAL thì mọi aggregate cũng CONFIDENTIAL?** Không nhất thiết nếu approved privacy/disclosure transformation cho output cụ thể; source vẫn được bảo vệ.

**Q23. Hash email có được PUBLIC?** Không mặc định; stable digest có thể linkable/dictionary attacks; pseudonymization cần governance riêng.

**Q24. Vector embedding có chứa thông tin cá nhân?** Có thể linkable/infer sensitive content theo model/source; cần lineage/risk review.

**Q25. Kết hợp hai datasets INTERNAL có thể thành CONFIDENTIAL?** Có thể nếu join tạo profile/identity/sensitive inference; cần derived classification.

**Q26. SQL table tag có tự mask fields?** Không. Cần DB/service field-level projection/authorization/masking implementation có kiểm chứng.

**Q27. Kafka label nên đặt chỗ nào?** Metadata/catalog/schema contract liên kết topic/event/field; xét cả key/header/payload, retries/DLQ/mirrors.

**Q28. Schema backward compatible có nghĩa policy compatible?** Không. Thêm field PII có thể không phá consumer nhưng tạo leakage mới.

**Q29. Log có classification riêng?** Có, vì logs có thể chứa raw PII/secret, nhiều sinks/recipients/retention.

**Q30. Prometheus metrics có thể chứa email?** Không nên; labels tạo nhiều bản copy, high cardinality và linkability. Sử dụng safe categories.

**Q31. Test DB gắn nhãn TEST_DATA có an toàn?** Không mặc định; production-derived data có thể vẫn nhận diện/linkable.

**Q32. Có thể dump production DB cho CI?** Không là mặc định an toàn; ưu tiên synthetic, nếu cần real-derived phải có authority/isolation/minimization/TTL.

**Q33. Backups có cần classification?** Có, theo source/copy lifecycle và access/recovery needs; encryption không thay retention/restore controls.

**Q34. Declassification khi public release có làm raw source PUBLIC?** Không. Chỉ đúng approved output/scope sau review, old/raw copies giữ controls.

**Q35. Thay label có làm xóa dữ liệu không?** Không. Metadata update khác physical/logical disposition.

**Q36. Retention có tính bằng label không?** Label là input, nhưng duration/trigger phụ thuộc purpose/category/legal/contract/holds; không có TTL universal per level.

**Q37. Legal hold có làm data không còn nhạy không?** Không. Nó có thể buộc preserve nhưng không mở quyền dùng cho purpose khác.

**Q38. DPA có thể thay technical controls với vendors?** Không. Contract là một lớp; cần effective runtime fields, ACL/retention/assurance.

**Q39. Vendor API 202 delete có nghĩa xóa xong?** Không tự động; thường accepted, cần job status/postcondition verification.

**Q40. Nếu vendor không cho xem backups?** Ghi evidence type/UNKNOWN hoặc attestation theo scope, không tuyên bố physical purge.

**Q41. Có phải mọi exception đều không nên có?** Exception có thể cần cho migration/DR/forensics hợp lệ, nhưng phải scoped, approved, time-bound và monitored.

**Q42. Ai được downgrade RESTRICTED→PUBLIC?** Theo delegated approval với evidence và risk/legal review; không để user tự gắn public tag để qua gate.

**Q43. Nếu classifier gắn nhãn sai?** Triage evidence, containment nếu high-risk, sửa registry/controls/downstream copies và cập nhật detection tests.

**Q44. Nếu missing owner?** Gắn REVIEW_REQUIRED và assign owner/escalate; không tự giải phóng dữ liệu hay public.

**Q45. Policy-as-code có thay privacy/legal review không?** Không. Nó tự động hóa kiểm tra có thể mã hóa, còn judgment/authority phải được quản trị.

**Q46. Tại sao có source-of-truth cho labels?** Vì tags ở DB, bucket và app dễ drift; authoritative registry + version/conflict handling tránh mâu thuẫn.

**Q47. Scanner không có quyền đọc một storage thì sao?** Mark UNKNOWN/STALE và owner/action; không coi 0 findings là safe.

**Q48. 100% tagged assets có nghĩa compliant?** Không nếu field categories sai, copies không theo policy hoặc runtime authz/log leakage.

**Q49. Khi nào review lại classification?** Schema/purpose/audience/vendor/recipient/derived-data/incident/contract changes, risk cadence hoặc policy triggers.

**Q50. Bước đầu để triển khai governance?** Inventory data products/fields/purposes, đặt taxonomy/authority, gắn owners/labels/retention refs, enforce vài high-risk flows và kiểm outcome/coverage thường xuyên.

## 37. Bài tập thực hành theo chủ đề

Giả sử nền tảng học tập xây bằng Spring Boot, PostgreSQL, Kafka, Redis, cloud object storage và có reporting/AI/vendor integrations. Chỉ dùng **synthetic data và môi trường được phê duyệt**; không thử thay nhãn hoặc xóa dữ liệu thật khi không có authority.

### 37.1. Chính sách và taxonomy

1. Viết một policy statement về mục đích, phạm vi và nguyên tắc phân loại.
2. Phân biệt policy, standard, procedure, label/tag và technical enforcement.
3. Tạo taxonomy bốn mức với examples/counterexamples.
4. Giải thích vì sao integrity/availability cần trục đánh giá riêng.
5. Thiết kế data category registry cho contact, grade, secret, support, telemetry, test, AI.
6. Ghi policy cho Unknown/Unclassified fields mà không default PUBLIC.
7. Tạo quyết định classification cho source gradebook và derived cohort report.
8. Thiết kế cách xử lý mixed PDF chứa public lesson và private learner scores.
9. Đánh giá khi public course directory được kết hợp với event timestamps.
10. Tạo policy field cho stable learner hash, nêu linkage risk.
11. Thiết kế classification metadata schema với policyVersionRef/ownerRef.
12. Giải thích vì sao đổi label không làm bản sao cũ tự thay đổi.
13. Xây ví dụ approval để declassify một file aggregate cụ thể.
14. Tạo bảng impact confidentiality/integrity/availability cho certificate validation.
15. Tạo dataflow inventory cho một vendor research export.

### 37.2. RACI, process và exception

16. Lập RACI cho classification proposal/approval, technical enforcement và incident.
17. Xác định segregation of duties cho high-risk downgrade.
18. Viết intake checklist khi tạo dataset/event/AI feature mới.
19. Tạo exception time-bound cho approved migration dual-run.
20. Xây escalation khi owner và DLP detector không đồng ý.
21. Mô phỏng legal hold xung đột với expired retention.
22. Thiết kế review procedure khi vendor thay DPA/subprocessor list.
23. Viết audit event cho label change không chứa raw PII.
24. Mô tả rollback nếu public release bị phát hiện chứa credential.
25. Lập retirement checklist cho legacy data product và backups.
26. Định nghĩa authority khi data owner rời nhóm.
27. Mô phỏng scanner mất quyền gây coverage UNKNOWN.
28. Viết policy cho imported partner dataset có contractual restrictions.
29. Tạo recurring review cadence theo risk thay vì một mốc chung.
30. Liên kết classification với data-subject request workflow.

### 37.3. Technical controls và code

31. Tạo Java `DataLabel` và `GovernedRequest` có trusted context boundary.
32. Viết negative test khi HTTP client tự gửi `classification=PUBLIC`.
33. Thiết kế DTO chỉ xuất `completionState` và `courseGroup`.
34. Viết SQL data dictionary/field classification tables và indexes phù hợp.
35. Viết query tìm assets thiếu owner/purpose/label.
36. Tạo schema-diff test fail khi thêm `guardianPhone` vào Kafka event.
37. Test Kafka key/header/DLQ không chứa raw reset token.
38. Thiết kế middleware log chỉ safe reasonCode/requestRef.
39. Viết policy-as-code test cho unapproved third-party export.
40. Thiết kế unauthorized tenant/instructor access negative tests.
41. Tạo integration test kiểm classification change invalidates policy cache.
42. Viết synthetic canary test cho HTTP error/ORM TRACE/APM logs.
43. Tạo IaC guardrails cho confidential bucket/versioning/TTL.
44. Thiết kế test backup restore không hồi sinh deleted subject.
45. Kiểm JUnit/CI artifacts không lưu source PII hoặc secrets.

### 37.4. Analytics, vendors, incident và metrics

46. Tạo report export manifest chứa source/purpose/recipient/retention.
47. Phân tích small-cell disclosure khi group chỉ có một learner.
48. Viết policy cho AI prompts, retrieved docs, vectors và model outputs.
49. Phân loại test clone có production timestamps/grade dù đã mask email.
50. Tạo third-party inventory cho vendor logs/backups/subprocessors.
51. Thiết kế data classification dashboard có coverage denominator.
52. Giải thích khác nhau giữa tag coverage và effective controls.
53. Tạo alert khi RESTRICTED data được đưa vào public object.
54. Viết incident triage khi student grade xuất trên APM trace.
55. Thiết kế scenario khi user deletion và legal hold overlap.
56. Lập metrics cho overdue exceptions và unowned copies.
57. Viết review khi một aggregate report được downgrade PUBLIC.
58. Phân tích vì sao 202 DELETE vendor không là verification.
59. Tạo evidence report gồm confirmed facts vs unobserved copies.
60. Lập lộ trình rollout policy với owners, schema gates, tests và KPIs.

### 37.5. Bài tập tình huống

**Tình huống 1:** Một team sản phẩm gọi `learner_hash` là PUBLIC vì không có email. Hãy đánh giá stable joinability qua analytics, vendor copies, allowed purposes và classification/retention đúng.

**Tình huống 2:** Một data owner approved aggregate report PUBLIC, nhưng S3 bucket chứa cả raw CSV cùng prefix. Hãy phân biệt output vs source classification, storage permissions, versioned objects và containment.

**Tình huống 3:** Một test team muốn giữ production snapshot trong staging để reproduce bug “thêm 2 tuần”. Hãy lập exception có authority, scope, masking/approval, short retention, backups, logs và post-test verification.

**Tình huống 4:** Product thêm `guardianPhone` vào `LearnerUpdated` event, consumer không lỗi. Hãy thiết kế schema privacy gate và cách xử lý historical messages, retry/DLQ, SIEM/APM.

**Tình huống 5:** Compliance owner cần giữ evidence cho một appeal, trong khi data subject request yêu cầu xóa account. Hãy phân loại theo từng category/subject, tách active use với legal preservation và report status per copy.

### 37.6. Tiêu chí đánh giá

Bài làm đạt khi có: taxonomy có tiêu chí/authority, metadata/source lineage, policy vs technical control separation, purpose/tenant/field/recipient enforcement, retention và copy handling, evidence/unknowns, exceptions/reclassification, positive+negative tests và không tuyên bố compliance tuyệt đối từ tags/scan alone.

## 38. Mini-lab: viết và kiểm chính sách phân loại cho một learning platform

### 38.1. Mục tiêu

Xây một catalog giả lập với ba data products, hai tenants, các API/event/export workflows và một policy decision service. Từ đó kiểm taxonomy, RACI, tag propagation, field-level minimization, external share gate, reclassification, exception và audit. Mọi record/test IDs đều synthetic; lab không yêu cầu truy cập data thật, vendor thật hoặc chỉnh policy production.

### 38.2. Fake data assets

```yaml
lab_assets:
  - asset_ref: COURSE-PAGE-SYNTH-017
    type: PUBLIC_CONTENT
    categories: [PUBLIC_LEARNING_CONTENT]
    owner_ref: content-team
    label: PUBLIC
    approved_purpose: COURSE_DISCOVERY
  - asset_ref: GRADEBOOK-SYNTH-017
    type: DATABASE_TABLE
    categories: [ACADEMIC_RECORD, PII_ACCOUNT]
    owner_ref: academic-team
    label: CONFIDENTIAL
    approved_purpose: ACADEMIC_ASSESSMENT
  - asset_ref: SUPPORT-SYNTH-017
    type: SUPPORT_TICKET
    categories: [SUPPORT_FREE_TEXT, PII_CONTACT]
    owner_ref: support-team
    label: CONFIDENTIAL
    approved_purpose: SUPPORT_CASE_HANDLING
  - asset_ref: RESET-TOKEN-SYNTH-017
    type: AUTH_SECRET
    categories: [AUTH_SECRET]
    owner_ref: identity-team
    label: RESTRICTED
    approved_purpose: ACCOUNT_RECOVERY
```

Các levels chỉ cho lab, không giả định tương đương với classification tại doanh nghiệp thật.

### 38.3. Fake principals và actions

```json
{
  "actors": [
    {"principalRef": "INSTRUCTOR-A", "role": "INSTRUCTOR", "courseRef": "COURSE-A", "tenantRef": "TENANT-A"},
    {"principalRef": "LEARNER-A1", "role": "LEARNER", "tenantRef": "TENANT-A"},
    {"principalRef": "SUPPORT-A", "role": "SUPPORT_AGENT", "tenantRef": "TENANT-A"},
    {"principalRef": "RESEARCH-PARTNER", "role": "EXTERNAL_PARTNER", "tenantRef": "EXTERNAL"}
  ],
  "actions": ["READ", "EXPORT", "PUBLISH", "UPDATE_LABEL", "DELETE"]
}
```

Trong production, identity/tenant/roles lấy từ authentication/authorization server, **không** tin bảng JSON do client gửi.

### 38.4. Acceptance goals

1. User anonymous xem approved public course page nhưng không xem raw grade.
2. Instructor A xem grade của learners/course được phân công, không xem tenant B.
3. Support agent không được bulk export gradebook.
4. Research partner chỉ nhận output có approved projection/recipient purpose.
5. Reset tokens không xuất vào logs, Kafka events hoặc public CI artifacts.
6. New unknown schema field làm gate review chứ không tự PUBLIC.
7. Label downgrade chỉ có hiệu lực sau authorized evidence review.
8. Retention/deletion/backup state tách với classification.

### 38.5. Triển khai lab

1. Tạo four-level taxonomy và category registry (bằng YAML mô tả).
2. Tạo field dictionary cho gradebook, support ticket và reset token.
3. Xác định business purposes, owners, delegated reviewers và RACI.
4. Tạo versioned classification metadata cho từng asset.
5. Tạo synthetic source records và DTOs chỉ chứa approved fields.
6. Viết policy decision interface `evaluate(principal,action,resource,context)`.
7. Bind server-verified tenant/course relationship, not client labels.
8. Chạy positive access test cho instructor A/course A.
9. Chạy negative cross-tenant access test.
10. Chạy negative partner raw-gradebook export test.
11. Tạo approved report aggregate và run small-cell privacy review.
12. Tạo synthetic event có field `guardianPhone` mới, test schema drift gate.
13. Test key/header/payload và DLQ không mang reset token.
14. Tạo fake object export với metadata owner/label/purpose/TTL.
15. Simulate object ACL public dù tag CONFIDENTIAL; ensure drift alert.
16. Simulate owner muốn hạ gradebook thành PUBLIC không evidence; DENY.
17. Tạo exception có review/expiry cho temporary internal migration copy.
18. Simulate expiry; ensure access revoked/review triggered.
19. Add fake legal hold for one assessment record; do not delete blindly.
20. Simulate source record deletion and old backup restore; test reconciliation.
21. Emit safe audit events/metrics with no learner emails/secret strings.
22. Simulate scanner outage; expect UNKNOWN and coverage alert.
23. Generate report of outcomes, owners, risk gaps and next actions.
24. Review policy readability and ease of applying at onboarding.
25. Validate positive business flows remain functional.

### 38.6. Mẫu output

```yaml
classification_lab_result:
  lab_ref: GOVERNANCE-SYNTH-017
  classification_policy_ref: DATA-CLASSIFICATION-v3
  total_known_assets: 4
  reviewed_asset_count: 4
  scanner_coverage: PARTIAL
  test_results:
    public_course_read: PASS
    cross_tenant_grade_read: DENIED_AS_EXPECTED
    external_raw_grade_export: DENIED_AS_EXPECTED
    approved_aggregate_export: REVIEW_REQUIRED_FOR_DISCLOSURE
    secret_in_log_canary: PASS_IN_TESTED_SCOPE
    unapproved_new_field: BLOCKED_FOR_REVIEW
    label_downgrade_without_evidence: DENIED_AS_EXPECTED
    expired_exception: FLAGGED_FOR_REVIEW
    legacy_backup_copy: ASSURANCE_UNKNOWN
  overall_governance_state: PARTIAL_WITH_OPEN_REVIEWS
```

`PARTIAL_WITH_OPEN_REVIEWS` là kết quả trung thực vì report disclosure và backup assurance chưa hoàn tất. Số `reviewed_asset_count=4` không tự chứng minh runtime mọi control đều có hiệu lực.

### 38.7. Negative scenarios

Đưa raw email vào Prometheus label; giả lập Spring mapper in JPA entity ở error path; cho client cung cấp label PUBLIC; dùng role instructor không kiểm courseRef; tắt scan và dashboard báo zero findings; tạo old data export không TTL. Các trường hợp phải được detect/block/triage theo policy.

### 38.8. Kết luận mini-lab

**Một data classification policy thành công khi các hành động ở API, DB, event, file, log, test và vendor được quyết định theo đúng context**, không chỉ khi file catalog đầy đủ. Kiểm hiệu quả end-to-end có cả allowed paths và denied paths, trạng thái unknown và evidence.

## 39. Checklist triển khai Data classification policy

### A. Governance và scope

- [ ] Có văn bản policy với phạm vi, owner, approver, version, effective date và review triggers.
- [ ] Policy phân biệt classification levels, categories, tags và handling standards.
- [ ] Định nghĩa rõ mức PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED hoặc taxonomy khác có semantics.
- [ ] Có tiêu chí confidentiality, integrity, availability, privacy/contract impact và data volume/linkability.
- [ ] Không suy ra retention hay quyền từ nhãn duy nhất.
- [ ] Có RACI cho owner/steward/system/security/privacy/legal/vendor manager.
- [ ] Có segregation of duties với downgrade/external release high-risk.
- [ ] Có policy cho UNKNOWN/UNCLASSIFIED/stale metadata thay vì tự PUBLIC.
- [ ] Có data inventory bao phủ database, events, logs, files, backups, test, AI và vendors.
- [ ] Có kiểm historical/legacy assets và shadow copies khi coverage chưa đủ.

### B. Data category và metadata

- [ ] Có registry category cho PII/academic/secret/support/telemetry/derived/test/public.
- [ ] Có field data dictionary, source/version, owner, purpose và recipient contracts.
- [ ] Tách category khỏi confidentiality label và impact overlays.
- [ ] Stable IDs/hashes/embeddings được đánh giá linkability.
- [ ] Derived/mixed exports được phân loại theo actual output/recipient context.
- [ ] Classification decisions có decisionRef, reviewer, method, evidence, policyVersion.
- [ ] Tags trong object storage/DB/app được reconcile với authoritative registry.
- [ ] Auto classifier có documented limitations, thresholds và human escalation.
- [ ] Không hạ label sau masking/aggregation khi chưa có output risk review.
- [ ] Catalog không giữ raw PII/secrets khi safe references đủ.

### C. Authorization, minimization và controls

- [ ] Access decisions xét verified identity/role/tenant/subject relationship/purpose/action.
- [ ] Client không được tự khai label/purpose để bỏ qua enforcement.
- [ ] Field-level projection/masking có tests, không serialize full ORM entity.
- [ ] API/webhook/SDK transfer có approved recipient/schema/fields.
- [ ] Kafka key/header/payload, DLQ/retry/mirrors được kiểm classification và ACL.
- [ ] DB roles/row/column controls và privileged access được review.
- [ ] Encryption/TLS/keys áp theo architecture, không thay purpose/retention.
- [ ] Secrets/token không được đưa vào logs, alert, metrics, CI hoặc analytics.
- [ ] Object tags, IAM, public access, signed URLs, versioning và exports được kiểm runtime.
- [ ] DLP/monitoring findings có coverage và rule limitations.
- [ ] Khi classifier/registry unavailable, high-risk path không silent ALLOW.

### D. Logs, copies, retention và deletion

- [ ] Logs/tracing/APM là data products có purpose/owner/classification/TTL.
- [ ] Không dùng email/learnerRef/signed URLs làm metrics labels/baggage.
- [ ] SQL bind/HTTP body/exception diagnostics được kiểm ở normal/error paths.
- [ ] CI/test fixtures dùng synthetic first; production-derived cần approvals và TTL.
- [ ] Backup/object versions, replicas, search/cache/AI vector stores có data lineage.
- [ ] Retention rule gắn category/purpose/trigger/legal basis/hold, không từ label alone.
- [ ] Legal hold có scope/authority/review, không mở unrelated uses.
- [ ] Xóa có stage request/ack/verified/copies unknown riêng.
- [ ] Backup restore/CDC replay không reintroduce dữ liệu đã xóa khi không hợp lệ.
- [ ] Offboarded vendors và historical copies chưa được dispose vẫn theo dõi.

### E. External sharing và contracts

- [ ] Vendor recipient/processor role/purpose/allowed fields được phê duyệt.
- [ ] Contract/DPA/subprocessor obligations được xác minh theo service/version phù hợp.
- [ ] Không đưa data ngoài purpose sang third party dù label đã có.
- [ ] AI provider training/secondary-use/retention terms được review cho đúng endpoint/account.
- [ ] Aggregate/pseudonymized data không tự coi anonymous; disclosure testing theo audience.
- [ ] Sharing/return/deletion có owner/contract/evidence và offboarding plan.
- [ ] Cloud region/cross-border restrictions được review nếu áp dụng.
- [ ] External data source có classification/contractual restrictions giữ theo lineage.
- [ ] Download/offline copies có residual uncertainty được báo đúng.
- [ ] Không nâng vendor attestation thành claim physical purge khi không có bằng chứng.

### F. Reclassification/exception và audit

- [ ] Schema/field/purpose/recipient changes trigger re-review.
- [ ] High-risk label downgrade có approver, evidence và asset scope đúng.
- [ ] Public release chỉ hạ classification cho approved artifact, không raw source.
- [ ] Label propagation xét cache/index/logs/backups/third-party copies.
- [ ] Exceptions có authority, risk, compensating controls, owner và expiry/review.
- [ ] Expired exceptions không tồn tại vĩnh viễn dưới trạng thái `temporary`.
- [ ] Classification conflict có precedence, safe containment và escalation.
- [ ] Audit lưu decision/actor/policy version/timestamps/target changes không raw source.
- [ ] Incident playbook hỗ trợ public leak, secret exposure, misclassification và retention drift.
- [ ] Declassification rollback có danh sách recipients/copies và realistic limitations.

### G. Verification, metrics và operations

- [ ] CI schema/gates phát hiện unknown fields và unauthorized recipients.
- [ ] Positive tests xác minh legitimate roles/purposes hoạt động.
- [ ] Negative tests kiểm wrong tenant, wrong purpose, forged label và expired exception.
- [ ] Synthetic canaries kiểm sensitive values không lộ ở logs/APM/CI.
- [ ] Runtime tests xác nhận object ACL/API DTO/field-level controls thật sự enforce.
- [ ] Có catalog-to-runtime drift scanner và alert khi coverage giảm.
- [ ] Dashboard phân biệt asset label coverage và effective control coverage.
- [ ] Metrics low cardinality, không chứa person IDs hay raw file paths.
- [ ] Có owners/due dates cho unclassified assets, unknown copies và overdue exceptions.
- [ ] Báo cáo final có scope, assumptions, evidence/verification level, unresolved risks.
- [ ] Review policy định kỳ và khi có trigger, không giả labels approved vĩnh viễn.

## 40. Lộ trình triển khai, câu hỏi quyết định và tổng kết

### 40.1. Giai đoạn 1 — Thống nhất language và accountability

Chọn taxonomy categories và sensitivity labels, tiêu chí tác động, ownership/RACI, policy version, allowed override/exception rules. Đặt outcome rõ: mỗi data product có purpose, owner, classification và retention refs. Không bắt đầu bằng việc gắn tags hàng loạt mà chưa thống nhất ý nghĩa.

**Kết quả kiểm:** Một data owner và một steward được chỉ định cho từng priority asset; classifications có rationale và trường UNKNOWN được theo dõi với owner/due date.

### 40.2. Giai đoạn 2 — Ưu tiên asset nhạy/rủi ro

Đi từ AUTH_SECRET, PII contact, gradebook, support free text, bulk exports, logs/APM, test clones và vendors. Catalog source/field/derived copies, owner/recipient/purpose; giảm dữ liệu dư thừa ở endpoints và reporting.

**Kết quả kiểm:** Known high-risk flows có data contract; các bản sao không có purpose/owner/TTL bị phát hiện và triage.

### 40.3. Giai đoạn 3 — Enforcement ở critical boundaries

Áp Spring/DB authorization, field projection, message schema gates, no-secret logs, object IAM/tags/expiry và approved share workflow. Đừng kỳ vọng một centralized engine kiểm mọi đường tắt như direct DB/admin exports nếu chưa thiết kế access policies.

**Kết quả kiểm:** Negative tests chặn forged label, wrong tenant, bulk export sai mục đích và secret in logs; positive tests vẫn cho phép workflow hợp lệ.

### 40.4. Giai đoạn 4 — Reclassification và version control

Schema/migration/SDK/AI/vendor changes kích hoạt review; registry versioned, label propagation và stale cache invalidation. High-risk declassification cần evidence và approver, exceptions có expiry.

**Kết quả kiểm:** CI rejects unknown sensitive fields; audited label changes liên kết đúng asset/release; old copies/retention issues được theo dõi.

### 40.5. Giai đoạn 5 — Retention, third-party và hậu kiểm

Gắn category/purpose vào retention triggers, holds, deletion per target, backup restore and vendor assurance. Monitor unknown/unobserved surfaces và offboarded recipients. Không báo 100% physical purge khi evidence chỉ là API ACK hoặc attestation giới hạn.

**Kết quả kiểm:** Có dashboard audit với stages/coverage/uncertainty, owner cho overdue copies/exception và re-test sau remediation.

### 40.6. Giai đoạn 6 — Governance bền vững

Định kỳ review taxonomy, category registry, RACI, metrics, business complaints, incident learnings, retention rules và contract changes. Đánh giá tổ chức có thật dùng policy trong release decisions không, không chỉ kiểm số tags.

**Kết quả kiểm:** Cross-team ownership rõ; mỗi incident/misclassification có root cause, corrective action, test mới và deadline; đo giảm unapproved exposure với denominator/coverage.

### 40.7. Maturity self-assessment

| Mức | Dấu hiệu quan sát được |
| --- | --- |
| Ad hoc | File đặt tên CONFIDENTIAL thủ công, không có owner/evidence |
| Documented | Taxonomy, policy và data dictionary được phê duyệt |
| Controlled | Tags/permissions/DTO/DLP/retention gắn với policy và CI gates |
| Verified | Runtime tests, access audits, copy lineage, exception/unknown reporting |
| Adaptive | Change-triggered reclassification, drift correction, vendor/AI review và feedback loops |

Thang mức chỉ để tự đánh giá, **không phải chứng nhận theo tiêu chuẩn hoặc luật cụ thể**.

### 40.8. Ghi nhớ

**Data classification policy là hệ thống quyết định và trách nhiệm xuyên vòng đời, không phải một danh sách nhãn dán lên bảng.** Để có hiệu lực, phải biết **dữ liệu là gì, ai chịu trách nhiệm, mục đích sử dụng, người nhận, tác động khi tiết lộ/sửa/mất, kiểm soát nào được áp dụng, khi nào phải đánh giá lại và bằng chứng nào xác nhận**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chuỗi áp dụng cốt lõi là **kiểm kê → data category/impact và purpose → owner/authority → approved classification + versioned label → minimize fields/recipients → enforce access, encryption, masking, DLP, logging và retention → propagate controls tới API/events/copies/AI/vendors → kiểm thử positive/negative, giám sát drift → reclassification/exception/incident và deletion evidence**.

Ba giới hạn quan trọng:

1. **Label không bằng authorization, legal basis hay retention.** Một data product gắn RESTRICTED nhưng gửi ra ngoài theo sai purpose vẫn là sai; một bản PUBLIC cũng cần integrity/release control.
2. **Classification theo context và bản sao thực tế.** Masking, hashing, aggregation và AI transformation không tự làm nguồn hoặc mọi derived copies vô danh. Nội dung được phê duyệt công khai không khiến raw source hay backup thành PUBLIC.
3. **Governance chỉ đáng tin khi có kiểm chứng và độ bất định trung thực.** Metadata complete không đảm bảo controls runtime; scanner fail/vender blind spots là UNKNOWN, không mặc định không còn dữ liệu hoặc đã xóa xong.

**Tài liệu tham khảo định hướng:** NIST Privacy Framework và security controls guidance, ISO/IEC 27001/27002 information classification and handling practices, OWASP Data Protection/Authorization/Logging/API Security guidance, privacy-by-design/data minimization/retention principles, Spring Boot/Spring Security, Java/JUnit, PostgreSQL, Kafka và cloud object storage documentation, vendor-specific DPA/retention/AI data handling terms. Các taxonomy, YAML/SQL/JSON/Java/Mermaid, thresholds, case studies và chính sách ví dụ trong bài **chỉ phục vụ học tập**; không phải policy đã được một tổ chức thông qua, code production hoàn chỉnh, đánh giá tuân thủ hoặc lời tư vấn pháp lý. Cần xác minh luật/hợp đồng, đúng phiên bản công cụ, authority, threat model và controls thực tế trước triển khai.
