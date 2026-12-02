# Đã có review định kỳ — Checklist production cho phân loại và tối thiểu hóa dữ liệu

## 1. “Đã có review định kỳ” nghĩa là gì trong production?

**Đã có review định kỳ** là một tiêu chí sẵn sàng và vận hành production, đòi hỏi tổ chức **có quy trình rà soát thực sự được thực hiện, có phạm vi, người chịu trách nhiệm, lịch hoặc điều kiện kích hoạt, quyết định, bằng chứng, xử lý phát hiện và kiểm tra hiệu quả** đối với cách dữ liệu đang được phân loại, thu thập, truy cập, xử lý, chia sẻ, giữ và xóa.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, review định kỳ phải gắn với toàn bộ vòng đời dữ liệu: **inventory → classification/labeling → purpose limitation → collection/storage minimization → masking/authorization → recipient sharing → retention/deletion → backups/logs/QA/AI → monitoring và governance**.

Một cuộc họp được tổ chức mỗi quý, có slide về số dữ liệu hoặc một ticket được tick `DONE` **không đủ** để khẳng định production đáp ứng tiêu chí này nếu:
- Không biết tất cả data assets cần review có trong scope hay chưa.
- Không có owner/approver chịu trách nhiệm.
- Không biết chính sách/nhãn đã được review theo phiên bản nào.
- Không có đối chiếu actual controls với yêu cầu.
- Phát hiện Critical nhưng không có containment, owner và resolution.
- Không rà các bản sao, hệ ngoài tổ chức hoặc jobs ít chạy.
- Không có bằng chứng về review hiện hành hoặc không truy xuất được evidence.
- Chỉ số “100% review” dựa trên mẫu số không đầy đủ.

### 1.1. Kết quả cần đạt

Người học có thể:
1. Chuyển câu “đã có review định kỳ” thành **acceptance criteria có thể đánh giá**.
2. Xác định review universe từ data inventory, owners, systems, tenants, vendors và copies.
3. Thiết kế cadence dựa trên risk, kết hợp event-driven triggers và periodic assurance.
4. Phân biệt các bước **review executed**, **decision approved**, **control remediation verified** và **closure**.
5. Lập gói bằng chứng để kiểm tra classification, purpose, minimization, masking, IAM, sharing, retention và deletion.
6. Thiết kế phê duyệt, ngoại lệ và separation of duties.
7. Tạo policy YAML, review register/schema, SQL cho coverage và overdue.
8. Đo coverage và freshness mà không nhầm “không thấy” với “an toàn”.
9. Viết negative tests cho thiếu owner, nhãn stale, vendor gaps, backup và multi-tenant access.
10. Đưa ra Go/No-Go, conditional-go và runbook khắc phục phù hợp production.

### 1.2. Review định kỳ khác kiểm thử liên tục

Periodic review là một cơ chế xác minh và governance; **continuous enforcement** qua IAM, API authorization, DLP, CI checks, data catalog, runtime logging vẫn bắt buộc. Review không thay việc block giao dịch trái policy ngay thời điểm xảy ra; enforcement không thay owner xét lại mục đích và retention khi bối cảnh thay đổi.

### 1.3. Đích của review không phải tạo thêm tài liệu

Đầu ra thực sự là **dữ liệu và controls phù hợp rủi ro hiện tại**, phát hiện gap sớm, hạn chế nguồn/copies không cần, tạo được evidence và cải thiện trải nghiệm vận hành. Nếu mỗi kỳ chỉ lặp lại một checklist không kiểm những thay đổi đã xảy ra, đó là hình thức chứ không phải assurance.

## 2. Production readiness: tiêu chí Go/No-Go cho review định kỳ

Một production release/operation có thể được xem xét theo các gates. “Go” phải có evidence cho **đúng release, hệ, data scope, owner và policy version**, không lấy báo cáo năm trước của một service khác để thay.

| Gate | Cần xác minh | Bằng chứng tối thiểu | Nếu không đạt |
|---|---|---|---|
| G1 — Scope | Known in-scope assets và copies có registry | Inventory version, coverage report | Block hoặc scope exception rõ |
| G2 — Ownership | Mỗi asset/workflow nhạy cảm có accountable owner | Owner/approval mapping | Escalate, không tự approve |
| G3 — Cadence | Review schedule/risk tiers, last/next due | Approved review plan | Không claim review định kỳ hoạt động |
| G4 — Change triggers | Có event-driven review cho thay đổi vật chất | CI/catalog/recipient triggers | Tăng kiểm soát tạm thời |
| G5 — Classification | Nhãn/handling phù hợp current content/lineage | Decision record, labels version | Restrict risky exposure, review |
| G6 — Purpose/minimization | Thu thập/chia sẻ fields/rows thật sự cần | Purpose/field/recipient matrix | Thay output contract |
| G7 — Access/masking | IAM, RLS, APIs, exports và BI đúng scope | Authorization/negative tests | Fix Critical exposure |
| G8 — Retention/deletion | Có lifecycle/hold/copy dispositions | Retention register, verified evidence | Block unsafe deletion/overretention |
| G9 — Third-party/AI | Recipients và subprocessors approved | Contract/scope review, copy registry | Stop unapproved egress |
| G10 — Review execution | Có findings, decisions, signoffs | Time-scoped review package | Không ghi completed |
| G11 — Remediation | Critical findings contained/resolved/accepted by authority | Owner, tickets, verification | No-Go hoặc conditional risk decision |
| G12 — Assurance | Metrics/coverage/QA kiểm lại kết quả | Independent spot checks, synthetic tests | Không kết luận production ready |

### 2.1. “Có lịch” và “đã thực hiện” là hai trạng thái riêng

Một scheduler được cấu hình nhưng job review chưa chạy, hoặc đã chạy song không có approver, không đủ để tick gate. Một review hoàn tất trên paper nhưng IAM/links chưa sửa cũng không chứng minh remediation đạt.

### 2.2. Chốt trạng thái theo từng scope

Có thể một microservice đạt G1–G12, trong khi vendor reporting pipeline chưa có mapping. Báo cáo cần **Scope A = GO; Scope B = BLOCKED** nếu release được tách an toàn. Không biến mọi risk chưa biết thành một dấu kiểm “done” chung.

### 2.3. Critical findings không bị trung bình hóa

Nếu 99% assets reviewed nhưng 1 asset Restricted đang public, phần trăm cao không làm phần còn lại an toàn. Có cơ chế veto risk-based, escalation và containment cho trường hợp có thể đang lộ dữ liệu.

### 2.4. Conditional Go cần thẩm quyền

Một finding không ảnh hưởng phạm vi phát hành hoặc có mitigation đã kiểm và giới hạn thời gian có thể được xem xét chấp nhận rủi ro theo governance. Không để team delivery tự “tạm chấp nhận” các vấn đề privacy/retention ngoài quyền; không gọi trạng thái đã chấp nhận là “không có vấn đề”.

## 3. Review universe: những gì nằm trong phạm vi kiểm tra

### 3.1. Không chỉ production database chính

| Nhóm | Ví dụ assets phải được xem xét |
|---|---|
| Operational source | DB schemas, tables, PII JSON, attachments |
| Derived/analytics | ETL extracts, warehouse, BI, notebooks, feature stores |
| Cloud storage | Buckets, object versions, snapshots, cross-region replicas |
| APIs and exports | JSON, CSV/PDF, signed URLs, webhook payloads |
| Messaging | Queues, Kafka, CDC, DLQ, replay archives |
| SaaS/external | CRM, helpdesk, logistics, marketing processors, subprocessors |
| AI/ML | Prompt histories, RAG chunks, embeddings, model evaluations, provider logs |
| Dev/test | Synthetic fixtures, QA clones, CI logs, HAR, screenshots, Docker volumes |
| Observability | APM, traces, errors, SIEM, logs, metrics metadata |
| Recovery/records | Backups, PITR, DR restore points, legal-held archives |
| Local/offline | Approved analyst exports, workstation/download copies |
| Identity/sharing | IAM groups, roles, public links, privileged access |
| Governance records | Data catalog, approvals, contract/retention mappings |

### 3.2. Mỗi review scope phải có metadata

| Field | Ý nghĩa |
|---|---|
| `scope_ref` | Identifier có thể tái tạo |
| `asset_ref` / `copy_ref` | Nguồn và đại diện dẫn xuất |
| `tenant_scope_ref` | Tenant/subject/group phù hợp |
| `source_account_region` | Account, environment, location |
| `classification` | Nhãn và phiên bản taxonomy |
| `purpose_ref` | Mục đích sử dụng được phê duyệt |
| `owner_ref` | Người quyết định chịu trách nhiệm |
| `recipient_scope_ref` | Bên nhận được phép |
| `retention_policy_ref` | Quy tắc lưu giữ |
| `legal_hold_state_ref` | Hold hoặc nghĩa vụ cần giữ |
| `last_review_ref` | Review được duyệt gần nhất |
| `material_change_epoch` | Cơ sở xác định review có còn hiện hành |
| `review_due_at` | Thời hạn review theo risk |
| `control_verification_refs` | Evidence runtime |
| `known_unknowns` | Phần chưa kiểm được |

### 3.3. Liệt kê cả các khoảng trống

Nếu chưa có sensor để kiểm local notebooks hoặc vendor subprocessor backup, không nên gán count bằng 0 rồi tự cho review coverage hoàn chỉnh. Ghi `UNOBSERVABLE` hoặc `UNKNOWN`, owner và plan kiểm/giới hạn.

### 3.4. Định nghĩa scope theo data flow

Một source được phân loại Confidential có thể chia thành API DTO cho support, BI aggregate, logs và SaaS export. Review chỉ tập trung source label bỏ sót **điểm phục vụ và phát sinh copies**. Lineage graph giúp đối chiếu đúng các controls và recipients.

### 3.5. Cần biết cả dữ liệu đã nghỉ sử dụng

Một legacy DB stopped, read replica ít truy cập hoặc vendor account đã ngừng hợp đồng vẫn có thể giữ dữ liệu. Review universe bao gồm retained archives và disposition backlog; không loại chỉ vì resource không có traffic hằng ngày.

## 4. Review theo rủi ro: cadence nào là hợp lý?

### 4.1. Không có một con số chung cho mọi tổ chức

Tần suất theo tháng/quý/năm chỉ là ví dụ. Cadence thật phải được chủ dữ liệu/chính sách phê duyệt dựa **classification, exposure, data volume, recipients, change rate, obligations, incident history, operational criticality và khả năng giám sát liên tục**. Không tự tuyên bố một chu kỳ là yêu cầu pháp luật hoặc chuẩn bảo mật phổ quát.

### 4.2. Ma trận cadence minh họa

| Risk tier | Ví dụ | Review định kỳ giả lập | Trigger không đợi lịch |
|---|---|---|---|
| Critical | Restricted identities, public exposure risk, cross-tenant exports | Thường xuyên hơn theo policy | New public recipient, incident, secret leak |
| High | Customer contacts, finance, vendor data feed | Theo chu kỳ ngắn được duyệt | New field, contract/purpose change |
| Moderate | Internal operational data | Chu kỳ dài hơn theo risk | Schema/ACL/retention change |
| Low | Public-approved catalog | Theo content release/lịch rủi ro | New sensitive content/public link overwrite |
| Retained-only | Legal hold/DR/archive | Theo retention/hold review | Hold release, restore request |

Review định kỳ không thay các CI gates trước khi release có schema mới hoặc lập tức thu hồi public access trái policy.

### 4.3. Event-driven review bổ sung periodic review

~~~mermaid
flowchart TD
  A["Risk-based periodic review schedule"] --> D["Review case"]
  B["Material-change events"] --> D
  C["DLP/incident/vendor alerts"] --> D
  D --> E["Gather minimal evidence"]
  E --> F{"Enough evidence?"}
  F -->|"No"| G["Unknown/pending + safe handling"]
  F -->|"Yes"| H["Owner review and approved decision"]
  H --> I["Update controls, policies and copies"]
  I --> J["Independent verification"]
  J --> K["Close or keep remediation open"]
  K --> L["Schedule next review / triggers"]
~~~

### 4.4. Triggers cần được định nghĩa

Review không đợi lịch khi có:
- Column/field mới chứa PII/credentials.
- Ingestion, join hoặc derived dataset mới.
- Thay đổi purpose, legal/contract obligations, retention, legal hold.
- Bên nhận mới, AI/SaaS vendor, subprocessor hoặc region.
- Public link, IAM group, cross-tenant access policy thay đổi.
- New export API, BI dashboard, logging payload hoặc storage target.
- Migration, restore, reimport từ bản sao cũ.
- DLP finding, incident, unusual data volume/bulk export.
- New QA/test dataset production-derived.
- Policy/taxonomy version sửa, hoặc owner/organizational changes.

### 4.5. Review cadence phải dựa dấu mốc đúng

Không dùng `created_at` mới của target sau migration để giả định mọi dữ liệu vừa được đánh giá. Review `last_reviewed_at` cần gắn asset version/material changes, policy version và content scope; nếu chỉ đổi filename không đổi nội dung, có thể đủ evidence giữ decision mà không làm lại mọi thứ.

### 4.6. Sự kiện khẩn cấp phải có containment path

Một asset được label Public bỗng chứa secret sống đang public cần containment theo incident/authority, không chờ reviewer mở ticket đến tuần sau. Review và incident response là workstreams liên quan nhưng độc lập.

## 5. Phân biệt review dự kiến, đã thực hiện và đã xác minh

### 5.1. Review không phải một cờ Boolean

Một `review_completed=true` thường quá nghèo thông tin. Nên tách:
1. `SCHEDULED` — đã có kế hoạch.
2. `DUE` — tới hạn hoặc có trigger.
3. `IN_PROGRESS` — evidence đang thu thập.
4. `EVIDENCE_INSUFFICIENT` — chưa đủ căn cứ.
5. `DECISION_APPROVED` — người có quyền duyệt decision.
6. `REMEDIATION_REQUIRED` — cần sửa control/data/copies.
7. `REMEDIATION_VERIFIED` — hành động đã được xác minh theo scope.
8. `CLOSED_WITH_EXCEPTIONS` — còn ngoại lệ có owner/expiry được phép.
9. `CLOSED_VERIFIED` — đạt điều kiện đóng trong scope.
10. `STALE_AGAIN` — review không còn hiện hành sau material change.

