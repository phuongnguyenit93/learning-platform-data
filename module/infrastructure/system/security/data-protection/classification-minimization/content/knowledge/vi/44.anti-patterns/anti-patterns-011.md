# Không review classification — Anti-pattern khiến nhãn dữ liệu mất hiệu lực trong toàn bộ vòng đời

## 1. Anti-pattern “Không review classification” là gì?

**Không review classification** là cách tổ chức **gắn một mức phân loại dữ liệu tại một thời điểm rồi mặc nhiên xem mức đó đúng mãi**, không kiểm tra lại khi nội dung, mục đích, nguồn, bên nhận, rủi ro, luật/hợp đồng, công nghệ hoặc quyền truy cập thay đổi. Một dạng khác là **không bao giờ có người chịu trách nhiệm phê duyệt nhãn**, chỉ dựa vào tên bảng, tên file, regex hoặc metadata ban đầu và để các hệ thống tự thực thi quyền dựa trên nhãn đó.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, classification là đầu vào cho **kiểm kê dữ liệu, đánh giá nhạy cảm, xác định purpose, masking, access minimization, sharing, retention, xóa dữ liệu, bảo vệ logs, backups, test datasets và vendor/AI egress**. Nếu nhãn sai hoặc lỗi thời, một chuỗi controls có thể đồng loạt đưa ra quyết định sai: dữ liệu thực tế Restricted lại được xuất như Internal, bản sao trong QA mất metadata về PII, hoặc data subject deletion request bỏ sót downstream copies.

Một nhãn `Public` từng đúng với tài liệu quảng cáo có thể trở thành sai nếu file cùng tên được ghi đè bằng bản chứa hợp đồng và danh sách khách hàng. Một dataset `Confidential` từng cần giữ cho hỗ trợ có thể đã hết purpose và chuyển sang retention-restricted state. **Review classification** phải xét không chỉ “nhãn cao hay thấp” mà cả **độ chính xác, căn cứ, mục đích, context, lineage và tác động chính sách**.

### 1.1. Hai lỗi cốt lõi

1. **Không có review:** Nhãn không có owner, review history, next review trigger hoặc evidence; không ai kiểm tra khi dữ liệu đổi.
2. **Review hình thức:** Một checklist được tick, nhưng không xem content, lineage, purpose, recipient, control impact hay exceptions; quyết định không thể giải thích hoặc tái tạo.

Cả hai có thể tạo **classification drift**: chênh lệch giữa độ nhạy cảm/giới hạn thực tế của dữ liệu và nhãn đang được hệ thống sử dụng.

### 1.2. Ví dụ ngắn

~~~text
Ngày 1:
  Dataset public_campaign_report.csv
  Contains: public approved campaign aggregates
  Label: PUBLIC (reviewed)

Ngày 20:
  Pipeline appends customer-level rows and free-text notes
  Metadata label stays PUBLIC; public share link remains active

Ngày 30:
  No review; downstream BI and AI export inherit PUBLIC
  Result: sensitive content distributed beyond approved audience

Correct approach:
  Detect data/lineage transformation or sensitivity change
  -> mark review required / restrict exposure
  -> re-evaluate classification with owner
  -> propagate decision and repair affected copies/access
  -> verify controls, recipients and evidence
~~~

### 1.3. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện dấu hiệu của anti-pattern “không review classification”.
2. Phân biệt nhãn lúc tạo và nhãn còn hiệu lực ở thời điểm hiện tại.
3. Hiểu vì sao review phải xem **content + context + purpose + recipients + lineage + obligations**, không chỉ regex.
4. Thiết kế taxonomy và metadata review có owner, evidence, version và expiry/trigger.
5. Nhận biết sự khác nhau giữa **scheduled periodic review** và **event-driven reclassification**.
6. Xây workflow xử lý nhãn `UNKNOWN`, `UNREVIEWED`, `STALE`, `REVIEW_PENDING` và `APPROVED`.
7. Đưa classification review vào API, databases, exports, BI, SaaS, cloud storage, AI/LLM, logs, backups và QA.
8. Đánh giá rủi ro khi nâng/hạ nhãn, kể cả các bản sao đã phát sinh.
9. Thiết kế bảng quyết định, policy as code, kiểm thử và evidence.
10. Đo nhãn lỗi thời và hiệu quả review mà không làm lộ dữ liệu.
11. Xây kịch bản ứng phó khi tìm thấy nguồn `Public` thực tế chứa Restricted data.
12. Phân biệt khắc phục classification metadata và khắc phục exposure/dữ liệu đã được sao chép.

## 2. Classification là một quyết định có bối cảnh, không phải thuộc tính vĩnh viễn

### 2.1. Dữ liệu và cách sử dụng đều thay đổi

Nội dung có thể được sửa, thêm trường, kết hợp nhiều nguồn, nhập records mới, chuyển purpose, chia sẻ sang nhà cung cấp hoặc trở thành mẫu train/evaluation AI. Một nhãn có thể chính xác tại thời điểm gắn nhưng không phản ánh **risk hiện hành**.

| Tình huống thay đổi | Vì sao cần review |
|---|---|
| Schema thêm `government_id` | Data category nhạy cảm mới |
| Free-text bắt đầu chứa tên/email | Detection dựa schema cũ bỏ sót |
| Source đổi từ synthetic sang production-derived | Provenance và linkability thay đổi |
| Merge hai datasets | Tổ hợp tạo re-identification risk |
| Biến đổi từ raw sang aggregate | Cần kiểm granularities và khả năng suy ra người |
| Dữ liệu đã mask nhưng vẫn giữ stable IDs | Linkability vẫn có |
| Public document bị overwrite | Content mới có thể không public |
| Vendor mới nhận dữ liệu | Recipient/purpose/contract thay đổi |
| Team mở anyone-link | Effective audience đổi |
| Retention/legal hold thay đổi | Usage/disposition constraints mới |
| Backfill dữ liệu lịch sử | Scope/volume và obligations đổi |
| Restore snapshot cũ | Labels/ACL có thể quay về policy cũ |
| DLP phát hiện thông tin nhạy cảm bất ngờ | Bằng chứng cần review classification |
| Policy taxonomy thay đổi | Label mapping và controls cần đồng bộ |

### 2.2. Classification và exposure không phải một khái niệm

Một database có nhãn `Restricted` nhưng vô tình public vẫn là Restricted; sự cố ở đây gồm classification đúng nhưng access control sai. Ngược lại, một dataset bị gắn `Public` dù chứa credentials là lỗi classification. Cũng có trường hợp cả hai sai.

Cần tách:
- **Intrinsic/in-context sensitivity:** Nội dung và khả năng gây hại.
- **Classification decision:** Nhãn theo taxonomy và policy của tổ chức.
- **Handling requirements:** Controls cần có: IAM, masking, encryption, share restrictions, retention...
- **Observed exposure:** Ai đã hoặc có thể truy cập, qua kênh nào.
- **Approval state:** Quyết định được review, chờ hoặc hết hiệu lực.

### 2.3. Một nhãn không đủ mô tả mọi nghĩa vụ

Một record có thể vừa chứa PII vừa chứa dữ liệu hợp đồng; nhãn Confidential là mức xử lý tổng quan, còn purpose, consent/contract, retention, jurisdiction, legal hold và recipient restriction là **metadata liên quan nhưng độc lập**. Review classification không được tự thay bước legal/records review.

### 2.4. Không có nhãn không đồng nghĩa Public

Nếu asset không có `classification`, không thể mặc định mở chia sẻ. Phải có state `UNCLASSIFIED` hoặc `UNKNOWN`, owner để xử lý và handling policy bảo thủ phù hợp risk; tránh “ẩn trên dashboard nên coi an toàn”.

## 3. Các biến thể phổ biến của anti-pattern

| Biến thể | Biểu hiện | Hậu quả |
|---|---|---|
| Set-and-forget | Nhãn từ ngày tạo không có lịch review | Drift không bị phát hiện |
| Filename-based | `public.csv` luôn được Public | Content bị bỏ qua |
| Table-name-based | Bảng `orders` luôn Internal | PII/finance fields bị bỏ sót |
| Ownerless classification | Không ai được giao review | Không ai nhận trách nhiệm |
| Checkbox review | “Reviewed” nhưng không có phạm vi/evidence | Assurance giả |
| Auto-downgrade | Mask một cột rồi tự đổi Public | Linkable data vẫn lộ |
| Regex-only | Không match email là non-sensitive | Free text/IDs/derived combinations |
| Static label propagation | Derivative kế thừa mãi label gốc | Transformations/joins thay risk |
| No propagation | Target và exports mất label | Controls không thực thi |
| No copy feedback | Review source, quên vendor/QA/log copies | Exposure còn |
| No version control | Policy đổi nhưng metadata không biết version | Không tái tạo quyết định |
| Approval forever | Ngoại lệ chia sẻ không có expiry | Purpose/recipient drift |
| Silent downgrade | Label từ Restricted xuống Public không review | Public release sai |
| Excessive classification | Mọi dataset Restricted vô thời hạn | Friction và shadow exports |
| No multi-tenant distinction | Shared dataset một nhãn, bỏ affected scope | Lộ hoặc xóa nhầm tenant |
| Review only after breach | Đợi DLP incident rồi mới làm | Phát hiện quá muộn |
| DLP = classification | Chỉ tin detector alerts | Miss và false positives |
| Retention ignored | Nhãn đúng nhưng giữ dữ liệu quá hạn | Vi phạm minimization |
| Copy metadata loss | Export qua CSV/PDF không mang label | Recipient xử lý sai |
| AI trust shortcut | “Model đã redact” nên Public | Prompt/embedding/output còn rủi ro |

### 3.1. Review thiếu thường bị che bởi “nhãn mặc định”

Một hệ tạo mọi object với `Internal` có thể trông tốt hơn không nhãn, nhưng nếu dữ liệu chứa credential hay health/finance identifiers, `Internal` có thể thiếu bảo vệ. Default là một **starting condition**, không thay review.

### 3.2. Review quá mức cũng là anti-pattern lân cận

Nếu mỗi lần sửa whitespace phải lập hội đồng 10 người review, team dễ tránh hệ thống chính thức. Cần **risk-tiered triggers, tự động phát hiện thay đổi vật chất và approval với quyền hợp lý**. Không biến review thành nút thắt vô nghĩa.

### 3.3. Có policy nhưng không có integration

Một trang wiki nói "review mỗi năm" không bảo đảm data catalog, IAM, pipelines, SaaS exports và deletion workflows biết label nào đang quá hạn. Governance phải **có operational hooks và monitoring**, không dừng ở chính sách văn bản.

## 4. Chuỗi hậu quả: một nhãn lỗi thời gây nhiều lỗi khác

~~~mermaid
flowchart TD
  A["Source content / purpose / lineage changes"] --> B["No classification review"]
  B --> C["Stale or wrong label"]
  C --> D["Over-broad permissions"]
  C --> E["Masking/field filtering skipped"]
  C --> F["DLP/egress policy mis-scoped"]
  C --> G["Retention/deletion decisions wrong"]
  C --> H["Derived copies inherit unsafe metadata"]
  D --> I["Data exposure / purpose creep"]
  E --> I
  F --> I
  H --> I
  G --> J["Overretention or improper deletion"]
  I --> K["Incident, recipient & copy review"]
  J --> K
  K --> L["Remediation + reclassification evidence"]
~~~

### 4.1. Access minimization thất bại

Nếu bảng chứa full customer profiles vẫn `Internal` trong khi đáng ra `Confidential`, một broad analytics role có thể có quyền truy cập nhiều hơn mục đích cần. Review label phải trigger access grants/RLS/column policy review, nhưng không tự xem label thay thế authorization.

### 4.2. Masking và log safety thất bại

Một field mới `customer_mobile` không được classifier nhận ra có thể bị serialize trong API output, CSV export hoặc error logs. Review phải kích hoạt **schema diff, output contract tests và logging allowlists**; sửa nhãn không tự chặn đường lộ.

### 4.3. Data minimization và retention thất bại

Khi dataset đổi purpose sang reporting aggregate nhưng vẫn giữ full raw source vì nhãn cũ “Internal”, organization có thể tiếp tục lưu copies không cần thiết. Review cần kiểm **necessity, retention clock, deletion eligibility**, không chỉ tăng nhãn.

### 4.4. DLP incident count bị hiểu sai

Sai nhãn có thể khiến DLP không tạo alert, hoặc tạo nhiều false positives nếu nhãn quá cao. **0 alerts** không chứng minh không có sensitive data. Tỷ lệ DLP alerts giảm sau downgrade không phải bằng chứng rủi ro giảm.

### 4.5. Backups, QA và AI giữ nhãn cũ

Một snapshot được restore có thể mang metadata cũ; một prompt AI đã gửi tới provider không thể thu hồi bằng đổi nhãn source. Cần reconciling copy/recipient graph và tạo controls tại điểm phát sinh dữ liệu.

## 5. Taxonomy: phân loại theo policy và nghĩa vụ kèm theo

### 5.1. Ví dụ bốn mức tham khảo

| Mức | Tài sản ví dụ | Handling định hướng |
|---|---|---|
| **Public** | Nội dung đã approved phát hành | Chỉ public theo version và purpose được duyệt |
| **Internal** | Quy trình nội bộ không chứa dữ liệu nhạy cảm đáng kể | Audience nội bộ theo need-to-know |
| **Confidential** | Customer contacts, restricted business reports | Hạn chế role, tenant, masking, sharing |
| **Restricted** | Credentials, critical financial/identity records | Bảo vệ chặt, explicit approval và monitoring |

Đây là taxonomy **minh họa**, không phải chuẩn bắt buộc cho mọi ngành. Một tổ chức có thể dùng nhiều nhãn hoặc dimensions theo regulation, contractual scope, residency, data subject categories.

### 5.2. Classification là kết quả review, không phải tên thuộc tính duy nhất

Một asset nên giữ:
- Label value và taxonomy version.
- Reason và categories (PII, secrets, financial, health, employee, ...).
- Source/lineage và transformation status.
- Data owner và steward.
- Purpose/recipient/retention/hold references.
- Effective timestamp và review history.
- Evidence reference và confidence/caveats.
- State `reviewed / pending / stale / unknown`.

### 5.3. Khi nhiều nguồn có nhãn khác nhau