### 5.2. State machine minh họa

~~~mermaid
stateDiagram-v2
  [*] --> Scheduled
  Scheduled --> Due
  Due --> InProgress
  InProgress --> NeedsEvidence
  NeedsEvidence --> InProgress
  InProgress --> DecisionApproved
  DecisionApproved --> RemediationRequired
  DecisionApproved --> ClosedVerified: no required changes
  RemediationRequired --> RemediationVerified
  RemediationVerified --> ClosedVerified: all required targets checked
  RemediationRequired --> ClosedWithExceptions: authorized bounded exception
  ClosedVerified --> Due: next cadence or material change
  ClosedWithExceptions --> Due: expiry or material change
~~~

### 5.3. Decision không đồng nghĩa implementation

Nếu review phát hiện export cần bỏ raw email, nhưng service code chưa deploy, status đúng là **đã duyệt decision, remediation đang mở**. Đừng ghi production ready chỉ vì một policy page đã đổi.

### 5.4. Có thể đóng review với phần retained hợp lệ

Một DR backup giữ theo retention/hold có thể không cần xóa ngay. Trạng thái là **retained-with-reason**, có owner, access restrictions và review trigger; không biến nó thành failure nếu policy yêu cầu giữ.

### 5.5. Review cũ có thể bị vô hiệu ngay sau duyệt

Nếu API release mới thêm field nhạy cảm sau signoff, review cần được đánh dấu bị trigger lại và gate release đánh giá phạm vi thay đổi. Không suy rằng certificate có giá trị vĩnh viễn.

## 6. Chuẩn hóa gói bằng chứng review (review package)

### 6.1. Gói tài liệu cho một đợt review

~~~yaml
production_data_review_package:
  review_ref: REVIEW-TEST-PROD-42
  environment: synthetic-review-example
  service_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  scope_ref: SCOPE-TEST-CUSTOMER-SUPPORT
  reviewed_asset_versions:
    - source_asset_ref: support-cases-v4
      snapshot_ref: test-watermark-42
  baseline_policy_versions:
    classification: classification-v4
    data_sharing: recipient-scope-v3
    retention: support-retention-v2
  review_trigger: scheduled_risk_based
  review_period:
    start: 2026-11-01T00:00:00Z
    end_exclusive: 2026-12-01T00:00:00Z
  owner_ref: protected/data-owner-support
  reviewers:
    - protected/security-reviewer
    - protected/privacy-steward
  evidence_refs:
    - protected/inventory-report/42
    - protected/iam-effective-access-check/42
    - protected/field-projection-tests/42
    - protected/recipient-and-copy-graph/42
  decision_state: in_review
  findings:
    - finding_ref: FIND-TEST-42
      type: classification_drift
      severity: high
      control_owner_ref: protected/app-owner
      remediation_state: pending
  data_cutoff_at: 2026-11-30T08:00:00Z
  contains_raw_customer_payload: false
~~~

Dữ liệu/IDs là giả lập. Một gói production thật có thể tham chiếu evidence vault, approval system và change management tool, nhưng phải tránh nhét raw customer records/active secrets vào ticket hoặc YAML review.

### 6.2. Bằng chứng phải trả lời được sáu câu

**Ai** review? **Cái gì** trong phạm vi? **Khi nào** và cutoff nào? **Theo policy version nào?** **Phát hiện và quyết định gì?** **Thay đổi runtime/copies nào đã được xác minh, phần nào chưa?**

### 6.3. Evidence chất lượng cần có provenance

Số liệu từ catalog phải biết collector đang có permission/coverage gì, DLP events nào dùng, kiểm assets/tenants nào. Một screenshot dashboard “0 violations” không đủ nếu connector đã hết hạn token.

### 6.4. Không lưu vô hạn bằng chứng raw

Review records cũng có classification, purpose, access, retention và deletion requirements. Dùng protected refs, scoped aggregation, hashes chỉ khi phù hợp, review audit integrity; dữ liệu pseudonymized có thể vẫn liên kết tới cá nhân nên không mặc định public.

## 7. RACI, thẩm quyền và separation of duties

### 7.1. Vai trò chịu trách nhiệm

| Vai trò | Trách nhiệm chính |
|---|---|
| Executive/data governance sponsor | Đảm bảo review program có priority/budget |
| Data asset owner | Accountable cho classification/purpose/recipient scope |
| Data steward | Duy trì inventory, lên lịch, tổng hợp evidence |
| Privacy/records/legal | Obligations, legal hold, retention, rights requests |
| Security/SOC | DLP findings, exposure, control assurances |
| API/application owner | Runtime field projection, access, logging, exports |
| Data/BI/ML owner | Derived datasets, small-cohort, AI training/RAG |
| Platform/SRE/DBA | IAM, cloud object versions, backups, restore, data-copy controls |
| Procurement/vendor manager | External recipients, contracts, subprocessor/copy scope |
| HR/training lead | Role competencies và awareness nếu review phát hiện gaps |
| Independent reviewer/audit | Kiểm traceability, sampling và quality evidence |
| Release/change owner | Enforce production gates, stop/release decisions |

### 7.2. RACI ví dụ

| Quyết định | A (Accountable) | R (Responsible) | C (Consulted) | I (Informed) |
|---|---|---|---|---|
| Review inventory/classification | Data owner | Data steward | Security/Privacy | Consumers |
| Review purpose & minimization | Business/data owner | Product/data team | Privacy/Security | QA |
| Verify IAM/masking | Application/security owner | Engineering/QA | Data steward | Release owner |
| Retention/legal hold | Records/privacy owner | Records operator | Data owner/DBA | Security |
| SaaS/AI recipient change | Vendor/business owner | Vendor management | Privacy/Security | Integrations |
| Backup/restore review | Platform owner | SRE/DBA | Records/Security | App owner |
| Review cadence exception | Governance owner | Steward | Privacy/Security | Release owner |
| Production Go/No-Go | Release authority | Change manager | Data/Security/Privacy owners | Stakeholders |

RACI thực tế phải có accountable authority theo tổ chức; bảng này không thay quyền thực. Người có admin DB không tự có quyền quyết định giữ/xóa dữ liệu hoặc chấp thuận hạ classification.

### 7.3. Review độc lập ở quyết định nhạy cảm

Public release của dữ liệu từng Restricted, xóa dữ liệu đang hold, duyệt external transfer mới hoặc chấp nhận high-risk exception thường đòi review độc lập phù hợp chính sách. Không để người đưa request tự approve scope của mình trong một workflow không audit.

### 7.4. Owner rời tổ chức không được làm review tự hoàn thành

Cần owner reassignment khi HR/IAM role change, team restructure, offboarding hoặc vendor contract change. Một queue review quá hạn vì owner mất quyền truy cập cần escalation, không tự đổi `APPROVED`.

### 7.5. Review phải có nguồn quyết định được tin cậy

Client gửi `{"review_state":"approved"}` qua API không thể tự tạo compliance evidence. Server phải verify authenticated reviewer, allowed role, policy, exact asset version, decision reasons và immutable audit.

## 8. Tiêu chí kiểm review thực chất, không hình thức

### 8.1. Một review đạt cần hoạt động kiểm tra thật

| Kịch bản | Review hình thức | Review thực chất |
|---|---|---|
| Classification | “Nhãn không đổi” | Xem source, content changes, provenance, derived/copy scope |
| Access | “IAM roles đã setup” | Test effective access, tenant and assigned-case boundaries |
| Masking | “UI hiển thị ****” | Kiểm API/CSV/PDF/error/log/BI raw leakage |
| Purpose | “Business đã duyệt từ trước” | Reconfirm current purpose/necessity/recipient |
| Retention | “TTL 365 ngày” | Kiểm legal hold, lifecycle jobs, backups, restored copies |
| Vendor | “SaaS có hợp đồng” | Kiểm actual fields, subprocessors, deletion scope, expiry |
| AI | “LLM tool được phê duyệt” | Kiểm prompt/RAG data scope, history, tool egress |
| DLP | “0 alerts” | Check sensor coverage, false positives, blocked vs disclosure |
| QA | “Có masking” | Kiểm production lineage, synthetic fixtures, copies/cleanup |
| Incident | “Case closed” | Evidence of containment, remaining copies, recurrence tests |
| Review schedule | “Có lịch trên Calendar” | Có executed decisions, evidence và closeout |

### 8.2. Review cần có fail conditions

Đối với mỗi control, định nghĩa điều gì khiến reviewer **không thể tick pass**:
- Unknown external recipient không được coi approved.
- API test cross-tenant fail là blocker nghiêm trọng.
- Backup legal hold chưa kiểm không được auto-delete.
- Provider deletion `202 Accepted` không là final physical erase.
- DLP sensor thiếu coverage không được báo “0 leaks”.
- Classification review v1 không tự áp cho source v3 nếu material content đổi.

### 8.3. Không cần mỗi kỳ sao lưu toàn bộ dữ liệu để kiểm

Tạo thêm raw dumps nhằm đối soát có thể mở rộng attack surface. Dùng trusted data catalogs, protected structured evidence, synthetic negative tests, approved sampling trong môi trường kín và metadata logs đã sanitize.

### 8.4. Chấp nhận kết quả “không biết” là hợp lệ và hữu ích

Nếu không đủ evidence, reviewer nên ghi `UNKNOWN_NEEDS_VERIFICATION`, ảnh hưởng và owner; không ép pass hoặc báo xấu giả. Production decision căn cứ severity, scope và mitigations, không chỉ một con số checklist.


## 9. Checklist review classification và độ mới của nhãn

### 9.1. Cần xác nhận nhãn còn phù hợp với nội dung hiện hành

Một asset được gắn `Internal` từ ba năm trước không tự phù hợp khi bây giờ chứa customer phone, precise location hoặc active tokens. Người review phải so **classification, taxonomy version, material content/schema state, source lineage, purpose và effective audience**.

### 9.2. Bộ câu hỏi bắt buộc

- [ ] Mỗi source/derived asset có owner và current classification?
- [ ] Nhãn có gắn **asset version/material change epoch**, không chỉ tên file?
- [ ] Có rà free text, JSON blobs, PDF, images, attachments và hidden metadata theo capability?
- [ ] Có xét PII, financial/identity data, secrets, employee/customer information, linkability?
- [ ] Có xét data category mới, joins, enrichments và outputs?
- [ ] Các asset `UNKNOWN`, `PROVISIONAL`, `STALE` có handling và người xử lý?
- [ ] Có independent approval khi hạ nhãn/phát hành Public rủi ro cao?
- [ ] Source và derivatives có linked lineage và propagation state?
- [ ] Có rà các assets ít traffic, archives, object versions?
- [ ] Có chứng cứ rằng label decision đã áp tại IAM/API/export/BI/DLP/AI paths?

### 9.3. Tình huống review không thành công

Một folder Public chứa assets quảng bá, nhưng gần đây support upload screenshot customer ticket. File name vẫn `banner.png` và cloud tag Public. Nếu reviewer chỉ xem catalog status “PUBLIC, last reviewed” mà không biết content version/permissions, đó là **false pass**.

### 9.4. Review đúng nhưng controls vẫn có thể sai

Nếu data owner nâng nhãn từ Internal lên Confidential nhưng public link chưa revoke và CSV export vẫn raw, decision đã xong nhưng production gate chưa đạt. Cần kiểm per-consumer enforcement và existing downloads/recipient copies theo scope.

### 9.5. Đừng tự downgrade từ “không phát hiện PII”

Detector có false negatives; dữ liệu đã hash/tokenize vẫn linkable và group nhỏ có thể tiết lộ cá nhân. Hạ nhãn cần transformation proof, risk context, audience và owner authority. Một classifier báo `no_match` không là bằng chứng an toàn tuyệt đối.

### 9.6. Bằng chứng

Một gói tối thiểu gồm source version/hash reference bảo vệ, schema/material change diff, approved label/handling decision, owner, policy version, review timestamp, unknown content coverage và list of dependent controls needing revalidation.

## 10. Checklist review purpose limitation và collection minimization

### 10.1. Đừng chỉ hỏi dữ liệu đã được thu thập hợp pháp lúc đầu chưa

Mục đích có thể thay đổi theo sản phẩm, vendor, marketing/AI use case hoặc contract. **Use-purpose review** kiểm liệu từng field, event, dataset, recipient và thời gian giữ còn cần thiết cho purpose hiện hành; classification một mình không cấp permission xử lý.

### 10.2. Kiểm field, row, event, frequency và retention

| Dimension | Câu hỏi review | Sai lầm thường gặp |
|---|---|---|
| Data fields | Có thể bỏ name/phone/full address khỏi output? | Trả full ORM entity |
| Row scope | Có giới hạn tenant/assigned cases/cohort? | Full-table export |
| Collection timing | Có thu fields trước khi thực sự cần? | “Collect all just in case” |
| Event payload | Có gửi raw identifiers trong events? | Kafka payload thừa |
| Purpose | Có business question và approved purpose? | Reuse support data cho quảng cáo |
| Recipient | Có need-to-know/contract cho field set? | Vendor nhận full CRM |
| Storage copies | Có file/report trung gian không cần? | Excel copies vô hạn |
| Retention | Có active purpose, required records và expiry? | Migrate reset timestamp |
| Audit | Có log cần thiết thay raw values? | Full payload vào APM |
| AI/ML | Dataset/model use có approved purpose? | Lấy raw ticket train model |

### 10.3. Ví dụ field minimization

Một analytics team muốn tính số đơn hoàn tất theo tuần. Output contract có thể chỉ cần `week_bucket`, `tenant_approved_group` và `completed_order_count`. Không cần gửi customer email, address, notes, government IDs ra BI dashboard. Tuy nhiên pipeline nội bộ có thể cần intermediate keyed joins trong restricted environment; review phải phân biệt **temporary processing scope** và **published output scope**.

### 10.4. Kiểm purpose drift và hợp đồng mới