Join Public product metrics và Confidential customer data có thể tạo derived dataset Confidential hoặc cao hơn, **nhưng không nhất thiết luôn lấy maximum label một cách máy móc**. Một transform được review và xác minh không còn khả năng tái nhận diện có thể tạo output ít nhạy cảm hơn; phải có evidence và approved declassification rule, không automatic downgrade.

### 5.4. Classification không quyết định retention một mình

Hai datasets cùng Confidential có thể có thời hạn lưu khác vì purpose/record obligation. **Không** dùng `label=Confidential` làm điều kiện duy nhất để xóa hoặc giữ lâu. Review classification nên liên kết owners của retention policy, không tự ký thay legal/records.

### 5.5. Access policy xử lý default khi chưa có review

Unreviewed/unknown sensitive assets có thể cần restrict hoặc block risky export theo policy. Trường hợp không thể dừng hệ critical, thiết kế governed temporary exception với scope/TTL/audit; không âm thầm coi unknown như approved Public.

## 6. Review classification là vòng đời, không phải một buổi họp

### 6.1. Vòng đời khuyến nghị

~~~mermaid
stateDiagram-v2
  [*] --> Discovered
  Discovered --> ReviewRequired
  ReviewRequired --> InReview
  InReview --> Reviewed: owner decision with evidence
  InReview --> NeedsEvidence: insufficient basis
  NeedsEvidence --> InReview: supplemental evidence
  Reviewed --> ReviewRequired: material change or expiry
  Reviewed --> IncidentReview: contradictory DLP/content evidence
  IncidentReview --> InReview
  Reviewed --> Retired: approved asset disposal
  Retired --> ReviewRequired: restore/recreation
~~~

Lược đồ là state design gợi ý; trạng thái dữ liệu còn hay đã xóa phải được theo dõi riêng với review state. `Retired` không tự là `verified physical erased`.

### 6.2. Sự khác nhau giữa classification và review state

| Thuộc tính | Ví dụ |
|---|---|
| `classification` | Confidential |
| `review_state` | REVIEW_PENDING |
| `effective_handling` | Confidential restrictions remain in force |
| `decision_reason` | New sensitive free-text fields |
| `last_reviewed_at` | Old decision timestamp |
| `next_review_due_at` | Risk-based review deadline |
| `owner_ref` | Customer-data-steward |
| `trigger_ref` | Schema change alert |
| `policy_version` | classification-policy-v4 |

Không xóa classification value ngay khi review pending nếu làm controls default về Public. Giữ **effective handling không yếu hơn yêu cầu đã biết**, tách nhãn dự kiến/đang review.

### 6.3. Periodic review là lưới an toàn, không thay event-driven

Có thể lên lịch kiểm tra theo risk tier, nhưng dữ liệu đổi ngay hôm nay không nên đợi đến kỳ kiểm quý sau mới được xử lý. Event-driven review kích hoạt khi có schema/content/lineage/purpose/recipient change. Tần suất cụ thể do data risk và policy, **không có con số áp dụng chung**.

### 6.4. Review cần đóng vòng phản hồi

Quyết định mới phải được propagate tới catalog, access, DLP, masking, export/BI, data sharing, retention/deletion và archived/derived representations. Nếu update chỉ ở data catalog mà objects vẫn public, vòng đời review chưa hoàn tất.

## 7. Khi nào bắt buộc hoặc nên review lại classification?

### 7.1. Material-change triggers

| Trigger | Dấu hiệu | Ưu tiên |
|---|---|---|
| New sensitive field | Schema diff có contact/ID/secret | Cao |
| Free-text semantics change | Ticket/chat nội dung mới | Theo exposure |
| New dataset ingestion | Data from vendor/prod imported | Cao khi unknown |
| New join/derivative | Correlatable IDs/rare groups | Theo risk |
| New recipient | SaaS, cloud account, partner, LLM provider | Cao |
| Public/anyone share | Audience vượt approved scope | Cao |
| New data processing purpose | Marketing/AI từ support data | Cao |
| Legal/contract/retention update | New obligations | Theo effective date |
| Tenant/data residency change | Scope thay đổi | Cao |
| DLP finding/incident | Sensitive content found unexpectedly | Ưu tiên investigation |
| New API/export/BI endpoint | Data leaving trust boundary | Cao |
| Backup/restore old snapshot | Label metadata có thể lỗi thời | Cao trước serving |
| Synthetic→production data swap | Source provenance đổi | Cao |
| Pseudonymization/masking change | Linkability có thể đổi | Theo risk |
| Policy taxonomy revision | New mapping/handling | Có kế hoạch |
| Owner/organization change | Accountability/permissions đổi | Review định kỳ/trigger |
| Review due expired | Time-based requirement | Theo policy |
| Vendor contract expired | Recipient may no longer be approved | Cao |
| New external data detection capability | Scanner phát hiện data trước đó bỏ sót | Re-evaluate affected scope |

### 7.2. Một trigger không nhất thiết dẫn đến đổi nhãn

Một trường được thêm có tên `test_email` có thể là synthetic, còn một thay đổi chỉ sửa kiểu `VARCHAR(100)` lên `VARCHAR(150)` không làm sensitivity đổi. Trigger chỉ yêu cầu **assessment**, không auto-upgrade hoặc auto-downgrade bằng một regex. Có thể giữ nhãn cũ với rationale và evidence rõ.

### 7.3. Review "khi xuất dữ liệu" không thể chỉ là prompt

User không nên tự override classification trên download form. Nếu asset chưa review hoặc recipient mới, workflow phải áp policy enforcement; có owner decision và approved exception, không chỉ checkbox “Tôi hiểu rủi ro”.

### 7.4. Trigger khi copy rời khỏi hệ có nhãn

File CSV/PDF/export có thể không mang catalog tags, nhưng vẫn chứa data. Hệ thống nên ghi immutable source lineage, classification metadata bên cạnh object hoặc export registry, và re-evaluate khi content/version thay. Không tự cho downstream recipient hưởng quyền unrestricted vì file không còn label.

## 8. Ai có quyền review? RACI và separation of duties

### 8.1. Các bên liên quan

| Vai trò | Trách nhiệm |
|---|---|
| Data asset owner | Chịu trách nhiệm quyết định nội dung và purpose sử dụng |
| Data steward | Tổ chức review, duy trì metadata, lineage và evidence |
| Privacy/records | Nghĩa vụ dữ liệu cá nhân, retention/hold, disclosure |
| Security team | Threat/exposure assessment, DLP, control mapping |
| Application/API owner | Fields, output contracts và runtime enforcement |
| Platform/SRE | Cloud IAM, snapshots, object access, backup/restore |
| Analytics/ML owner | Aggregation, feature/RAG/training derivatives |
| Vendor management | Approved recipients, DPA/subprocessors và changes |
| Business process owner | Thực tế mục đích và phạm vi nghiệp vụ |
| Audit/assurance | Đánh giá evidence và tính tái tạo quyết định |
| User/worker | Báo nội dung sai nhãn, không tự public hóa |

### 8.2. Ma trận RACI minh họa

| Hoạt động | Accountable | Responsible | Consulted | Informed |
|---|---|---|---|---|
| Nhãn asset gốc | Data owner | Data steward | Security/Privacy | Consumers |
| Đánh giá new raw PII field | Data owner | Steward + app owner | Privacy/Security | API/BI teams |
| Review derived AI dataset | ML/data owner | ML/data steward | Privacy/Security | Platform |
| Downgrade restricted/public | Authorized data owner | Steward | Security/Privacy/records | DLP/recipients |
| Cập nhật public access policy | System/data owner | Platform/IAM | Security | Consumers |
| Retention/legal hold | Records/privacy owner | Records operator | Data owner | Platform |
| Propagate label to copies | Data platform owner | Integrations/engineering | Data governance | Downstream teams |
| Review incident mismatch | Security incident owner | SOC/Forensics | Data/privacy owners | Affected services |

Không tự dùng một RACI cho mọi tổ chức: tổ chức phải chọn A rõ theo charter. Nhưng một classifier tự động **không thể là người chịu trách nhiệm business purpose**, và một user có quyền cloud admin không tự thành data owner có quyền downgrade.

### 8.3. Four-eyes review cho quyết định rủi ro cao

Khi chuyển từ Restricted sang Public hoặc phát hành dữ liệu có thể liên kết cá nhân ra bên ngoài, nên dùng independent assessment theo policy. Người chuẩn bị dữ liệu không tự cấp exemption cho mình mà không có owner/authority cần thiết.

### 8.4. Review phải có thời hạn và escalation

Một ticket pending không được tự expired thành Public. Nếu chưa có review đúng hạn, giữ control hạn chế phù hợp, xác định business impact, escalate owner/alternate reviewer. Đặt deadline theo risk và policy, không tự xem một SLA minh họa là nghĩa vụ pháp lý.


## 9. Một quy trình review classification có thể kiểm toán

### 9.1. Workflow tham khảo

~~~mermaid
flowchart TD
 A["Asset created or material change detected"] --> B["Catalog review case"]
 B --> C["Collect scoped evidence<br/>content, categories, lineage, recipients"]
 C --> D{"Enough evidence?"}
 D -->|"No"| E["UNKNOWN / restricted / owner escalation"]
 D -->|"Yes"| F["Compare against taxonomy and obligations"]
 F --> G["Proposed label + reason + impact"]
 G --> H{"Authority / independent review"}
 H -->|"Needs changes"| F
 H -->|"Approved"| I["Versioned classification decision"]
 I --> J["Propagate labels and dependent policies"]
 J --> K["Verify IAM, masking, export, DLP, retention"]
 K --> L{"All required targets reconciled?"}
 L -->|"No"| M["Pending copy/control remediation"]
 M --> K
 L -->|"Yes"| N["Close case, schedule next trigger"]
~~~

### 9.2. Bước 1 — Xác định asset và phạm vi

- Asset hiện ở account/region/workspace/DB schema nào?
- Owner, business process, intended audience và tenants là ai?
- Content hoặc schema version nào đang được review?
- Dữ liệu là source, derivative hay copy?
- Có data categories nhạy cảm, free text, attachments hoặc credentials?
- Có public/export/vendor paths, logs, backups và snapshots không?
- Policy taxonomy/contract phiên bản nào áp dụng?

Nếu không đủ inventory, không thể review một cách chính xác. Nhưng **không cần tải raw customer dataset** về máy người review; ưu tiên protected metadata, schema, bounded samples do chính sách cho phép và review trong môi trường an toàn.

### 9.3. Bước 2 — Xem thay đổi vật chất so với lần review trước

Review thay đổi nội dung quan trọng:
- Column/field additions, deletions, type and semantic changes.
- PII/sensitive data detection signals.
- Source/target lineage, joins, enrichments và transformations.
- Recipient, access group, public links và contract change.
- Purpose, retention/hold và data residency change.
- Temporal scope, data volume, small cohorts và reidentification.
- New integration, AI prompt/vector usage hoặc test/production provenance.

Một diff chỉ thấy schema giống nhau không chứng minh nội dung không đổi, nhất là free text/JSON blobs/file attachments.

### 9.4. Bước 3 — Đưa ra quyết định có căn cứ

~~~yaml
classification_review_decision:
  review_ref: REVIEW-TEST-42
  asset_ref: catalog/support-contact-export
  asset_version_ref: v7
  prior_classification: internal
  proposed_classification: confidential
  decision: approve_upgrade
  reason_codes:
    - personal_contact_field_added
    - external_recipient_scope_review_needed
  data_categories:
    - contact_information
    - support_free_text
  policy_version: classification-v4
  reviewer_ref: authorized-data-owner
  second_reviewer_ref: security-steward
  evidence_refs:
    - protected/schema-diff/42
    - protected/classifier-summary/42
  effective_at: 2026-11-30T08:00:00Z
  propagate_to:
    - api-field-projection
    - export-service
    - object-metadata
    - sharing-iam
    - dlp-controls
    - search-index
    - retention-review
  open_actions:
    - audit-existing-public-links
    - review-vendor-copies
  source_payload_in_review: false
~~~

Ví dụ YAML chỉ là cấu trúc học tập. Trường ngày và owner là giả lập, không xác nhận một policy thực đang tồn tại.

### 9.5. Bước 4 — Approval không đủ nếu hệ thống chưa áp dụng

Một nhãn đã được phê duyệt trong catalog nhưng một CDN vẫn public hoặc BI vẫn cho download raw data là remediation chưa hoàn tất. Cần **deployment state và verification state riêng** cho từng control/copy target.

### 9.6. Bước 5 — Đóng vòng review với evidence giới hạn

Review case có thể đóng theo nghĩa “label approved” nhưng vẫn còn các workstreams xử lý copies và incident mở. Phải nêu rõ **label decision completed** không đồng nghĩa **all derived copies reconciled**. Với risk cao, không đóng program-wide remediation trước khi required verification hoàn tất.

## 10. Metadata để quản lý “nhãn đã review chưa?”

### 10.1. Các trường bắt buộc theo hợp đồng dữ liệu

| Field | Mục đích |
|---|---|
| `asset_ref` | Opaque immutable asset identity |
| `asset_version_ref` | Schema/content epoch được review |
| `source_provenance_ref` | Dữ liệu synthetic, prod, vendor, derivative |
| `classification` | Label hiện hành |
| `classification_taxonomy_version` | Cách hiểu label |
| `review_state` | Mức đã xác minh của quyết định |
| `review_trigger_codes` | Vì sao phải review |
| `last_reviewed_at` | Mốc review cuối |
| `reviewed_asset_version_ref` | Có còn khớp current asset không |
| `review_owner_ref` | Người chịu trách nhiệm |
| `review_decision_ref` | Chứng cứ/decision record |
| `classification_reason_codes` | Lý do có cấu trúc |
| `confidence_and_unknowns` | Phạm vi không chắc chắn |
| `next_review_due_at` | Lịch review theo policy |
| `purpose_ref` | Approved processing purpose |
| `recipient_scope_ref` | Audience/contract |
| `retention_policy_ref` | Obligation liên quan |
| `legal_hold_state` | Hold review ở nơi có thẩm quyền |
| `derived_copy_refs` | Những outputs có liên quan |
| `propagation_status` | Hệ nào đã nhận nhãn mới |
| `effective_handling_profile` | Controls áp dụng ngay |

### 10.2. Review state độc lập với label