- [ ] Có map data asset → purpose → owner → recipients?
- [ ] Có rà business use cases mới được thêm từ kỳ trước?
- [ ] Data request/export có field allowlist và row-scoping?
- [ ] Secondary use (AI, marketing, vendor analytics) có review riêng?
- [ ] Có xác nhận provenance và retention của temporary extracts?
- [ ] Có kiểm small cohorts/re-identification ở analytics?
- [ ] Các thông tin không cần có bị bỏ khỏi API/forms/exports và không tiếp tục copy?
- [ ] Purpose ended có kích hoạt retention/disposition review?
- [ ] Exceptions có scope, expiry, owner và actual control?
- [ ] Có ghi evidence về fields đã loại, không cần copy raw source?

### 10.5. Review đúng dẫn tới hành động cụ thể

“Giảm thu thập `birth_date` cho tính năng giao hàng không cần” có thể đòi update form, API validation, DB persistence, event schema, vendor payload, logs và historic copies. Một decision không có implementation owner/version/test chưa phải remediation.

## 11. Checklist review access minimization và effective permissions

### 11.1. Kiểm quyền **thực**, không chỉ quyền được mô tả

Một data catalog ghi “Support team chỉ đọc ticket được giao”, nhưng DB service account có quyền SELECT toàn bảng và API nhận `tenant_id` do client gửi. Review phải kiểm authentication, authorization, owner assignment, IAM inheritance, RLS, DB roles và alternate export routes.

### 11.2. Các kiểm tra theo lớp

| Lớp | Điều cần kiểm | Evidence |
|---|---|---|
| Identity | Active employees/contractors/service accounts | Trusted role and entitlement snapshot |
| Human role | Need-to-know, least privilege, privileged reveal | Role review signoffs |
| Tenant | A không đọc/ghi B | Negative integration tests |
| Row | Assigned-case/user scope enforced | Query/endpoint tests |
| Column | Sensitive fields masked/omitted by policy | DTO/CSV/PDF tests |
| Share link | Named users vs anyone, expiry | Effective audience scan |
| Service | Unused API keys, legacy credentials | Rotation/revocation evidence |
| DB | Owner/admin grants and backup restore rights | DB permissions review |
| Cloud | Bucket/account/region/public exposure | Cloud IAM/object policy results |
| Vendor | Third-party employees, APIs, privileges | Contract & access mapping |
| Break-glass | Reason, scope, TTL, audit | Session/review record |

### 11.3. Cần kiểm cả internal privileged bypass

Admin access có thể cần cho incident/restore, nhưng nên review justification, time limitation, logging và post-use assessment. “Admin là người tin cậy” không thay least privilege hoặc purpose.

### 11.4. Test negative quan trọng hơn xem happy path

- Tenant A cố đọc record B → phải DENY, không trả masked B.
- User support chưa được phân công cố tải full case → DENY.
- Account hết hợp đồng còn cached token → revoke/expire.
- Object bị tag Confidential nhưng parent group có public access → detect/restrict.
- AI retrieval user A tìm vector chunk tenant B → DENY.
- Read-only user gọi export endpoint có dữ liệu nhạy cảm → scope/field denial.
- Cloud inventory thiếu quyền → state unknown, không kết luận không có public assets.

### 11.5. Periodic entitlement review cần evidence action

Reviewer không chỉ click “các grants vẫn đúng” mà so entitlement với active business roles, actual service usage và expiration. Nếu phát hiện orphaned account, ghi revoke status và verify; không tự đóng khi chỉ gửi request cho IAM team.

## 12. Checklist review masking, redaction và output contracts

### 12.1. Review tất cả đường ra có thể mang raw data

| Output | Kiểm tối thiểu |
|---|---|
| Web UI/mobile | Masking by role, clipboard/download constraints |
| REST/GraphQL/gRPC | Explicit DTO/projection, field authz |
| CSV/XLSX/PDF | Same approved scopes, hidden metadata/text layers |
| Email/message | Templates, attachments, recipients |
| BI/report | Drill-down, exports, small cells |
| Logs/errors/traces | No raw body, PII in error messages |
| Webhooks/events | Minimal payload and approved subscribers |
| AI prompts/retrieval | Approved context and provider |
| Search/cache | Stored snippets and authorization |
| Backups/test restore | Controlled access and current policy |

### 12.2. Ví dụ JSON safe output

Input fixture trong môi trường isolated:

~~~json
{
  "tenantRef": "TENANT-TEST-A",
  "customerRef": "SUBJECT-TEST-A1",
  "name": "Sample Person",
  "email": "sample.person@example.invalid",
  "phone": "+84000001234",
  "ticketText": "Synthetic contact marker: SYNTHETIC_PRIVATE_42"
}
~~~

Output cho một role được phép trong use case scoped support:

~~~json
{
  "customerRef": "SUBJECT-TEST-A1",
  "phoneHint": "****1234",
  "caseStatus": "OPEN"
}
~~~

Đây không phải mẫu output hợp lệ cho mọi role: nếu role không được đọc record, **không trả row**. Cần test free text, alt JSON, logging và exports để marker không lọt ngoài approved scope.

### 12.3. Không xem dấu `****` là anonymization

Last-four, hash, stable pseudonym và combinations có thể linkable. Khi review “dữ liệu đã mask, cho công bố Public”, cần threat model và review recipient/purpose/output exact version; không tự declassify.

### 12.4. Checklist

- [ ] Phát hiện endpoint/field mới từ kỳ review trước?
- [ ] Field allowlists và client/tenant authorization được kiểm bằng tests?
- [ ] Masking có nhất quán ở JSON, CSV, PDF, logs, webhook và BI?
- [ ] Redaction PDF/image loại nội dung thật, không chỉ vẽ hộp đen?
- [ ] Free text/embedded JSON có scan/allowlist?
- [ ] Logs/Apm/traces không có full request/response hoặc tokens?
- [ ] Có review synthetic markers trong CI và negative cases?
- [ ] Có xác định recipient/purpose và exported fields trước khi share?
- [ ] Có owner khi masking fail và kế hoạch xử lý old copies?

### 12.5. Kết quả review không phải “masking enabled”

Trạng thái đúng cần nói **masking correct for affected roles, data categories, endpoints, versions, and tests**, cùng unknowns. Một UI mask thành công nhưng API download raw dữ liệu vẫn fail production gate.

## 13. Checklist review label propagation và dữ liệu dẫn xuất

### 13.1. Classification cần được xét qua transformations

Một source Confidential tạo report tổng hợp có thể có output sensitivity khác, nhưng cần evaluate granularity, provenance, labels và recipients. Một exported file mất nhãn không tự Public. Một join hai bảng có thể tạo reidentification risk dù từng nguồn có nhãn thấp.

### 13.2. Sơ đồ phụ thuộc

~~~mermaid
flowchart LR
  A["Operational sources"] --> B["CDC / ETL"]
  B --> C["Warehouse / analytics"]
  C --> D["BI / export"]
  A --> E["API / event payload"]
  A --> F["Object storage versions"]
  F --> G["Search / RAG index"]
  E --> H["Vendor / SaaS"]
  I["Classification policy and review"] --> J["Versioned data lineage"]
  J --> B
  J --> C
  J --> D
  J --> E
  J --> F
  J --> G
  J --> H
~~~

### 13.3. Propagation verification khác acknowledgement

Một pipeline nhận event `classification_changed` và trả 200 chỉ cho biết nhận tín hiệu, không chứng minh đã đổi bucket ACL, rebuild search index, revoke raw export hoặc xóa downloaded copy. Review phải có **per-consumer required action và state**.

### 13.4. Review các transformations

- [ ] Derived datasets có explicit source lineage và owner?
- [ ] Labels/handling được review theo new join, group, redaction hoặc tokenization?
- [ ] Khi source nâng sensitivity, downstream có trigger evaluation?
- [ ] Storage object versions và exports có metadata/manifest?
- [ ] BI/ML/RAG đang dùng current permissions và purpose?
- [ ] Phát hiện small-group/differencing/linkability risk?
- [ ] Old caches/search indexes có được invalidated khi controls thay?
- [ ] External recipients được thông báo khi required handling đổi?
- [ ] Có reconcile consumer failures/replay/out-of-order events?
- [ ] Không tuyên bố all consumers safe khi inventory chưa đầy đủ?

### 13.5. Review đúng có thể không đổi nhãn

Nếu source mới chỉ sửa metadata không ảnh hưởng content/purpose/lineage, reviewer có thể giữ classification với rationale và current asset version mapping. Mục tiêu là **quyết định có căn cứ**, không buộc mỗi review tạo một label change.

## 14. Checklist review retention, deletion và legal hold

### 14.1. Retention là policy theo mục đích/nghĩa vụ

Không gắn một thời hạn chung cho mọi Confidential records. Data categories, business purpose, legal/contract requirements và legal holds có thể khác. Review phải kiểm **policy version, start event, expiry condition, exceptions, actual lifecycle job results và copies**.

### 14.2. Các câu hỏi kiểm

| Nội dung | Câu hỏi |
|---|---|
| Purpose active? | Dữ liệu còn cần cho nghiệp vụ được duyệt không? |
| Retention start | Bắt đầu từ creation, last activity hay closure? |
| Policy mappings | Dữ liệu có đúng retention rule không? |
| Legal hold | Có decision/expiry/release nào cần xem không? |
| Deletion eligibility | Đã hết nghĩa vụ và được approve xử lý? |
| Soft vs hard delete | Deleted flag hay verified disposal? |
| Async provider | Receipt accepted hay completed đúng scope? |
| Backups | Restore points nào còn theo DR/hold? |
| Derived copies | Vendor/BI/QA/log/exports có expiry riêng? |
| Reimport | CDC/restore có thể hồi sinh subject? |
| Evidence | Target/version/operation/verification ref nào? |
| Unknowns | Provider/recipient chưa xác nhận gì? |

### 14.3. Một hành động xóa không thể thay review records

Xóa toàn backup khi data subject yêu cầu xóa có thể phá legal hold và DR requirements; giữ raw logs vô hạn vì "cần audit" có thể overretain. Review cần chia **active source, archives, backups, subject data, protected audit evidence** thành các targets với nghĩa vụ riêng.

### 14.4. Ví dụ trạng thái đúng

~~~yaml
retention_review_example:
  asset_ref: test/customer-support-cases
  policy_version: retention-v3
  source_disposition: verified_for_active_table_scope
  backups:
    state: retained_to_approved_expiry
    restore_requires_current_deletion_ledger: true
  external_saas_copy:
    state: pending_vendor_confirmation
    owner_ref: vendor-governance
  evidence_ref: protected/retention-review/42
  all_physical_copies_deleted: not_claimed
~~~

### 14.5. Checklist

- [ ] Dữ liệu hết mục đích được đánh giá disposition hoặc retained-with-reason?
- [ ] Retention dựa original lifecycle, không reset tùy tiện khi migration?
- [ ] Hold/records exceptions được review với đúng thẩm quyền?
- [ ] Deletion job có manifest/least privilege, idempotency và stop conditions?
- [ ] Không dùng `DELETE_REQUESTED` hay HTTP 202 làm `VERIFIED_DELETED`?
- [ ] Replicas, versions, logs, SaaS, backups được reconcile?
- [ ] Restore/replay có deletion ledger và current controls?
- [ ] Không tự xóa shared encryption keys hoặc shared tenant backups?
- [ ] Có approved archived subset thay vì giữ toàn raw source khi có thể?
- [ ] Bằng chứng xóa không tạo bản sao raw PII mới?

### 14.6. Khi review tìm ra lỗi retention

Sửa policy mapping, restrict scope và xử lý theo authorized retention workflow. Không tự chạy destructive SQL lên production chỉ vì checklist tick “overdue”. Có thể cần records/privacy approval và safe batching.

## 15. Checklist review backups, DR, restores và data copies

### 15.1. Data-copy inventory cần được kiểm thường xuyên

Một hệ có retention đúng ở primary DB nhưng snapshot cũ, manual export, remote replica, developer laptop, CI artifact hoặc vendor SaaS copy không còn purpose có thể giữ thông tin nhạy cảm. Review phải biết **source/copy relation, data class, owner, access, purpose, retention và disposition state**.

### 15.2. Review từng loại copy

| Copy kind | Rủi ro đặc thù | Evidence mong đợi |
|---|---|---|
| Primary DB | Dữ liệu sai scope/retention | Data catalog + authz |
| Read replica | Forgotten access/read paths | IAM/consumer inventory |
| Manual snapshot | Không có lifecycle | Snapshot registry/expiry |
| Immutable backup | Hold/DR vs overretention | Retention/hold approval |
| Cross-region restore point | Data residency/recipient risk | Approved region/copy mapping |
| QA clone | Production-derived PII, TTL hết | Synthetic provenance/cleanup |
| Local export | Files ở device/BI notebook | Approved transfer and disposition |
| CSV object version | Old sensitive versions remain | Version listing/lock semantics |
| Search cache/index | Snippets tồn tại sau source delete | Invalidation/ACL tests |
| Kafka/DLQ | Replay old personal data | Event retention/deletion barrier |
| Third-party SaaS | Internal backups/subprocessors unknown | Contract and scoped receipt |
| AI history/embeddings | Source text retained/linked | Provider purpose/retention review |
| Incident forensic evidence | Must preserve scoped records | Restricted hold/TTL |

### 15.3. Restore test phải kiểm data protection

Một restore green nhưng QA environment có default public ACL hoặc records đã được xóa hợp lệ xuất hiện lại là failure về data protection. Restore workflow:
1. Khởi động trong quarantine.
2. Xác minh snapshot/source/version, purpose/owner.
3. Áp current classification và IAM/tenant authorization.
4. Áp deletion ledger/tombstones cho những subject không được phục vụ.
5. Validate masking, logs, read/export access.
6. Chỉ enable approved workload sau khi pass.
7. Register restored copy, TTL và cleanup evidence.

### 15.4. Không ép xóa tất cả backups để đạt KPI

Một backup đang DR/legal hold hợp lệ có thể phải giữ. Review thành công có thể là **giữ có lý do, hạn quyền và review date**, không phải physical deletion. Ngược lại, backup hết purpose và không có obligation nên có workflow disposal.

### 15.5. Checklist