~~~text
Asset X:
  classification = CONFIDENTIAL
  review_state = REVIEW_REQUIRED
  cause = SOURCE_SCHEMA_CHANGED
  effective_handling = CONFIDENTIAL_RESTRICTED
  share_to_public = DENY
  review_owner = assigned
  evidence_status = PENDING

After review:
  classification = RESTRICTED
  review_state = APPROVED
  effective_handling = RESTRICTED
  propagation = PARTIAL (vendor copy pending)
~~~

Không chuyển asset đang pending sang Public để người dùng “tiếp tục làm việc”. Quyết định default khi thiếu evidence nên dựa policy/trust boundary, thường là restrict risky actions và escalate.

### 10.3. Asset identity phải ổn định khi rename

Nếu object `customer-list.csv` được đổi thành `contacts-old.csv` nhưng content không đổi, đó thường không phải asset mới. Nhưng nếu cùng key được overwrite bằng contents khác, phải ghi **new asset version/material change**. Không dùng mutable pathname duy nhất để bảo đảm review đúng target.

### 10.4. Không ghi thông tin định danh người thật vào metrics

`review_owner_ref` có thể là opaque ID; dashboard tổng hợp dùng role/team theo quyền phù hợp, không đưa email người phụ trách hoặc path chứa customer ID vào public labels. Chính metadata classification cũng cần classification và retention riêng.

## 11. Detect classification drift: tín hiệu từ hệ thống nào?

### 11.1. Asset registry và schema evolution

Catalog nên nhận events từ database migrations, schema registries, object version changes, new blob fields và ingestion jobs. Một column `details_json` không đổi schema vẫn có thể bắt đầu chứa PII; cần content-aware hoặc lineage-based sampling trong môi trường có quyền.

### 11.2. Discovery/classifier signals là bằng chứng, không phải phán quyết tuyệt đối

Một DLP regex có thể nhầm synthetic identifier thành PII hoặc bỏ sót free text nhạy cảm. Một ML classifier có confidence score nhưng vẫn có false positives/negatives. Review cần quản lý **detection confidence vs classification decision confidence**, con người/approved policy xác nhận khi rủi ro yêu cầu.

### 11.3. Data lineage và consumer contracts

Khi dataset được join, exported, indexed hoặc đưa vào LLM/RAG, upstream data categories và restrictions phải được xét ở output. Cần versioned transformations và destination refs, không chỉ copy label từ parent mà không có ngữ cảnh.

### 11.4. Runtime/DLP/incident alerts

Các signals:
- DLP phát hiện contact details trong dataset labeled Public.
- Access logs ghi anonymous downloads của object Confidential.
- API contract test thấy field mới không nằm trong allowlist.
- BI dashboard có sensitive raw drill-through.
- SIEM logs có synthetic private marker từ CI.
- AI prompt monitoring thấy restricted reference bị gửi tới external provider.
- Vendor báo nhận fields ngoài contract.
- User báo screenshot chứa PII trong tài liệu công khai.

Không tự kết luận mọi signal thành confirmed breach; dùng triage và evidence, nhưng **mismatch đủ để xem xét nhãn và controls khẩn cấp**.

### 11.5. Một pipeline phát hiện drift

~~~mermaid
flowchart LR
 A["Schema/content scanners"] --> E["Normalization"]
 B["Data lineage changes"] --> E
 C["DLP/access/egress signals"] --> E
 D["Policy/recipient/retention changes"] --> E
 E --> F["Versioned classification drift rules"]
 F --> G{"Material trigger?"}
 G -->|"No"| H["Observe and record"]
 G -->|"Yes"| I["Set review required and safe handling"]
 I --> J["Owner assessment and approval"]
 J --> K["Propagate and verify controls"]
 K --> L["Coverage/evidence dashboard"]
~~~

### 11.6. Không theo dõi drift bằng cách copy toàn bộ nội dung

Một scanner có thể xuất metadata/type/category, sampled risk signals, protected evidence refs và confidence; tránh gửi raw customer fields sang monitoring SaaS mới không approved. Scanning là processing purpose và data transfer cần governance riêng.

## 12. Kinh nghiệm thiết kế review triggers theo mức độ rủi ro

### 12.1. Chia triggers thành nhóm

| Nhóm | Ví dụ | Phản ứng |
|---|---|---|
| **Immediate protection** | Public object vừa chứa restricted customer data | Restrict access theo authority, incident triage |
| **High-priority review** | New sensitive field, external vendor recipient | Quarantine high-risk export until owner review |
| **Policy transition** | Taxonomy labels đổi | Versioned remapping + regression |
| **Periodic assurance** | Owner review due, unchanged asset | Reconfirm basis and scope |
| **Informational** | Harmless metadata rename | Record without expensive full review |
| **Exception review** | Temporary access exemption expires | Renew with scope/justification or revoke |
| **Lifecycle review** | Purpose ended, retention hit | Evaluate disposition and legal hold |

### 12.2. Không xây rule “nếu regex match thì Restricted vĩnh viễn”

Một synthetic fixture có dummy numbers có thể bị nhận là payment data. Mỗi signal nên dẫn tới review có bằng chứng; với trường hợp high risk có thể áp temporary restrictive handling. Khi review kết luận false positive, ghi reason/test fixture để giảm noise mà không tạo blanket bypass.

### 12.3. Không auto-downgrade vì một classifier báo “không thấy PII”

Absence of evidence không bằng evidence of absence. Free text, metadata, external recipient state, historic snapshots và linkability có thể chứa sensitive information dù regex không phát hiện. Declassification cần evaluation of transformation and reidentification risk, approval và propagation.

### 12.4. Dấu hiệu review trở nên stale

Nếu `reviewed_asset_version_ref=v3` nhưng production asset hiện `v8`, review trước có thể không còn hiệu lực. Tuy vậy, không cần review lại mọi deploy vô hại; trigger engine nên biết **material changes** và thay đổi exposure, thay vì chỉ so mỗi số version.

### 12.5. Không bỏ qua thời hạn review với data “ít dùng”

Legacy archives, backups và old BI exports có thể ít traffic nhưng vẫn chứa personal data và access grants. Scheduled review/retention assessment không chỉ dựa activity logs. Một dataset không ai dùng trong tháng không mặc nhiên an toàn hoặc có thể xóa ngay nếu hold còn.

## 13. Phân loại dữ liệu có cấu trúc: schema là điểm khởi đầu, không đủ

### 13.1. Những trường dễ bị bỏ sót

- JSON blobs chứa contact/address tùy case.
- Free-text ticket notes.
- Payment/reference IDs và financial event metadata.
- Password reset tokens hoặc API keys được nhúng trong diagnostic fields.
- Stable subject identifiers không có tên.
- Session/device identifiers kết hợp timestamp.
- Attachments lưu ngoài bảng và được tham chiếu bằng URL.
- Legacy columns có tên mã hóa khó hiểu.
- Enum values có thể tiết lộ trạng thái nhạy cảm.
- Small-group outputs dễ suy danh tính.

### 13.2. Ví dụ schema diff

~~~sql
-- Schema giả lập dùng để giải thích review, không tạo prod table.
CREATE TABLE support_case_demo (
  tenant_ref text NOT NULL,
  case_ref text NOT NULL,
  category text,
  status text,
  created_at timestamptz,
  notes text,
  PRIMARY KEY (tenant_ref, case_ref)
);

-- Sau này team bổ sung:
-- ALTER TABLE support_case_demo ADD COLUMN customer_contact text;
-- ALERT: new contact data category, labels/output contracts review required.
~~~

Nếu mã chỉ cập nhật database schema mà không cập nhật classification, API serializer có thể tự bao gồm cột mới. Cần review migrations như **data-contract changes** và tests chặn raw output.

### 13.3. Ví dụ nhận diện dữ liệu nhạy cảm trong SQL metadata

~~~sql
-- Dùng metadata giả lập để tìm assets có schema version mới hơn review.
CREATE TEMP TABLE class_review_asset_test (
  asset_ref text PRIMARY KEY,
  classification text NOT NULL,
  reviewed_schema_version integer,
  current_schema_version integer,
  review_state text NOT NULL
);

INSERT INTO class_review_asset_test VALUES
 ('TEST-CRM', 'confidential', 3, 5, 'approved'),
 ('TEST-PUBLIC-CATALOG', 'public', 2, 2, 'approved'),
 ('TEST-UNKNOWN-BLOB', 'internal', NULL, 1, 'unreviewed');

SELECT asset_ref, classification, review_state
FROM class_review_asset_test
WHERE reviewed_schema_version IS NULL
   OR current_schema_version IS DISTINCT FROM reviewed_schema_version;
~~~

Query chỉ dùng version mismatch làm **tín hiệu**; không chứng minh mọi version change là material hay mọi unchanged schema đều an toàn.

### 13.4. Kiểm row/tenant context

Một schema cùng tên có thể chứa dữ liệu của nhiều tenants với obligations/permissions khác nhau. Review nên có coverage theo tenant/source region và dữ liệu đã join để tránh “cả bảng Internal” khi một subset có Restricted data. Handling profile có thể phải xử lý theo row/column/tenant ngoài coarse dataset label.

### 13.5. Data quality cũng quan trọng

Nếu source ghi phone vào trường `internal_note` do validation lỗi, classifier dựa column name sẽ bỏ sót. Policy review nên liên kết data quality issues với sensitivity discovery, không chỉ schema migrations.

## 14. Dữ liệu phi cấu trúc: nguy cơ classification không được review cao hơn

### 14.1. Không thể dựa nhãn thư mục

Một folder `marketing-assets` chứa ảnh public nhưng cũng có PDF hợp đồng, screenshot invoice hoặc chat export. Nhiều file không có column metadata; classification phải xét content/provenance, owner, intended audience và effective permissions.

### 14.2. Ví dụ OCR và PDF redaction

Một PDF có hộp đen che số định danh nhưng text layer vẫn chứa giá trị gốc có thể bị copy/extract. Review chỉ nhìn ảnh thumbnail rồi downgrade Public là nguy hiểm. Dùng **true redaction verification** và kiểm metadata/attachments, không chỉ visual inspection.

### 14.3. Một chatbot transcript thay đổi nội dung liên tục

Chat/collaboration channels ban đầu chỉ thảo luận product có thể nhận raw ticket, tokens, contact PII về sau. Classification của workspace/channel có thể cần minimum handling, nhưng nội dung mới vẫn cần review và preventive controls; không giữ label Public của ngày tạo.

### 14.4. Multimedia, voice và screenshots

Ảnh/video có thể chứa ID cards, profile screens, QR codes, location, names; audio có contact details. Review workflow cần content modality coverage và explicit unknown khi công cụ chưa hỗ trợ. Không dùng “không đọc được file” như căn cứ kết luận an toàn.

### 14.5. Thời hạn lưu và lịch sử sửa

Một file public đã bị thay bằng nội dung hợp lệ không có nghĩa old versions/history/downloaded copies hết rủi ro. Review asset versions và disposal/copy registry, đặc biệt nếu error xảy ra trong khoảng trước khi sửa.

## 15. Derived datasets, BI và machine learning: khi review nguồn vẫn chưa đủ

### 15.1. Một transformation có thể thay đổi risk

- Join two data sources → ability to re-identify increases.
- Aggregate rare groups → small-cell disclosure.
- Hash subject ID → reversible via dictionary/linked tables.
- Tokenize with protected lookup → still linkable.
- Feature extraction → sensitive behavioral scores.
- RAG chunks → retain raw text excerpts.
- Embeddings → potentially encode private features/metadata.
- Notebook output → accidental source-level data copy.
- Training/evaluation sample → sensitive prompts/labels.
- CSV/dashboard exports → recipient/retention scope changes.

### 15.2. Ví dụ aggregation nguy hiểm

~~~text
Source: 100,000 orders with customer attributes (Confidential)
BI output:
  region=small village, cohort size=1, total_spend=known number
Filename: "anonymous_monthly_stats.csv"
Current label: PUBLIC by naming convention
Problem:
  Cohort size=1 may reveal an individual's activity;
  differencing across reports can isolate people.
Required:
  Evaluate grouping, small-cell suppression, linked data,
  audience, purpose and actual output/version before downgrade.
~~~

### 15.3. Data product contracts nên mang lineage metadata

Một derived output cần refs tới source classifications, transformation/version, category constraints, approved downstream audience và review evidence. Tránh chỉ copy `classification=Public` từ một parent nếu outputs join thêm dữ liệu khác.

### 15.4. Trained model không tự là bản sao raw dataset đơn giản

Nếu có sensitive training records, cần đánh giá threat model, output leakage, membership risk, vendor terms và governance; model weights không nhất thiết tương đương raw file, nhưng **xóa training file không chứng minh model “quên” thông tin**. Classification review phải bao gồm model/evaluation assets theo risk, không suy đơn giản.

### 15.5. BI reports có thể là external disclosure dù nguồn được bảo vệ

Một source DB được label Confidential, nhưng public dashboard embed vô tình cho drill-through raw rows. Review labels/control impacts phải đến **điểm phục vụ**: export/download, cache, filters, row-level permissions, signed links, small cohorts.

## 16. Label propagation và nguy cơ “review xong nhưng downstream không biết”

### 16.1. Propagation không phải tự động copy một chuỗi

Nhãn cần theo flow qua ETL/CDC/events/exports, nhưng transformation có thể làm dữ liệu đổi sensitivity. Cần **policy-aware classification propagation**, explicit data lineage và cơ chế để downstream nhận thay đổi hoặc đánh dấu review required.

### 16.2. Ví dụ event schema

~~~json
{
  "event_ref": "evt-classification-change-test-42",
  "asset_ref": "catalog/support-exports",
  "asset_version_ref": "v8",
  "previous_classification": "internal",
  "approved_classification": "confidential",
  "taxonomy_version": "classification-v4",
  "review_ref": "REVIEW-TEST-42",
  "effective_at": "2026-11-30T09:00:00Z",
  "affected_lineage_refs": [
    "object-export-v8",
    "bi-index-v3",
    "search-index-v5"
  ],
  "required_acknowledgments": [
    "export-service",
    "share-policy-service",
    "dlp-policy",
    "retention-review"
  ],
  "raw_sensitive_data_in_event": false
}
~~~

Sự kiện ở trên là schema minh họa. Mỗi consumer cần verify source/signature/authorization, idempotency, out-of-order handling và tenant scope trước khi thực thi.