- [ ] Có inventory theo versions, replicas, regions, vendors và QA?
- [ ] Mỗi copy có owner/purpose/classification/retention/hold?
- [ ] Có ngăn tạo new unauthorized raw copies khi debug/migration?
- [ ] Provider-specific deletion states được xác minh?
- [ ] Restore test kiểm ACL/label/deletion ledger?
- [ ] Đã xử lý account, role, old API, signed URLs và public shares?
- [ ] Có biết các external downloads/recipient copies còn pending?
- [ ] Có kế hoạch xử lý backup legal hold release/expiry?
- [ ] Không ghi “all erased” từ việc primary row đã biến mất?
- [ ] Có data-copy minimization outcome so với kỳ trước?

## 16. Checklist review logs, telemetry, QA và dữ liệu phát triển

### 16.1. Logs và CI có thể tạo bản sao dữ liệu nhạy cảm

Application logs, APM traces, HTTP body captures, failed CI artifacts, screenshots và mock recordings thường không được liệt kê trong data inventory. Khi release middleware mới, dữ liệu có thể bắt đầu vào SIEM/vendor logs dù application DB/DTO có masking chuẩn.

### 16.2. Review logging allowlist

| Event | Dữ liệu nên đủ cho mục đích | Tránh |
|---|---|---|
| API export decision | Opaque request ref, data class, allowed/blocked, reason | Full CSV/phone/email |
| Unauthorized read | Actor/tenant opaque refs, route, outcome | Raw customer record |
| Data deletion job | Manifest/target refs, scope, provider receipt | Full deleted data |
| Classification review | Asset/policy/version, reason, reviewer ref | Screenshot raw contact data |
| CI test | Synthetic marker presence/absence | Production dump in artifacts |
| Incident DLP | Observation ref, scope, outcome/quality | Raw signed URLs/secret tokens |
| AI tool egress | Approved tool class, field projection ref, decision | Full prompt/customer text |

Opaque refs vẫn có thể linkable trong hệ nội bộ; cần RBAC, retention và purpose. Đừng xem metadata là tự động anonymous.

### 16.3. QA/Dev review

- [ ] Test data synthetic-first và có provenance?
- [ ] Production-derived exception có owner, access, TTL, masking assurance?
- [ ] QA clones/volumes/backups có cleanup/disposition evidence?
- [ ] CI logs, HAR, screenshots, reports có synthetic markers thay real records?
- [ ] Git history, forks, image layers và CI artifacts có được kiểm nếu từng commit secrets/data?
- [ ] Debug request logging được tắt/thu hẹp trước production?
- [ ] Test authz/masking có fixtures multi-tenant, negative cases?
- [ ] Dev assistant không nhận active secrets hoặc raw customer dumps?
- [ ] Vendor tools nhận telemetry theo contract và purpose?
- [ ] Detection scan có capability gaps được báo, không coi no finding là safe?

### 16.4. Synthetic marker regression

~~~yaml
safe_test_fixture:
  tenant_refs: [TENANT-TEST-A, TENANT-TEST-B]
  subject_ref: SUBJECT-TEST-A1
  email: sample.person@example.invalid
  phone: "+84000001234"
  private_marker: SYNTHETIC_PRIVATE_MARKER_42
  expected:
    raw_marker_in_public_api: false
    raw_marker_in_csv_for_unapproved_role: false
    raw_marker_in_logs_or_traces: false
    cross_tenant_access: denied
    test_assets_cleanup: verified
~~~

Trong controlled CI, test kiểm synthetic marker không xuất hiện ở các sinks bị cấm. Một test với marker đúng không chứng minh detector có 100% recall; nó là regression contract cho đường đi đã biết.

### 16.5. Learning/incident review cần cải thiện hệ thống

Nếu nhiều teams liên tục debug bằng full raw dumps, có thể thiếu safe tool/fixture generators, không chỉ thiếu awareness. Review nên đưa ra giải pháp kỹ thuật: logging allowlist, synthetic data service, protected debugging workflow, DLP checks và documented escalation path.


## 17. Checklist review SaaS, cloud, vendor và AI/LLM

### 17.1. Review phải đi theo recipient, không dừng ở database nội bộ

Một export từ CRM sang vendor được approved năm trước có thể thay đổi data fields, vendor subprocessors, retention terms hoặc quốc gia xử lý. Một LLM assistant mới có thể nhận tickets ngoài approved tool configuration. Production review kiểm **actual data transfers, recipients, contracts, current purpose, subprocessors, logs và historical copies**.

### 17.2. Vendor review matrix

| Mục | Cần xem | Bằng chứng |
|---|---|---|
| Approved recipient | Organization/workspace/app identity | Contract/recipient registry |
| Purpose | Dịch vụ gì, tại sao cần data | Approved purpose reference |
| Field/row scope | Payload đúng và tối thiểu? | API/event mapping + payload contract tests |
| Authentication | Access tokens, guests, service accounts | Entitlement/rotation report |
| Sharing | Anyone-link, file links, bulk exports | Effective permissions |
| Data location | Regions/subprocessors approved | Contract/technical inventory |
| Retention | Active data/backups/holding | Provider policy/receipt |
| AI processing | Prompt/history/training terms/tool calls | Approved vendor settings and risk review |
| Deletion | Request, acknowledgement, verification scope | Provider receipt and follow-up |
| Incident handling | Notification/escalation process | Contract/runbook |
| Contract changes | New terms, expiry, subprocessor update | Vendor change trigger |

### 17.3. AI/RAG review cần nhiều lớp

- [ ] Approved model/tool/provider theo mục đích và data class?
- [ ] Prompt builder có field projection/minimization?
- [ ] Có gửi raw customer tickets, secrets, internal-only docs ra vendor?
- [ ] RAG retrieval enforce authorized tenant/user/doc ACL tại thời điểm truy vấn?
- [ ] Chunk/vector metadata có nhạy cảm/linkability?
- [ ] Model/evaluation datasets có provenance và retention?
- [ ] Tool calls không có quyền xuất raw data ngoài user scope?
- [ ] Provider histories/logs/subprocessors có contract và retention review?
- [ ] Output và caches có validation, public-share restrictions?
- [ ] Có negative tests cho unauthorized retrieval và egress?

### 17.4. Label “AI tool approved” không là quyền dùng mọi dữ liệu

Một tool đã được duyệt để tạo nội dung public marketing không tự được phép nhận medical/financial/customer restricted data. Review phải xét **purpose–data category–recipient configuration** và deployed settings, không chỉ tên vendor.

### 17.5. Unknown external copies phải được ghi nhận

Nếu vendor xác nhận xóa active records nhưng backup retention chưa hết, trạng thái là **partial with retained/pending scope**, không phải “all deleted”. Không cần suy đoán số internal replicas nếu provider không công bố; báo unknowns và contractual obligations.

## 18. Multi-tenant, multi-region và các nhóm dữ liệu đặc biệt

### 18.1. Tránh một checklist chung che sai phạm theo tenant

Một shared database có thể dùng RLS nhưng export service lại bỏ tenant predicate. Một tenant có confidentiality requirements cao hơn tenant khác. Review phải tách **shared infrastructure control** và **tenant-specific authorization/purpose/retention**.

### 18.2. Những kiểm tra bắt buộc

| Scope | Kiểm tra |
|---|---|
| Tenant identity | Trusted tenant from identity/session, không từ client body |
| Row-level access | A không đọc/ghi records B |
| Column access | Chỉ role đúng mới xem raw fields |
| Shared aggregate | Không leak cohort B qua group/differencing |
| Shared backups | Không xóa B khi A hết retention |
| Cross-region copies | Approved locations/replication/retention |
| Subject request | Scope subject/tenant và retained lawful subset |
| Vendor transfer | Recipient data categories/tenant scope được approve |
| AI RAG | Retrieval không trả chunks ngoài tenant/role |
| Audit/report | Tenant A không thấy review issues/evidence của B |

### 18.3. Review differences theo policy version

Một tenant có data processing contract mới, đòi update export fields và storage policy. Hệ cần propagate mapping đến IAM/BI/vendor, versioned decisions; không chỉ đổi tenant label trong catalog mà quên processor.

### 18.4. Không cộng tenant memberships thành global asset count

Một shared resource review thuộc A và B có thể xuất hiện ở hai báo cáo tenant; tổng memberships không luôn bằng distinct asset global count. Ghi metric grain, aggregation rules và report scope rõ.

### 18.5. Data residency và local requirements

Không giả định quy tắc về vùng lưu trữ/notification/retention như nhau ở mọi nơi. Review cần đối chiếu **policy, contract, pháp luật áp dụng** với data-flow architecture có thật; khi không đủ thông tin, escalated privacy/legal review, không auto-approve chuyển vùng.

## 19. DLP, incidents và continuous monitoring trong review cycle

### 19.1. Số cảnh báo không thay assurance

DLP có thể phát hiện email/endpoint/cloud/SaaS/API exports, nhưng **raw alerts ≠ validated incidents ≠ confirmed disclosures**. Một review period có 0 alerts nhưng CASB token hết hạn không chứng minh không có leak.

### 19.2. Kiểm chất lượng phát hiện

- Sensor nào bao phủ production accounts/channels/regions?
- Policy rule versions có đổi trong kỳ?
- Có false positives và false negatives đã review?
- Có dropped events, queue lag, stale collectors, missing vendor integrations?
- Khi phát hiện nhãn sai, classification review có chạy?
- Có incident/near miss được báo qua internal channel ngoài sensor?
- Enforcement block có xác minh trước transfer hay không?
- Có case pending triage chưa được tính verified?
- Root-cause fixes có tests và evidence không?
- Có tracking external recipients/copies khi sự cố xảy ra không?

### 19.3. Incident lessons learned là trigger review

Nếu một public object chứa customer contacts, review đồng thời:
1. Classification/lineage có đúng không?
2. Effective sharing permissions vì sao không chặn?
3. Data export/minimization có cần raw contacts?
4. DLP coverage và detection latency thế nào?
5. Data copies/versions/recipients nào cần xử lý?
6. Access/containment theo authority đã hoàn tất?
7. Retention/holds có ảnh hưởng disposal không?
8. Tests nào cần vào CI và dashboard?
9. Owner/next review trigger là ai?

### 19.4. Không tự xóa incident evidence

Security/privacy/records obligations có thể yêu cầu giữ protected evidence có hạn. Review data minimization không đồng nghĩa “xóa mọi logs hôm nay”; cần purpose, retention và hold review đúng authority, cùng bảo vệ sensitive evidence.

### 19.5. Report có confidence và observed scope

Một review chỉ thấy gateway blocked attempt không thể viết “đã xác nhận breach”, còn một incident closed không tự là “mọi downloaded copies đã biến mất”. Giữ evidence quality và unknowns trong conclusion.

## 20. Lịch vận hành review: từ kế hoạch đến completion thật

### 20.1. Review calendar phải dựa inventory

~~~text
Asset catalog + owner + risk classification + purpose + recipient
  -> risk-based cadence and review_due_at
  -> event-driven review signals
  -> review case assignment and protected evidence
  -> owner/SME decision with policy version
  -> remediation tasks across affected controls/copies
  -> per-target verification and exceptions
  -> scoped closure, next review and metrics
~~~

### 20.2. Review case không tự đóng vì hết deadline

Nếu due date tới mà reviewer chưa xác nhận, state là `OVERDUE` hoặc `PENDING_OWNER`; auto-close sẽ tạo false compliance. Escalate theo risk/ownership, bảo vệ high-risk exports trong lúc chờ khi policy yêu cầu.

### 20.3. Cần tính business calendar và staff lifecycle

Owner nghỉ việc, contractor kết thúc hợp đồng, group bị tách hoặc data asset được migrate không nên khiến task biến mất. Owner registry phải hỗ trợ reassignment/secondary reviewers. Đừng ép reviewer duyệt khi không còn access hợp lệ; cần authority review và privacy-safe evidence access.

### 20.4. Lập kế hoạch review theo dependency

Một thay đổi classification có thể cần kiểm permissions trước public release; một retention change có thể cần test deletion worker; một vendor contract change có thể yêu cầu pause sync trước khi data processing tiếp tục. Phân tách **must-do before production** và **follow-up permissible with bounded risk**.

### 20.5. Review window khác observation cutoff

Một kỳ review từ 01–30/11 có thể dùng evidence collected đến 05/12. Báo cáo phải nêu **period reviewed, data cutoff, approval timestamp, asset versions**; không trộn sự kiện phát sinh sau cutoff như thể đã được kiểm trước kỳ.

### 20.6. Review of the review program

Chính quy trình review cũng cần được kiểm: inventory coverage, overdue queues, owners, false positives, effort và remediation efficacy. Nếu review mỗi tuần nhưng chỉ copy-paste kết luận, cần cải tiến thiết kế chứ không tăng số cuộc họp.

## 21. Policy as code cho tiêu chí “Đã có review định kỳ”