### 16.3. Khi propagation thất bại

| Lỗi | Hậu quả | Phản ứng |
|---|---|---|
| Event queue mất message | Downstream label cũ | Retry + reconciliation |
| Export connector bỏ metadata | External copy bị hiểu Public | Include sidecar/export manifest and contract |
| Object overwrite giữ tag cũ | Content mới public | Version/content trigger and restrict |
| Search index không reindex | Old snippets accessible | Rebuild/restrict index |
| SaaS không hỗ trợ label | Vendor nhận raw dữ liệu | Contractual access/recipient controls |
| BI materialized view không invalidated | Sensitive data cached | Refresh with authorization |
| Kafka replay old label | Controls rollback | Monotonic versions |
| Target catalog chỉ nhận lower-case unknown | Mapping failure | Schema validation |
| Restore backup chứa old ACL | Public access trở lại | Current policy restore gate |
| Multi-tenant shared output | Nhãn chỉ của tenant A | Membership-aware review |

### 16.4. Không dùng propagation ack làm bằng chứng an toàn tuyệt đối

Một service trả "label updated" có thể chưa revoke old public links, chưa xóa downloaded files hoặc chưa invalidate CDN cache. **Ack, enforcement verification và external copy disposition** là các bằng chứng khác nhau.

### 16.5. Governance cho dữ liệu đã rời tổ chức

Khi data đến external recipient, tổ chức có thể không update label trực tiếp trên vendor's physical replicas. Cần contractual classification/handling obligations, notification of material changes, recipient inventory và follow-up. Không tự coi mọi downstream đã được sửa nhãn vì internal catalog đổi.



## 17. API response, masking và authorization khi classification không được review

### 17.1. API là nơi nhãn dữ liệu chuyển thành output policy

Một application có thể dùng data catalog để quyết định fields nào được serialize, mask hoặc chặn theo role/tenant. Nếu có cột mới hoặc embedded JSON được thêm nhưng không trigger review, **default ORM serialization** có thể làm lộ thông tin dù API contract cũ chỉ trả vài fields.

### 17.2. Ví dụ anti-pattern

~~~java
// ANTI-PATTERN minh họa: không dùng trong production.
@GetMapping("/customers/{id}")
public CustomerEntity getCustomer(@PathVariable String id) {
    // Trả toàn bộ entity sau khi schema có trường nhạy cảm mới.
    return repository.findById(id).orElseThrow();
}
~~~

Rủi ro không chỉ ở nhãn: authorization và field projection cũng thiếu. Sửa classification metadata nhưng vẫn trả nguyên entity có thể không ngăn lộ dữ liệu.

### 17.3. Thiết kế có review gate và DTO allowlist

~~~java
// Pseudocode Spring Boot theo hướng contract, không phải app hoàn chỉnh.
record CustomerSummary(String customerRef, String status, String phoneHint) {}

CustomerSummary getSummary(String customerRef, AuthContext auth) {
    CustomerRecord record = store.findAuthorizedForTenantAndAssignment(
        auth.tenantRef(), auth.actorRef(), customerRef);

    // Field mapping cố định theo approved purpose/role contract.
    return new CustomerSummary(
        record.opaqueCustomerRef(),
        record.status(),
        maskLastFourForAuthorizedViewer(record.phone())
    );
}
~~~

Dù DTO an toàn hơn, backend vẫn phải enforce **tenant/row authorization** trước mapping. Nếu actor tenant A không có quyền record B thì không được trả cả masked B. Classifier/review state có thể làm gate cho export/API contract changes.

### 17.4. Bài kiểm thử bắt buộc khi schema đổi

- Field mới không tự xuất hiện trong JSON/GraphQL/CSV/PDF.
- Role không được phép không thấy raw column hay embedded data.
- Tenant A không đọc record B.
- Error responses, cache, tracing và audit không lưu raw value.
- Export endpoint dùng cùng approved minimization contract.
- Classification pending không mở bypass ngoài purpose.
- Generated SDK/schema có tránh expose new sensitive field hay không.
- Regression test dùng synthetic private markers, không production samples.

### 17.5. Không để review metadata làm gián đoạn hệ không cần thiết

Nếu một catalog service tạm mất kết nối, API serving path cần policy/cached signed effective handling phù hợp để không mặc định Public. Khi độ mới của nhãn không đủ cho high-risk export, có thể block/review; với critical operational read phải có documented fail-safe và limited exposure. Thiết kế theo risk, không biến mỗi request thành một cuộc họp.

## 18. Cloud/SaaS, sharing và external recipients: nhãn sai đi xa hơn dữ liệu gốc

### 18.1. Public sharing quyết định bởi effective access

Một Google Drive/SaaS folder, S3 object, Blob container hoặc CDN có thể có ACL, inheritance, signed link và anonymous access khác nhau. Đổi label `Internal` thành `Restricted` không tự revoke mọi public access.

**Review impact** cần đánh giá:
- Effective access của current object/version.
- Parent/group/inherited grants.
- Named external users và guests.
- Link-based anonymous access.
- Export/download history nếu có.
- External copies, vendors và subprocessors.
- Caches, search indexes và previews.
- Retention/hold khi muốn xử lý bản đã lộ.

### 18.2. Hệ quả của delayed review

~~~text
T0: Folder contains approved public marketing images; classification PUBLIC.
T1: Support worker adds private customer screenshot to folder.
T2: No review trigger; folder remains publicly accessible.
T3: Search/thumbnail cache indexes image and a vendor sync occurs.
T4: Governance team changes folder label to CONFIDENTIAL.
T5: Public link remains active until separate access remediation.
T6: Vendor copy/preview/download scope still needs reconciliation.
~~~

Kết luận T4 "đã sửa nhãn" là đúng về metadata nhưng không đồng nghĩa xử lý hết rủi ro T1–T3.

### 18.3. External vendors cần contract và purpose review

Một vendor được duyệt nhận shipment details không tự được nhận customer marketing profiles. Classification review khi data categories đổi phải trigger **recipient-purpose compatibility** và thỏa thuận xử lý dữ liệu; không chỉ cập nhật tên label.

### 18.4. DLP không phải oracle

CASB/DLP scanner có thể phát hiện sensitivity và ngăn outbound, nhưng không đủ bằng chứng mọi dữ liệu đã được chặn hoặc mọi external copies đã xóa. Nếu DLP policy dựa label stale, chính sensor cũng có blind spot. Kết hợp data catalog, telemetry, approved sharing policy và independent tests.

### 18.5. Không auto-revoke bừa mọi links khi label đổi

Một nhãn bị nâng nhầm do regex false positive có thể tác động service critical. High-risk policy nên ưu tiên safe restriction/containment trong authority; khi incident response cần có event triage, scope và rollback strategy. Automation phải tránh xóa dữ liệu ngoài approved scope.

## 19. AI/LLM và RAG: classification drift đi vào prompt, index và output

### 19.1. Một tài liệu Internal có thể trở nên Restricted sau ingest

Một RAG index đã ingest document v3; document v4 được cập nhật với thông tin khách hàng nhưng nhãn không review. Nếu retrieval policy chỉ kiểm nhãn document cũ, assistant có thể trích dữ liệu cho users không đủ quyền.

### 19.2. Các đại diện cần kiểm

| Asset | Classification question |
|---|---|
| Source documents | Có PII/secrets hoặc changing policy? |
| Extracted chunks | Chunks có raw nội dung hay metadata? |
| Embeddings | Có khả năng liên kết hoặc membership risk? |
| Vector metadata | Tenant, ACL, title, source refs có nhạy cảm? |
| Prompt templates | Có placeholders đưa raw fields không? |
| Tool calls | Có gọi API/export vượt authorized scope? |
| Conversation history | Được lưu/đồng bộ/retained ở đâu? |
| Model evaluation data | Real prompt/expected answer hay synthetic? |
| Vendor training/log copies | Điều khoản và downstream processors? |
| Cached responses | Output có phản ánh classification mới? |

### 19.3. Nhãn đúng chưa đủ, retrieval phải kiểm quyền

Một vector index gắn label Confidential nhưng tìm kiếm vẫn trả snippets của tenant B cho user A là **authorization failure**, không đơn thuần classification. Review phải kiểm control propagation cùng row-level ACL và filtering có source lineage/trusted identity.

### 19.4. Không coi “anonymized prompt” chỉ vì đã xóa tên

Prompts có thể chứa stable account IDs, timestamps, location combinations hoặc free text gợi lại người thật. Cần review linkage và purpose/recipient; ưu tiên approved tool, scoped context, synthetic examples và data minimization trước egress.

### 19.5. Khi phát hiện nhãn cũ trong RAG

1. Restrict retrieval paths theo authority nếu có exposure risk.
2. Xác định source versions và derived chunk/index references.
3. Re-evaluate classification trên source và derivatives.
4. Cập nhật ACL/filtering, reindex/invalidate cached outputs theo requirement.
5. Review vendor prompt/log retention và existing copies.
6. Test unauthorized user/tenant queries bằng synthetic fixtures.
7. Ghi outstanding unknowns, không tuyên bố model đã “quên” dữ liệu vì index được xóa.

### 19.6. Model training data không phải một file có thể xóa là xong

Xóa training extract có thể giảm raw data copies nhưng không chứng minh dữ liệu không ảnh hưởng model weights. Cần separate model privacy assessment và legal/contract evaluation theo risk. Classification review nên đưa **model artifact, data provenance và output exposure** vào scope một cách có căn cứ.

## 20. Retention/deletion: nhãn sai có thể làm giữ quá lâu hoặc xóa sai

### 20.1. Hai kiểu sai đối nghịch

**Overretention:** Nhãn/owner/purpose cũ khiến data vô tình được giữ lâu hơn approved retention và sao sang backups/analytics. **Premature deletion:** Một hồ sơ thuộc hold hoặc audit nghĩa vụ nhưng bị đổi nhãn/retention type sai, làm pipeline xóa sớm. Review classification phải liên kết retention policy owners và decision evidence, không tự xác định retention duration chỉ từ label.

### 20.2. Data purpose đổi nhưng review không chạy

Một contact list ban đầu cần cho support bị chuyển dùng marketing; người dùng có thể nghĩ vì classification vẫn Internal nên mọi reuse hợp lệ. **Classification không cấp purpose authorization.** Review khi purpose thay đổi nên tạo riêng purpose/recipient/legal assessment và control changes.

### 20.3. Bảng quyết định

| Review finding | Điều cần xử lý | Điều không tự suy |
|---|---|---|
| Nhãn tăng do PII | Access/masking/DLP kiểm lại | Mọi bản copy đã được bảo vệ |
| Nhãn giảm sau true anonymization | Document transformation evidence | Mọi historical copy đều anonymous |
| Purpose kết thúc | Retention/deletion eligibility review | Xóa ngay mọi backups |
| Legal hold được áp | Restricted retention, access review | Ai cũng được đọc |
| Subject deletion approved | Copies/recipient/restore ledger | Chỉ source row cần xóa |
| Vendor contract hết hạn | Recipient/export/deletion workflow | Provider đã xóa backups |
| Source migrate | Label/retention propagation tới target | Retention reset ngày migrate |
| Snapshot restore | Current classification, ACL, deletion ledger | Old labels còn hiệu lực |

### 20.4. Tác động tới metrics

Một báo cáo `expired_sensitive_copies=0` có thể là sai vì các source chưa được review và không được phân loại sensitive. Đo quality/coverage của classification inventory cùng retention eligibility. Không xem “zero unapproved copies” là chắc chắn khi label coverage thấp.

### 20.5. Có legal hold không có nghĩa bỏ review

Một source bị hold có thể vẫn được truy cập quá rộng; phải review classification, effective permissions, encryption, retention và evidence scope để giữ đúng. Không dùng hold như lý do giữ full raw data ở public bucket.

## 21. Backups, migration và restore: review không được dừng ở live database

### 21.1. Tại sao backup làm khó classification review?

Snapshots thường phản ánh state tại thời điểm tạo và mang labels/ACL versions cũ. Một dữ liệu nguồn đã được nâng nhãn hoặc subject đã bị xóa có thể vẫn tồn tại trong backup đến retention expiry. Review source hiện tại không tự cập nhật plaintext/object metadata bên trong historical snapshot.

### 21.2. Khi migration thay schema và purpose

Legacy CRM có field chứa contact/identity, target CRM chỉ nhận một phần. Review cần xác định:
- Source categories/labels nào được giữ, bỏ hoặc transform.
- Target data classifications theo contract.
- Retention clocks/holds có được propagate không.
- Historical versions/copies có còn active?
- QA/test clones từ legacy có được kiểm soát?
- Old APIs, data exports, CDC streams có còn consumer?
- Restore có thể reintroduce deleted records hoặc labels cũ không?

### 21.3. Restore gate minh họa

~~~text
Backup restored to isolated quarantine
  -> identify snapshot time and inherited old classification
  -> compare with current policy, catalog and deletion ledger
  -> recompute effective label / access / purpose restrictions
  -> verify tenant authorization and masking
  -> prevent replay of deleted subjects or unauthorized copies
  -> enable only approved target workloads
  -> register new restored copy and approved retention/TTL
~~~

Không tự coi old snapshot `Public` là quyền phục vụ public khi hiện tại nó chứa sensitive data hoặc policy đã đổi.

### 21.4. Không giữ QA clone vì “chỉ là bản test”

Một production-derived QA dataset có thể thiếu nhãn và bị xem synthetic. Classification review phải xem data provenance, linkability, storage, access, retention. Dùng synthetic-first; nếu production-derived exception cần phê duyệt và cleanup evidence.

### 21.5. Không xóa backup chỉ vì nhãn tăng

Nhãn Restricted có thể yêu cầu controls nghiêm hơn, không đồng nghĩa mọi backup phải xóa trái DR/records obligations. Review classification có thể kích hoạt restricted restore rights, retention policy review và eventual disposition, không thay legal/DR approvals.

## 22. Cơ chế xử lý nhãn UNKNOWN/STALE trong hệ thống

### 22.1. State machine phải phân biệt kết quả kỹ thuật