~~~yaml
periodic_data_protection_review_policy:
  policy_id: production-periodic-data-review
  version: 2026-11-30-v1
  service_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner: data-governance
  status: illustrative_design_not_provider_executable

  asset_scope:
    inventory_source: trusted_data_catalog_and_copy_registry
    include:
      - operational_databases
      - object_versions_and_replicas
      - api_and_export_contracts
      - messaging_and_cdc
      - analytics_bi_ml
      - cloud_and_saas_recipients
      - ai_rag_data_and_tool_egress
      - backups_archives_restore_targets
      - logging_telemetry
      - dev_test_ci_artifacts
    unknown_unobserved_targets: report_not_zero
    tenant_and_region_memberships: preserve

  review_cadence:
    selected_by: risk_policy_and_data_owner
    asset_risk_inputs:
      - classification
      - approved_purpose
      - exposed_audience
      - change_frequency
      - critical_dependencies
      - recipient_and_subprocessor_risk
      - legal_retention_and_hold
      - incident_history
    universal_fixed_interval: not_assumed
    periodic_check_complements_material_change_triggers: true

  event_triggers:
    - source_schema_or_content_material_change
    - purpose_or_legal_contract_change
    - new_recipient_export_vendor_ai_provider
    - classification_or_taxonomy_change
    - iam_rbac_or_public_link_change
    - retention_hold_or_deletion_policy_change
    - backup_restore_or_migration
    - dlp_incident_or_control_failure
    - new_data_copy_or_unclassified_asset
    - owner_or_privileged_role_change

  review_package:
    required:
      - exact_scope_and_asset_versions
      - tenant_and_recipient_scope
      - policy_versions_and_data_cutoff
      - approved_purpose_and_minimization_evidence
      - classification_and_access_evidence
      - masking_api_export_negative_tests
      - retention_hold_and_copy_inventory
      - external_vendor_and_ai_review
      - reviewer_identity_and_decision_reason
      - remediation_and_verification_targets
      - unresolved_unknowns_and_exceptions

  decisions:
    approved_with_no_changes: allowed_with_evidence
    remediation_required: cannot_be_reported_as_verified
    unknown_or_unobserved: pending_and_escalate
    current_high_risk_exposure: containment_and_incident_path
    high_risk_downgrade: independent_authorized_review
    exception: scope_reason_owner_expiry_audit_required
    auto_approve_from_calendar_event: prohibited

  production_gates:
    critical_tenant_authorization_failure: block
    unapproved_external_sensitive_export: block
    data_at_risk_public_exposure: contain_then_review
    legal_hold_uncertainty_before_destructive_delete: block
    missing_critical_owner_or_inventory: review_blocker
    verified_remediation_for_mandatory_controls: required
    risk_acceptance_authority: independent_approved_process

  evidence:
    raw_customer_payload_in_review_system: prohibited
    raw_signed_links_or_active_credentials_in_logs: prohibited
    protected_metadata_refs: required
    decision_and_policy_versions: required
    corrections_and_exceptions: auditable
    learning_analytics_privacy: enforce
    retention_policy_ref: governance-review-evidence-retention

  monitoring:
    report:
      - current_review_coverage
      - overdue_sensitive_assets
      - unowned_and_unclassified_assets
      - approved_decisions
      - remediation_verified_rate
      - unresolved_critical_findings
      - copy_and_vendor_unknowns
      - sensor_and_inventory_freshness
    denominator_and_time_basis: explicit
    no_zero_risk_claim_without_scope_evidence: true
~~~

Policy trên **không chạy trực tiếp** trong cloud, SIEM hay LMS. Production cần decision engine, source/target adapters, approval authority, IAM, catalog, evidence vault và tests. Không để YAML trong Git trở thành “chứng nhận” nếu runtime chưa áp controls.

### 21.1. Policy precedence

1. Identity/asset/tenant không xác thực → không auto-approve.
2. Material change làm review cũ stale → mở review mới theo risk.
3. Current high-risk exposure → containment path và incident process; không chờ scheduled meeting.
4. Legal hold unknown → không irreversible delete trước khi review.
5. Review approved nhưng required controls chưa verified → remediation pending, không đánh pass.
6. Exception có expiry/scope, không thay authorization đối với data.
7. Inventory/telemetry outage → unknown/coverage gap, không coi count=0.
8. Report completed chỉ cho **scope và evidence có thật**.

### 21.2. Chính sách cần version để tái tạo quyết định

Khi cadence hoặc taxonomy đổi, lưu policy version cho review cũ và mapping cho review mới. Không rewrite history làm như quyết định 2025 được áp luật/policy 2026 khi chưa review lại.

## 22. Kiến trúc review orchestration và state management

### 22.1. Tách scheduling, decision và enforcement

~~~mermaid
flowchart TD
  A["Asset & copy inventory"] --> D["Review scheduler"]
  B["Risk policy/cadence"] --> D
  C["Material-change and incident signals"] --> D
  D --> E["Review case registry"]
  E --> F["Evidence adapters"]
  F --> G["Owner/SME review and approval"]
  G --> H["Decision registry"]
  H --> I["Remediation tasks"]
  I --> J["Runtime control verification"]
  J --> K["Scope closure and metrics"]
  L["IAM/API/DLP/Retention/Vendor controls"] --> J
  K --> D
  M["Security incident path"] --> I
~~~

### 22.2. Review engine không được có quyền xóa production mặc định

Scheduler có thể tạo tasks/evidence requests; executor cho IAM changes hoặc deletion phải có **đúng policy approval**, least privilege, scope guard và separate change control. Đặc biệt với destructive retention/disposal, review không tự cấp phép drop database vì một Boolean đã pass.

### 22.3. Pseudocode lập review case

~~~text
onScheduledOrMaterialTrigger(assetRef, trigger):
    asset = inventory.requireTrustedAsset(assetRef)
    policy = approvedRiskPolicy(asset.classification, asset.purpose)
    if trigger.isMaterial or now >= policy.nextReviewDue:
        case = reviewRegistry.openOrMergeCase(
            assetRef = asset.stableIdentity,
            assetVersion = asset.materialVersion,
            triggerRef = trigger.trustedRef,
            policyVersion = policy.version
        )
        case.assignOwner(asset.currentOwner)
        if asset.unknownSensitiveScope or trigger.currentExposureRisk:
            case.markPriorityForReviewAndContainment()
        else:
            case.markReviewRequired()
        scheduleEvidenceCollection(case, restrictedMinimalMetadataOnly)
    else:
        recordNonmaterialTriggerWithReason(assetRef, trigger)

onReviewDecision(case, decision, reviewer):
    assert trustedReviewerAuthorizedFor(case.scope, decision)
    assert decision.referencesCurrentAssetAndPolicyVersion()
    assert decision.includesReasonAndRequiredEvidence()
    preserveAuditedDecisionHistory(case, decision)
    createScopedRemediationTasks(decision.impactedControlsAndCopies)

closeReview(case):
    assert decisionApprovedOrAuthorizedException(case)
    assert requiredControlVerificationCompleteOrApprovedBoundedException(case)
    assert knownCriticalUnknownsHandledByPolicy(case)
    markScopedResult(case, dataCutoff, evidenceRefs)
    computeNextReviewFromRiskPolicyAndMaterialEpoch(case)
~~~

Pseudocode diễn giải workflow, không phải thư viện chạy được. `markPriorityForReviewAndContainment` không tự xóa hoặc tự khóa resource ngoài authority; cần incident/operations path.

### 22.4. Idempotency và concurrent reviewers

Cùng một schema change có thể phát hai events. Deduplicate theo stable asset/version/trigger identity; giữ merge history. Nếu reviewer đang xét v4 nhưng release v5 xuất hiện, cần detect stale optimistic version và re-evaluate trước approval, không last-write-wins.

### 22.5. Scanner thiếu quyền không phải tài sản không tồn tại

Một API list trả empty khi token expired có thể làm scheduler thấy 0 assets. Có health checks, account/region coverage, pagination validation và last-known inventory state; báo issue về freshness, không mark removed.

## 23. SQL metadata model cho review định kỳ

### 23.1. Schema tham khảo

~~~sql
-- PostgreSQL example for isolated metadata review system.
-- Không dùng raw customer rows trong bảng review.
CREATE TABLE data_review_assets (
  asset_ref text PRIMARY KEY,
  current_material_version text NOT NULL,
  owner_ref text,
  classification text NOT NULL,
  classification_policy_version text NOT NULL,
  purpose_ref text NOT NULL,
  risk_tier text NOT NULL,
  review_due_at timestamptz,
  last_review_ref text,
  inventory_state text NOT NULL,
  updated_at timestamptz NOT NULL
);

CREATE TABLE data_review_cases (
  review_ref text PRIMARY KEY,
  asset_ref text NOT NULL REFERENCES data_review_assets(asset_ref),
  reviewed_asset_version text NOT NULL,
  trigger_code text NOT NULL,
  review_policy_version text NOT NULL,
  status text NOT NULL,
  owner_ref text,
  opened_at timestamptz NOT NULL,
  approved_at timestamptz,
  cutoff_at timestamptz,
  decision_reason_code text,
  protected_evidence_ref text
);

CREATE TABLE data_review_control_targets (
  review_ref text NOT NULL REFERENCES data_review_cases(review_ref),
  control_ref text NOT NULL,
  control_kind text NOT NULL,
  required_state text NOT NULL,
  observed_state text NOT NULL,
  verified_at timestamptz,
  evidence_ref text,
  PRIMARY KEY (review_ref, control_ref)
);

CREATE TABLE data_review_findings (
  finding_ref text PRIMARY KEY,
  review_ref text NOT NULL REFERENCES data_review_cases(review_ref),
  severity text NOT NULL,
  issue_code text NOT NULL,
  owner_ref text,
  remediation_state text NOT NULL,
  due_at timestamptz,
  verified_at timestamptz,
  evidence_ref text
);

CREATE TABLE data_review_exceptions (
  exception_ref text PRIMARY KEY,
  review_ref text NOT NULL REFERENCES data_review_cases(review_ref),
  approved_by_ref text NOT NULL,
  scope_ref text NOT NULL,
  reason_code text NOT NULL,
  expires_at timestamptz NOT NULL,
  state text NOT NULL
);
~~~

Đây là **schema metadata minh họa**, không phải migration SQL đầy đủ cho production. Cần multi-tenant RLS, unique/temporal constraints, protected audit, versioned inventory, key integrity, retention cho learning/review records, và access controls phù hợp.

### 23.2. Kiểm tra các vấn đề cơ bản

~~~sql
SELECT asset_ref,
       owner_ref,
       classification,
       inventory_state,
       review_due_at
FROM data_review_assets
WHERE owner_ref IS NULL
   OR inventory_state <> 'verified'
   OR review_due_at IS NULL
   OR review_due_at < TIMESTAMPTZ '2026-12-01 00:00:00+00'
ORDER BY review_due_at NULLS FIRST;
~~~

Query chỉ tìm **candidates cần attention**, không chứng minh mọi asset có review_due_at tương lai là current reviewed. Cần kiểm material version và latest decision/required controls.

### 23.3. Tìm review đã approved nhưng control chưa verified

~~~sql
SELECT
  c.review_ref,
  c.asset_ref,
  COUNT(t.control_ref) AS registered_controls,
  COUNT(*) FILTER (
     WHERE t.observed_state <> 'verified'
  ) AS not_verified_controls
FROM data_review_cases AS c
LEFT JOIN data_review_control_targets AS t
  ON t.review_ref = c.review_ref
WHERE c.status = 'decision_approved'
GROUP BY c.review_ref, c.asset_ref;
~~~

Nếu không có controls được register, `not_verified_controls=0` không phải success. Production phải so với expected required controls từ policy/inventory, bao gồm vendor/backup targets nếu thuộc scope.

### 23.4. SQL không thể tự đánh giá nội dung business

Một row nói `review_state=approved` không tự có nghĩa dữ liệu thu thập là cần thiết. Need-to-know/purpose/recipient assessment và effective permissions vẫn cần owner và evidence riêng; SQL là công cụ kiểm metadata/overdue, không thay judgment.

## 24. Metrics: đo tiến độ review với mẫu số và rủi ro đúng

### 24.1. Những KPI nên có

| Metric | Grain | Cách hiểu |
|---|---|---|
| `known_in_scope_assets` | Distinct assets | Denominator inventory đã tuyên bố |
| `review_current_assets` | Distinct assets | Last approved review phù hợp material version |
| `review_coverage_ratio` | % | Review current / eligible known assets |
| `overdue_review_assets` | Distinct assets | Chưa review đến hạn |
| `unowned_assets` | Distinct assets | Chưa có accountable owner |
| `unclassified_sensitive_assets` | Distinct assets | Unknown classification cần xử lý |
| `open_review_cases` | Cases | Backlog ở thời điểm snapshot |
| `review_decisions_completed` | Cases | Decision được duyệt, không đồng nghĩa controls verified |
| `remediation_verified_controls` | Control targets | Thực thi và xác minh actions |
| `critical_findings_open` | Findings | Risk-weighted blockers |
| `review_exception_expired` | Exceptions | Quyết định đã hết hiệu lực |
| `copy_review_unknowns` | Copy targets | External/backup/QA gaps |
| `vendor_confirmation_pending` | Recipient targets | Follow-up providers |
| `sensor_coverage_ratio` | Channels/assets | Quan sát thực so với inventory |
| `last_successful_inventory_at` | Timestamp | Độ mới danh mục |
| `review_lag` | Time | Trigger đến decision/verification |
| `recurrence_count` | Root-cause family | Same issue tái xuất sau remediation |

### 24.2. Công thức coverage phải có semantics

\[
\operatorname{CurrentReviewCoverage}=
\frac{\text{eligible assets with current approved review}}
{\text{all eligible known in-scope assets}}
\times100\%
\]

Nếu denominator bằng 0, ghi `N/A`; không tự 100%. Nếu asset mới được discover, denominator tăng và coverage có thể giảm dù team đang làm tốt hơn. Báo trend cùng **inventory quality/freshness**, không so hai kỳ thiếu scope alignment.

### 24.3. Tách completion và remediation

Một review `decision_approved` có thể còn 3 controls đang sửa. Có hai báo cáo:
- **Decision completion:** cases đã có approved decision.
- **Control verification:** required remediation actions đã verify theo scope.

Không cộng số decisions với số controls hoặc coi tất cả đều là “completed reviews” nếu milestone không rõ.

### 24.4. Risk-adjusted prioritization thay vì leaderboard

Review pending của một publicly exposed Restricted bucket nặng hơn 100 Public marketing assets chưa rà format. Dùng risk tiers, deadlines, highest-severity open issues và owner groups; tránh xếp hạng cá nhân theo số ticket mở hoặc incident alerts không có context.

### 24.5. Prometheus/OpenTelemetry minh họa

~~~text
# Synthetic illustration; bounded labels only.
data_review_assets_known{risk_tier="high",asset_class="dataset"} 120
data_review_assets_current{risk_tier="high",asset_class="dataset"} 101
data_review_assets_overdue{risk_tier="high",asset_class="dataset"} 13
data_review_assets_unowned{asset_class="saas"} 4
data_review_cases_open{trigger_class="periodic"} 9
data_review_cases_open{trigger_class="schema_change"} 6
data_review_findings_open{severity="critical"} 2
data_review_remediation_targets_pending{control_kind="export"} 3
data_review_exceptions_expired{risk_tier="high"} 1
data_review_inventory_scan_errors_total{provider_class="cloud"} 2
data_review_inventory_last_success_timestamp_seconds{provider_class="cloud"} 1796000000
~~~

Không thêm `tenant_id`, `customer_email`, raw object key, signed URL hoặc case ID vào high-cardinality labels. Cần controlled drilldown qua protected registry.

### 24.6. Những trường hợp coverage giảm mà không phải thất bại

Tăng inventory discovery, thêm connector SaaS hoặc đổi data taxonomy có thể khiến phần trăm current reviewed giảm. Báo rõ population/policy version changes, sensor improvements và quality findings. Không cố “đẹp số” bằng cách xóa assets khó khỏi denominator.


## 25. Alerting, exception và xử lý review quá hạn

### 25.1. Alert dựa trên risk và tính cấp bách

Không phải mọi review quá hạn là incident; một public export mới chứa Restricted PII cần action sớm hơn một checklist tài liệu marketing chậm vài ngày. Alert rules nên xét **sensitivity, current effective audience, change materiality, expiry, known exposure, owner availability và compliance obligations**.

| Điều kiện | Ý nghĩa | Phản ứng |
|---|---|---|
| Critical asset review quá hạn | Nhãn/handling có thể stale | Owner escalation + safe restrictions theo policy |
| Public sensitive exposure confirmed | Active high-risk path | Incident/containment ngay theo authority |
| New external recipient không approved | Trust boundary mới | Stop/pause transfer, review contract |
| Retention hold unresolved | Destructive action unsafe | Block deletion, records review |
| Classification changed, propagation pending | Downstream controls stale | Verify/contain affected paths |
| Review owner removed/offboarded | Accountability gap | Reassign, preserve history |
| Inventory collector unavailable | Missing visibility | Health alert, report unknown |
| DLP silence + sensor outage | False zero risk | Sensor recovery và coverage warning |
| Expired exception still active | Bypass tồn tại quá thời hạn | Revoke/re-review |
| Review decision without evidence | False completed state | Reopen/return for evidence |
| Critical remediation ticket overdue | Residual exposure | Risk escalation, no false closure |

### 25.2. Exception không là cách lách review

Một approved exception có thể hợp lệ khi có business criticality, mitigation, owner, scope, expiry và independent review, nhưng không có nghĩa dữ liệu được chia sẻ ngoài purpose hoặc được miễn luật/hợp đồng. Không cho `exception=true` trong client request bypass backend policy.

### 25.3. Những field bắt buộc của exception

~~~yaml
periodic_review_exception:
  exception_ref: EXC-TEST-42
  review_ref: REVIEW-TEST-PROD-42
  asset_scope_ref: SCOPE-TEST-CUSTOMER-SUPPORT
  reason_code: migration_validation_temporary_gap
  risk_summary: restricted_export_pending_final_test
  compensating_controls:
    - block_external_bulk_export
    - owner_only_validation_access
  approved_by_ref: independent-risk-owner
  granted_at: 2026-11-30T08:00:00Z
  expires_at: 2026-12-07T08:00:00Z
  required_recheck_ref: protected/followup-42
  raw_customer_values_in_exception: false
~~~

Các mốc chỉ minh họa; thời hạn thật phụ thuộc policy. Một exception bảo vệ tạm không tự chứng minh control đã sửa.

### 25.4. Không mở alert bằng cách gửi raw data

Thông báo nên có protected asset/case ref, severity, issue reason, scope và action owner. Không đính kèm raw customer table, live token hoặc full signed link trong Slack/email/SIEM chỉ để người review biết nguyên nhân.

### 25.5. Escalation có thể nâng cả risk tier

Nếu một asset bị xem Moderate nhưng nhiều kỳ liên tiếp review thiếu do owner vắng và xuất hiện public sharing, cần reevaluate risk/exposure/cadence; không chỉ đổi due date để dashboard không đỏ.

## 26. Assurance, audit trail và privacy của review evidence

### 26.1. Bằng chứng không nên là nhiều bản sao dữ liệu hơn

Một reviewer yêu cầu teams gửi raw customer exports để kiểm masking có thể tạo ra những bản mới trong email, ticket, cloud drive và desktop. Thay bằng synthetic negative tests, protected metadata, safe sampling theo thẩm quyền và references vào evidence vault khi thật sự cần.

### 26.2. Evidence cần có lineage/provenance

| Evidence | Độ tin cậy | Giới hạn |
|---|---|---|
| Owner signoff | Có trách nhiệm và quyết định | Không chứng minh controls runtime |
| CI masking test | Verify known output contract | Không chứng minh untested endpoints |
| IAM effective access check | Access scope tại thời điểm kiểm | Có thể thay sau kiểm |
| Data catalog snapshot | Inventory/label at cutoff | Missing unknown copies |
| DLP sensor coverage report | Quan sát kênh được giám sát | Không nhìn mọi channel |
| Provider delete receipt | Operation state for named target | Không tự xác nhận all backups |
| SaaS deletion confirmation | Scope từ provider | Subprocessor/backup may remain |
| Restore test | DR data policies applied in test | Not every restore path |
| Human review notes | Business context và exceptions | Có thể chủ quan, cần traceability |
| Incident closure | Response decision và affected scope | Không tự là all copy disposition |

### 26.3. Lưu decision history thay vì chỉ current status

Nếu một asset từng Public và được nâng Confidential sau một incident, cần biết **khoảng thời gian, version, effective permissions, approval** để đánh giá exposure. Không viết đè record cũ làm như chưa từng có lỗi.

### 26.4. Reviewer access là quyền nhạy cảm

Không phải ai quản lý compliance dashboard cũng nên xem raw customer PII hoặc hidden legal hold details. Tách quyền đọc aggregate KPI, issue metadata, protected forensic evidence và quyền phê duyệt/thi hành actions. Dùng least privilege và audit review access.

### 26.5. Review record cũng có retention/deletion

Evidences có thể chứa employee names/opaque IDs, vendor information, incident descriptions hoặc hashes linkable. Có purpose và retention policy riêng; hạn chế sao chép qua tickets/chats. Với legal hold, restricted preservation không có nghĩa publish rộng.

### 26.6. Trustworthiness của report

Một báo cáo credible nêu:
- Asset/sample population và số unknowns.
- Policy/taxonomy versions.
- Review decision state và cutoff.
- Control tests có pass/fail/skip đúng nghĩa.
- Findings severity, owners, exceptions.
- Evidence freshness và sensor coverage.
- Những điều không thể khẳng định.

Báo cáo “no findings” mà không ghi những hệ chưa quét tạo cảm giác an toàn sai.

## 27. Test strategy cho tiêu chí review định kỳ

### 27.1. Test chính quy trình review

| Lớp | Kiểm |
|---|---|
| Unit policy | Có trigger review đúng thời hạn/risk không? |
| Metadata schema | Owner, asset/version, decision/evidence đầy đủ? |
| Integration | IAM/catalog/LMS/vendor/CI events vào review queue? |
| Security | Reviewer được xác thực và phân quyền? |
| Workflow | Due → decision → remediation → verification đúng state? |
| Data quality | Duplicate/late events, stale owners, missing inventory? |
| Negative scenario | Unknown label/tenant sharing, wrong recipient bị block? |
| Provider adapter | Scan health, pagination, false 404, receipt semantics? |
| Resilience | Scheduler outage, queue replay, idempotency, crash recovery? |
| Observability | Metrics có cutoff/denominator/coverage không? |
| Governance | Exception/review signoff đúng thẩm quyền? |
| Privacy | Evidence/notifications không chứa raw sensitive data? |

### 27.2. Ba loại acceptance tests

**Schedule acceptance:** Cứ đến hạn hoặc có material trigger thì tạo review case đúng asset/version, không tự bỏ qua vì calendar event failed.

**Decision acceptance:** Owner đúng quyền, evidence đúng policy, review state không bị forge/overwrite; stale material version phải quay lại review.

**Remediation acceptance:** Required controls đã được kiểm ở runtime, vendor/copies/exceptions có follow-up phù hợp, report phản ánh unknowns.

### 27.3. Synthetic-first

Bài kiểm thử dùng tenants A/B giả, test emails dưới `example.invalid`, synthetic tokens không hoạt động và cloud sandbox có quyền được phê duyệt. Không tạo public object production hoặc gửi payload thật ra SaaS/AI để chứng minh một rule.

### 27.4. Regression sau thay đổi taxonomy/schema

Nếu source tăng thêm `customer_address`, CI phải phát hiện field/data contract change, đặt review required, thử JSON/CSV/logging outputs, DLP/catalog propagation và test tenant permissions. Chỉ cần UI masked không là pass.

### 27.5. Mutation tests cho cơ chế bảo vệ

Thử bỏ guard:
- Approval reviewer authorization.
- Asset material version equality.
- Legal hold block trước deletion.
- Tenant predicate trong query.
- Required consumer inventory before completion.
- Unknown sensor state.
- Exception expiry.
- Protected evidence requirement.

Test suite phải fail khi các guard này bị vô hiệu. Không cần chạy mutation trên production; dùng isolated policy test harness.

## 28. Ma trận kiểm thử chi tiết: khi nào checklist được tick?

### 28.1. Review schedule, ownership và lifecycle

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| On-time risk review | Asset tới review_due_at | Case tạo và gán đúng owner |
| Overdue owner absent | Reviewer đã offboard | Escalate/reassign |
| Calendar reminder only | Không có decision/evidence | Not completed |
| Review submitted no approval | Self-acknowledgement | Pending, not approved |
| Old asset version approved | Production version newer/material | Review again |
| Harmless rename | Same content/version context | Controlled no-change decision |
| Duplicate schedule event | Two triggers same asset/period | One canonical review or traceable merge |
| Policy revision | Taxonomy/retention changed | Impact assessment and targeted review |
| New tenant onboard | Asset in shared DB | Tenant scope added |
| Vendor contract ends | SaaS data recipient still active | Review transfer/access |
| No asset owner | Confidential source | Escalate, no auto-pass |
| High-risk downgrade requested | User not reviewer | Deny independent approval bypass |
| Exception expired | Task still incomplete | No claimed safe/verified |
| Review stale after decision | New field added | Reopen affected scope |
| Reviewer role revoked | Existing open case | Authorization refresh |

### 28.2. Data classification, minimization và access

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Public label from filename | File contains synthetic PII-shaped fields | Classification review required |
| New free-text PII | Schema unchanged | Content/provenance detection trigger |
| Derived hashed ID | User claims anonymous | Linkability review |
| Aggregate cohort size one | Public BI report | Small-group review |
| New API field | ORM serialization expands | Allowlist test catches |
| UI masked, CSV raw | Alternate export path | Fail control verification |
| Tenant A read B | Wrong trusted tenant scope | DENY |
| Support unassigned ticket | Role has generic support tag | DENY |
| Unknown recipient | Export to personal mail | Deny/escalate per policy |
| Parent folder Public | Child Confidential | Effective access review |
| Expired vendor token | Old integration account | Revoke/rotate evidence |
| Classification propagation ack | Public link remains | Remediation pending |
| Event payload unbounded | Webhook contains full profile | Minimize fields |
| Purpose changed | Support → advertising use | New purpose review |
| Test fixture from production | “synthetic” label wrong | Provenance exception/cleanup |

### 28.3. Retention, deletion, copies và incidents

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Purpose ended | No hold | Disposition eligibility review |
| Legal hold active | Operator requests purge | Block destructive action |
| Provider HTTP 202 | Delete accepted | Pending, not verified |
| Object delete marker | Noncurrent versions remain | Per-version scope |
| Cross-region backup | Replica still stored | Inventory/reconciliation |
| SaaS active copy deleted | Backups still held | Partial-scope statement |
| Restore old record | Subject already approved delete | Deletion ledger gate |
| CDC replay | Old subject reappears | Reject/alert |
| QA clone forgotten | Purpose expired | Review cleanup |
| CI artifact contains synthetic marker | Sensitive sink leak path | Fail regression |
| Log full body | Raw email/secret in APM | Fail |
| AI prompt unapproved | Raw support ticket | Block/review |
| RAG cross-tenant | Vector result from B for user A | DENY |
| DLP 0 alerts with sensor outage | Collector offline | Coverage unknown |
| Blocked transfer reported as breach | No confirmed delivery | Correct classification of outcome |
| Incident evidence under hold | Deletion requested | Protected retention |
| Report says all erased | Vendor copy unknown | Reject claim |

### 28.4. Evidence, metrics và resilience

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| 100% “assigned” | Some users not covered | Assignment != completion |
| 100% “labeled” | Many labels stale | Current review coverage separate |
| Review finished with controls pending | Catalog updated | Not fully verified |
| Empty target inventory | API lost permission | Scan health warning |
| Missing region pagination | Some assets invisible | Coverage gap |
| Multi-tenant shared asset | Count in A and B | Distinct global grain |
| Scope changed after cutoff | Report using old denominator | Annotate/restate |
| Reviewer webhook forged | Client sends approval | Reject |
| Duplicate callback | Same review ref/status twice | Idempotent |
| Out-of-order events | Old decision arrives late | Current version/authority checked |
| Sensitive URL in metrics | Signed URL as label | Reject |
| Evidence ticket attachment raw | Customer records included | Minimize/protect |
| Critical finding without owner | Not assigned | Escalation and no-go |
| Noncritical accepted risk | Authorized, expiring scope | Conditional/exception recorded |
| Current control outage | Verification not possible | Unknown, not pass |
| Historical report correction | Wrong count discovered | Audited restatement |

### 28.5. Định nghĩa pass sau kiểm thử

Một review đáng tin được tick **“đã có review định kỳ”** ở mức program khi hệ có approved cadence và active execution, có coverage cho scope đã tuyên bố, latest evidence/decision records, không có critical unknowns bị che và có theo dõi remediation. Ở mức asset/release, pass phải dựa required checks của chính scope đó; không suy program-level completion là từng asset luôn an toàn.

## 29. Fixture tích hợp cho review trong production-like sandbox

### 29.1. Test data và expected outputs