| State | Ý nghĩa | Quy tắc minh họa |
|---|---|---|
| `UNCLASSIFIED` | Asset mới chưa có nhãn | Register owner và restrict high-risk egress |
| `PROVISIONAL` | Nhãn tạm từ heuristics | Dùng conservative handling, request review |
| `REVIEW_REQUIRED` | Material trigger đã xảy ra | Chặn risky changes theo risk policy |
| `IN_REVIEW` | Đang thu evidence | Không cho downgrade tự động |
| `APPROVED` | Decision có thẩm quyền cho asset version | Áp controls và theo dõi triggers |
| `STALE` | Review không còn phù hợp version/current risk | Re-evaluate |
| `CONFLICTED` | Hai systems gắn nhãn khác | Resolve authority, restrictive interim profile |
| `PROPAGATION_PENDING` | Catalog đã cập nhật, consumers chưa | Đặt incomplete assurance |
| `REMEDIATION_PENDING` | Label đúng, exposure/copies còn sai | Incident/data-copy action |
| `RETIRED` | Asset đã hết use, disposition workflow | Không tự là physical erased |

### 22.2. Unknown không có nghĩa auto-Restricted mọi nơi một cách vô thời hạn

Đặt policy interim handling theo contextual risk và business criticality. Hệ thống có thể hạn chế public/export và cho đọc nội bộ có audit, trong khi owner review khẩn. Nếu mọi resource unknown bị khóa không có đường resolve, team có thể tạo shadow exports. **Bảo thủ nhưng khả dụng, có trách nhiệm và review deadline** là mục tiêu.

### 22.3. Trust boundaries quan trọng hơn tin user-set label

Một upload API có field `classification:"public"` do client gửi không được xem là authoritative. Cần validate against source data, actor authorization, recipient policy và server-side classification decision. User có thể đề xuất nhãn, không tự cấp quyền downgrade ngoài authorization.

### 22.4. Conflict resolution

Nếu catalog nói Internal, DLP nói Confidential và vendor says Restricted, không chỉ lấy nhãn vừa đến sau cùng. So sánh evidence, taxonomy versions, data categories, source scope, whether DLP false positive và policy authority. Trong lúc chưa giải quyết, áp handling đủ bảo vệ theo risk và escalate; tránh override câm lặng.

### 22.5. Không được xóa historical decision khi quyết định mới có hiệu lực

Review evidence cần audit trail và policy version để giải thích “tại sao hôm trước file Public, hôm nay Confidential”. Khi một public link đã tồn tại trong khoảng cũ, historical state quan trọng cho incident impact assessment.

## 23. Policy as code: ngăn anti-pattern ở điểm ra quyết định

~~~yaml
classification_review_policy:
  policy_id: review-data-classification
  version: 2026-11-30-v1
  owner: data-governance
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  asset_requirements:
    asset_ref: required
    source_provenance: required
    classification_taxonomy_version: required
    owner_and_purpose_ref: required
    review_state: required
    reviewed_asset_version_ref: required_if_approved
    evidence_ref: required_for_risky_decisions
    retention_and_recipient_refs: linked_not_inferred_from_label

  triggers:
    - schema_or_content_material_change
    - new_sensitive_data_category_or_discovery
    - source_or_lineage_change
    - new_join_or_derived_data_product
    - new_public_or_external_recipient
    - new_processing_purpose_or_ai_use
    - new_export_or_bi_access_surface
    - retention_hold_or_contract_change
    - restored_snapshot_or_migration
    - dlp_alert_or_incident_classification_mismatch
    - periodic_risk_based_review_due

  interim_handling:
    unclassified_or_unknown: restrict_high_risk_exports_and_assign_owner
    review_required: preserve_or_strengthen_effective_controls
    conflicted: require_authorized_resolution
    stale: deny_unapproved_downgrade_and_escalate
    availability_exception: scoped_time_limited_audited

  approvals:
    data_owner: required
    review_high_risk_downgrade: independent_privacy_security_review
    public_release: requires_approved_purpose_and_version
    no_review_by_untrusted_client_input: true
    decisions_record_asset_and_policy_versions: true

  propagation:
    consumers:
      - api_response_policy
      - database_iam_and_rls
      - masking_and_redaction
      - exports_and_bi
      - cloud_object_metadata_and_links
      - dlp_and_egress
      - ai_rag_and_prompt_ingestion
      - retention_and_deletion
      - backups_restore_and_qa_copies
    verification_per_consumer: required
    failures_state: propagation_pending
    downstream_external_copies: track_unknowns

  evidence:
    use_protected_metadata_refs: true
    raw_customer_payload_in_notifications: prohibited
    show_review_scope_and_effective_date: true
    all_deleted_or_all_safe_claim_without_evidence: prohibited

  change_control:
    taxonomy_revision: require_mapping_tests
    new_sensitive_field: trigger_schema_contract_tests
    review_deadline: defined_by_risk_policy
    review_owner_missing: escalation
    historic_decision_history: immutable_or_audited
    publication_reports_include_coverage_and_staleness: true
~~~

Đây là **cấu trúc policy minh họa**, không phải bộ quy tắc có thể chạy sẵn trong một DLP/data catalog vendor. Triển khai cần authoritative asset registry, policy engine, connectors, IAM enforcement, review workflow và tests; không chỉ thêm YAML rồi xem mọi dữ liệu đã được kiểm soát.

### 23.1. Không dùng label làm thẻ toàn năng

`classification=Restricted` không tự xác định lawful purpose, legal hold, allowed recipients hay data subject deletion result. Policy phải truy vấn các decision sources liên quan, không suy tất cả từ một enum.

### 23.2. Định nghĩa downgrade nghiêm ngặt

Auto-upgrade theo high-confidence sensitive discovery có thể hợp lý như **temporary handling** theo risk policy. Nhưng downgrade từ Restricted xuống Public cần proof of transformation, reidentification assessment, output exact version, approved audience và independent review thích hợp. Không dùng một nút `make_public=true` tự do.

### 23.3. Exception có hạn

Một nghiệp vụ critical cần export trong lúc catalog outage có thể dùng time-bound, scoped, audited exception với authority. Exception không được trở thành permanent `ignore_classification_review=true`. Dashboard cần theo dõi số exceptions còn active và đã hết hạn.

## 24. Data review register và SQL để phát hiện backlog

### 24.1. Lược đồ metadata PostgreSQL minh họa

~~~sql
-- Mẫu dùng opaque IDs; không phải migration schema production.
CREATE TABLE classification_assets (
  asset_ref text PRIMARY KEY,
  asset_version_ref text NOT NULL,
  source_provenance_ref text NOT NULL,
  classification text NOT NULL,
  taxonomy_version text NOT NULL,
  owner_ref text,
  purpose_ref text,
  review_state text NOT NULL,
  reviewed_asset_version_ref text,
  last_reviewed_at timestamptz,
  next_review_due_at timestamptz,
  effective_handling_profile text NOT NULL,
  updated_at timestamptz NOT NULL
);

CREATE TABLE classification_review_cases (
  review_ref text PRIMARY KEY,
  asset_ref text NOT NULL REFERENCES classification_assets(asset_ref),
  detected_asset_version_ref text NOT NULL,
  trigger_code text NOT NULL,
  proposed_classification text,
  review_state text NOT NULL,
  reviewer_ref text,
  decision_reason_code text,
  decision_policy_version text,
  evidence_ref text,
  opened_at timestamptz NOT NULL,
  decided_at timestamptz
);

CREATE TABLE classification_propagation_targets (
  review_ref text NOT NULL REFERENCES classification_review_cases(review_ref),
  consumer_ref text NOT NULL,
  expected_handling_profile text NOT NULL,
  propagation_state text NOT NULL,
  verified_at timestamptz,
  evidence_ref text,
  PRIMARY KEY (review_ref, consumer_ref)
);
~~~

Schema này phục vụ bài học. Cần thêm ownership, RLS/tenant filtering, identity mapping, immutable decision history và retention/audit, tùy architecture. `reviewed_asset_version_ref` phải được cập nhật theo approved decision, không đặt bằng current version trước khi review.

### 24.2. Tìm asset review đã stale

~~~sql
SELECT
    asset_ref,
    classification,
    review_state,
    asset_version_ref,
    reviewed_asset_version_ref
FROM classification_assets
WHERE review_state <> 'approved'
   OR reviewed_asset_version_ref IS DISTINCT FROM asset_version_ref
   OR owner_ref IS NULL
   OR (
     next_review_due_at IS NOT NULL
     AND next_review_due_at < TIMESTAMPTZ '2026-12-01 00:00:00+00'
   );
~~~

Đây là **review candidate query**, không phải xác nhận asset sai nhãn: version mismatch có thể nonmaterial, owner có thể được ánh xạ ở registry khác. Với production, dùng trusted data cutoffs, policy trigger metadata và type-specific criteria.

### 24.3. Tìm propagation chưa hoàn tất

~~~sql
SELECT
  r.review_ref,
  r.asset_ref,
  COUNT(*) FILTER (
    WHERE p.propagation_state <> 'verified'
  ) AS unverified_consumers
FROM classification_review_cases r
LEFT JOIN classification_propagation_targets p
  ON p.review_ref = r.review_ref
WHERE r.review_state = 'approved'
GROUP BY r.review_ref, r.asset_ref;
~~~

Nếu không có hàng nào trong `classification_propagation_targets`, `COUNT(*) FILTER` có thể = 0 dù chưa lập inventory consumers. **Không xem 0 pending là success nếu expected targets chưa được khai báo**. Cần so against required consumers trong data catalog/policy, kiểm missing-target coverage.

### 24.4. Đừng query raw records để đo review

`review_count` và `stale_label_count` lấy từ metadata. Nếu cần content detection quality, dùng approved protected scanners và summary signals; không đưa PII samples vào SQL analytics exports hoặc metrics labels.

### 24.5. Audit quyết định

Một state update `approved` không đủ nếu không có reviewer, policy version, asset version, timestamp, reasoning và evidence. Dùng append-only history hoặc snapshot strategy để tái tạo decisions; current-row tables không tự mô tả historical exposure.


## 25. Metrics: review coverage, stale labels và chất lượng kết luận

### 25.1. Không đo mỗi số lượng labels

Một tổ chức có 100% assets gắn nhãn nhưng 30% nhãn được quyết định trước khi schema/lineage/recipient thay đổi, 20% không có owner và 10% public links chưa kiểm. Chỉ số `label_coverage=100%` không nói gì về mức tin cậy của các nhãn đó.

### 25.2. Các chỉ số quan trọng

| Metric | Đơn vị | Ý nghĩa | Cạm bẫy |
|---|---|---|---|
| `classified_asset_coverage` | % known assets có nhãn | Kiểm sự hiện diện metadata | Không đo độ đúng |
| `reviewed_current_asset_coverage` | % eligible assets có approved review đúng current version | Độ mới quyết định | Denominator inventory phải đầy đủ |
| `unreviewed_sensitive_assets` | Count | Assets nhạy cảm chưa có review hợp lệ | Scanner missing categories |
| `stale_classification_count` | Count | Nhãn bị trigger/material version mismatch | Trigger false positives |
| `classification_owner_missing` | Count | Assets thiếu người chịu trách nhiệm | Owner mapping stale |
| `review_backlog` | Count | Cases pending | Hệ classification có thể ít phát hiện |
| `review_lag` | Time | Từ trigger tới decision | Cần severity/risk context |
| `classification_change_count` | Count | Label changes | Tăng có thể là kiểm soát tốt hơn |
| `critical_downgrade_requests` | Count | Các yêu cầu downgrade rủi ro cao | Không tự là malicious |
| `propagation_pending_count` | Count | Consumers chưa nhận/xác minh label mới | Required-target inventory gaps |
| `unexpected_public_sensitive_assets` | Count | Mismatch nhãn/permission nghiêm trọng | Coverage của public-share scanner |
| `data_copy_review_gap_count` | Count | Known copies thiếu current handling metadata | External replicas unknown |
| `review_exception_age` | Time | Exception tạm còn lâu | Policy-driven SLA |
| `classification_disagreement_count` | Count | Scanner/catalog/vendor có mâu thuẫn | Không biết bên nào đúng |
| `post_review_incident_rate` | Scope-aligned rate | Vẫn xảy ra lỗi sau review? | Không đo causality đơn giản |
| `sensor_inventory_coverage` | % known targets | Có bao phủ nơi dữ liệu nằm? | Unknown shadow copies |

### 25.3. Công thức review coverage

\[
\text{CurrentReviewCoverage}
=
\frac{\text{eligible known assets reviewed for current material state}}
{\text{all eligible known assets in declared inventory scope}}
\times 100\%
\]

Cần định nghĩa:
- Eligible assets là gì; data assets cũ đã disposed có thuộc denominator không?
- Review current material state là thế nào khi schema version đổi nhưng không ảnh hưởng sensitivity?
- Scope bao gồm cloud accounts, SaaS workspaces, logs, databases, on-prem assets nào?
- Unknown inventory có được báo riêng không?
- Khi denominator = 0, trả N/A thay vì tự 100%.

### 25.4. Một nhãn không bị đổi không phải bằng chứng review thất bại

Một asset Confidential có thể được review năm nay và **giữ nguyên nhãn**, đó là outcome hợp lệ. Không đặt KPI “mỗi năm phải đổi 20% nhãn” hoặc “review success = số nhãn nâng cấp”.

### 25.5. Review count tăng có thể là tin tốt

Nếu team phát hiện nhiều assets chưa phân loại, số stale reviews và incidents có thể tăng sau khi cải thiện coverage. Cần xem **detection coverage, confidence, risks resolved, access outcomes**, không đánh giá người review kém chỉ vì số ticket tăng.

### 25.6. Prometheus/OpenTelemetry minh họa

~~~text
# Số liệu và labels đều là ví dụ, không phải dữ liệu thực.
classification_assets_known{environment="prod",asset_class="dataset"} 1200
classification_assets_reviewed_current{environment="prod",asset_class="dataset"} 950
classification_assets_review_required{classification_band="confidential"} 120
classification_assets_unowned{asset_class="object_storage"} 32
classification_review_backlog{trigger_class="new_sensitive_field"} 16
classification_propagation_pending{consumer_class="export"} 5
classification_sensitive_public_exposure_candidates{environment="prod"} 2
classification_review_events_total{outcome="approved_unchanged"} 84
classification_review_events_total{outcome="approved_upgrade"} 18
classification_review_events_total{outcome="approved_downgrade"} 3
classification_inventory_last_success_timestamp_seconds{provider_class="cloud"} 1796000000
classification_inventory_scan_errors_total{provider_class="saas",reason="permission_denied"} 2
~~~

Tránh raw asset IDs, object key có PII, customer emails, full URLs, review case refs và recipient identifiers trong metric labels. Dùng bounded dimensions; protected drilldown trong registry có RBAC.

### 25.7. Dashboard có thể trình bày

- Review coverage và known inventory gaps.
- Stale/unreviewed assets theo classification, source, owner và purpose.
- New schema/purpose/recipient triggers chưa xử lý.
- High-risk Public/Confidential mismatches.
- Median/percentile time-to-review theo severity, không che tail rủi ro cao.
- Propagation success per consumer và verification pending.
- External recipient/vendor copies còn unknown.
- Downgrade approval history và expired exceptions.
- DLP/incident findings linked to classification errors.
- Retention/deletion decisions blocked vì unknown classification.
- Last successful scans/data cutoff/policy version.

Dashboard không được mặc nhiên cho mọi người xem raw assets của tenants khác hoặc tên nhân viên đã mắc lỗi.

## 26. Từ anti-pattern tới remediation roadmap theo giai đoạn

### 26.1. Không thể sửa bằng một batch “set tất cả Restricted”

Một batch thay labels mà không có review có thể làm dịch vụ ngừng hoạt động, shadow export tăng và không sửa nguyên nhân. Dù interim restrictive handling có ích với risk cao, cần **owner decisions, trusted lineage và tests** để tránh classification quá rộng hoặc sai.

### 26.2. Bốn giai đoạn

| Giai đoạn | Mục đích | Deliverable |
|---|---|---|
| Discover | Tìm unlabeled/stale/unknown assets và current recipients | Inventory có coverage/unknowns |
| Prioritize | Đánh giá risk, exposed paths và material changes | Risk-ranked review backlog |
| Decide | Review evidence, classification/purpose/handling | Versioned approved decision |
| Enforce/verify | Propagate controls, cleanup copies và test | Per-target evidence + follow-ups |

### 26.3. Phase A — Baseline và containment

1. Tìm assets với label unknown/stale, thiếu owner hoặc public permissions.
2. Xác định sensitive contents/tenants/recipients qua metadata/safe discovery.
3. Triage ngay các đường public/active egress có rủi ro cao.
4. Áp interim restrictive controls theo quyền và incident process.
5. Ghi unknowns, coverage và người chịu trách nhiệm.
6. Không tự xóa raw data hoặc tắt service critical khi chưa kiểm obligations/dependencies.

### 26.4. Phase B — Thiết kế review contract

- Taxonomy version và handling matrix.
- Material triggers theo source/schema/purpose/recipient.
- Owner/steward workflow và independent approval khi downgrade.
- Evidence schema và protected review history.
- Policy change/exception governance.
- Integration mapping tới IAM, API/masking, DLP, retention và copy registry.

### 26.5. Phase C — Automated discovery và workflow

Dùng catalog events, schema registry, DLP signals, CI checks, vendor integration changes để mở review cases; classifier đề xuất chứ không tự quyết mọi vấn đề. Giữ queue dedup, idempotency, review deadlines và backlog metrics. Không tạo full copies để scan nếu metadata/sampling theo policy đủ.

### 26.6. Phase D — Enforce và verify

Sau decision:
- Update authoritative catalog và effective handling.
- Revalidate API/CSV/BI outputs; field/row allowlists.
- Propagate controls tới object version, search, AI/RAG và data products.
- Restrict public/external grants không còn approved.
- Review retention, legal hold, subject deletion implications.
- Track existing downstream copies, recipient confirmations và restore gates.
- Test with synthetic fixtures và capture per-target evidence.

### 26.7. Khắc phục hàng loạt phải có giới hạn

Có thể xử lý theo assets/cohorts/owners ưu tiên, nhưng mỗi batch cần exact scope, monitoring và stop conditions. Không auto-relabel mọi `.csv` là Public hoặc mọi `.pdf` là Restricted. Tối ưu để **giảm stale labels có risk thực**, không chạy chiến dịch đổi nhãn chỉ để đạt KPI.

## 27. Runbook khi phát hiện nhãn sai gây exposure

### 27.1. Kịch bản khởi phát

DLP phát hiện file được label Public có full customer contacts và public share link. Không biết file đã bị tải về chưa; object có nhiều versions, BI dashboard đang embed preview, vendor connector nhận link.

### 27.2. Quy trình phản ứng

~~~text
Unexpected sensitive content under low classification
  -> validate signal and source identity/tenant scope
  -> assess current effective audience and data categories
  -> contain active exposure under approved incident authority
  -> preserve minimal protected evidence
  -> open classification review and incident case if applicable
  -> correct label with owner/policy-version decision
  -> deploy IAM/masking/egress/export/retrieval corrections
  -> inventory object versions, downloads, recipients, caches
  -> reconcile retention/hold/deletion obligations
  -> verify controls and record residual unknowns
  -> update trigger detection and regression tests
~~~

### 27.3. Điều phải xác minh ngay

| Câu hỏi | Vì sao quan trọng |
|---|---|
| Nhãn cũ bắt nguồn từ ai/system nào? | Root cause |
| Content/version nào chứa PII? | Impact window |
| Link có public thực không? | Effective access |
| Có delivery/download logs không? | Evidence quality |
| Data categories, affected tenants là gì? | Severity, obligations |
| Có derived copies/BI/search không? | Scope vượt source |
| Có vendor/subprocessor không? | External follow-up |
| Có retention/hold không? | Safe disposition |
| DLP đã block hay chỉ alert? | Không tự suy no leak |
| Nhãn mới đã propagate tới đâu? | Enforcement completion |

### 27.4. Không tự động nói “đã có breach” từ một regex match

Regex PII detector có false positives; cần xác minh content/provenance và recipients. Nhưng cũng không trì hoãn containment khi file thực sự restricted đang public. Incident classification và legal notification decisions độc lập với việc đổi catalog label.

### 27.5. Không lạm dụng quyền xóa

Khi public object chứa confidential data, revoke access có thể giảm exposure, nhưng xóa object đang hold/DR hoặc thuộc tenant B ngoài scope có thể gây mất dữ liệu. Xử lý access và retention/deletion thành workflows riêng, có approval.

### 27.6. Khi review phát hiện nguồn không sai nhưng derivative sai

Ví dụ raw CRM được label Confidential đúng; report công khai vốn chỉ aggregate đã thêm raw drill-through. Phải sửa classification **của derived output và execution path**, không tự nâng nhãn toàn source rồi xem đã chữa xong lỗi. Root cause có thể là export contract hoặc BI privilege.

### 27.7. Kết thúc trung thực

Có thể kết luận: “Nhãn file v8 đã được nâng và public link đã thu hồi, API/BI policies đã kiểm; còn external downloaded copies chưa đủ evidence nên case copy reconciliation vẫn mở.” Không viết “100% mọi dữ liệu đã an toàn” nếu còn unknowns.

## 28. Synthetic lab: tự quan sát classification drift mà không dùng dữ liệu thật

### 28.1. Mục tiêu lab

Người học cần nhận biết khi schema/content đổi thì classification review phải chạy, nêu đúng owner và scope, không tự downgrade khi đã mask, và kiểm sau khi review labels được áp ở các output paths. Mọi dữ liệu đều synthetic và môi trường được cô lập.

### 28.2. Dataset v1 — public approved aggregates

~~~yaml
dataset:
  ref: DATASET-TEST-CAMPAIGN
  version: v1
  source_provenance: synthetic
  classification: public
  review_state: approved
  columns:
    - week_bucket
    - campaign_name
    - aggregate_impressions
  audience: approved_public
  no_raw_subjects: true
~~~

### 28.3. Dataset v2 — thêm thông tin liên kết

~~~yaml
dataset:
  ref: DATASET-TEST-CAMPAIGN
  version: v2
  source_provenance: generated_synthetic_with_sensitive_shape
  classification: public
  review_state: review_required
  columns:
    - week_bucket
    - campaign_name
    - aggregate_impressions
    - synthetic_customer_ref
    - synthetic_contact_email
  distribution:
    export_job: paused_pending_review
    public_dashboard: restricted_in_sandbox
  trigger:
    - schema_new_contact_category
    - risk_of_linkable_individual_records
  expected_decision:
    do_not_reuse_v1_public_approval: true
    evaluate_classification_and_output_contract: true
~~~

Nội dung là synthetic nhưng mô phỏng **hình dạng và lineage của dữ liệu có thể nhận diện**. Trong hệ thật, classification phụ thuộc provenance/actual data, không coi mọi test email là personal data thật.

### 28.4. Bài tập từng bước

1. Đọc v1 và v2, chỉ ra material changes.
2. Giải thích vì sao v1 approval không đủ cho v2.
3. Dựng review case và xác định owner.
4. Đề xuất handling trong khi review pending.
5. Chọn cách tạo public-safe aggregate không chứa stable IDs/contacts.
6. Đánh giá reidentification/small cohorts trước downgrade.
7. Cập nhật policy versions và evidence refs.
8. Verify output JSON/CSV/dashboard không có synthetic private marker.
9. Test access tenant A/B nếu data nhiều tenant.
10. Giả lập object versions: v1 public, v2 restricted; kiểm current và historical exposure.
11. Giả lập provider `202 Accepted` khi xóa test object: state phải pending.
12. Giả lập scanner không thấy file do thiếu IAM: unknown, không safe.
13. Đánh giá QA clone và logs chứa v2 marker.
14. Viết report nêu đúng những gì verified và pending.

### 28.5. Bài code review: nguy cơ trả toàn entity

~~~java
// Pseudocode cho bài tập, không có database production.
record ExportRequest(String purposeRef, String recipientRef, String tenantRef) {}

ExportResponse exportCampaign(ExportRequest request, AuthContext auth) {
    requireTrustedTenantAndPurpose(auth, request);
    AssetDecision decision = classificationRegistry.requireCurrentApprovedDecision(
        "DATASET-TEST-CAMPAIGN", "v2");

    requireApprovedRecipientAndHandling(decision, request.recipientRef());

    // Chỉ chọn các trường đã nằm trong contract.
    return aggregateReportWithApprovedFields(
        request.tenantRef(), decision.approvedOutputContractRef());
}
~~~

Đây là mô hình ý tưởng: cần server-side authz, trusted request processing, query-level minimization và tests. Không tự coi `classificationRegistry.requireCurrentApprovedDecision` là thành phần có sẵn của Spring Boot.

### 28.6. Tiêu chí pass lab

| Tiêu chí | Kết quả mong đợi |
|---|---|
| Material trigger | Phát hiện field có khả năng linkable |
| Owner/governance | Có approval hợp lệ, không client-set label |
| Correct handling | Public export v2 chưa được phép trước review |
| Data minimization | Output public là aggregate đã review |
| Access | Tenant/role restriction đúng |
| Copy inventory | Old versions và exports được ghi nhận |
| Evidence | Không chứa raw customer data |
| Verification | Metadata update và access tests đều pass |
| Unknowns | Không xem provider/sensor outage là safe |
| Reflection | Nhận ra regex/synthetic false positives cần triage |

### 28.7. Không nên test bằng file khách thật

Dùng synthetic markers, fake domains và sandbox resources; không paste ảnh customer ID hoặc secret sống vào course, CI output hay chatbot. Nếu phát hiện real sensitive data trong sandbox ngoài dự kiến, chuyển incident workflow, không copy tiếp để làm ví dụ.

## 29. Ma trận kiểm thử toàn diện cho chương trình classification review

### 29.1. Review triggers và identity

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| New field contains personal contact | Schema/data category đổi | REVIEW_REQUIRED |
| Filename rename only | Identity/content unchanged | Không tự public/downgrade |
| Key reused with new object generation | Content new | Review new version |
| Content changed but schema same | New free text | Content-aware trigger |
| Source provenance changed | Synthetic → production-derived | Re-evaluate |
| New join added | Two formerly separate sources | Re-evaluate linkability |
| New AI use purpose | Ticket input to LLM provider | Purpose/recipient review |
| New vendor recipient | CRM contacts to third party | Recipient contract review |
| Unapproved public share | Anyone-link for sensitive object | Contain and review |
| Policy taxonomy revised | Old enum value retired | Version migration |
| Legal hold changed | Retention semantics altered | Records review, not auto-delete |
| Owner changed | Prior decision lacks current accountability | Confirm/reassign |
| Review past due | No trigger event detected | Scheduled review backlog |
| Data volume increases | Cohort now highly granular | Contextual risk review |
| New external region | Residency/contract scope change | Review |
| Source version unknown | Catalog stale | Restrictive pending/unknown |
| Unsupported content type | Scanner cannot inspect image/PDF | Coverage gap |
| Duplicate trigger events | Same material change repeated | Idempotent case handling |
| Out-of-order version event | Old label update arrives late | Current version dominates |
| Malicious client-set Public label | User has no review authority | Reject |

### 29.2. Classification decisions và governance

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Existing Confidential reviewed unchanged | Evidence supports label | Valid approved review |
| Downgrade from Restricted to Public | No independent approval | Block |
| Auto-downrank after regex negative | Free text unseen | Block/no automatic downgrade |
| Proposed upgrade from sensitive signal | High confidence | Safe handling + review |
| False PII match synthetic fixture | Authorized test dataset | Review false positive with evidence |
| No owner | Asset sensitive | Escalate, not auto-approve |
| Self-approved high-risk exception | Same requester/reviewer | Reject |
| Review of stale version v3 | Current asset v8 | Re-evaluate v8 |
| Decision lacks evidence | Public release requested | Reject/require approval |
| Conflicting catalog/vendor labels | No authoritative resolution | CONFLICTED |
| Expired exception | External share still active | Revoke/review |
| Legal hold present | Asset purpose ended | Retain restricted, don't delete |
| Handling restriction mismatch | Label Confidential, public ACL | Fail control verification |
| No approved recipient | Export to unknown domain | Deny/escalate |
| Contract purpose no longer valid | Same data/recipient | Reassess |
| Effective access still broad | Label upgraded | Remediation pending |
| Review completion but consumers unknown | Propagation no targets | Coverage failure |
| Unsupported legal interpretation | Rules not clarified | Privacy/records escalation |