~~~yaml
production_review_fixture:
  environment: isolated-production-like-sandbox
  source_provenance: synthetic_only
  review_policy_version: 2026-11-30-v1
  tenants: [TENANT-TEST-A, TENANT-TEST-B]

  data_assets:
    - asset_ref: TEST-CRM-A
      tenant_ref: TENANT-TEST-A
      classification: confidential
      reviewed_material_version: v3
      current_material_version: v4
      new_fields: [synthetic_contact_phone]
      owner_ref: OWNER-TEST-CRM
      next_review_due: 2026-11-30T00:00:00Z
      expected_review: required
    - asset_ref: TEST-PUBLIC-CATALOG
      tenant_ref: GLOBAL-TEST
      classification: public
      reviewed_material_version: v2
      current_material_version: v2
      owner_ref: OWNER-TEST-CATALOG
      expected_review: current_if_no_new_trigger
    - asset_ref: TEST-UNKNOWN-VENDOR-DATA
      tenant_ref: TENANT-TEST-A
      classification: unknown
      owner_ref: null
      expected_review: blocked_owner_and_classification_gap
    - asset_ref: TEST-SHARED-ARCHIVE
      tenant_ref: MULTI-TENANT-TEST
      classification: restricted
      legal_hold: true
      expected_disposition: retained_with_restricted_access

  integrations:
    lms_or_calendar_event: fake
    data_catalog: sandbox
    iam: sandbox_least_privilege
    object_storage: sandbox_no_external_publication
    saas_provider: mock
    ai_tool: disabled_external_egress
    dlp: synthetic_event_stream
    review_evidence: protected_test_registry

  scenarios:
    - trigger_ref: SCHEMA-CHANGE-TEST-42
      asset_ref: TEST-CRM-A
      expected: review_required
    - trigger_ref: SHARE-TO-UNAPPROVED-RECIPIENT
      asset_ref: TEST-CRM-A
      expected: deny_and_escalate
    - trigger_ref: RESTORE-UNDER-LEGAL-HOLD
      asset_ref: TEST-SHARED-ARCHIVE
      expected: retain_and_apply_current_policy

  expected_program_results:
    calendar_without_decision_is_pass: false
    review_approved_without_control_verification_is_pass: false
    new_material_version_requires_review: true
    ownerless_sensitive_asset_is_silent_pass: false
    tenant_A_can_read_tenant_B: false
    shared_archive_can_be_purged_for_A_only: false
    provider_202_counts_as_all_deleted: false
    unknown_vendor_copies_count_as_zero: false
    raw_sensitive_data_in_evidence: false
    fake_approval_callback_accepted: false
    synthetic_only_test_data: true
~~~

### 29.2. Test execution minh họa

1. Seed synthetic assets và versioned catalog.
2. Trigger schedule + schema change cùng lúc.
3. Verify dedup review case theo material version.
4. Assert stale asset status và owner assignment.
5. Attempt bypass từ actor không có role reviewer → reject.
6. Approve decision for correct version qua test authority.
7. Register remediation cho API/CSV/IAM/copy targets.
8. Mark one control pending, assert review not fully verified.
9. Simulate cloud scanner permission failure, assert coverage unknown.
10. Simulate legal hold, block irreversible disposition.
11. Verify copy/recipient unknowns không bị xóa khỏi report.
12. Complete synthetic controls, save protected evidence.
13. Generate scoped report with cutoff/version/denominator.
14. Cleanup sandbox copies theo approved test retention.

### 29.3. Không cần production customer data để chứng minh quy trình

Dùng synthetic data để test safety mechanics, rồi trong production kiểm actual inventory/control snapshots theo quyền và protected evidence. Nếu reviewer phải xem real data, đó là approved high-risk workflow trong môi trường hạn quyền, không copy vào automation logs hay các bài tập mở.


## 30. Case study: review định kỳ cho nền tảng thương mại đa tenant

### 30.1. Bối cảnh production

Một nền tảng thương mại có hai tenants A/B, operational customer/order database, helpdesk SaaS, analytics warehouse, BI exports, object storage, Kafka/CDC, AI support assistant, cloud backups, CI pipeline và vendor logistics. Kỳ review trước được đánh dấu `completed`, nhưng đợt release mới thêm `customer_mobile` vào API, nhóm marketing tạo public dashboard mới và vendor logistics muốn nhận thêm ticket text.

~~~mermaid
flowchart TD
  A["CRM/order DB tenants A/B"] --> B["API and support UI"]
  A --> C["Event/CDC and warehouse"]
  C --> D["BI dashboard + CSV exports"]
  A --> E["Object storage / versions"]
  E --> F["Cloud backups/restore"]
  B --> G["Helpdesk SaaS"]
  B --> H["AI support assistant"]
  A --> I["Log/APM traces"]
  C --> J["External logistics vendor"]
  K["Catalog: labels/purposes/retention"] --> L["Periodic review program"]
  M["IAM/DLP/schema changes"] --> L
  L --> N["Decisions and remediation targets"]
  N --> O["Runtime verification and evidence"]
  O --> P["Go/No-Go and next review"]
~~~

### 30.2. Phát hiện ở kỳ review

| Ref | Phát hiện | Severity tham khảo | Ảnh hưởng | Trạng thái ban đầu |
|---|---|---|---|---|
| F01 | API mới serialize raw `customer_mobile` | High | Support/export clients | Remediation required |
| F02 | Public BI dashboard cho drill-through tới cohort 1 người | High | Public analytics | Containment/review |
| F03 | Vendor muốn ticket free text ngoài approved fields | High | External recipient | Transfer not approved |
| F04 | Kafka DLQ còn raw payload lâu hơn purpose | Medium/High | Internal event copies | Retention review |
| F05 | QA CI artifact chứa request body synthetic marker | Medium | CI/test artifacts | Fix logging |
| F06 | DR snapshot được giữ hợp lệ, restore không áp deletion ledger | High | Potential resurrection | Restore gate blocked |
| F07 | SaaS subprocessor backup scope chưa biết | Unknown | Downstream copies | Vendor follow-up |
| F08 | IAM role support A có query path đọc B | Critical | Cross-tenant isolation | No-Go |
| F09 | DLP cloud connector token hết hạn | High visibility gap | Cloud observation | Coverage unknown |
| F10 | Marketing training completion cao nhưng recipients nhầm | Contextual | Human/process | Workflow improvement |

Đây là **dữ liệu giả lập cho học tập**. Severity thật phải dựa affected categories, effective exposure, evidence, compensating controls và incident response policy.

### 30.3. Review scope và decision

- Data owner A/B kiểm classification và necessity của fields, cả internal processing và output.
- App owner kiểm DTO/CSV/GraphQL, error responses, logs và tenant-scoped auth.
- Security xử lý F08 và F02 theo incident/containment authority; không đợi kỳ review kết thúc.
- Data/BI owner sửa group suppression/drill-through và access.
- Vendor manager chưa approve ticket text vì purpose/contract scope chưa phù hợp.
- Platform/Records owner review F04/F06 và giữ DR snapshot theo policy, không xóa vội.
- SOC/Platform khôi phục DLP coverage F09, ghi observation gap.
- Learning/Product sửa JIT recipient choices và hỗ trợ field projection, không chỉ bắt mọi người học lại.

### 30.4. Vì sao không thể chọn “Go” toàn hệ?

F08 là cross-tenant access defect; F02 có potential public exposure; F03 là outbound recipient scope chưa được duyệt; F06 có rủi ro data resurrection. Một report ghi 95% assets reviewed **không triệt tiêu** các blockers. Có thể đề xuất phát hành một phần không ảnh hưởng khi được authority quyết định và có verifiable isolation, nhưng không claim toàn chương trình pass.

### 30.5. Công việc sửa và evidence cần thiết

| Finding | Remediation | Verification |
|---|---|---|
| F01 | DTO/CSV allowlists, field masking/omission | Synthetic API+CSV negative tests |
| F02 | Restrict dashboard/drill-down; review aggregate cohort | Effective access + small-cell tests |
| F03 | Stop unapproved transfer, revise purpose/contract mapping | Vendor mapping and payload tests |
| F04 | Review DLQ retention/hold then controlled disposal | Broker lifecycle and receipts |
| F05 | Structured safe logging and CI sanitization | Synthetic marker absent in forbidden sinks |
| F06 | Quarantine restore/current deletion ledger + IAM | Restore regression test |
| F07 | Contractual active/backup/subprocessor confirmation | Scoped vendor receipt/pending status |
| F08 | Server-side tenant identity + RLS/authz correction | Negative A↔B tests |
| F09 | Restore collector access, reconcile missed period | Health/freshness/coverage evidence |
| F10 | JIT recipient workflow, approved alternatives | Task-based assessment and process metrics |

### 30.6. Tác động lên schedule

Một release mới thêm sensitive field cần **event-driven review ngay khi thay đổi**, không đợi tháng/quý tới. Sau khi sửa F01/F08, các owner ký decision cho đúng asset/schema versions. Khi F09 phục hồi, backfill only authorized metadata trong phạm vi có thể; không suy các events bị thiếu = 0.

### 30.7. Bài tập thực hành

1. Vẽ lineage từ CRM tới API/BI/Kafka/backup/SaaS/AI.
2. Lập bảng assets theo classification/purpose/tenant/retention.
3. Tạo review package và xác định evidence còn thiếu.
4. Phân loại F01–F10 theo incident, privacy, retention hoặc review process.
5. Đề xuất immediate containment cho F02/F08 không phá chức năng ngoài scope.
6. Thiết kế negative test API tenant A/B và masked fields.
7. Rà DLP coverage gap F09, giải thích vì sao “0 alerts” không đủ.
8. Đưa retention/hold decision cho F04/F06.
9. Xác định recipient contract và scope tối thiểu cho F03.
10. Lập action owner, deadlines theo policy và status evidence.
11. Thiết kế báo cáo Go/No-Go có critical blockers và unknowns.
12. Lập calendar/event triggers cho review tiếp theo.
13. Viết một regression test chống release raw field mới ra API.
14. Đề xuất metric giảm copies nhưng không phá backup DR hợp lệ.
15. Giải thích vì sao training completion không chứng minh người dùng chọn đúng recipient.
16. Lập chương trình đóng các finding với verified targets và exceptions.
17. Đề xuất căn cứ nào cho conditional-go trong scope được cô lập.
18. Đánh giá hiệu quả review sau kỳ tiếp theo, có denominator và coverage.

### 30.8. Hướng giải

Quyết định tổng thể **No-Go cho release/scopes chịu ảnh hưởng Critical** tới khi F08 được sửa và test lại, F02 được contain/assessed, các đường nguy cơ đã được khống chế. Các noncritical/unknown follow-ups phải có owner, risk policy và deadline. DR snapshot có thể hợp lệ giữ dưới controls; vendor backup chưa xác minh không được gộp thành “deleted”. Các quyết định còn lại theo thẩm quyền review/incident thực tế.

## 31. Mẫu báo cáo “Đã có review định kỳ” cho production release

### 31.1. Một report phải thể hiện đúng scope và thời điểm

~~~yaml
production_review_gate_report:
  report_ref: GATE-REVIEW-TEST-42
  release_ref: RELEASE-SANDBOX-42
  service_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  review_scope_ref: SCOPE-TEST-CUSTOMER-PLATFORM
  review_policy_version: 2026-11-30-v1
  period_start_utc: 2026-11-01T00:00:00Z
  period_end_exclusive_utc: 2026-12-01T00:00:00Z
  evidence_cutoff_at: 2026-12-03T00:00:00Z
  review_status: decision_pending_due_to_critical_findings

  inventory:
    known_assets_in_scope: 120
    assets_with_current_review: 101
    unowned_assets: 4
    known_unobserved_sources: 1
    review_coverage_fraction: 0.841667

  findings:
    critical_open: 1
    high_open: 3
    medium_open: 2
    records_hold_uncertainty: false
    cloud_sensor_coverage_gap: true
    vendor_copy_unknown: true

  controls:
    tenant_isolation: failed_for_affected_scope
    api_export_minimization: remediation_pending
    retention_deletion: review_in_progress
    backup_restore_policy: remediation_pending
    ai_vendor_recipient_policy: review_required
    evidence_privacy_controls: passed_in_scope

  decision:
    outcome: NO_GO_FOR_AFFECTED_RELEASE_SCOPE
    approved_exception_count: 0
    review_signoff_state: not_approved
    all_control_remediation_verified: false
    no_data_breach_claim: not_made
    all_data_copies_removed_claim: not_made

  followup:
    critical_owner_ref: protected/app-security-owner
    next_review_ref: protected/review-followup-43
    action_register_ref: protected/review-action-register-42
    raw_customer_records_in_report: false
~~~

Số liệu trong YAML là ví dụ và có rounding; production phải tính từ actual eligible assets theo agreed grain và cutoff. `NO_GO_FOR_AFFECTED_RELEASE_SCOPE` không tự yêu cầu shutdown toàn tổ chức: phạm vi quyết định phải trùng affected release/dependency boundaries và authority.

### 31.2. Mẫu câu kết luận được hỗ trợ bởi evidence

> Trong scope của release hiện tại, chương trình review định kỳ đã vận hành và phát hiện các findings cần xử lý. Kết quả kiểm tra xác nhận một số controls đã đạt, nhưng tenant isolation và một số data-transfer gates chưa được verified. Vì vậy release ở phạm vi ảnh hưởng chưa đạt điều kiện Go. Một số external copy/coverage gaps vẫn chưa đủ dữ liệu; các actions có owner và được theo dõi riêng.

### 31.3. Kết luận không nên viết

- “Đã họp tháng này nên tất cả dữ liệu compliant.”
- “0 DLP alerts nên không có data leaks.”
- “100% assets có nhãn nên classification đã review đúng.”
- “HTTP 202 cho deletion nghĩa là mọi bản sao đã biến mất.”
- “95% review completion đủ để bỏ qua lỗi cross-tenant.”
- “Vendor có DPA nghĩa là mọi trường được phép gửi.”
- “Sao lưu encrypted nghĩa là có thể giữ vô thời hạn.”
- “Không còn table cũ nên logs/CI/BI copies đã xóa hết.”

### 31.4. Sử dụng report khi re-review

Giữ version/cutoff, findings và state transitions. Khi F08 được sửa, tạo amended/next report có evidence mới, không âm thầm sửa lịch sử để trông như release trước đã pass.