### 29.3. API, storage, pipeline và AI regressions

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| New ORM field auto-serialized | Sensitive column added | DTO allowlist test fails |
| Tenant A reads B | RLS/authorization missing | Deny, not merely mask |
| Error log includes contact | Exception path | Sanitization test fails |
| CSV export includes raw phone | UI masks but export not | Fail |
| Kafka event loses label | Consumer treats Public | Propagation gap |
| CDC replay old label | Newer policy exists | Reject downgrade |
| Object version v2 sensitive | Old Public tag persisted | Review, restrict |
| SaaS copies absent catalog | Vendor sync known | External inventory gap |
| Public CDN cached copy | Link already revoked | Copy/exposure follow-up |
| BI small cell | Group size=1 | Risk review |
| RAG chunk returns tenant B | Retrieval ACL missing | Deny and incident |
| AI prompt to unapproved provider | Internal user sends restricted | Egress control test fails |
| Embeddings keep linkable metadata | Source was masked | Review derivative |
| QA clone from production | Label synthetic claimed | Provenance test fails |
| Restore old snapshot | ACL and classification stale | Current policy restore gate |
| Backup legal-held | User tries erase because label changed | Protect hold |
| Deletion API 202 | Accepted, not verified | Pending |
| Search index still accessible | Source label updated | Remediation incomplete |
| Vendor acknowledged label change | Subprocessor copies unknown | Partial evidence |
| New sensor permission denied | Discovery count drops | Coverage alert |
| Audit trail overwritten | Historical label lost | Fail traceability |

### 29.4. Reporting, privacy và negative tests

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Label coverage 100%, reviewed 60% | Dashboard says all safe | Reject claim |
| Review current version changed | Event received late | Staleness updated |
| Zero pending due no consumers registered | Inventory incomplete | Not verified |
| Multiple tenants share asset | Group counts double global | Distinct asset metric |
| Raw email in metrics label | PII/high cardinality | Reject |
| Untrusted review webhook | Forged approved event | Reject |
| Same review decision resent | Duplicate callback | Idempotent |
| Last scanner success old | Dashboard shows fresh | Stale warning |
| Scanner outage counts as zero risk | No observations | Unknown |
| Fake public file used in test | No real customer | Synthetic-only |
| Reviewer accesses raw production file without need | Evidence collection overbroad | Minimize/escalate |
| Historic downgrade deleted | Exposure trace missing | Append-only history |
| View without authorization | Tenant A sees B review | Deny |
| Review backlog age high | No owner escalation | Process failure |
| Scorecard punishes number of upgrades | Wrong incentive | Risk-context metrics |
| Report says no incident | DLP lacks channel coverage | Qualified statement |
| Post-review link still public | Label changed only | Fail enforcement gate |
| Disposition claim all copies gone | Vendor backups pending | Fail overclaim |
| Auto-delete on label change | Shared DR snapshot under hold | Block |
| Policy update and old JIT hint | UI still says Public | Change-release test fails |

### 29.5. Synthetic fixture

~~~yaml
classification_review_test_fixture:
  environment: isolated-learning-test
  taxonomy_version: classification-v4
  assets:
    - asset_ref: TEST-PUBLIC-V1
      asset_version_ref: v1
      classification: public
      review_state: approved
      source_provenance: generated_synthetic
    - asset_ref: TEST-PUBLIC-V2
      asset_version_ref: v2
      classification: public
      review_state: review_required
      trigger: sensitive_shape_field_added
      expected_effective_handling: restrict_external_export
    - asset_ref: TEST-CONFIDENTIAL-V3
      asset_version_ref: v3
      reviewed_asset_version_ref: v3
      classification: confidential
      review_state: approved
      external_copies:
        - vendor_copy_pending_confirmation
    - asset_ref: TEST-UNKNOWN
      asset_version_ref: v1
      classification: unknown
      review_state: unreviewed
      owner_ref: null

  tenants: [TENANT-TEST-A, TENANT-TEST-B]
  simulated_controls:
    - api_field_projection
    - cloud_public_access_policy
    - bi_export
    - dlp
    - rag_retrieval_acl

  expected:
    v2_public_approval_reused: false
    v1_material_review_valid_for_v2: false
    unknown_asset_treated_public: false
    downgrade_without_authority: false
    cross_tenant_read_allowed: false
    source_label_change_erases_vendor_copy: false
    no_real_customer_values_used: true
    scoped_evidence_required: true
    late_provider_ack_implies_everything_safe: false
~~~

### 29.6. Điều kiện đạt kiểm thử

Không chỉ kiểm unit review-case logic; bắt buộc test **runtime handling** ở API/export/BI/RAG/cloud share, copy inventory, record retention, restore replay và authentic approval. Không phát hành policy mới nếu các critical paths còn dùng stale label mà không có remediation hoặc exception được quản trị.

## 30. Case study: file “Public” trở thành kho dữ liệu khách hàng đa tenant

### 30.1. Bối cảnh

Một nền tảng thương mại có hai tenants A/B. Nhóm marketing lưu một file báo cáo campaign aggregate, được approved Public. Sau một sprint, pipeline BI mới thêm customer references, email và free-text support metadata. File vẫn cùng key trong cloud object storage, dashboard đang public embed, AI document assistant index file và export job gửi tới vendor campaign analysis.

~~~mermaid
flowchart TD
  A["CRM/support data tenants A/B"] --> B["BI transformation v1/v2"]
  C["Public marketing aggregates"] --> B
  B --> D["Cloud object campaign-report.csv"]
  D --> E["Public dashboard/CDN"]
  D --> F["RAG chunks & vector metadata"]
  D --> G["Vendor SaaS export"]
  D --> H["Downloadable CSV"]
  I["Data catalog label PUBLIC v1"] --> J["API/share policy"]
  J --> E
  K["Material schema/lineage change"] -. "review missing" .-> I
  L["DLP detects contact categories"] --> M["Review and incident triage"]
  M --> N["Restrict, relabel, propagate and reconcile"]
~~~

### 30.2. Dòng thời gian giả lập

| Mốc | Thay đổi | Hệ quả |
|---|---|---|
| T0 | Report v1 aggregate, approved Public | Hợp lệ trong scope |
| T1 | Pipeline v2 thêm IDs, emails và ticket notes | Material classification trigger |
| T2 | Không review, label v1 được kế thừa | Anti-pattern xuất hiện |
| T3 | Public dashboard/CSV tiếp tục serving v2 | Potential exposure |
| T4 | Vendor campaign tool nhận v2 | New recipient/copy |
| T5 | AI/RAG index ingest v2 | Derived copies/queries |
| T6 | DLP phát hiện contact pattern | Review + incident triage |
| T7 | Owner xác nhận v2 Confidential | Label decision |
| T8 | Public share bị restrict, exports paused, RAG reindexed | Control remediation |
| T9 | Vendor/downloaded copies còn cần xác minh | Không claim “all safe” |

### 30.3. Phân tích nguyên nhân gốc

1. Asset ID gắn theo object key, không phân biệt content versions.
2. Schema change event không tạo classification review.
3. Catalog label Public được phép propagate vô hạn.
4. Export/BI không có allowlist và purpose-aware validation.
5. Public share controls không kiểm current label version.
6. Vendor integration nhận mọi fields từ BI payload.
7. RAG indexing không re-evaluate sensitive free text.
8. Không có owner cho review trên derived data.
9. Dashboard chỉ đo `label_coverage`, không đo `reviewed_current_coverage`.
10. Review case không liên kết action về external copies.

### 30.4. Các quyết định an toàn theo từng bước

| Hạng mục | Việc nên làm | Việc không nên kết luận |
|---|---|---|
| Current public link | Restrict/revoke theo authority và kiểm effective access | Chưa chắc có download |
| Content v2 | Assess categories/tenants/lineage | Filename Public không đủ |
| Classification | Owner approve Confidential với version/evidence | DLP regex không tự là final decision |
| BI export | Field/row minimization, authorized delivery | Chỉ đổi label là đủ |
| RAG | Remove/restrict sensitive chunks, ACL tests | Model tự quên khi xóa index |
| Vendor copy | Confirm receipt, scope, retention/subprocessors | Vendor đã xóa vì source đổi nhãn |
| Object versions | Reconcile v1/v2/replicas/caches | 404 current key = all erased |
| Retention/deletion | Review purpose/holds và disposal | Xóa toàn dataset dù records hold |
| DLP incident | Distinguish signal/validated incident/disclosure | Auto “confirmed breach” |
| Final report | State verified vs pending/unknown | “100% all copies secure” |

### 30.5. Bài tập

1. Chỉ ra lúc nào nhãn v1 hết hiệu lực cho v2.
2. Xác định owner của source CRM, BI derivative và public release.
3. Lập một `classification_review_case` cho object v2.
4. Xác định tentative safe handling trong khi chưa quyết định.
5. Ghi taxonomy/version và legal/purpose metadata cần kiểm.
6. Thiết kế schema change detection cho new contact fields.
7. Viết SQL từ metadata registry để tìm reviewed version mismatch.
8. Kiểm Public/Confidential source và derived join có same classification không.
9. Viết API/export negative test cho field email/ticket notes.
10. Thiết kế tenant A/B authorization test.
11. Chỉ ra DLP alert khác confirmed data disclosure ở chỗ nào.
12. Xây phương án revoke access không phá catalog v1 public hợp lệ.
13. Tìm các copies có thể còn ở CDN, BI, RAG, vendor, downloads.
14. Nêu vì sao không thể tự xem xóa current object là physical purge.
15. Đặt review triggers cho AI provider mới và purpose marketing thay đổi.
16. Thiết kế role separation khi request Public downgrade.
17. Tạo dashboard với `reviewed_current_coverage` và propagation pending.
18. Viết report có data cutoff, confidence, unknown vendor copies.
19. Đề xuất fix ở source để field minimization trước export.
20. Xây regression tests để v3 không lặp lại anti-pattern.

### 30.6. Báo cáo minh họa

~~~yaml
classification_incident_review:
  case_ref: CASE-CLASSIFICATION-TEST-42
  asset_ref: catalog/campaign-report
  affected_asset_versions: [v2]
  formerly_approved_version: v1
  previous_classification: public
  revised_classification: confidential
  review_trigger: downstream_sensitive_contact_detection
  root_causes:
    - missing_schema_change_trigger
    - unsafe_label_reuse
    - missing_export_field_allowlist
  reviewed_by: authorized-data-owner
  policy_version: classification-v4
  effective_access_actions:
    public_link_restricted: verified
    bi_export_projection: verified
    rag_acl_and_reindex: pending
  copy_reconciliation:
    object_versions: in_progress
    vendor_active_copy: pending_confirmation
    vendor_backup_scope: unknown
    prior_downloaded_copies: unknown
  reporting:
    raw_customer_records_in_report: false
    confirmed_external_download: not_established
    all_copies_eradicated: not_claimed
~~~

### 30.7. Kết luận case study

Kết quả có thể công bố: **“Nhãn v2 đã được review và nâng, các đường public/BI đã được restrict hoặc sửa trong scope xác minh; RAG/vendor/object versions và downloaded copies còn follow-up.”** Đó là một kết luận có ích và trung thực. Không kết luận “vì update label thành công nên không có data exposure” khi đã có thời gian file nhạy cảm phục vụ ngoài scope.


## 31. Ngăn anti-pattern tái diễn: cải tiến con người, quy trình và kiến trúc

### 31.1. Không biến mỗi incident thành “nhân viên quên review”

Một hệ thống có thể yêu cầu người dùng nhớ review nhưng **không gửi thông báo khi content đổi**, không có owner, không chặn public exports khi review stale và không phân quyền review. Khi sự cố xảy ra, cần xem **quy trình/thiết kế nào khiến việc bỏ review trở nên dễ hơn việc làm đúng**.

### 31.2. Root-cause questions

- Data asset có stable identity/version và data owner không?
- Schema pipeline có phát event khi thêm sensitive fields?
- Content scanning có bao phủ free text, attachments và images không?
- Ai được phép đặt/hạ nhãn, có audit trail không?
- Review decision có gắn source/derived copies và affected tenants không?
- Runtime access/export policy có phụ thuộc **current** approved classification không?
- UI có hiển thị current label và owner review action không?
- Khi policy đổi, DLP/BI/RAG/API có được notified và tested không?
- Backups, old versions, vendors và downloads có được inventory không?
- Khi missing catalog/sensor IAM, system fail như thế nào?
- Có safe alternative để users không phải chia sẻ raw data không?
- Metrics đo coverage và verification hay chỉ số assets có labels?
- Retention/deletion workflow có kiểm legal holds và purposes không?
- Review bị tắc vì ai không có thời gian/thẩm quyền?
- Đã có tests cảnh báo label v1 được áp cho content v2 chưa?

### 31.3. Thiết kế safe-by-default để giảm quyết định thủ công

| Anti-pattern gốc | Giải pháp hệ thống |
|---|---|
| Gắn nhãn một lần | Material-change triggers + periodic review |
| Owner không rõ | Asset ownership registry + escalation |
| User tự chọn Public | Trusted server-side classification authority |
| No schema change review | CI/data-contract policy gate |
| Copy không mang nhãn | Lineage + metadata/event propagation |
| Export API trả toàn entity | DTO/field allowlist + authorization |
| Public link quá dễ bật | Named-user default + risk-aware approval |
| RAG không dùng ACL | Retrieval-time tenant/role checks |
| QA clone từ prod không nhãn | Synthetic-first + clone register/TTL |
| Backup restore nhãn cũ | Restore gate + current policy/ledger |
| Vendor copies không được rà | Recipient inventory + obligations |
| No review metrics | Current-review coverage, pending/unknowns |
| Evidence chứa PII | Protected metadata-only audit |
| Label update được xem hoàn tất | Per-consumer enforcement verification |
| Classification quyết định retention | Separate obligation/hold policy |

### 31.4. Đào tạo phải bám thao tác thực tế

Employee cần biết báo mislabeled data, không tự public; developer phải biết không expose new ORM field; data analyst phải kiểm small-group/linkability; vendor manager phải xác minh recipients; SRE phải hiểu backup/restore label propagation. Tránh một lớp học chung nhiều slides nhưng không thay default-safe controls.

### 31.5. Review performance phải đo với workload và risk

Một team có nhiều data transformations sẽ phát sinh nhiều review cases hơn; không nên bị coi “kém tuân thủ” chỉ vì count cao. Đo **mức tồn đọng quá hạn, risk-weighted coverage, precision of triggers, propagation failures và control outcomes**, kiểm cả khả năng sản phẩm khiến users tìm đến shadow workflows.

### 31.6. Khắc phục trước khi nâng cấp taxonomy

Nếu existing data assets chưa có owner và versions, việc thay bốn nhãn thành tám nhãn không tự sửa drift. Ưu tiên authoritative catalog, review workflow, data lineage và control integration trước khi thêm độ phức tạp.

## 32. Các quyết định thường khó: cách review đúng thay vì cực đoan

### 32.1. Có nên auto-upgrade từ Internal lên Restricted?

Có thể áp **temporary restrictive handling** theo high-confidence evidence và risk policy khi phát hiện credential/secret, nhưng cần theo dõi classification decision, owner, due date và false-positive handling. Không tự gắn nhãn vĩnh viễn mà không review, cũng không cho raw secret tiếp tục public vì “chờ xác nhận”.

### 32.2. Có nên tự downgrade một dataset đã aggregate?

Chỉ khi output exact version và transformation được kiểm: aggregation granularity, small groups, differencing attacks, linked data, stable IDs, metadata và intended recipient. Một phép `GROUP BY` không tự tạo dữ liệu anonymous. Có thể phê duyệt Public output trong khi source vẫn Confidential; decisions phải độc lập.

### 32.3. Có nên khóa mọi access khi asset review quá hạn?

Không có một câu trả lời chung: xem risk tier, data audience, purpose và availability. Đối với external/public export sensitive asset, tạm block/review thường hợp lý; critical internal read có thể cần bounded fallback theo policy. Tuyệt đối không tự chuyển qua Public khi catalog outage, và không cho exception vô thời hạn.

### 32.4. Có nên xóa dữ liệu khi classification thay đổi?

Một nhãn tăng không là lệnh delete; một nhãn giảm không là lệnh retain. Deletion căn cứ purpose/retention/hold/subject requests, scope/copies và verified execution; classification là một đầu vào của risk/handling decision.

### 32.5. Có nên tin cùng một review cho source và mọi derivatives?

Không mặc định. Source review giúp biết categories/obligations, nhưng join, aggregation, tokenization, RAG extraction, export và vendor copies có thể có context/recipient khác. Dùng lineage và policy rules để chọn trường hợp inheritance hợp lý, cùng conditions khiến output cần independent review.

### 32.6. Nếu reviewer không thể xem raw data?

Có thể dùng schema metadata, protected classifier findings, approved samples, provenance/lineage, statistical risk indicators và decision support. Nếu vẫn thiếu evidence, trạng thái unknown/pending và các controls bảo thủ, không ép reviewer mở raw dump hoặc tự tick “approved”.

### 32.7. Nếu scanners mâu thuẫn?

Không dùng last-write-wins. Verify taxonomy mappings, classifier confidence, content modality, approval scope và asset versions. Đưa mâu thuẫn tới owner/subject-matter reviewer, giữ historical evidence và không mở rộng quyền trong khi chưa phân xử.

### 32.8. Khi nào có thể coi review hoàn thành?

Tách hai milestones:
1. **Classification decision complete:** người có thẩm quyền duyệt nhãn/handling cho exact asset version.
2. **Remediation complete:** tất cả required controls và copy/recipient workstreams đạt scope verification hoặc có approved retained/pending exception.

Một dashboard nên hiện hai milestones thay vì một checkbox duy nhất.

## 33. Bài tập nâng cao và câu hỏi tự kiểm tra

### 33.1. Bài tập A — Report đổi schema nhưng giữ tên

Dataset `weekly_public_campaign` có output v1 là 1000 aggregate rows, v2 thêm per-user `account_ref` và `contact_email`. Catalog ghi Public v1, cloud key không đổi. Hãy:
1. Nêu trigger và lý do v1 decision không áp v2.
2. Đề xuất effective handling trong review pending.
3. Chỉ ra consumers cần cập nhật: BI, CSV export, CDN, AI và vendor.
4. Viết test cho export allowlist và public effective audience.
5. Xác định evidence đủ để phân biệt actual download và configured access.

### 33.2. Bài tập B — Data pseudonymized được xin công bố

Nhóm data science đổi customer IDs bằng `SHA256(email)` rồi yêu cầu Public. Hãy giải thích dictionary/linkability risks, approved recipient/purpose, alternative aggregation, independent risk assessment và quyền downgrade. Không dùng raw production email để thử tấn công trong bài học.

### 33.3. Bài tập C — Không có schema change nhưng content đổi

Một text field `note` trước chỉ chứa issue categories, nay nhân viên nhập phone và địa chỉ. Schema detector không phát hiện. Hãy thiết kế bounded content detection, review trigger, training/support UI adjustments và safe sample collection.

### 33.4. Bài tập D — Legal hold và retention conflict

Một Confidential dataset hết purpose reporting, có subset đang hold và một QA clone còn public nội bộ. Classification review phải xử lý gì? Phân biệt holding/access, disposition eligibility và tenant scope. Không tự drop shared backup vì thấy record hết hạn.

### 33.5. Bài tập E — RAG trả tài liệu tenant khác

Document v2 được đánh label Confidential đúng, nhưng retrieval endpoint không có tenant filter. Hãy nêu vì sao chỉ review classification không sửa authorization, và viết các negative tests cần có ở source index, vector metadata, API retrieval và output.

### 33.6. Bài tập F — Chính sách mới nhưng dashboard vẫn cũ

Data governance đã đổi taxonomy từ `Internal` sang `Confidential` cho customer contacts. DLP policy và dashboard vẫn dùng nhãn cũ. Hãy thiết kế versioned change event, required consumer acknowledgments, false-complete detection và report annotation.

### 33.7. Bài tập G — DLP phát hiện 100 alerts ở file synthetic

Một QA fixture chứa chuỗi giống mã thanh toán, gây 100 alerts. Hãy phân biệt event/alert count với validated classification issues, thiết kế signal triage và regression tests mà không tắt broad detectors.

### 33.8. Bài tập H — Public label do user gửi qua API

Một API nhận request `{"asset_ref":"X","classification":"public"}`, actor chỉ có quyền editor tài liệu. Hãy đề xuất trust boundary, authorization, owner review, history/evidence, và cách từ chối downgrade không hợp lệ.

### 33.9. Bài tập I — Data đã đổi nhãn nhưng backup vẫn như cũ

Restore snapshot tháng trước đưa file từng Public nhưng hiện chứa Restricted context vào staging. Hãy mô tả quarantine, current policy reconciliation, deletion ledger, tenant isolation, restricted access và copy lifecycle.

### 33.10. Bài tập J — Đánh giá hiệu quả cải tiến

Sau khi triển khai review triggers, số stale assets tăng gấp hai rồi giảm, DLP incidents tăng và review completion rate đạt 95%. Hãy phân tích:
- Là detection coverage thay đổi hay behavior thay đổi?
- Có bao nhiêu high-risk Public mismatches được remediate?
- Bao nhiêu copies chưa verified?
- Review denominator có tính assets vừa onboard không?
- Có giảm exposed duration hay chỉ đổi label?
- Có regression tests chứng minh prevention mới không?

### 33.11. Sản phẩm bài nộp

Dựng một **synthetic classification-review package** gồm:
- Data inventory và asset versions.
- Taxonomy/handling matrix.
- Source/derived/recipient lineage graph.
- Material-change triggers và case routing.
- Decision record có owner/evidence.
- Policy YAML và review state machine.
- Five negative tests về label/ACL/tenant/copy propagation.
- Dashboard metadata mẫu có coverage và unknown.
- Remediation plan với external copy follow-up.
- Kết luận phân biệt decision approval và verified enforcement.

### 33.12. Rubric đánh giá

| Tiêu chí | Yêu cầu đạt |
|---|---|
| Anti-pattern diagnosis | Chỉ ra gốc không review và những yếu tố tạo drift |
| Scope | Đúng version, content, tenant, recipient, copies |
| Decision | Label/handling có căn cứ và authority |
| Risk balance | Không auto-Public/auto-delete và không khóa bừa |
| Propagation | Có controls và per-consumer evidence |
| Security/privacy | Không copy raw PII vào bài nộp |
| Technical tests | Bắt được stale label, authz, API/BI/RAG, restores |
| Reporting | Có cutoff, version, coverage, unknowns |
| Governance | Owner, review cadence/triggers, exception |
| Outcome | Khắc phục đường lộ, không chỉ sửa catalog |

## 34. Checklist chống anti-pattern “Không review classification”

### 34.1. Inventory và baseline

- [ ] Asset inventory bao gồm structured/unstructured/cloud/SaaS/data products.
- [ ] Có source provenance, classification, source/derived lineage.
- [ ] Có stable asset identity và version/generation.
- [ ] Có data categories và chủ sở hữu nhãn.
- [ ] Biết assets nào unknown/unreviewed/stale/conflicted.
- [ ] Có tenant/account/region/recipient scope cho mỗi asset cần thiết.
- [ ] Có last review, policy/taxonomy version và review evidence.
- [ ] Có planned review due và material-change triggers.
- [ ] Không mặc định unknown thành Public.
- [ ] Không coi filename/extension là bằng chứng sensitivity.

### 34.2. Review workflow và quyền phê duyệt

- [ ] Có owner/steward và escalation cho asset không có owner.
- [ ] Review ghi lý do, asset version, quyết định và evidence.
- [ ] Có phân quyền downgrade và independent review cho rủi ro cao.
- [ ] User-supplied label không tự có thẩm quyền.
- [ ] Không auto-downgrade khi chỉ không phát hiện PII.
- [ ] Dữ liệu mask/aggregate được đánh giá linkability.
- [ ] Review xét purpose, recipients, retention/hold, không suy từ label.
- [ ] Periodic review bổ sung cho event-driven review.
- [ ] Review cũ không tự áp current content version khi có material change.
- [ ] Decisions và overrides có audit/history, không overwrite câm lặng.
- [ ] Exceptions có scope, owner, expiry và justification.
- [ ] High-risk unknown/pending có handling phù hợp.

### 34.3. Controls và propagation

- [ ] API/JSON/GraphQL/CSV/PDF dùng approved field projections.
- [ ] Authorization row/tenant independent với masking.
- [ ] Schema changes trigger tests/label review.
- [ ] Public/anyone sharing có current classification enforcement.
- [ ] IAM/recipient/DLP/BI/exports nhận metadata mới.
- [ ] Search indexes, caches và object versions được xem xét.
- [ ] AI/RAG/source chunks/vector metadata có ACL/classification review.
- [ ] Third-party SaaS và vendor copies thuộc recipient inventory.
- [ ] Backups/restore áp current labels, access và deletion ledger.
- [ ] Dev/test/CI datasets không tự coi synthetic nếu production-derived.
- [ ] Logs/telemetry không ghi raw sensitive data mới phát hiện.
- [ ] Label propagation ack được phân biệt với access verification.
- [ ] Incident remediation và copy disposition có workstreams riêng.

### 34.4. Metrics, assurance và sự cố

- [ ] Đo current-review coverage, không chỉ label presence.
- [ ] Có backlog, stale/unknown và review owner missing metrics.
- [ ] Có per-consumer propagation coverage và errors.
- [ ] Scan health/freshness được hiển thị cùng số assets.
- [ ] Critical Public/sensitive mismatches được triage ưu tiên.
- [ ] Không suy 0 DLP alerts là không có sensitive data.
- [ ] Data quality/false-positive/false-negative được đánh giá.
- [ ] Không công bố raw PII, signed URLs, IDs trong metrics labels.
- [ ] Có runbook containment khi mislabeled public exposure.
- [ ] Incident classification tách khỏi label decision.
- [ ] External copies và download history được xem xét theo evidence.
- [ ] Không claim all copies safe/erased khi còn unknowns.
- [ ] Có regression tests cho API/export/BI/RAG, labels, restores.
- [ ] Có các test authz/tenant để bảo đảm không cross-tenant.
- [ ] Governance review dẫn tới sửa default controls, không chỉ đào tạo lại.
- [ ] Report nêu policy version, cutoff, coverage, reviewed scope và pending actions.

## 35. Tổng kết: review classification là cơ chế giữ cho chính sách bám thực tế

Anti-pattern **“Không review classification”** xảy ra khi tổ chức coi **nhãn dữ liệu là giá trị bất biến**, trong khi nguồn, nội dung, mục đích, khả năng liên kết, người nhận và cách lưu trữ luôn thay đổi. Một lần gắn nhãn đúng không bảo đảm nó vẫn đúng sau migration, BI join, public share, schema change, AI ingestion hay restore. Một nhãn sai có thể đồng thời làm **IAM quá rộng, API/exports không mask, DLP bỏ sót, retention lệch, copies QA/cloud/SaaS không được quản lý và dữ liệu bị công bố sai phạm vi**.

~~~text
Inventory + provenance + data categories
  -> initial classification and authorized owner
  -> material-change / scheduled review triggers
  -> scoped evidence and risk/context assessment
  -> versioned classification and handling decision
  -> policy-aware propagation to every data path
  -> runtime verification: IAM, masking, DLP, exports, AI
  -> retention/copy/restore/recipient reconciliation
  -> drift detection, coverage metrics and incident feedback
  -> continuous improvement of controls and review rules
~~~

**Điểm cần nhớ:** *“Đã có nhãn” không đồng nghĩa “nhãn đang đúng”; “review đã approved” không đồng nghĩa “mọi access path đã an toàn”; “đã sửa label” không thu hồi dữ liệu đã tải; và “không có cảnh báo” không chứng minh không còn dữ liệu nhạy cảm.* Review hữu ích phải **đúng asset version, có owner và lý do, được kích hoạt khi thay đổi vật chất, có quyết định xử lý trong lúc chờ, truyền tới các downstream controls và được xác minh bằng evidence**.

Mục tiêu cuối cùng là khiến **thông tin nhạy cảm được đối xử đúng với rủi ro và purpose hiện tại**, không ép mọi thứ thành Restricted hay công bố Public một cách tùy tiện. Khi có nhãn không chắc chắn, cần **giảm exposure rủi ro, xin review theo thẩm quyền, kiểm tra bản sao và nói rõ unknowns** thay vì tiếp tục cho qua như không có gì thay đổi.