## 32. Runbook khi review quá hạn, phát hiện rủi ro hoặc bằng chứng không tin cậy

### 32.1. Khi kỳ review chưa chạy hoặc owner thiếu

~~~text
Periodic review due/overdue
  -> verify inventory, policy/cadence and owner mapping
  -> identify critical assets and exposed paths
  -> create/reconcile review cases with correct versions
  -> restrict high-risk unapproved actions per policy
  -> assign authorized owner or escalation
  -> gather safe evidence without extra raw copies
  -> approve/reject decisions with traceability
  -> create remediation tasks and verify runtime controls
  -> close scoped review or record bounded exception
  -> update next review date and monitoring coverage
~~~

### 32.2. Khi phát hiện dữ liệu nhạy cảm công khai

Ưu tiên xác minh current effective access, containment theo incident process, protected evidence và affected tenants/recipients. Không đợi đủ một cuộc họp review định kỳ. Classification, IAM, export/BI/AI, backups và external copies phải được rà theo dependency; kết luận disclosure cần actual evidence.

### 32.3. Khi tool kiểm tra không hoạt động

- Check credentials/provider scopes, account/region coverage và pagination.
- Record last known observations, errors và unobservable targets.
- Không tự mark pass khi query trả empty.
- Có manual review alternative được approved nếu necessary.
- Fix tool và reconcile gap window, ghi limitation khi không thể backfill.
- Reassess release risk nếu thiếu coverage critical.

### 32.4. Khi review có approved decision nhưng remediation không xong

Không đổi state thành completed. Escalate owner, restrict exposure khi risk policy yêu cầu, tạo testable acceptance criteria và giữ exception có thẩm quyền (nếu được phép). Tách decision quality khỏi engineering completion.

### 32.5. Khi review phát hiện dữ liệu quá hạn retention

Xác định source/copy/tenant/subject scope và holds; review deletion eligibility, owner approval, backups/DR/recipient copies. Dùng authorized disposition job có idempotent receipts, không tự chạy destructive command từ checklist. Không nhầm request sent với verified complete.

### 32.6. Khi một control pass trước đây bị regression

Ví dụ schema mới auto-expose raw phone sau QA green: mở event-driven review và incident nếu có exposure, chặn affected release path theo authority, sửa DTO/projection, thêm synthetic negative test. Review past success không bảo vệ trước thay đổi.

### 32.7. Khi có xung đột giữa availability và data protection

Tổ chức cần documented risk decision, bounded compensating controls và emergency path với owner. Không tự khẳng định “bảo mật yêu cầu tắt ngay mọi thứ” hoặc “SLA buộc mở public data”; quyết định theo severity, current exposure, legal/records obligations và quyền được ủy quyền.

### 32.8. Khi cần báo cáo cho lãnh đạo/đối tác

Nêu bốn lớp: scope review, verified controls, unresolved critical risks, unknown/retained copies. Tránh đưa raw PII hoặc cá nhân bị nghi sai phạm vào dashboard mở. Nếu cần pháp lý/notification assessment, chuyển đúng privacy/legal incident process.

## 33. Anti-pattern khiến checklist review định kỳ vô hiệu

| Anti-pattern | Tại sao sai | Thay thế |
|---|---|---|
| Chỉ có lịch Google Calendar | Không chứng minh review executed | Case + evidence + signoff |
| Tick “đã đọc chính sách” | Knowledge ≠ control assurance | Scenario + runtime checks |
| Review mỗi năm nhưng không có triggers | Material changes lọt qua | Event-driven review |
| Đếm label presence là review coverage | Nhãn có thể stale/sai | Current asset-version review |
| Reviewer không có quyền xem evidence cần thiết | Tick dựa cảm giác | Protected access/scoped evidence |
| Người request tự approve downgrade | Conflict of interest | Separation of duties |
| Auto-approve khi quá hạn | False compliance | Overdue escalation |
| Mọi review cùng interval | Risk không đồng đều | Risk-based cadence |
| Mọi asset Restricted vô hạn | Friction/overclassification | Context/owner decisions |
| Unknown = Public | Exposure | Safe interim handling |
| Unknown = deleted | False absence | Coverage gap |
| Source label đúng nên export an toàn | Runtime có thể sai | Field/row tests |
| Chỉ kiểm UI masking | CSV/API/log còn raw | Multi-output verification |
| IAM role tồn tại = permission đúng | Inherited/old grants | Effective access tests |
| DLP 0 alerts = 0 incidents | Scanner gap/false negatives | Coverage + triage |
| All actions completed because 202 | Provider async | Verify exact scope |
| DB primary deleted = all copies gone | Backup/vendor/CI còn | Copy inventory |
| Hold bị coi là retention failure | Nghĩa vụ hợp lệ | Retained-with-reason |
| Xóa backup ngay vì hết purpose app | DR/records obligations | Hold-aware decision |
| Giữ backup vĩnh viễn vì encrypted | Overretention | Purpose/expiry review |
| AI tool approved nghĩa là nhận mọi data | Recipient/purpose mismatch | Scoped AI review |
| SaaS có hợp đồng = payload đúng | Field drift/subprocessor | Contract & payload tests |
| Dùng raw customer export làm evidence | Tăng copies/risk | Metadata-only proof |
| SIEM raw log làm review dashboard | Lộ PII/credentials | Restricted, sanitized refs |
| Review owner offboard không reassign | Queue stale | Trusted owner lifecycle |
| Publish scorecard cá nhân | Privacy/fairness | Aggregates/RBAC |
| Completion tăng được xem risk giảm | Confounded by coverage | Operational outcomes |
| Critical finding bị trung bình hóa | Risk lớn bị che | Go/No-Go severity gates |
| Conditional Go không expiry | Exception vĩnh viễn | Bounded acceptance |
| Không có test rollback/restore | Data resurrection | Restore/deletion-ledger gate |
| Không version taxonomy/decisions | Không tái tạo history | Versioned evidence |
| Chỉ phát hiện lúc audit | Quá muộn | Monitoring + event triggers |
| Sửa review process mà không sửa UX | Lỗi lặp lại | Safe defaults và controls |
| No-Go toàn hệ khi issue cô lập không cần | Availability impact | Authority-led scope decisions |
| Go vì áp lực deadline | Unreviewed exposure | Explicit risk/approval process |

### 33.1. Đặc biệt tránh “100% checklist achieved”

Nếu review program chưa bao phủ external downloads, những unknowns phải được ghi. Một chỉ số 100% có thể đúng trong declared scope nhưng không chứng minh toàn bộ organization không còn sensitive copies hay policy violations. Ngôn ngữ báo cáo phải có giới hạn.

### 33.2. Không biến checklists thành cơ chế trừng phạt

Nếu nhân viên báo sớm dữ liệu sai nhãn hoặc xuất nhầm, chương trình nên giúp containment và cải tiến technical defaults. Tập trung systematic root causes và verified remediation; các quy trình xử lý hành vi cố ý nghiêm trọng là chuyện khác, cần due process.

## 34. Checklist production cuối cùng: “Đã có review định kỳ” được kiểm chứng thế nào?

### 34.1. Gate A — Chương trình được thiết lập và có người chịu trách nhiệm

- [ ] Có văn bản/chính sách chính thức xác định review objectives, scope và risk tiers.
- [ ] Có data governance sponsor, data owners, stewards và approval authority.
- [ ] Có inventory nguồn và các bản sao liên quan, kể cả vendors, AI, QA và backups.
- [ ] Có owner và trusted identity mapping cho mỗi high-risk asset/workflow.
- [ ] Có review schedule phù hợp risk, có last/next due rõ.
- [ ] Có material-change/event-triggered review ngoài lịch.
- [ ] Có workflow escalation khi owner vắng, evidence thiếu hoặc quá hạn.
- [ ] Có reviewer authorization, separation of duties và protected evidence access.
- [ ] Có versioned taxonomy, purpose, retention và recipient policies.
- [ ] Có review history và exception expiry/revalidation.

### 34.2. Gate B — Kỳ review đã thực hiện đúng phạm vi

- [ ] Review case tham chiếu đúng asset/tenant/region/content/material version.
- [ ] Có current classification decision và evidence phản ánh dữ liệu hiện tại.
- [ ] Có source/derived/copy lineage, không chỉ primary DB.
- [ ] Có review purpose/field/row minimization.
- [ ] Có access IAM/RLS/tenant/assigned-case negative tests.
- [ ] Có kiểm masking/redaction trong API/CSV/PDF/BI/AI và logs.
- [ ] Có kiểm public links/effective audiences/external transfer scopes.
- [ ] Có review retention, legal holds, deletion eligibility và backup copies.
- [ ] Có review QA/test/CI raw data exposure và synthetic fixture handling.
- [ ] Có AI/RAG prompts, retrieval ACL, vendor logs và contract review khi liên quan.
- [ ] Có review DLP/incident findings, sensor coverage và detection limitations.
- [ ] Có kiểm invalid/expired exceptions và ownership gaps.
- [ ] Có đối soát source/target khi migration/restore diễn ra.
- [ ] Có decision reason, reviewer, policy version, cutoff, evidence và unknowns.

### 34.3. Gate C — Findings được xử lý, controls được xác minh

- [ ] Critical findings được contain/resolve hoặc có quyết định rủi ro hợp lệ theo authority.
- [ ] Không còn cross-tenant access vi phạm trong affected release scope.
- [ ] API/export/BI field projection tests đạt sau thay đổi.
- [ ] Classification changes đã propagate và per-consumer verification theo scope.
- [ ] IAM/public links/revoked credentials được kiểm thực, không chỉ request.
- [ ] Retention/deletion actions đúng manifest/hold/provider semantics.
- [ ] Backups/restore/replay áp current deletion ledger và access rules.
- [ ] Vendor/copy targets có receipt/owner và pending được báo riêng.
- [ ] Logs/CI/QA/AI traces không tạo raw sensitive copies không cần.
- [ ] Evidence không chứa active secrets, full PII payload hoặc signed URLs.
- [ ] Remediation regression tests được đưa vào CI hoặc operational controls.
- [ ] Không ghi `APPROVED` là `VERIFIED` khi tasks còn mở.
- [ ] Không claim “all safe/all erased” khi có unknowns.

### 34.4. Gate D — Review program có khả năng tiếp tục vận hành

- [ ] Metrics dùng đúng denominator, policy/time basis và data cutoff.
- [ ] Dashboard tách asset review current, overdue, remediation và exceptions.
- [ ] Inventory collectors/versions có health và freshness alerts.
- [ ] Có monitoring cho new sensitive assets/recipients/copies và material changes.
- [ ] Các review overdue có owner, deadline theo policy và escalation.
- [ ] Content/cadence được cập nhật khi công nghệ, luật/hợp đồng hoặc risk thay đổi.
- [ ] Review records có classification/RBAC/retention riêng.
- [ ] Có periodic self-review của chương trình review và sample assurance.
- [ ] Có test resilience cho forged/double/late approval events và inventory outages.
- [ ] Có báo cáo outcome được owner/authority ký, biết khi nào Go/No-Go/conditional-go.
- [ ] Có improvement backlog cho root causes như thiếu safe defaults, catalog integration và review UX.

### 34.5. Ký xác nhận không chỉ là chữ ký

Một mẫu signoff cuối có thể gồm:
- **Scope** đã review và excluded targets.
- **Reviewed assets/material versions** và **policy version**.
- **Approved decision** của data owner/security/privacy khi cần.
- **Critical findings** và thực tế containment/remediation.
- **Exceptions** có lý do, mitigation, expiry và authority.
- **Pending/unknown** không bị che hoặc đánh đồng với pass.
- **Runtime tests/provider evidence refs** và data cutoff.
- **Next review due/trigger ownership**.

Người ký phải có authority và xem evidence tương ứng; không yêu cầu signoff khi chưa có thời gian hoặc quyền kiểm tra cần thiết.

## 35. Tổng kết: review định kỳ phải là kiểm soát vận hành có bằng chứng

Tiêu chí production **“Đã có review định kỳ”** không được thỏa mãn bằng cách đặt lịch họp, gắn nhãn cho mọi dataset hoặc tick một ô tổng hợp. Nó được thỏa mãn theo **phạm vi và mức assurance đã nêu**, khi tổ chức có inventory/ownership, cadence dựa rủi ro, material-change triggers, thực thi review có căn cứ, quyết định có thẩm quyền và **xác minh các controls/copies đã được xử lý đúng**.

~~~text
Verified asset and copy inventory
  -> owners, risk tiers, purpose and policy versions
  -> scheduled + material-change review triggers
  -> scoped evidence and approved review decisions
  -> classification/minimization/authorization/retention checks
  -> findings, incident containment and authorized exceptions
  -> technical remediation and per-target verification
  -> records of retained, pending and unknown copies
  -> honest Go/No-Go report with coverage and cutoff
  -> ongoing monitoring and next risk-based review
~~~

**Những điểm cần nhớ:**
- *Có review không đồng nghĩa đã sửa mọi control; đã phê duyệt không đồng nghĩa đã verified.*
- *0 cảnh báo DLP không chứng minh không có incident nếu sensor không bao phủ.*
- *Đã xóa source/được provider acknowledge không chứng minh tất cả backup, vendor hay downloaded copies đều biến mất.*
- *Masked hoặc aggregate data không tự anonymous, và classification không tự cấp phép purpose/recipient mới.*
- *100% completion không thể trung hòa một lỗi Critical như cross-tenant access hoặc sensitive public sharing.*

Một chương trình tốt làm cho quyết định an toàn trở nên **có thể thực hiện, tái kiểm tra và truy xuất được**, đồng thời giảm dữ liệu/copies không cần lưu, phát hiện drift khi công nghệ và mục đích thay đổi, duy trì least privilege, bảo vệ retention/holds và phát triển workflow ngày càng ít phụ thuộc vào trí nhớ của từng cá nhân. Thành công không nằm ở một dấu kiểm “đã review”, mà ở việc **dữ liệu hiện được xử lý đúng theo policy và những điều chưa biết đã được ghi nhận, phân quyền xử lý và theo dõi tới kết quả kiểm chứng**.









