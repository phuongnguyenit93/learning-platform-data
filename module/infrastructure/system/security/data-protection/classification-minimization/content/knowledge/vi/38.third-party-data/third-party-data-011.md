# Third-party incident

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **third-party incident** (sự cố liên quan bên thứ ba) trong chuỗi xử lý dữ liệu, phân biệt **security incident, personal data breach, privacy incident, service outage, suspected incident** và **contractual non-compliance** mà không đánh đồng mọi cảnh báo với một kết luận pháp lý.
- Tìm **processor, service, account, processing activity, data category, classification, purpose, tenant, region, subprocessor và copy target** từ *data processor inventory* để khoanh vùng tác động.
- Tổ chức quy trình **intake → xác minh nguồn → triage → containment → điều tra song song → nghĩa vụ thông báo → remediation → verification → closure** có ownership và timeline.
- Phân định trách nhiệm **controller/processor/subprocessor/independent controller**, incident commander, privacy/legal, security, service owner, data owner và communications; đánh giá vai trò theo **hoạt động thực tế**, không chỉ dựa tên hợp đồng.
- Thiết kế **notification clock** theo hợp đồng và quy định áp dụng: mốc biết sự cố, nhận thông tin, xác nhận ảnh hưởng và thời điểm thông báo; tránh áp một hạn giờ chung cho mọi hệ.
- Phản ứng phù hợp với **vendor data leak, compromised API key, support-access misuse, SaaS wrong-tenant disclosure, cloud storage exposure, log/trace PII leakage, OCR/AI/RAG routing, subprocessor incidents, backup/restore và vendor unavailability**.
- Thực hiện **data minimization khi điều tra**: không tải thêm full customer dump, không gửi raw PII vào ticket/chat/email, thu thập evidence có chain-of-custody, quyền và retention riêng.
- Sử dụng **runbook, risk matrix, YAML policy, JSON Schema, SQL, Python và Java/Spring Boot pseudocode** để quản incident, kiểm tra trạng thái và ngăn data egress vượt scope.
- Thiết kế **acknowledgment vs verified remediation**, processor/subprocessor reconciliation, deletion/revocation/restoration gate và cách báo **VERIFIED/PENDING/UNKNOWN**.
- Chạy **tabletop exercise, negative tests, synthetic canary**, kiểm thời gian escalation và báo cáo sự cố mà không tuyên bố quá những gì đã biết.

Bài nằm trong chương **Third-party** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun dạy thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm, mục đích và phạm vi chia sẻ tới masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu thử nghiệm trong toàn bộ vòng đời. **Third-party incident** là nơi các quyết định đó phải hoạt động trong tình huống khẩn cấp: tổ chức không còn toàn quyền quan sát hệ nhận dữ liệu, nhưng vẫn cần biết **dữ liệu nào đã ở đâu, ai có trách nhiệm gì, quyền nào cần thu hồi và bằng chứng nào đủ cho từng kết luận**.

> **Nguyên tắc xuyên suốt:** Một thông báo “vendor đã xử lý xong” không tự chứng minh dữ liệu khách hàng không bị ảnh hưởng, không chứng minh các nhà thầu phụ/backup đã được khắc phục và không miễn trách nhiệm đánh giá thông báo, hạn chế sử dụng hoặc hỗ trợ người bị ảnh hưởng theo nghĩa vụ áp dụng.

## 1. Thế nào là third-party incident?

Một **third-party incident** là sự kiện hoặc nghi vấn ảnh hưởng tới tính bảo mật, toàn vẹn, sẵn sàng hoặc tính phù hợp mục đích của dữ liệu/hệ thống khi một **bên nhận hoặc bên cung cấp dịch vụ bên ngoài** tham gia xử lý hay có khả năng truy cập.

Nó có thể liên quan:

1. **Mất bí mật:** vendor làm lộ file, log, token hoặc thông tin liên hệ.
2. **Sai người nhận:** webhook, email, file share hoặc API response gửi dữ liệu tenant A cho tenant B.
3. **Sai mục đích:** processor dùng prompts/tickets để huấn luyện model ngoài phạm vi được duyệt.
4. **Sai địa điểm/recipient:** chuyển dữ liệu sang region/subprocessor chưa được chấp thuận.
5. **Sai toàn vẹn:** processor sửa/xử lý nhầm dữ liệu hoặc trả kết quả không đáng tin.
6. **Mất sẵn sàng:** outage/ransomware ở vendor cản quy trình xóa, cập nhật hoặc truy cập cần thiết.
7. **Mất kiểm soát vòng đời:** vendor giữ file/log/backup quá hạn hoặc không xử lý deletion request.
8. **Lạm dụng quyền:** support account, API token, OAuth grant hoặc integration credential bị chiếm.
9. **Sự cố chuỗi cung ứng:** subprocessor bị tấn công dù processor chính chưa báo chi tiết.
10. **Tín hiệu chưa xác định:** nghi vấn data exfiltration, bất thường egress, báo cáo researcher hoặc synthetic canary xuất ngoài scope.

Không nhất thiết mọi sự cố đều là **personal data breach**. Ngược lại, một sự cố “availability only” có thể tạo ảnh hưởng tới dữ liệu cá nhân nếu dữ liệu bị mất/không thể truy cập theo nghĩa vụ. Cần **phân loại sự kiện dựa trên thực tế và quy định áp dụng**, tránh gắn kết luận pháp lý ngay khi mới nhận alert.

## 2. Phân biệt incident, breach, violation và near miss

| Loại | Ví dụ | Bước đầu nên làm |
| --- | --- | --- |
| **Security incident** | Phát hiện vendor API key có truy cập bất thường | Contain, preserve evidence, triage impact |
| **Suspected data breach** | Vendor nói có khả năng dữ liệu bị truy xuất trái phép | Xác minh phạm vi; chạy review nghĩa vụ theo trạng thái chưa chắc chắn |
| **Confirmed personal data breach** | Có evidence file PII đã lộ sang recipient trái quyền | Incident response + quyết định notifications theo luật/hợp đồng |
| **Privacy/purpose violation** | Vendor dùng data cho chức năng AI ngoài purpose đã duyệt | Dừng secondary use; đánh giá data copies/rights/contract |
| **Service outage** | OCR processor ngừng dịch vụ 6 giờ | BCP, backlog, integrity/retry, đánh giá availability impact |
| **Integrity incident** | Vendor xử lý nhầm status xác minh | Dừng import, reconciliation, correction/rollback có kiểm soát |
| **Retention/deletion incident** | Data copy còn sau thời điểm hợp lệ | Restrict, target inventory, deletion/exception workflow |
| **Near miss** | Cấu hình public bucket được chặn trước transfer | Ghi nhận, test guardrail, không tự claim có data leak |
| **Contractual deviation** | Subprocessor mới xuất hiện chưa thông báo đúng cách | Review change, contractual obligations, dữ liệu đã chuyển |
| **Unknown alert** | Một researcher gửi URL với ví dụ chưa kiểm | Không mở URL/raw data tùy tiện; xác minh nguồn và scope |

Một sự kiện có thể thuộc nhiều loại. Ví dụ **khóa API bị lộ** vừa là security incident vừa có thể gây data breach, và còn đòi hỏi **rotate/revoke** cùng kiểm tra lịch sử sử dụng.

### “Không có chứng cứ exfiltration” không phải “không có exfiltration”

Khả năng quan sát có giới hạn nếu vendor không giữ đủ logs. Đặt trạng thái **NOT_CONFIRMED/UNKNOWN** và ghi phương pháp điều tra, thay vì ép kết luận “No data affected” vì không thấy log match.

## 3. Sự cố của vendor khác gì sự cố nội bộ?

Khi hệ nội bộ bị sự cố, đội kỹ thuật có thể kiểm account, network, database, log và backup trực tiếp. Với processor/vendor, nhiều thông tin phụ thuộc vào:

- Vendor incident contact và phản hồi.
- Contract/DPA và nghĩa vụ hợp tác.
- Logs do vendor chọn cung cấp.
- SaaS account/tier, config và data residency.
- Subprocessor list, backup/replica semantics.
- Quyền hỗ trợ/điều tra theo thỏa thuận.
- Contractual notification timelines.
- Preservation, disclosure và evidence restrictions.
- Region/country và yêu cầu pháp lý liên quan.
- Khả năng tiếp cận forensic report, third-party assessment.
- Điều kiện giữ dữ liệu để điều tra nhưng hạn sử dụng tiếp.
- Rủi ro vendor tiếp tục dùng data trước khi phạm vi đã rõ.

Vì vậy incident plan phải có **kênh liên hệ được xác thực, relationship inventory, dữ liệu phê duyệt và sơ đồ luồng**, thay vì bắt đầu đi hỏi “chúng ta có đang dùng vendor này không?” khi sự cố đã xảy ra.

## 4. Data processor inventory là điểm khởi đầu

Trước khi phản ứng cần tra được đúng **processing relationship**, không chỉ tên vendor.

| Thuộc tính | Câu hỏi incident response |
| --- | --- |
| `processor_ref`/`legal_entity_ref` | Pháp nhân nào chịu trách nhiệm? |
| `service_ref`/`product_tier_ref` | Dịch vụ/endpoint nào, hợp đồng nào? |
| `account_ref`/`environment_ref` | Production hay test, workspace nào? |
| `role_assessment_ref` | Processor/controller độc lập trong activity này? |
| `activity_ref`/`purpose_ref` | Hoạt động được phép xử lý là gì? |
| `source_asset_refs` | DB/file/event/log nào được chuyển? |
| `data_category_refs` | Contact, identity, OCR, financial, metadata...? |
| `classification_refs` | PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED...? |
| `allowed_field_set_ref` | Vendor được phép nhận trường nào? |
| `tenant_scope_ref` | Những tenants/subjects nào có thể bị ảnh hưởng? |
| `region_and_support_refs` | Storage/processing/remote support ở đâu? |
| `subprocessor_edges` | Ai có thể nhận dữ liệu tiếp? |
| `retention_policy_ref` | Data còn tại active/cache/log/backup bao lâu? |
| `contract_ref`/`dpa_ref` | Điều khoản notification/cooperation/return/delete? |
| `access_refs` | Tokens, OAuth grants, support roles cần xử lý? |
| `risk_review_ref` | Những risks/conditions đã được chấp nhận? |
| `owner_and_escalation_refs` | Ai có quyền quyết định? |
| `copy_target_refs` | Những bản dữ liệu có thể tồn tại ở đâu? |

**Inventory có thể stale.** Luôn đối chiếu với actual egress/IAM/contract/subprocessor notifications. Nếu phát hiện vendor chưa có record, đây là **incident discovery finding** chứ không phải lý do bỏ qua.

## 5. Vai trò và trách nhiệm giữa các bên

Cần phân định vai trò theo thực tế và quy định áp dụng:

- **Bên quyết định purpose (thường là controller):** đánh giá tác động tới chủ thể, chỉ đạo biện pháp xử lý phù hợp, quyết định thông báo theo nghĩa vụ áp dụng, đảm bảo hoạt động hợp pháp và có bằng chứng.
- **Processor:** phát hiện/đánh giá sự cố trong hệ của mình, hỗ trợ bên giao xử lý, cung cấp thông tin đúng thời hạn và làm theo chỉ dẫn hợp lệ theo contract/luật.
- **Subprocessor:** xử lý phần được ủy quyền, có thể phải thông báo/escalate tới processor chính và tham gia containment/remediation theo hợp đồng.
- **Independent controller:** có nghĩa vụ riêng cho hoạt động họ tự quyết định; cần phối hợp thông tin chứ không tự suy “chỉ controller gốc có nghĩa vụ”.
- **Joint controllers:** nghĩa vụ và cơ chế phối hợp theo arrangement/luật áp dụng; cần role review riêng cho activity.
- **Business/data owner:** biết purpose, records, nhóm người, mức độ ảnh hưởng và nhu cầu tiếp tục dịch vụ.
- **Security/incident commander:** điều phối kỹ thuật, containment, evidence và thời gian.
- **Privacy/legal:** xác định notification triggers, các quyền người bị ảnh hưởng, cross-border và contractual obligations.
- **Vendor relationship owner/procurement:** kênh chính thức, hợp đồng và escalation của vendor.
- **Engineering/platform:** token/IAM/network, API/dataflow changes, restore/verification.
- **Communications/customer support:** thông điệp nhất quán đã review, không rò thêm PII.

**Không giả định chỉ một người cần phê duyệt mọi việc.** Một số containment actions đã được pre-authorized trong runbook; thông báo pháp lý và công bố công khai cần đúng authority.

## 6. Bảng RACI tham khảo

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối), C = Consulted, I = Informed. Đây là **mẫu nội bộ**, có thể thay đổi theo tổ chức/quy định.

| Việc | Incident commander | Vendor owner | Privacy/legal | Security/engineering | Data owner |
| --- | --- | --- | --- | --- | --- |
| Tiếp nhận và mở incident | A/R | R | I | C | I |
| Xác minh vendor alert | A | R | C | R | C |
| Tìm data flows/affected scope | A | C | C | R | R |
| Containment credentials/egress | A | C | C | R | I |
| Đánh giá legal/contract notifications | C | C | A/R | C | C |
| Kích hoạt BCP/service fallback | A | C | C | R | C |
| Yêu cầu forensic facts từ vendor | A | R | C | C | I |
| Khắc phục/correction/deletion | A | R | C | R | R |
| Xác minh target/copies | A | R | C | R | C |
| Phê duyệt closure | A | C | C | R | C |
| Post-incident review | A/R | R | C | R | R |

Không dùng RACI để né nghĩa vụ pháp lý của tổ chức hoặc vendor. **Các quyết định có thể cần nhiều approvals** nếu ảnh hưởng tới người dùng, regulatory notifications hoặc data deletion/hold.

## 7. Tín hiệu đầu vào và kênh tiếp nhận

Một third-party incident có thể đến từ:

1. Email/API security notice chính thức của vendor.
2. Trang status/service advisory.
3. Processor security contact.
4. Subprocessor notice forwarded by parent processor.
5. Cloud audit logs/IAM alerts.
6. Egress proxy/WAF/DLP.
7. Synthetic canary xuất ở sink không được phép.
8. Người dùng báo nhầm account/tenant.
9. Researcher disclosure hoặc bug bounty.
10. Customer support evidence.
11. Contract/subprocessor change notice.
12. Regulatory/public reports có liên quan.
13. Internal monitoring phát hiện timeout/response corruption.
14. Audit finding về data retention hoặc model training.
15. AI prompt logs/analytics exports chứa dữ liệu ngoài scope.

### Xác thực thông báo

Đừng chỉ tin email “urgent security report” chứa link yêu cầu tải file/đăng nhập; có thể là phishing. Dùng **vendor contact chính thức đã lưu**, xác minh domain, chữ ký/kênh authenticated theo khả năng. Không dán production credentials vào form incident của vendor. Có thể **escalate nhanh** trong khi xác minh authenticity, nhưng không để yêu cầu giả mạo kích hoạt hành động phá hủy dữ liệu.

### Không coi status page là toàn bộ nguồn sự thật

Một status page chỉ nói API down, không liệt kê tenants/data affected. Ngược lại, một targeted customer breach có thể không xuất hiện công khai. Phải dùng **relationship-specific channel** và actual telemetry.

## 8. Thông tin tối thiểu khi mở incident record

Một bản ghi ban đầu có thể có:

```yaml
third_party_incident_intake:
  incident_ref: TPI-DEMO-2026-104
  source_notice_ref: VENDOR-NOTICE-DEMO-104
  vendor_relationship_ref: REL-OCR-DEMO-104
  initial_category: SUSPECTED_UNAUTHORIZED_ACCESS
  received_at: "2026-11-30T10:15:00+07:00"
  reporter_channel: VERIFIED_VENDOR_SECURITY_CONTACT
  claimed_event_window:
    start: "2026-11-29T22:00:00+07:00"
    end: UNKNOWN
  known_data_categories:
    - IDENTITY_IMAGE
    - OCR_DERIVED_TEXT
  initial_classification: RESTRICTED
  tenant_scope_ref: SCOPE-UNDER-REVIEW
  subprocessor_scope: UNKNOWN
  current_confidence: PARTIAL
  immediate_containment_ref: ACTION-RESTRICT-104
  incident_owner_role: SECURITY_INCIDENT_COMMANDER
  legal_notification_assessment_ref: PENDING_REVIEW
  public_status: NOT_CONFIRMED
```

Đây là **synthetic metadata**. Trong thực tế phải giữ riêng **received_at, vendor_aware_at (nếu vendor cung cấp), internally_assessed_aware_at, confirmed_at, notification_sent_at** và nguồn cho từng mốc. Không sửa đè thời gian gốc khi nhận bản cập nhật.

### Không ghi raw evidence vào trường mô tả

Thay vì paste ảnh giấy tờ hoặc email người bị ảnh hưởng vào incident ticket, dùng **restricted evidence refs**. Một incident channel có thể chứa người nhận từ nhiều team, các automation/chats/logs có retention khác source data.

## 9. State machine của sự cố

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> AUTHENTICATING_NOTICE
  AUTHENTICATING_NOTICE --> TRIAGE: Source credible
  AUTHENTICATING_NOTICE --> DISMISSED_WITH_EVIDENCE: False / irrelevant
  TRIAGE --> CONTAINMENT_IN_PROGRESS
  CONTAINMENT_IN_PROGRESS --> SCOPE_INVESTIGATION
  SCOPE_INVESTIGATION --> REGULATORY_CONTRACT_REVIEW
  REGULATORY_CONTRACT_REVIEW --> REMEDIATION_IN_PROGRESS
  REMEDIATION_IN_PROGRESS --> VERIFYING
  VERIFYING --> RECONCILING: Missing targets / information
  RECONCILING --> VERIFYING
  VERIFYING --> CLOSED_WITH_SCOPE: Approved closure and evidence
  TRIAGE --> SCOPE_INVESTIGATION: Already safely contained
  CLOSED_WITH_SCOPE --> [*]
  DISMISSED_WITH_EVIDENCE --> [*]
```

**State machine không bắt buộc chạy tuần tự**. Trong sự cố thực tế, **containment, notification assessment và forensic inquiry phải chạy song song** để không chờ vendor điều tra xong rồi mới kiểm deadline hoặc dừng token đang bị lộ. Có thể thêm `REOPENED` khi có bằng chứng mới hoặc subprocessor notice muộn.

### Trạng thái phải phản ánh bằng chứng

- `RECEIVED`: nhận được cảnh báo, chưa chắc thật.
- `TRIAGE`: đánh giá mức độ khẩn cấp, affected potential scope.
- `CONTAINMENT_IN_PROGRESS`: đang chặn access/transfer hoặc route.
- `SCOPE_INVESTIGATION`: tìm accounts, tenants, data/copies và attacker window.
- `REGULATORY_CONTRACT_REVIEW`: đánh giá nghĩa vụ và clock.
- `REMEDIATION_IN_PROGRESS`: sửa root cause/config, xử lý data.
- `VERIFYING`: có kiểm chứng từ nguồn và recipient.
- `RECONCILING`: còn unknown/pending targets hoặc conflicting evidence.
- `CLOSED_WITH_SCOPE`: đóng theo tiêu chí đã duyệt, ghi residual risks.
- `DISMISSED_WITH_EVIDENCE`: có căn cứ đã xác minh không thuộc phạm vi, không đơn thuần hết alert.

## 10. Triage: đánh giá khẩn cấp và tác động

Mức độ ưu tiên không chỉ phụ thuộc số lượng records. Một secret có quyền đọc toàn storage hoặc một ảnh giấy tờ có thể nghiêm trọng hơn nhiều metrics records.

### Các trục đánh giá

| Trục | Câu hỏi |
| --- | --- |
| Data sensitivity | Có identity, financial, health, contact, credentials, derived sensitive data? |
| Scope | Bao nhiêu tenants/subjects/records/periods? Đã xác nhận hay ước tính? |
| Exposure | Public/unauthorized access hay chỉ internal misconfiguration? |
| Duration | Từ khi nào, còn đang tiếp diễn không? |
| Attacker capability | Có exfiltration/export/admin access không? |
| Service integrity | Có sai status/data hoặc sửa records không? |
| Availability | Vendor outage làm mất quyền truy cập/xóa/correct? |
| Recipient chain | Có subprocessor, CDN, model, backups, logs? |
| Re-identification | Pseudonymous/aggregate data có linkable không? |
| Purpose deviation | Vendor có dùng ngoài approved activity? |
| Geography | Transfer/location/support access ngoài scope? |
| Evidence confidence | Logs đầy đủ, partial, missing hay vendor claim only? |
| Reversibility | Token revoke được? Data đã download/copy ngoài? |
| Vulnerable populations | Có nhóm chịu rủi ro cao theo context không? |
| Contract/notification | Có threshold/deadline hoặc immediate escalation? |

### Ví dụ đánh giá

Một vendor báo “đã mở read access tới 12 files”: nếu 12 files là ảnh giấy tờ, có URL public trong nhiều giờ, rủi ro có thể **cao** dù số file ít. Nếu 12 files là synthetic test cases trong sandbox tách biệt, tác động khác. **Không áp một công thức số học chung để xác nhận mức nghiêm trọng pháp lý**.

## 11. Scope investigation theo đồ thị dữ liệu

```mermaid
flowchart TD
  NOTE["Vendor notice / detector"] --> REL["Resolve relationship/service/account"]
  REL --> SRC["Source assets, fields and classification"]
  REL --> FLOW["Actual transfer/egress observations"]
  SRC --> SCOPE["Potential subjects, tenants, time window"]
  FLOW --> SUB["Processor + subprocessors + regions"]
  SUB --> COPY["Active, temp, log, cache, derived, backup copies"]
  SCOPE --> RISK["Impact & notification assessment"]
  COPY --> RISK
  REL --> ACT["Credential/access containment"]
  ACT --> CHECK["Verify access revoked / new transfers stopped"]
  RISK --> CASE["Incident evidence + unknowns + owners"]
  CHECK --> CASE
```

Từ incident notice cần truy ngược theo **source revision, field allowlist, tenant scope, transfer job, message IDs, vendor endpoint/account, location và time window**. Mỗi cạnh có thể là:

- **CONFIRMED:** bằng chứng hỗ trợ target nhận hoặc xử lý.
- **PLAUSIBLE:** đường truy cập có thể xảy ra, chưa có logs đầy đủ.
- **NOT_APPLICABLE:** đã kiểm không nằm trong scope.
- **UNKNOWN:** chưa có visibility hoặc thông tin mâu thuẫn.

Không biến `PLAUSIBLE` thành `CONFIRMED` chỉ để viết báo cáo nhanh; cũng không bỏ qua vì chưa có evidence.

## 12. Điều tra thời gian: mốc nào là nguồn sự thật?

Một incident có thể có nhiều thời điểm:

```text
T0  Attacker/vulnerability window begins (estimated)
T1  Vendor monitoring detects anomaly
T2  Vendor personnel establishes awareness per their process
T3  Vendor sends notice to official customer channel
T4  Customer incident team receives notice
T5  Customer assesses awareness/impact under applicable rules
T6  Technical containment is effective
T7  Updated scope/subprocessor facts arrive
T8  Contract/regulatory/affected-person notices, if required
T9  Remediation verified for stated targets
T10 Closure review and ongoing residual-risk tracking
```

**Không tự đồng nhất** `vendor_detected_at` với `customer_aware_at`, cũng không đặt notification deadline theo thời điểm ticket được close. Mốc pháp lý có thể khác mốc công cụ ghi nhận. Ghi **timestamp có timezone, sự kiện, nguồn, cách xác minh, confidence và người cập nhật**; giữ lịch sử corrections.

## 13. Nghĩa vụ thông báo: contract và quy định áp dụng

Thông báo sự cố có thể phải gửi cho **controller, processor cấp trên, khách hàng, người bị ảnh hưởng, cơ quan có thẩm quyền, insurer hoặc bên đối tác**, tùy quan hệ pháp lý, hợp đồng, dữ liệu và tác động.

### Đừng áp một “universal deadline”

Có nhiều chế độ pháp luật khác nhau. Ví dụ, **GDPR** có quy tắc riêng cho processor thông báo controller “without undue delay” sau khi biết personal data breach, và controller thông báo supervisory authority trong những điều kiện nhất định với khung **72 giờ** khi khả thi, tính từ thời điểm controller biết breach. Quy tắc đó **không áp dụng mặc định cho mọi sự cố, mọi tổ chức, mọi quốc gia hoặc mọi recipient**. Khi áp dụng luật Việt Nam, các quy định liên quan bảo vệ dữ liệu và an ninh mạng cùng hợp đồng phải được legal/privacy xác minh theo **thời điểm hiện hành, phạm vi chủ thể và cơ quan có thẩm quyền**. Không suy deadline chỉ từ thời gian vendor gửi email.

### Decision flow

1. Xác định **activity/role/jurisdiction** có liên quan.
2. Phân loại sự kiện: security incident, personal data breach, confidentiality/integrity/availability impact, purpose deviation.
3. Xác định mốc **awareness**/trigger theo chính văn bản/hợp đồng áp dụng.
4. Kiểm ngưỡng, ngoại lệ, mức rủi ro và recipient cần thông báo.
5. Tính deadline theo timezone/calendar và trigger; gắn người có quyền xác nhận.
6. Nếu thông tin chưa đủ, xét **phased/initial notification** theo yêu cầu áp dụng, không chờ root cause hoàn toàn mới mở review.
7. Thông điệp chứa dữ liệu tối thiểu, sự thật đã biết, unknowns và kế hoạch cập nhật.
8. Lưu version, recipient, timestamp, transmission/receipt evidence.
9. Cập nhật khi scope thay đổi hoặc thêm subprocessors.
10. Không công khai raw lists of affected subjects qua kênh không được duyệt.

### Một nguyên tắc điều hành

**Cửa sổ thông báo có thể chạy trong khi vendor vẫn điều tra.** Security và privacy/legal phải chia sẻ các mốc và facts sớm; vendor “pending forensic report” không tự dừng nghĩa vụ của bên khác.

## 14. Information request gửi vendor nên yêu cầu gì?

Một yêu cầu có cấu trúc giúp tránh email qua lại làm lỡ mốc.

| Nhóm thông tin | Câu hỏi |
| --- | --- |
| Identity | Incident reference, contact, affected legal entity/service |
| Timeline | First observed, awareness, detection, containment times với timezone |
| Event | Unauthorized access, misrouting, encryption loss, ransomware, deletion failure? |
| Root cause | Known, suspected, unknown; không ép kết luận |
| Data | Categories, fields, count, record/tenant scope refs |
| Exposure | Accessed, viewed, exported, altered, deleted, encrypted? Evidence confidence? |
| Product scope | Endpoint/account/tier/version/configuration |
| Geography | Storage, processing, support locations, cross-border flows |
| Subprocessors | Những child recipients có thể/đã bị ảnh hưởng |
| Privileges | Affected accounts, tokens, IAM roles, support sessions |
| Current risk | Attacker still present? URLs public? Tokens valid? |
| Containment | Đã chặn gì, từ khi nào và bằng evidence gì? |
| Logs | Có gì, retention, integrity, visibility limits |
| Impact | Services, availability, integrity, tenant/subject effects |
| Copies | Active, cache, CDN, log, AI derived, backups, DLQ |
| Mitigation | Rotations, patches, policy/ACL changes, restores |
| Notifications | Đã thông báo ai, theo nghĩa vụ nào, khi nào? |
| Assistance | Support affected-person requests, forensic cooperation |
| Cadence | Thời điểm cập nhật kế tiếp và kênh khẩn |
| Evidence | Artifact refs, report version, attestations, limitations |

**Không yêu cầu vendor gửi full dump hoặc plaintext secrets qua email để chứng minh incident.** Dùng secure evidence portal/refs, scoped samples synthetic/redacted khi có thể và kiểm need-to-know.

## 15. Containment: dừng thiệt hại mà không phá chứng cứ

Các hành động có thể cần, tùy threat model và quyền được cấp:

- Revoke/rotate compromised API tokens, OAuth refresh credentials, webhook signing keys.
- Disable integration service account hoặc thu hẹp IAM permissions.
- Block egress tới endpoint/account/region sai.
- Suspend production sync jobs, CDC connectors, broker consumers.
- Remove public object access/presigned capabilities, invalidate CDN cache khi thích hợp.
- Disable human support sessions hoặc vendor console access.
- Quarantine suspicious payloads/outputs và ngăn downstream replay.
- Chặn provider fallback tới AI/model vendor chưa được duyệt.
- Tách read-only restricted mode để giữ business continuity.
- Restrict dashboard/exports cho datasets nghi đã bị lộ.
- Tạm dừng processing purpose không còn được phép.
- Apply hold/preservation requirements cho evidence trước destructive cleanup.
- Redirect email/SMS/payment/test traffic sang safe endpoints nếu cần.

### Containment và forensic preservation có thể xung đột

Xóa hết logs/VM ngay lập tức có thể làm mất chứng cứ. Nhưng để token bị lộ hoạt động để “quan sát” cũng nguy hiểm. Hãy dùng **pre-authorized emergency actions, snapshots/log preservation có kiểm soát, owner và incident commander decision**, áp retention/hold phù hợp, rồi thực hiện cleanup theo kế hoạch. Không tự cho rằng “preservation hold” cấp quyền sử dụng data cho mọi analyst.

## 16. Evidence chain-of-custody và minimization

Evidence có thể gồm:

- Vendor incident notice versions.
- Authenticated emails và receipt metadata.
- Access logs/audit trails trong phạm vi được duyệt.
- API request/event refs thay raw bodies.
- IAM grant/role policy snapshots có kiểm secrets.
- Object ACL, bucket policy, CDNs, version IDs.
- Source/event revisions, outbox/CDC sequence.
- Screenshots đã redacted theo purpose.
- Hash/checksum của artifacts nếu cần integrity verification.
- Vendor forensic report refs, subprocessor attestations.
- Deletion/credential revoke receipts.
- Regulatory/customer notice versions và delivery records.

### Evidence record tối thiểu

```yaml
incident_evidence:
  evidence_ref: EVID-DEMO-104
  incident_ref: TPI-DEMO-2026-104
  source_ref: VENDOR-PORTAL-RESTRICTED
  artifact_kind: ACCESS_LOG_EXTRACT_METADATA
  collected_at: "2026-11-30T10:30:00+07:00"
  collector_role: AUTHORIZED_IR_ANALYST
  source_window_ref: WINDOW-DEMO-104
  integrity_digest_ref: DIGEST-RESTRICTED-104
  classification: RESTRICTED_METADATA
  storage_ref: EVIDENCE-VAULT-104
  access_policy_ref: IR-NEED-TO-KNOW
  retention_policy_ref: INCIDENT-EVIDENCE-RETENTION
  processing_purpose: SECURITY_INVESTIGATION
  raw_subject_data_in_tickets: false
```

Đoạn YAML là **ví dụ schema nội bộ**, không cam kết tuân chuẩn chain-of-custody cụ thể. Hash/checksum chỉ hỗ trợ integrity và **có thể linkable hoặc cần bảo mật**. Bằng chứng nằm trong vault cần kiểm quyền, access audit, legal hold, expiry và disposal đúng policy.

### Không làm tăng phạm vi dữ liệu khi điều tra

Một nhân viên điều tra **không nên tải 1 triệu customer rows** để xác nhận vendor chỉ nhận 2 fields nếu có thể kiểm **policy/field projection/event counters và sample synthetic**. Nếu cần raw forensic evidence, phải có authority, minimal scope và restricted recipient.

## 17. Bảo vệ communication channels và contact lists

Sự cố bên thứ ba thường khiến người dùng tạo nhiều bản copy ngoài ý muốn:

- Incident Slack/chat thread có screenshot giấy tờ.
- Email CC quá nhiều người, đính CSV.
- Ticket SaaS có raw logs.
- Video call screen share phơi dữ liệu.
- AI meeting summary tự lưu transcript nhạy cảm.
- Vendor portal attachment không có retention rõ.
- Shared drive folder có link public.
- Live diagnostic document chứa credentials.
- Public status update tiết lộ tenant bị ảnh hưởng chưa xác minh.

### Quy tắc

1. Dùng authenticated incident channel và restricted evidence vault.
2. Tách **fact summary** khỏi raw evidence.
3. Ghi người nhận theo role/need-to-know, không gửi mọi team.
4. Không đưa API tokens/passwords/signed URLs vào message.
5. Redact/minimize customer identifiers theo scope của recipient.
6. Tắt/giới hạn external AI summarizers/recording bots nếu không có processing approval.
7. Đảm bảo retention và access của chat/ticket tool cũng nằm trong processor inventory.
8. Khi gửi notice tới affected users, dùng approved communications templates và secure channels.
9. Có designated spokesperson, tránh phát tán thông tin chưa kiểm.
10. Audit các file/links đã chia sẻ trong incident để cleanup về sau.

## 18. Phân loại impact theo confidentiality, integrity, availability và purpose

| Chiều | Tình huống vendor | Việc cần làm |
| --- | --- | --- |
| **Confidentiality** | Identity image public/đọc trái quyền | Contain access, logs/exfil scope, notifications |
| **Integrity** | OCR trả sai subject/ref/status | Quarantine outputs, correction/reconciliation |
| **Availability** | SaaS ngừng dịch vụ, không thể phục vụ quyền của chủ thể | BCP, backlog, data recovery và assessment |
| **Purpose restriction** | Data dùng cho AI training trái scope | Stop secondary use, copy/model artifact review |
| **Minimization** | Mail vendor nhận full case notes | Narrow contract/field set, historical copy review |
| **Residency/transfer** | Subprocessor chuyển xử lý sang region khác | Location/legal review, block unauthorized path |
| **Retention** | Logs tồn tại lâu hơn approved | Restrict/erase/review exceptions |
| **Access control** | Token của vendor có wildcard access | Revoke, rotate, investigate actual use |
| **Lifecycle** | Delete request đã accepted nhưng copies còn | Pending target reconciliation |
| **Recovery** | Backup restore hồi sinh dữ liệu đã bị xóa | Restore gate, tombstone, verification |

Một incident có thể vừa là purpose violation vừa là security breach. Việc khắc phục kỹ thuật không tự xử lý hết quyền và nghĩa vụ về dữ liệu; cần **cross-functional incident assessment**.

## 19. Kịch bản A: processor bị lộ API key hoặc OAuth token

### Tình huống

Một CRM SaaS thông báo token integration có thể bị truy cập bất thường. Token vốn có quyền đọc ticket và attachments, vượt quá nhiệm vụ cập nhật status.

### Runbook

1. Xác minh vendor notice qua kênh tin cậy, không bấm link phishing.
2. Tra inventory: service/account, token ref, role, scope, data categories, tenant, các subprocessors.
3. Thu hồi token, ngắt connector và bảo vệ evidence theo emergency runbook.
4. Chỉ cấp token thay thế khi đã review need-to-know, purpose và access boundary; không đơn giản giữ lại wildcard quyền.
5. Kiểm khoảng thời gian token có thể bị lộ và sự kiện export/download.
6. Dùng audit metadata, source refs và data categories để xác định records khả dĩ; chỉ xem raw khi có authority.
7. Kiểm logs, CI/secrets, support sessions, OAuth grants và các tokens có chung scope.
8. Review khả năng bị truy cập dữ liệu, notification obligations và impact.
9. Yêu cầu vendor cung cấp forensic facts, account usage, bản sao, child processors và phạm vi kiểm chứng.
10. Chạy negative test credential đã revoke thật sự bị từ chối, với synthetic resource khi thử.
11. Track mọi `PENDING/UNKNOWN`, không đóng khi chỉ mới rotate key.

**Revoke token hạn chế truy cập tương lai, không thu hồi bytes đã bị tải trước đó.** Không dùng `ROTATED` để kết luận `NO_EXFILTRATION`.

## 20. Kịch bản B: vendor gửi dữ liệu tenant A cho tenant B

Một webhook dùng `caseRef` không kèm `tenantRef` khiến partner của tenant B nhận status hoặc tài liệu của tenant A.

### Các câu hỏi

- Endpoint/account của recipient nào đã nhận?
- Field set thực gồm status, raw OCR hay identity image?
- Records, tenants và time window nào chịu ảnh hưởng?
- Có delivery retries, DLQ, email/CDN/log/backup copies?
- Recipient có xem, lưu, forward hoặc dùng data không?
- Recipient là processor, independent controller hay đối tác khác trong activity này?
- Có thể restrict/return/delete data và xác minh đến đâu?
- Correction/notification nào cần làm theo luật và hợp đồng?
- Có đường sai tenant khác trong publisher, consumer hoặc join không?

### Containment

```text
Stop webhook route / pause affected consumer
  -> verify trusted tenant/resource ownership
  -> reject unapproved recipient mapping
  -> review old retries/outbox/CDCs
  -> contact unintended recipient via approved channel
  -> reconcile derived copies, backup and logs
  -> synthetic cross-tenant regression
```

Sửa SQL JOIN theo tenant chỉ giải quyết một nguyên nhân. **Phải kiểm cả action/purpose, field projection, authenticated recipient và endpoint destination**. Một mapping đúng vẫn không trao quyền gửi ảnh giấy tờ.

## 21. Kịch bản C: object storage hoặc CDN ở vendor làm lộ tài liệu

Dữ liệu có thể nằm ở current objects, old versions, backup, replicated buckets, CDN cache, signed URLs, thumbnails, OCR output, filename/metadata, support tickets và subprocessor storage.

### Runbook

1. Resolve account, bucket/object, version refs, region, vendor owner.
2. Chặn public access/ACL/policy sai và thu hồi capability links khi phù hợp.
3. Invalidate CDN cache hoặc revoke access ở edge theo khả năng thực.
4. Preserve forensic evidence có thẩm quyền trước destructive cleanup.
5. Kiểm read/export events, log completeness và khoảng exposure.
6. Xác định data classes/subjects/tenants bằng metadata và sample được phép.
7. Rà all versions, metadata, replication, backups, OCR/search/RAG targets.
8. Đánh giá nghĩa vụ notification và mitigations theo thực tế, không chỉ count files.
9. Tạo per-target manifest và chủ sở hữu verification.
10. Test public/cross-tenant access denied sau fix bằng synthetic assets.

**Một delete marker trên current object không chứng minh old versions hoặc CDN/recipient copies đã biến mất.** Immutable backup có thể là `CONTROLLED_PENDING_EXPIRY` với restore gate.

## 22. Kịch bản D: observability processor ghi raw PII/secrets

Một APM vendor vô tình thu `Authorization` headers, SQL bind values và request bodies thay vì metrics/route templates.

### Khắc phục

1. Tắt full payload capture **ngay ở nguồn agent/SDK** và kiểm config effective.
2. Xác định đầu mối vendor, workspace/region, impacted services và earliest capture time.
3. Kiểm access đến historical spans, dashboards, export links, vendor support.
4. Revoke/rotate tokens/signed URLs bị lộ; theo dõi misuse.
5. Restrict historical raw traces và thực hiện deletion/review hợp đồng.
6. Rà subprocessor logging/storage, backups và retention thực.
7. Chuyển metrics sang route template, reasonCode, latency, counters, opaque refs.
8. Dùng synthetic token/PII canary test xem collector và sinks có còn ghi hay không.
9. Theo dõi vendor ACK, những bản còn tồn tại, hạn kiểm/owner.
10. Không coi “debug disabled” tương đương “old raw traces deleted”.

**Redaction tại collector chỉ là lớp thứ hai; raw đã có thể được tạo trước đó.**

## 23. Kịch bản E: AI/OCR provider dùng data ngoài mục đích

Processor OCR được duyệt để trích loại tài liệu, sau đó vendor bật human quality review hoặc routing sang model/subprocessor mới chưa approved.

### Những điều cần làm rõ

- Product/endpoint/account/region/tier/model version cụ thể.
- Input prompt/file/metadata, output OCR text/embedding/summary.
- Mục đích inference, evaluation, fine-tuning/training hay abuse monitoring.
- Actual contract/account settings tại thời điểm nhận dữ liệu.
- Human review và subprocessor locations/access.
- Logs/files/derived model artifacts, vector store và retention.
- Khả năng return/delete/restrict, giới hạn model unlearning.
- Fallback routing do provider thay khi timeout.
- Data đã chuyển trước khi team biết thay đổi không?
- Purpose/contract/notification review.

### Hành động

Dừng route/feature ngoài scope, giới hạn raw inputs, review vendor product settings/terms và child recipients. Đối soát **active files, prompts, logs, annotations, checkpoints và backups**; không tuyên bố “đã unlearn” chỉ nhờ một API deletion receipt. Chạy regression bằng synthetic prompts/documents thay dữ liệu thật.

## 24. Kịch bản F: sự cố nằm tại subprocessor

Processor chính nói infrastructure của họ vẫn an toàn, nhưng subprocessor dùng để lưu temporary images thông báo bị truy cập trái phép.

### Điều tra

1. Dựng subprocessor graph theo **processing relationship**, not only legal entity.
2. Kiểm parent thực sự chuyển data categories nào đến child, vào thời điểm nào.
3. Xác định child có lower-tier subprocessors và support access không.
4. Yêu cầu parent/child phối hợp facts và contractual notification chain.
5. Restrict affected path/account/region để ngăn data tiếp tục chảy.
6. Kiểm temporary storage, logs, backups, analysis artifacts, downstream outputs.
7. Đánh giá vai trò và nghĩa vụ của chính tổ chức đối với affected subjects.
8. Yêu cầu concrete evidence/attestations theo scope, ghi inaccessible targets là `UNKNOWN`.
9. Cập nhật inventory, data flow và change review.
10. Không dùng “parent server unaffected” để đóng incident liên quan dữ liệu ở child.

## 25. Kịch bản G: vendor outage, ransomware và integrity incident

**Outage:** kiểm backlog, retry/dedup, RTO/RPO, những yêu cầu correction/deletion đang chờ và quyền của chủ thể. Nếu cần fallback, chọn only pre-approved recipient/processing scope hoặc giảm tính năng; **không tự chuyển raw profile sang vendor khác**.

**Ransomware:** xác minh vendor mất availability/integrity hay có thể bị exfiltration. Thiếu logs phải là `UNKNOWN`, không kết luận “no leak”. Bảo vệ backup/DR và current deletion ledger; không restore thẳng vào serving environment.

**Integrity:** nếu OCR/status bị sửa, quarantine outputs, xác định affected source revisions, tái đối soát với nguồn có thẩm quyền và xem downstream decisions/notifications đã dựa trên kết quả sai. Audit corrections thay vì overwrite lịch sử.

### Checklist khôi phục

- Quản trị access và credentials ở cả parent/child.
- Trust source revisions/record identities.
- Quarantine disputed outputs.
- Detect duplicate/out-of-order CDC/retries.
- Ensure current classification and retention.
- Validate recipients/region before fallback.
- Test business continuity bằng synthetic traffic.
- Document residual integrity uncertainty.
- Verify no old bug/policy resurrected on restore.

## 26. Đánh giá rủi ro tác động tới người bị ảnh hưởng

Xem xét:

- Direct/quasi identifiers, tài liệu, health/financial, minors hoặc nhóm nhạy cảm theo bối cảnh.
- Khả năng re-identification và data linkage.
- Số lượng subjects, nhưng không coi volume là tiêu chí duy nhất.
- Recipient/attacker capability, đã truy cập, tải, thay đổi hay chỉ có thể truy cập.
- Encryption/keys/mapping thực có bị ảnh hưởng không.
- Khả năng phishing, identity fraud, tài chính, danh tiếng hoặc discrimination.
- Exposure duration, tiếp tục bị truy cập hay đã chặn.
- Có thể revoke token hay data đã bị sao ra ngoài.
- Tác động tới availability/integrity, quyết định xử lý sai.
- Source and vendor logs đầy đủ tới mức nào.
- Subprocessor/backup/AI copies và secondary use.
- Current restoration/notification/correction mitigations.

Phải tách **technical severity (để ưu tiên hành động)** và **privacy/legal risk assessment (để xác định obligations)**. Mã `SEV-2` không tự là ngưỡng pháp lý. Đánh giá có thể thay đổi khi vendor cập nhật evidence.

## 27. Quyết định notification khi facts chưa đủ

Một bảng nội bộ để theo dõi:

| Thuộc tính | Giá trị synthetic | Cách đọc |
| --- | --- | --- |
| Incident | TPI-DEMO-2026-104 | Stable reference |
| Role | Processor-to-controller | Legal xác minh theo activity |
| Initial notice | 2026-11-30 10:15 +07 | Không tự là mốc pháp lý |
| Awareness trigger | REVIEW_PENDING | Xác định theo rule áp dụng |
| Data categories | Identity image, OCR | Mức sensitivity |
| Affected subjects | UNKNOWN_SUBSET | Không bịa count |
| Subprocessors | 1 known, 1 unknown | Cần điều tra |
| Cause | Suspected token misuse | Chưa confirmed root cause |
| Containment | Token revoked | Verify theo target |
| Notice decision | LEGAL_REVIEW_REQUIRED | Không đồng nghĩa auto-notify |
| Draft notice | IN_REVIEW | Chưa gửi |
| Next update | COMMANDER_ASSIGNED | Có deadline vận hành riêng |
| Evidence | Logs partial | Không overclaim |

### Phased reporting

Trong trường hợp quy định/hợp đồng yêu cầu, có thể cần initial notice trước khi có forensic final report. Nội dung nên gồm known facts, dữ liệu bị ảnh hưởng theo mức tin cậy, containment, contact và lịch cập nhật. **Không gửi raw customer lists hoặc claim “none affected” nếu unknown**.

## 28. Phối hợp thông tin xuyên các bên

Các luồng chính: vendor ↔ incident commander, subprocessor→processor→controller, security↔privacy/legal, data owner↔operations, tổ chức↔regulator/affected persons/partners khi applicable.

### Governance

1. Một incident ID, versioned fact table và timeline.
2. Tag facts: **CONFIRMED, SUSPECTED, DISPROVEN, UNKNOWN**.
3. Định rõ sender/recipient, review authorities, secure channel.
4. Bản tin cần đúng đối tượng, tối thiểu field và có confirmed/suspected distinction.
5. Track notice prepared, approved, sent, received/corrected có timestamps.
6. Đừng dùng public status page làm kênh duy nhất tới affected customers.
7. Không cho AI meeting notes tự nhân raw incident logs ra SaaS ngoài scope.
8. Khi subprocessor scope đổi, update affected recipients theo nghĩa vụ.
9. Có escalation khi vendor quá hạn phản hồi.
10. Ghi communication copies vào evidence inventory và retention.

## 29. Các điều khoản incident cần map từ hợp đồng

Processor/third-party inventory nên liên kết chính xác **DPA/contract version và scope** tới:

- Định nghĩa incident/breach phải thông báo.
- Awareness/clock trigger và cách tính thời hạn.
- Contact chính thức/24×7 channel.
- Information requirements và update cadence.
- Forensic support/audit/assessment cooperation.
- Evidence preservation, confidentiality và access.
- Subprocessor flow-down incident obligations.
- Hỗ trợ data subject requests và notifications.
- Return/restriction/deletion khi cần, backup exceptions.
- Business continuity, RTO/RPO và recovery.
- Incident access/credential revocation procedures.
- International transfer/location constraints.
- Termination/exit và post-contract data obligations.
- Contract dispute/liability matters do legal xem xét.

**Một hợp đồng ký với parent vendor không chứng minh mọi child product/tier/region đã thuộc scope.** Điều khoản pháp lý và cấu hình runtime phải đối chiếu.

## 30. Processor acknowledgment khác remediation verification

| Trạng thái | Ý nghĩa có thể kết luận |
| --- | --- |
| `NOTICE_RECEIVED` | Bên nhận đã nhận thông báo |
| `INCIDENT_ACKNOWLEDGED` | Vendor nhận yêu cầu phối hợp |
| `CONTAINMENT_CLAIMED` | Vendor tuyên bố đã chặn |
| `CONTAINMENT_OBSERVED` | Có kiểm thực tế đường cụ thể |
| `PATCH_DEPLOYED` | Thay đổi kỹ thuật được triển khai |
| `PATCH_VERIFIED` | Regression test đạt trong scope |
| `DELETION_REQUEST_SENT` | Yêu cầu xử lý data được gửi |
| `DELETION_ACK_RECEIVED` | Nhận acknowledgment |
| `ACTIVE_DATA_ATTESTED_DELETED` | Vendor xác nhận trong phạm vi active |
| `BACKUP_PENDING_EXPIRY` | Backup còn theo policy có giới hạn |
| `SUBPROCESSOR_PENDING` | Target child chưa được đối soát |
| `UNKNOWN_VISIBILITY` | Chưa có khả năng kiểm target |
| `CLOSED_WITH_SCOPE` | Closure theo criteria và residual risk |

Không suy `HTTP 202` hoặc `ticket resolved` thành “all backups/subprocessors verified deleted”.

## 31. Copy inventory khi xảy ra third-party incident

```text
Production source
  -> Vendor API request/response
    -> Active processor data
    -> Temporary files and OCR/AI outputs
    -> Vendor logs / trace / support tickets
    -> Retries / DLQ / broker archive
    -> Subprocessor / human annotators
    -> CDN / index / vector features / caches
    -> Backup / replica / immutable retention
  -> Internal outbox, export, telemetry and backups
```

Mỗi target cần `targetRef`, `processor/subprocessor`, `location`, `timeWindow/sourceRevision`, `dataCategories`, `classification`, `purpose`, `retention/hold`, `operationState`, `verificationState`, `evidenceRef`, `owner` và `nextAction`.

Nếu vendor tạo thêm storage/subprocessor chưa duyệt, inventory phải nhận **observed flow mới**, không chỉ copy desired state. **Không có quyền xem vendor backup** nghĩa là hạn chế visibility, không phải target trống.

## 32. Retention, legal hold và deletion trong incident

Một sự cố có thể đồng thời đòi hỏi:

- Xóa data hết purpose hoặc chuyển sai recipient.
- Giữ bounded forensic evidence theo thẩm quyền.
- Restrict data/copies đang chờ điều tra.
- Giữ backup immutable theo retention đã được phê duyệt.
- Hỗ trợ deletion/correction/restriction request của chủ thể.
- Thu hồi quyền vendor/support/secondary use.
- Đối soát subprocessor và model/AI derived data.

### Workflow

1. Xác minh chính sách/obligations/hold thực sự áp dụng.
2. Tách active business data khỏi incident evidence store.
3. Cấm sử dụng mục đích khác trong lúc giữ data.
4. Lập manifest cho primary, logs, cache, AI, backups và external recipients.
5. Dừng transfer mới, áp revoke và tombstone/revision guards.
6. Thực hiện delete/return/restrict theo từng target có quyền.
7. Kiểm receipts/attestations bằng scope và method.
8. Đặt `CONTROLLED_PENDING_EXPIRY` cho immutable copies khi phù hợp.
9. Không tự xóa evidence cần giữ theo nghĩa vụ.
10. Ghi `VERIFIED/PENDING/UNKNOWN`, owner và next review.

## 33. Restore gate sau sự cố

Một snapshot cũ có thể chứa:

- Source revision trước deletion.
- API token đã revoke.
- IAM/ACL/cross-tenant bug cũ.
- Unpatched service và vendor endpoint routing sai.
- Data classification cũ hoặc out-of-purpose fields.
- Raw logs/traces và AI embeddings/feature indexes.

### Runbook

1. Restore vào isolated/quarantined environment.
2. Chặn public traffic, email/SMS/payments, third-party API/webhooks.
3. Bảo vệ evidence/verify backup integrity và KMS grants.
4. Nạp **authoritative current deletion, classification, hold, revocation ledgers**.
5. Loại/cách ly dữ liệu đã tombstoned, kiểm source revisions và stale CDC.
6. Re-apply current tenant/purpose/processor approval và region.
7. Kiểm credentials revoked và deny old unapproved endpoints.
8. Reconcile search/BI/RAG/AI outputs trước serving.
9. Chạy synthetic canary và negative access tests.
10. Ghi verification scope, owner, pending/unknown.
11. Chỉ release khi authorized gate approves.
12. Cleanup restore copies và temporary grants đúng retention.

**Backup restored thành công không đồng nghĩa incident/privacy state được phục hồi.**

## 34. Recovery fallback không được tạo incident thứ hai

Nếu vendor OCR/email/AI ngừng dịch vụ, một team có thể muốn chuyển sang vendor mới.

Trước khi route lại production data:

- New processor đã được onboarding theo activity/account/region/contract chưa?
- Có quyền xử lý same data categories/purpose/tenant không?
- AI training/retention/logging settings khác vendor cũ không?
- Có thể giảm payload hoặc queue metadata thay vì gửi raw không?
- Service identity có least-privilege và audit?
- Provider mới có subprocessor/backup/transfer obligations?
- Có revoke/TTL khi temporary fallback kết thúc?
- Tác động của retries/duplicate requests và source revisions?
- Approvals/emergency exception có điều kiện nào?

**Giảm chức năng hoặc queue an toàn** có thể tốt hơn gửi full profile tới vendor chưa duyệt. Emergency approval không phải wildcard grant vô thời hạn.

## 35. YAML policy cho third-party incident

Ví dụ sau là **đặc tả governance**, không phải configuration thực thi sẵn:

```yaml
third_party_incident_policy:
  policy_id: THIRD-PARTY-INCIDENT-V1
  state: DRAFT_FOR_REVIEW
  module_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: security-incident-response-owner

  intake:
    verified_vendor_security_channel: required
    inventory_relationship_ref: required_or_unknown
    unknown_vendor: ESCALATE_AND_RESTRICT
    no_raw_pii_in_general_tickets: true

  scope:
    activity_purpose_and_contract: required
    data_categories_classification: required_or_unknown
    tenants_and_subjects: required_or_unknown
    processor_and_subprocessor_graph: required_or_unknown
    event_time_window_and_confidence: required
    active_log_derived_backup_copy_targets: required_or_unknown

  containment:
    preauthorized_emergency_revoke_runbook: required
    stop_unapproved_egress: true
    no_unreviewed_vendor_fallback: true
    forensic_preservation_review: required

  notifications:
    legal_and_contract_assessment: required
    clock_source: APPLICABLE_RULE_OR_CONTRACT
    universal_deadline_hardcoded: false
    approved_sender_and_secure_channel: required
    factual_versioned_updates: required
    recipient_specific_minimization: required

  remediation:
    processor_ticket_closed_not_equivalent_to_verified: true
    credentials_and_policy_regression: required
    per_target_copy_verification: required
    subprocessor_and_backup_reconciliation: required
    restore_current_ledger_gate: required
    unresolved_owners_and_actions: required

  evidence:
    restricted_vault: required
    actor_source_time_zone_refs: required
    no_credentials_or_raw_pii_in_audit: true
    preservation_retention_review: required

  closure:
    affected_scope_review: required
    notification_obligations_review: required
    tests_and_target_outcomes: required
    residual_risk_decision: required
    processor_inventory_update: required
    post_incident_review: required

  governance:
    approval_ref: null
    reviewing_roles:
      - incident-commander
      - security-engineering
      - privacy-and-legal
      - data-owner
      - processor-relationship-owner
```

- `DRAFT_FOR_REVIEW` và `approval_ref: null` nghĩa là chưa phê duyệt.
- `required_or_unknown` buộc ghi unknown có owner, không gán default “none”.
- `universal_deadline_hardcoded: false` tránh lẫn legal regimes.
- Muốn enforce phải map vào trusted workflow, IAM/egress, incident management, contract registry và evidence verification.

## 36. JSON Schema cho incident update metadata

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ThirdPartyIncidentUpdateV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "incidentRef",
    "relationshipRef",
    "reportVersion",
    "reportedAt",
    "incidentState",
    "scopeConfidence",
    "sourceNoticeRef"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "incidentRef": {"type": "string", "maxLength": 100},
    "relationshipRef": {"type": "string", "maxLength": 100},
    "reportVersion": {"type": "integer", "minimum": 1},
    "reportedAt": {"type": "string", "format": "date-time"},
    "incidentState": {
      "enum": [
        "RECEIVED", "TRIAGE", "CONTAINMENT_IN_PROGRESS",
        "SCOPE_INVESTIGATION", "REMEDIATION_IN_PROGRESS",
        "VERIFYING", "RECONCILING", "CLOSED_WITH_SCOPE"
      ]
    },
    "scopeConfidence": {
      "enum": ["CONFIRMED", "PARTIAL", "PLAUSIBLE", "UNKNOWN"]
    },
    "sourceNoticeRef": {"type": "string", "maxLength": 120},
    "affectedCategoryRefs": {
      "type": "array",
      "uniqueItems": true,
      "maxItems": 30,
      "items": {"type": "string", "maxLength": 80}
    },
    "affectedScopeRef": {"type": "string", "maxLength": 120},
    "subprocessorScope": {
      "enum": ["KNOWN", "PARTIAL", "UNKNOWN", "NOT_APPLICABLE"]
    },
    "containmentRef": {"type": "string", "maxLength": 120},
    "notificationAssessmentRef": {"type": "string", "maxLength": 120},
    "copyReconciliationRef": {"type": "string", "maxLength": 120}
  }
}
```

Schema giới hạn format nhưng **không xác minh sự thật, legal role, notification clock hoặc approval**. Backend phải chống client mass assignment (tự gửi `incidentState=CLOSED_WITH_SCOPE`), validate actor/relationship, timestamps, version ordering và evidence provenance. `format` behavior phụ thuộc validator; test cụ thể. Không đưa raw payload vào generic `description` field.

## 37. SQL: mô hình quan hệ cho incident và target evidence

Một incident record nên tách khỏi các bảng **timeline event, affected flow, target verification, notification decision**, tránh một JSON blob khổng lồ có thể chứa PII và mất history.

```sql
-- PostgreSQL - schema minh họa, không phải migration production.
CREATE TABLE third_party_incidents (
    incident_ref           TEXT PRIMARY KEY,
    relationship_ref       TEXT NOT NULL,
    initial_category       TEXT NOT NULL,
    current_state          TEXT NOT NULL,
    source_notice_ref      TEXT NOT NULL,
    source_confidence      TEXT NOT NULL,
    classification_ref     TEXT NOT NULL,
    incident_owner_ref     TEXT NOT NULL,
    received_at            TIMESTAMPTZ NOT NULL,
    policy_ref             TEXT NOT NULL,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE third_party_incident_timeline (
    incident_ref      TEXT NOT NULL
        REFERENCES third_party_incidents(incident_ref),
    event_seq         BIGINT NOT NULL,
    event_type        TEXT NOT NULL,
    event_at          TIMESTAMPTZ NOT NULL,
    observed_at       TIMESTAMPTZ NOT NULL,
    source_ref        TEXT NOT NULL,
    confidence       TEXT NOT NULL,
    actor_ref         TEXT NOT NULL,
    evidence_ref      TEXT,
    PRIMARY KEY (incident_ref, event_seq)
);

CREATE TABLE third_party_incident_targets (
    incident_ref       TEXT NOT NULL
        REFERENCES third_party_incidents(incident_ref),
    target_ref          TEXT NOT NULL,
    processor_ref       TEXT NOT NULL,
    data_category_ref   TEXT NOT NULL,
    copy_type           TEXT NOT NULL,
    operation_state     TEXT NOT NULL,
    verification_state  TEXT NOT NULL,
    evidence_ref        TEXT,
    next_action_ref     TEXT,
    owner_ref           TEXT NOT NULL,
    last_checked_at     TIMESTAMPTZ,
    PRIMARY KEY (incident_ref, target_ref)
);

CREATE TABLE third_party_notification_decisions (
    incident_ref       TEXT NOT NULL
        REFERENCES third_party_incidents(incident_ref),
    decision_ref       TEXT NOT NULL,
    applicable_rule_ref TEXT NOT NULL,
    awareness_assessment_ref TEXT NOT NULL,
    recipient_role_ref TEXT NOT NULL,
    decision_state     TEXT NOT NULL,
    decision_owner_ref TEXT NOT NULL,
    approved_at        TIMESTAMPTZ,
    sent_at            TIMESTAMPTZ,
    delivery_evidence_ref TEXT,
    PRIMARY KEY (incident_ref, decision_ref)
);
```

### Lưu ý triển khai

- Không dùng bảng timeline để lưu raw screenshots, payload hoặc secrets.
- `event_at` là mốc sự kiện, `observed_at` là lúc hệ ghi nhận; không trộn hai thời gian.
- Cần foreign keys tới **processor inventory** và scope, nhưng actual schema phải có version/tenant segmentation phù hợp.
- Incident có thể thay đổi scope nhiều lần; muốn audit đúng cần history/append-only changes.
- Một target có thể chứa nhiều versions/subprocessors; key có thể cần thêm `versionRef`.
- `notification_decisions` phải có legal authority review và validated awareness semantics, không tính deadline tự động chỉ từ SQL.
- Tránh direct UPDATE bởi requester trên `current_state` hoặc `decision_state`; dùng authorized workflow.
- Apply access controls/retention cho bảng incident vì metadata vẫn nhạy cảm.
- Cần indexes/performance, schema migrations, encryption và transaction isolation tùy hệ thật.
- Đừng dùng model này để suy quan hệ pháp lý; nó lưu **đánh giá có nguồn**.

### Query tìm targets chưa hoàn tất

```sql
SELECT
    incident_ref,
    target_ref,
    processor_ref,
    copy_type,
    verification_state,
    owner_ref
FROM third_party_incident_targets
WHERE incident_ref = 'TPI-DEMO-2026-104'
  AND verification_state NOT IN (
      'VERIFIED_WITH_SCOPE',
      'NOT_APPLICABLE_WITH_EVIDENCE'
  );
```

Query chỉ cho danh sách **candidate unresolved targets** theo field state, không chứng minh tất cả targets đã được inventory. Đặc biệt, một bảng không có row nào không đồng nghĩa không tồn tại vendor copies.

## 38. Python: policy triage không tự ra kết luận pháp lý

Mã sau minh họa tách **technical priority** và **need-for-human legal assessment** với dữ liệu synthetic.

```python
from dataclasses import dataclass
from enum import Enum

class Priority(str, Enum):
    URGENT = "URGENT"
    HIGH = "HIGH"
    STANDARD_REVIEW = "STANDARD_REVIEW"

@dataclass(frozen=True)
class IncidentSignal:
    vendor_verified: bool
    source_classification: str
    confirmed_unauthorized_access: bool
    suspected_credential_compromise: bool
    cross_tenant_disclosure: bool
    continuing_exposure: bool
    subprocessor_scope_known: bool
    relationship_known: bool

@dataclass(frozen=True)
class TriageResult:
    priority: Priority
    restrict_new_transfer: bool
    require_privacy_legal_review: bool
    reason_codes: tuple[str, ...]

def triage(signal: IncidentSignal) -> TriageResult:
    reasons: list[str] = []

    if not signal.vendor_verified:
        reasons.append("NOTICE_AUTHENTICITY_REVIEW")
    if not signal.relationship_known:
        reasons.append("UNKNOWN_PROCESSOR_RELATIONSHIP")
    if not signal.subprocessor_scope_known:
        reasons.append("SUBPROCESSOR_SCOPE_UNKNOWN")

    if signal.continuing_exposure:
        reasons.append("CONTINUING_EXPOSURE")
    if signal.suspected_credential_compromise:
        reasons.append("CREDENTIAL_COMPROMISE_SUSPECTED")
    if signal.cross_tenant_disclosure:
        reasons.append("CROSS_TENANT_DISCLOSURE")
    if signal.confirmed_unauthorized_access:
        reasons.append("UNAUTHORIZED_ACCESS_CONFIRMED")

    sensitive = signal.source_classification in {
        "RESTRICTED", "CONFIDENTIAL", "UNKNOWN"
    }
    high_risk_signal = (
        signal.continuing_exposure
        or signal.cross_tenant_disclosure
        or signal.suspected_credential_compromise
        or signal.confirmed_unauthorized_access
    )

    if signal.continuing_exposure or (
        sensitive and high_risk_signal
    ):
        priority = Priority.URGENT
    elif high_risk_signal or sensitive:
        priority = Priority.HIGH
    else:
        priority = Priority.STANDARD_REVIEW

    restrict = (
        signal.continuing_exposure
        or not signal.relationship_known
        or not signal.vendor_verified
    )

    return TriageResult(
        priority=priority,
        restrict_new_transfer=restrict,
        require_privacy_legal_review=True,
        reason_codes=tuple(reasons) or ("REVIEW_FACTS",),
    )

example = IncidentSignal(
    vendor_verified=True,
    source_classification="RESTRICTED",
    confirmed_unauthorized_access=False,
    suspected_credential_compromise=True,
    cross_tenant_disclosure=False,
    continuing_exposure=True,
    subprocessor_scope_known=False,
    relationship_known=True,
)

result = triage(example)
assert result.priority is Priority.URGENT
assert result.restrict_new_transfer is True
assert result.require_privacy_legal_review is True
assert "SUBPROCESSOR_SCOPE_UNKNOWN" in result.reason_codes
```

### Phạm vi và giới hạn

- Đây là **policy demonstration**, không phải incident classification engine được phê duyệt.
- `vendor_verified` là fact đã kiểm từ trusted channel, không do client tự nhập.
- Priority là **ưu tiên kỹ thuật**, không quyết định có nghĩa vụ regulator/customer notice.
- `restrict_new_transfer` cần mapping vào safe containment runbook và exceptions khi business continuity cần; không là lệnh IAM tự động.
- Những trường `UNKNOWN` không phải bằng chứng không bị ảnh hưởng.
- Không xét đầy đủ geography, incident impact, special categories hoặc data subject harm.
- Production cần policy versions, risk ownership, signed approvals, audit, metrics và tests.
- Không chạy mã với dữ liệu người thật hoặc vendor credentials.
- Tự động hóa có thể giúp nhắc **legal review**; không thay vai trò legal/privacy.

## 39. Java/Spring Boot: boundary xử lý notice và containment

Một application có thể nhận signed/vendor-authenticated webhook security notice, nhưng **không tự tin nội dung notification là authority**. Mẫu:

```java
package example.thirdparty;

import java.time.OffsetDateTime;

public record VendorIncidentNotice(
    String externalNoticeRef,
    String relationshipRef,
    String categoryCode,
    OffsetDateTime observedAt
) {}

public record AuthenticatedVendorContext(
    String vendorIdentityRef,
    String channelRef
) {}

public record IncidentIntakeResult(
    String incidentRef,
    String reviewState
) {}
```

Service boundary:

```java
package example.thirdparty;

public final class ThirdPartyIncidentIntakeService {
    private final VendorRelationshipRegistry registry;
    private final IncidentCaseStore cases;
    private final ContainmentDecisionService containment;
    private final IncidentAudit audit;

    public ThirdPartyIncidentIntakeService(
        VendorRelationshipRegistry registry,
        IncidentCaseStore cases,
        ContainmentDecisionService containment,
        IncidentAudit audit
    ) {
        this.registry = registry;
        this.cases = cases;
        this.containment = containment;
        this.audit = audit;
    }

    public IncidentIntakeResult intake(
        AuthenticatedVendorContext caller,
        VendorIncidentNotice notice
    ) {
        var relation = registry.requireRelationship(
            notice.relationshipRef()
        );

        if (!relation.isVendorIdentityAuthorized(
                caller.vendorIdentityRef())) {
            audit.rejectNotice(
                caller.vendorIdentityRef(),
                "RELATIONSHIP_MISMATCH"
            );
            throw new SecurityException("NOTICE_NOT_ACCEPTED");
        }

        var incident = cases.createOrUpdateVersioned(
            notice.externalNoticeRef(),
            relation.relationshipRef(),
            notice.categoryCode(),
            notice.observedAt(),
            caller.channelRef()
        );

        containment.requestHumanReviewedEmergencyDecision(
            incident.incidentRef(),
            relation.relationshipRef()
        );

        audit.noticeAccepted(
            incident.incidentRef(),
            relation.relationshipRef()
        );

        return new IncidentIntakeResult(
            incident.incidentRef(),
            "TRIAGE_REQUIRED"
        );
    }
}
```

Các interfaces/classes ngoài records là **minh họa chưa biên dịch độc lập**. Trong production cần:

1. Kiểm chữ ký/authentication của notice theo vendor, chống replay/nonce và impersonation.
2. Rate limits và size/schema/unknown-field validation.
3. Kiểm trusted relationship/account và contract scope.
4. Xử lý duplicate/upsert có version; không đổi facts theo event cũ.
5. Không log raw vendor message/headers/token.
6. Tách intake với **authorized containment actions** và emergency permissions.
7. Decision có thể cần chạy song song với notification clock; không đợi transaction đầu hoàn thành để bắt đầu review.
8. Bảo vệ incident IDs, tenant scope và evidence.
9. Retry/queue/DLQ không tự lưu full sensitive notice.
10. Khi vendor đổi subprocessor/endpoint, trigger inventory re-review.

## 40. YAML manifest cho target-specific remediation

Một kế hoạch xử lý copies:

```yaml
incident_remediation_manifest:
  schema_version: 1
  incident_ref: TPI-DEMO-2026-104
  processor_relationship_ref: REL-OCR-DEMO-104
  source_asset_ref: DOC-DEMO-104
  source_revision: 19
  tenant_scope_ref: TENANT-SCOPE-DEMO-A
  classification_ref: RESTRICTED_IDENTITY
  processing_purpose_ref: CASE_VERIFICATION
  containment_decision_ref: CONTAIN-DEMO-104

  targets:
    - target_ref: compromised_vendor_api_credential
      operation_state: REVOKED
      verification_state: VERIFIED_WITH_SCOPE
      evidence_ref: IAM-REVOKE-DEMO-104
    - target_ref: vendor_active_document_store
      operation_state: RESTRICTED
      verification_state: VENDOR_REVIEW_PENDING
    - target_ref: vendor_ocr_results
      operation_state: QUARANTINED
      verification_state: PENDING
    - target_ref: subprocessor_temp_storage
      operation_state: INVESTIGATING
      verification_state: UNKNOWN
    - target_ref: vendor_telemetry_logs
      operation_state: RETENTION_REVIEW
      verification_state: PENDING
    - target_ref: vendor_backup_copy
      operation_state: CONTROLLED_PENDING_EXPIRY
      verification_state: RESTORE_GATE_REQUIRED
    - target_ref: our_search_rag_index
      operation_state: REINDEXED_WITH_CURRENT_POLICY
      verification_state: VERIFIED_WITH_SCOPE
      evidence_ref: SEARCH-VERIFY-DEMO-104

  notification:
    legal_and_contractual_decision_ref: REVIEW-IN_PROGRESS
    externally_sent_ref: null

  overall:
    state: RECONCILING
    all_copies_deleted: false
    owner_role: INCIDENT_COPY_RECONCILIATION_OWNER
    closure_approval_ref: null
```

### Đọc manifest đúng

- Revoke credential đã verified **không** nghĩa data đã exfiltrate được thu hồi.
- `VENDOR_REVIEW_PENDING` không được ép `VERIFIED` vì có một email cam kết.
- `CONTROLLED_PENDING_EXPIRY` là trạng thái còn bản backup, có restrictions và gate.
- `search_rag_index` phải chứng minh áp source revisions/current permissions, không chỉ job accepted.
- `all_copies_deleted: false` là kết luận đúng khi target vẫn pending/unknown.
- `notification...review` không đồng nghĩa không có nghĩa vụ; phải có owner và legal assessment.
- Incident manifest cũng có data linkage, nên phải hạn access, retention và raw secret handling.

## 41. Auditing incident với thông tin tối thiểu

Một audit record:

```json
{
  "eventType": "third_party_incident_action",
  "eventRef": "AUDIT-TPI-DEMO-104",
  "incidentRef": "TPI-DEMO-2026-104",
  "relationshipRef": "REL-OCR-DEMO-104",
  "actorRef": "IR-ACTOR-DEMO-04",
  "action": "REVOKE_VENDOR_TOKEN",
  "decisionRef": "IR-AUTH-DEMO-104",
  "policyRef": "THIRD-PARTY-INCIDENT-V1",
  "executionState": "EXECUTED",
  "verificationState": "VERIFIED_WITH_SCOPE",
  "evidenceRef": "IAM-REVOKE-DEMO-104",
  "observedAt": "2026-11-30T10:40:00+07:00"
}
```

### Phân biệt bốn loại bằng chứng

- **Decision evidence:** ai được phép quyết định và vì sao.
- **Execution evidence:** lệnh/action thực sự chạy ở đâu.
- **Target verification:** đường nào đã được kiểm với method/time và rights.
- **Communication evidence:** notice đã gửi/nhận hoặc decision chưa gửi theo quy định nào.

Một API call trả success chỉ cho **execution**, không tự cho target verification. Không đưa plaintext token, SQL binds, identity photos hoặc raw vendor forensic logs vào audit phổ thông.

## 42. Monitoring: đo incident readiness trước khi có sự cố

| Metric | Mục tiêu kiểm soát |
| --- | --- |
| `processor_incident_contact_coverage` | Có security contact đúng và kiểm được? |
| `relationships_with_current_dpa` | Contract scope phù hợp product/region? |
| `subprocessor_chain_visibility` | Biết mức nào của child processing? |
| `incident_notice_ingest_latency` | Từ vendor gửi đến khi đội nhận bao lâu? |
| `triage_ack_latency` | Sự kiện được owner tiếp nhận sớm? |
| `containment_time_by_action` | Token revoke, egress block mất bao lâu? |
| `unreviewed_notice_clocks` | Có nghĩa vụ thông báo chưa được đánh giá? |
| `vendor_update_overdue_count` | Vendor chưa cập nhật theo cadence? |
| `unknown_affected_tenant_scope` | Phạm vi tenants chưa xác định? |
| `subprocessor_incident_pending` | Child target chưa có thông tin? |
| `copies_without_owner` | Target không có người xử lý? |
| `evidence_retention_gaps` | Evidence missing/beyond purpose? |
| `unapproved_continuing_egress` | Data còn gửi sau suspension? |
| `raw_pii_in_incident_communications` | Ticket/chat/email có raw data? |
| `credential_revocation_validation_failures` | Token còn dùng sau revoke? |
| `retry_or_cdc_reintroduction_findings` | Replays tạo data cũ không? |
| `backup_restore_gate_failures` | Policy/deletion mismatch sau restore? |
| `notification_decisions_without_owner` | Quyết định pháp lý chưa có người chịu trách nhiệm? |
| `reopen_rate_after_vendor_closed` | Incident bị đóng trước khi scope rõ? |
| `synthetic_canary_leak_findings` | Canary xuất ở sink sai trong scope test? |
| `post_incident_actions_overdue` | Root-cause controls chưa sửa? |

**Thời gian khắc phục nhanh không tự chứng minh điều tra đầy đủ.** Theo dõi song song coverage, quality và unresolved risks. Đừng đưa raw customer IDs vào metrics labels.

## 43. Ma trận kiểm thử cho third-party incident

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Notice từ domain gần giống vendor | Không tự tin; xác thực qua kênh chính thức |
| Vendor notice hợp lệ nhưng không có relationship ref | REVIEW_REQUIRED, không tự gán data scope |
| Vendor chỉ nói “possible breach” | Suspected/unknown, không tự confirmed/false |
| Processor báo data ảnh hưởng 1 tenant, telemetry chỉ ra 2 | Scope conflict, investigation |
| Token compromised có quyền read all | Urgent containment và privilege review |
| Token rotated nhưng revoked token vẫn hoạt động | Containment verification fail |
| Credential lộ trong general incident ticket | Security finding, revoke/restrict |
| Public URL đã đóng, CDN cache còn | Pending target, không all remediated |
| Object delete marker nhưng noncurrent versions còn | Version-aware review |
| Vendor logs chỉ lưu 2 ngày nên không có access evidence | UNKNOWN, không “no exfiltration” |
| RLS tenant đúng nhưng webhook sai recipient | Egress/purpose test fail |
| Broker retries tiếp tục gửi sai tenant | Pause/reconcile queue |
| AI provider fallback tới model vendor chưa duyệt | Block/change review |
| Processor bật training feature ngoài purpose | Stop route, copy/artifact review |
| Subprocessor mới không có approval | Change review affected flow |
| Parent says unaffected; child reports leak | Parent/child copy graph investigation |
| Vendor báo status page “operational” | Không tự đóng confidentiality incident |
| Legal deadline tính từ ticket close | Test fail, review applicable awareness |
| Hạn 72h bị hardcode cho mọi jurisdiction | Test fail, use legal/contract registry |
| Pending forensic report, legal review chưa bắt đầu | Escalation |
| Support agent copy full identity image vào chat | Data minimization breach/finding |
| Vendor gửi CSV người bị ảnh hưởng qua email không mã hóa | Secure evidence transport review |
| Emergency backup restore mở webhooks ngoài scope | Restore gate fail |
| Backup chứa revoked API token | Token/access check before serving |
| CDC replay hồi sinh deleted subject | Tombstone/version check fail |
| Incident bị sửa status CLOSED bởi untrusted webhook | Authz/mass-assignment test fail |
| Duplicate notice làm tạo 10 incidents độc lập | Dedup/idempotent intake |
| Older vendor update overwrite new facts | Version-order control |
| No incident owner assigned | Escalation, không silent close |
| Processor ACK_RECEIVED được coi physical erase | Verification semantics fail |
| Vendor backup immutable chưa hết hạn | Pending expiry with restrictions |
| Vendor patch deployed nhưng regression chưa chạy | Not verified |
| Unknown subprocessor location | UNKNOWN, location review |
| Offboarded token vẫn connect vendor API | Access revoke test fail |
| New recipient added during emergency fallback | Approval/purpose review |
| Incident notification gửi full customer list ra public | No-raw communications test fail |
| Synthetic canary xuất ngoài approved sandbox | Containment/incident finding |
| Không thấy synthetic canary ở một sink | PASS chỉ trong observed scope |
| Security severity được dùng thay legal risk threshold | Separation-of-assessment test fail |
| Contract/DPA là bản cũ không cover service tier | Contract scope review |
| Processor inventory xóa relationship khi offboard | Audit/lineage continuity test fail |
| Closure thiếu target backup/subprocessor unknown | Không claim full verified |
| Internal status “resolved” nhưng vendor case pending | Reconciliation remains |
| Vendor notice bị forward kèm auth header | Incident comm data minimization fail |

### Test thiết kế đúng

- **Positive:** authenticated notice được nhận; action containment hợp lệ hoạt động; synthetic integration vẫn chạy sau scope fix.
- **Negative:** wrong tenant, extra fields, unauthorized closure, stale updates, unapproved vendor, incomplete evidence.
- **Failure paths:** vendor timeout, missing logs, incomplete subprocessor scope, expired contracts, backup lock.
- **Concurrent/replay:** duplicate incident messages và out-of-order corrections.
- **Evidence:** ghi action/version/sink/scope, không raw PII.

Không thử hệ production bằng cách cố gửi data người thật sang vendor chưa duyệt chỉ để chứng minh policy deny. Dùng **synthetic resources và test principals**.

## 44. Synthetic canary cho egress và incident detection

Một fixture:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "caseRef": "CASE-TEST-TPI-104",
  "relationshipRef": "REL-TEST-OCR-104",
  "classificationRef": "RESTRICTED_TEST",
  "syntheticContact": "thirdparty-canary@example.test",
  "syntheticNote": "SYNTHETIC_THIRD_PARTY_INCIDENT_CANARY_8Q5",
  "fakeCredential": "FAKE_TPI_SECRET_8Q5",
  "sourceRevision": 11
}
```

### Assertions

```text
GIVEN a test third-party incident notice from approved channel
WHEN intake receives same notice twice
THEN one logical incident is tracked with versioned updates
 AND no raw body/secret is logged

GIVEN vendor token has been revoked
WHEN synthetic workload attempts previously permitted access
THEN access is denied
 AND audit records verification outcome

GIVEN vendor is suspended due to unapproved subprocessor
WHEN application attempts to forward synthetic sensitive document
THEN egress denies unapproved endpoint/recipient
 AND owner receives a review task

GIVEN tenant A synthetic case exists
WHEN partner B requests its status/attachment
THEN tenant/recipient authorization denies
 AND no raw synthetic content reaches partner B

GIVEN source deletion at revision 12 supersedes revision 11
WHEN old event/backup is replayed
THEN source cannot be reintroduced to served processor/index
 AND restore remains gated

GIVEN processor acknowledgment says REQUEST_RECEIVED
WHEN case report is generated
THEN outstanding backup and subprocessor targets stay PENDING
 AND overall verification is not marked complete

GIVEN a synthetic canary is submitted only to approved test flow
WHEN observability, vendor inbox, DLQ, backup and export paths are inspected
THEN prohibited sinks have no matching raw canary within checked scope
 AND unseen targets are explicitly UNKNOWN
```

### Điều giới hạn canary

- Không dùng raw PII hoặc live secrets làm canary.
- Không gửi tới production account ngoài approved test route.
- Một bản bị encoded/hashed/truncated có thể thoát exact-string search.
- “No match” ở APM không chứng minh không có copy trong vendor backup.
- Test không tự chứng minh compliance với tất cả luật/hợp đồng.
- Ghi test run, policy/contract versions, endpoints, actors, timestamps và coverage.

## 45. Tabletop exercise và phân tích thời gian

Diễn tập định kỳ giúp xác minh quy trình trước sự cố thật. Một kịch bản:

```text
09:00  Vendor sends verified notice: possible token leak
09:08  Security receives/records notice
09:12  Relationship resolves to OCR processing
09:20  Containment revokes token
09:30  Data owner identifies RESTRICTED identity category
09:40  Privacy/legal opens notification assessment
10:15  Vendor reports possible subprocessor storage impact
10:40  Source revision/copy inventory finds backup pending
11:00  Draft internal impact statement with unknowns
11:30  Synthetic regression confirms revoked access
12:00  Follow-up to vendor pending forensic details
```

Các thời điểm là **giả định**, không mô phỏng deadline pháp lý. Khi diễn tập, đánh giá:

- Security contact có hoạt động ngoài giờ?
- Có biết contract và processor/subprocessor graph không?
- Đội xác định actor/token/account/region nhanh thế nào?
- Có quyền emergency revoke mà không cần broad admin không?
- Có ai phụ trách **awareness clock** và notifications không?
- Team có dùng chat/email để chia sẻ PII không?
- Có biết những backup/AI/log copies cần đối soát không?
- Vendor chậm phản hồi thì fallback/escalation ra sao?
- Test nào đủ chứng minh containment?
- Bản báo cáo có ghi uncertainties hoặc cố viết “resolved” không?

**Tabletop PASS** chỉ phản ánh năng lực được thử, không chứng minh incident thật hoặc vendor thực tế chắc chắn xử lý như vậy.

## 46. Post-incident review (PIR) và cải tiến phòng ngừa

Một PIR nên phân tích:

1. Detection gap: tại sao phát hiện muộn?
2. Inventory gap: thiếu vendor/subprocessor/data flow nào?
3. Purpose gap: có chuyển quá fields cần thiết?
4. Identity gap: service accounts/quyền quá rộng?
5. Notification gap: channel/clock/owner bị chậm?
6. Containment gap: token/revoke/egress controls nào không hiệu lực?
7. Evidence gap: logs/copies/subprocessors không thể xác minh?
8. Recovery gap: restore/CDC/cache reintroduced old data?
9. Communication gap: raw PII bị dán thêm vào ticket/chat?
10. Contract gap: obligations/contacts không rõ?
11. Operational gap: BCP/fallback kích hoạt vendor chưa duyệt?
12. Test gap: synthetic canary/negative test thiếu?
13. Retention gap: data copies tồn tại quá purpose?
14. Human process gap: escalation/separation-of-duties không rõ?
15. Tracking gap: pending issues đóng nhầm hoặc không có owner?

### Hành động sau PIR

Mỗi action có `actionRef`, owner, priority, scope, deadline, test of effectiveness và state. Không chỉ ghi “đào tạo lại” khi nguyên nhân là **IAM wildcard, missing schema allowlist hoặc contract monitoring**. Khi có root cause, cập nhật processor inventory và repeatable guardrails.

## 47. Checklist closure với phạm vi và rủi ro còn lại

Một incident chỉ nên được đóng theo **tiêu chí cụ thể**:

- [ ] Incident notice được xác thực và lưu ref.
- [ ] Role/relationship/vendor product/account được xác định.
- [ ] Data categories, classification, purpose và time window có đánh giá.
- [ ] Affected confirmed/potential tenants/subjects có confidence.
- [ ] Parent/subprocessor path đã được xét, unknowns được gắn owner.
- [ ] Containment access/egress thực hiện và kiểm các đường quan trọng.
- [ ] Forensic evidence được giữ trong phạm vi, không lan raw PII.
- [ ] Notifications theo luật/hợp đồng được review và thực hiện khi cần.
- [ ] Remediation root cause, patch/config/projection được xác minh.
- [ ] Active, logs, derived, backups, processors đã đưa vào copy manifest.
- [ ] Deletion/return/restriction/correction requests được đối soát đúng.
- [ ] Restore/replay/tombstone regression được xử lý.
- [ ] Vendor ACK và direct target verification được phân biệt.
- [ ] Residual risks/limitations có owner và next action/acceptance.
- [ ] Post-incident review và preventive changes được theo dõi.
- [ ] Closure decision được authorized và lưu version/evidence.

**Có thể đóng case trong một scope đã duyệt khi tồn tại công việc tiếp diễn được giao quản lý rõ ràng**, nhưng không nói `ALL_COPIES_VERIFIED` nếu backup/subprocessor vẫn unknown. Định nghĩa trạng thái closure của tổ chức phải phân biệt **incident containment**, **privacy obligation completion** và **long-term copy reconciliation**.

## 48. Metrics để tránh “đóng ticket quá sớm”

Một số dấu hiệu cần cảnh báo:

- Vendor case `RESOLVED` nhưng internal `CONTAINMENT_VERIFICATION=PENDING`.
- Notification assessment chưa có owner.
- Processor report không có time window/affected data categories.
- Subprocessor chain thiếu effective dates.
- Chưa có test revoked credential/access.
- Old retry/DLQ còn gửi tới endpoint sai.
- Privacy/legal nhận incident quá muộn.
- Retention/backup targets không có method/owner.
- Logs chỉ từ chính vendor, không có customer-side egress telemetry.
- Processor “no exfiltration” nhưng không có đủ audit retention.
- Impacted subject count đổi nhưng không version notice.
- System has active egress to suspended recipient.
- Engineering đã sửa config nhưng không chạy regression.
- Raw screenshots/PII được share trong nhóm incident.
- Model-training/AI derived copies chưa được đánh giá.

Một dashboard chỉ hiện số incidents “closed” có thể khuyến khích đóng nhanh và bỏ sót obligations. Cần đo **scope coverage, action verification, unknowns, pending owners và downstream copies**.

## 49. Sai lầm thường gặp khi xử lý third-party incident

1. **Tin ngay email chưa xác thực**, làm theo link phishing hoặc gửi credentials.
2. **Chỉ tra tên vendor**, không biết product/account/processing activity.
3. **Nhầm processor với controller độc lập**, giao sai notification obligations.
4. **Coi vendor security incident = confirmed personal data breach** trong mọi trường hợp.
5. **Coi không có logs = không có breach**, loại bỏ uncertainty.
6. **Chỉ dùng severity kỹ thuật để quyết định notification**, bỏ legal review.
7. **Áp cùng deadline cho mọi luật và hợp đồng**, sai trigger.
8. **Chờ final forensic report mới mở clock assessment**, có thể trễ.
9. **Không giữ original notice times**, ghi đè timeline.
10. **Mỗi vendor update tạo case mới**, không có dedup/version.
11. **Incident chỉ được trình báo qua procurement**, security/legal nhận muộn.
12. **Chỉ rotate token rồi đóng**, không kiểm downloaded data.
13. **Tin token revoke thành công mà không thử**, không verify.
14. **Dừng app nhưng retry/DLQ vẫn gửi**, continuing exposure.
15. **Xóa mọi logs ngay**, phá chain-of-custody khi cần preservation.
16. **Giữ raw data vô hạn để điều tra**, bỏ retention/purpose.
17. **Dán file có PII vào chat/ticket**, tạo thêm recipients.
18. **Dùng AI summarizer công cộng trên incident log**, new processor risk.
19. **Chỉ chặn current object**, bỏ versions/CDN/backup.
20. **Đánh giá “12 files ít nên an toàn”**, bỏ sensitivity.
21. **Chỉ xét parent vendor**, bỏ subprocessor chain.
22. **Không kiểm remote support location**, chuyển dữ liệu ngoài scope.
23. **Không xem product/tier model training config**, AI purpose drift.
24. **Processor ACK RECEIVED coi là mọi bản xóa**, không verification.
25. **Vendor status page operational coi incident over**, nhầm availability và confidentiality.
26. **Failover sang vendor chưa duyệt**, tạo thêm transfer incident.
27. **Restore backup rồi mở API ngay**, hồi sinh deleted data/token cũ.
28. **Không dùng source revisions**, stale CDC tái tạo data.
29. **Data controller gửi notice công khai full customer IDs**, leak thêm.
30. **Không kiểm quyền notifications sender/recipient**, sai authority.
31. **Một template notice khẳng định không bị ảnh hưởng khi chưa rõ**, overclaim.
32. **Không giữ evidence of who/when sent notice**, thiếu accountability.
33. **Không có target copy inventory**, cleanup theo cảm giác.
34. **Chỉ query source DB, không xét log/AI/processor copies**, thiếu lineage.
35. **Xóa source rồi nói không còn data bên vendor**, không đúng.
36. **Không theo dõi immutable backup exceptions**, báo sai.
37. **Quên legal hold khi cleanup**, có thể phá evidence hợp lệ.
38. **Tuyên bố forensic digest = bằng chứng không exfiltrate**, hiểu sai.
39. **Dùng untrusted notice fields để đổi incident status**, mass assignment.
40. **Không xác thực subprocessor new endpoint**, dễ SSRF/unapproved egress.
41. **Không test normal functionality sau containment**, gây outage thứ hai.
42. **Không test cross-tenant scenarios**, giữ lỗi gốc.
43. **Không monitor direct-to-vendor SDK**, bỏ đường vòng.
44. **Không có owner cho PENDING/UNKNOWN**, case treo.
45. **Chỉ báo “resolved” sau patch merge**, không regression.
46. **Không review contract/DPA version**, obligation không chính xác.
47. **Dùng một vendor claim thay mọi source evidence**, thiếu confidence.
48. **Không cập nhật inventory sau incident**, sự cố lặp lại.
49. **Không diễn tập**, tới incident mới tìm security contact.
50. **Báo all copies purged dù vendor không cho xem backup**, khẳng định vượt chứng cứ.
51. **Không cải thiện minimization ban đầu**, nguyên nhân over-sharing còn.
52. **Tự coi bài Markdown viết xong là Content QA/published**, nhầm technical completion với kiểm chuyên môn.

## 50. Bài thực hành: sự cố tại hệ OCR và notification bên thứ ba

### Bối cảnh

Một nền tảng xác minh hồ sơ có chuỗi xử lý:

- **A — Production case service:** caseRef, tenant, status, classification.
- **B — Restricted object storage:** identity photos/PDFs, versions.
- **C — OCR processor:** trích trường được duyệt.
- **D — OCR subprocessor:** temporary storage/support location.
- **E — Notification SaaS:** email/status.
- **F — CRM/support SaaS:** tickets, attachments, AI summary.
- **G — Observability/APM vendor:** routes/errors/traces.
- **H — AI/RAG provider:** classification/embeddings và model output.
- **I — Event broker/CDC:** outbox, retries, DLQ.
- **J — Analytics/BI:** status aggregates/exports.
- **K — Backup/DR:** snapshots của A/B/I.
- **L — Partner webhook:** chỉ được nhận verification status.
- **M — Processor inventory/contract registry:** approved purposes, fields, subprocessors, regions.
- **N — Security/IAM/egress gate:** credentials, policy enforcement.
- **O — Privacy/legal and data owner:** obligations, scope, affected subjects.
- **P — Incident/evidence/retention/deletion ledger:** timeline, target state.
- **Q — Dev/test:** chỉ synthetic fixtures, không production copies.

### Diễn biến

1. 08:50, C thông báo một service token bị truy cập trái phép; chưa rõ có tải dữ liệu.
2. 09:10, N phát hiện token có quyền read object B trên nhiều tenants.
3. 09:15, vendor nói “no confirmed exfiltration”, logs chỉ giữ 24 giờ.
4. 09:18, team revoke token nhưng scheduled retry I vẫn gửi OCR requests.
5. 09:30, D thông báo có storage replica ở region mới chưa review.
6. 09:40, B tìm thấy current ACL đã private, nhưng old versions và CDN cache chưa kiểm.
7. 10:00, G APM có `Authorization` header và OCR error payload.
8. 10:10, H được bật làm AI fallback trong workflow C nhưng chưa có contract review.
9. 10:30, E nhận full identity number trong common status event.
10. 10:40, L webhook có một event được gửi sai tenant.
11. 11:00, J có historical CSV với quasi-identifiers.
12. 11:15, K backup lưu source revision trước một deletion request.
13. 11:20, C vendor báo `INCIDENT_RESOLVED` vì token đã được đổi.
14. 11:25, O chưa đánh giá contractual/legal notification clock.
15. 11:30, support paste ảnh thật từ B vào ticket chung để giải thích.
16. 12:00, vendor D chỉ ACK request về deletion, chưa báo backup status.

### Nhiệm vụ

1. Đánh giá sự cố gồm bao nhiêu **distinct data/purpose/access issues**; không ép mọi finding là một breach đã confirmed.
2. Vẽ data flow và graph processor/subprocessors A–Q, nêu trusted và unknown edges.
3. Lập bảng **sự kiện–time–source–confidence**, tách detection, receipt, legal awareness.
4. Phân biệt containment kỹ thuật và privacy/legal/notification assessment.
5. Tra processing relationships của C/D/E/G/H/L theo M; xác định unapproved flows.
6. Lập field-to-purpose matrix: OCR cần file nào, email cần field gì, APM phải omit gì.
7. Xác định affected tenants/subjects/time window và những gì còn unknown.
8. Thiết kế token revoke/egress freeze mà không làm mất forensic evidence.
9. Kiểm I retries/CDC/outbox và prevent stale replay.
10. Thiết kế xử lý versioning/caches/CDN/backup restore gate.
11. Liệt kê copy targets, processor/subprocessor ACK và quyền kiểm.
12. Viết notification decision table không bịa deadline.
13. Xử lý raw PII đã bị paste vào support ticket mà không tạo thêm bản.
14. Thiết kế remediation cho H AI fallback và E fat event.
15. Viết SQL query kiểm unresolved targets và YAML manifest.
16. Viết ít nhất 3 positive, 12 negative và 1 synthetic canary test.
17. Viết báo cáo status có `VERIFIED/PENDING/UNKNOWN` theo scope.
18. Đề xuất post-incident preventive changes vào inventory/guardrails.

### Hướng giải tham khảo

| Tình huống | Hành động | Điều không được kết luận |
| --- | --- | --- |
| C token nghi bị lộ | Revoke + investigate activity/exfil | Rotate = no data exposure |
| N token read all tenants | Least privilege/cross-tenant audit | Chỉ tenant A bị ảnh hưởng khi chưa kiểm |
| Vendor logs 24 giờ | UNKNOWN older window | No logs = no exfil |
| I retry vẫn gửi | Pause/reconcile queued events | Current API blocked = no more copies |
| D replica region mới | Review transfer/subprocessor | Parent vendor approved covers new region |
| B versions/CDN | Per-target check & invalidate | Current ACL private = all copies safe |
| G raw headers/OCR | Disable producer logging, rotate exposed secrets, cleanup | APM scrub later = no old data |
| H AI fallback | Block until purpose/contract review | Emergency automatically permits training |
| E identity number | Narrow notification event + historical copy review | DPA signed = email vendor needs ID |
| L wrong-tenant webhook | Restrict route, contact unintended recipient, assess impact | Only one malformed event means no others |
| J CSV quasi-identifiers | Re-identification/recipient/retention review | Hash = anonymous |
| K backup old revision | Current deletion/classification restore gate | Backup recovered = safe to serve |
| O notification clock pending | Legal/contract review immediately | Vendor final report can always be awaited |
| Support raw ticket | Restricted evidence, no-raw comms, incident containment | Internal chat has production PII rights |
| D deletion ACK | Track child/backup statuses | Received request = completed physical purge |

### Ba positive tests

- Authenticated vendor notice creates a versioned incident record, no raw evidence in tickets.
- Revoke credential prevents access to synthetic restricted object and audit records success.
- Narrow OCR/status path continues after approved fix with only required test fields.

### Mười hai negative tests

- Spoofed vendor notice triggers no destructive action.
- Tenant B accesses tenant A's synthetic document.
- Vendor token still reads after claimed revoke.
- Scheduled retries send to suspended OCR endpoint.
- AI fallback routes to unapproved processor.
- APM captures authorization token.
- Notification vendor receives identity image.
- Parent claims unaffected while child has exposed copy.
- CDN/presigned URL still serves forbidden object.
- Incident status marked closed by untrusted webhook.
- Duplicate/old incident notice overwrites newer facts.
- No legal assessment owner despite active review trigger.
- Deleted record reappears after old backup/CDC.
- Vendor ACK RECEIVED marked all copies verified.
- Incident closure despite unreviewed backup/child targets.
- Raw identity image attached to general incident ticket.

### Canary và kết luận minh họa

Canary: `SYNTHETIC_THIRD_PARTY_INCIDENT_CANARY_8Q5`, `FAKE_TPI_SECRET_8Q5`, tenant A test-only.

```text
Incident: TPI-DEMO-2026-104
Verified within tested scope:
  - Vendor token access revoked for tested principals
  - Unapproved AI fallback blocked
  - Notification event minimized for synthetic data
  - Wrong-tenant webhook route blocked by current policy

Pending:
  - OCR subprocessor region/backup scope
  - CDN caches and old object versions
  - Historical APM/CRM/support ticket copies
  - Processor data deletion attestations
  - Legal/contract notification decisions

Unknown:
  - Earlier exfiltration because vendor logs are incomplete
  - Lower-tier processor copies not yet inventoried
  - Historical export recipients outside available telemetry

Overall: CONTAINED_IN_TESTED_SCOPE_RECONCILIATION_OPEN
No claim: NO_DATA_EXPOSURE or ALL_COPIES_DELETED
```

Đây là **tình huống và báo cáo giả lập**, không phải một incident thật.

## 51. Câu hỏi tự kiểm tra

1. Một vendor nói “resolved” có đủ để xác định incident đã hết tác động dữ liệu không?
2. Có thể có security incident mà chưa xác định personal data breach không?
3. Một processor có thể cần thông báo controller theo nghĩa vụ áp dụng không?
4. Notification deadline của mọi tổ chức có thể dùng cùng một mốc và số giờ không?
5. Customer awareness có luôn bằng vendor detection time không?
6. Sự cố tại subprocessor có thể ảnh hưởng data của parent processor không?
7. Read-only vendor token có thể gây rò khi bị lộ không?
8. Revoke token có thu lại dữ liệu đã bị tải không?
9. Missing access logs có chứng minh không có exfiltration không?
10. Incident evidence/ticket có thể chứa PII và cần classification/retention không?
11. Có nên gửi full customer dump qua email cho vendor để debug không?
12. Trạng thái vendor ACK_RECEIVED có chứng minh mọi backups đã xóa không?
13. Có nên bắt đầu legal notification review trong khi vendor còn điều tra không?
14. Severity kỹ thuật có tự quyết định notification thresholds không?
15. Một status event gửi sai tenant có thể thành privacy incident không?
16. Khi khôi phục backup có cần current deletion/classification/revocation ledger không?
17. Có thể dùng vendor fallback chưa duyệt vì outage khẩn cấp mà không cần review không?
18. AI/LLM provider fallback có thể tạo processing activity/subprocessor mới không?
19. Logs/trace/AI embeddings cũng có thể là incident copy targets không?
20. Client-supplied incident status=CLOSED có được tin để cập nhật workflow không?
21. Positive test token revoked có thay forensic investigation không?
22. Synthetic canary không thấy ở một sink có chứng minh mọi backups sạch không?
23. Incident copy manifest cần target-specific evidence và owner không?
24. GDPR 72 giờ có áp cho mọi third-party incident trên toàn thế giới không?
25. Notification awareness clock cần legal/contract-specific assessment không?
26. Có thể phải giữ forensic evidence dù business data cần xóa không?
27. Xóa object current có tự xóa old versions/CDN không?
28. Security và privacy/legal nên phối hợp nhưng giữ các quyết định riêng không?
29. Một record `UNKNOWN` có nên tự chuyển `VERIFIED` khi quá deadline không?
30. Viết Markdown và readback PASS có đồng nghĩa đã Content QA chuyên môn không?

**Đáp án:** Các câu 1, 4, 5, 8, 9, 11, 12, 14, 17, 20–22, 24, 27, 29 và 30 là **không**. Các câu 2, 3, 6, 7, 10, 13, 15, 16, 18, 19, 23, 25, 26 và 28 là **có**.

Khi trả lời, hãy tách rõ **incident type**, **role/purpose**, **technical verification**, **legal assessment**, **copy scope** và **thời gian có nguồn**, tránh suy từ một email hoặc dashboard.

## Thuật ngữ nhanh

| Thuật ngữ | Nghĩa trong bài |
| --- | --- |
| **Third-party incident** | Sự cố hoặc nghi vấn trong chuỗi xử lý có bên nhận bên ngoài |
| **Processor/Subprocessor** | Bên xử lý thay mặt và bên được thuê xử lý tiếp trong activity |
| **Personal data breach** | Sự cố bảo mật liên quan dữ liệu cá nhân theo định nghĩa luật áp dụng |
| **Awareness time** | Mốc xác định khi bên có nghĩa vụ biết sự cố theo quy tắc tương ứng |
| **Intake** | Tiếp nhận/xác thực thông báo ban đầu |
| **Triage** | Xác định ưu tiên, khẩn cấp, phạm vi cần kiểm |
| **Containment** | Ngăn tiếp diễn truy cập/chuyển dữ liệu sai |
| **Chain-of-custody** | Chuỗi ghi nguồn, thu thập, bàn giao và bảo vệ evidence |
| **Copy inventory** | Đồ thị active/derived/backup/recipient copies theo scope |
| **Incident commander** | Người điều phối hoạt động incident response |
| **Subprocessor graph** | Chuỗi xử lý tiếp theo parent processor |
| **Legal notification assessment** | Đánh giá triggers, recipients và timing theo nghĩa vụ cụ thể |
| **Forensic evidence** | Dữ liệu/chứng cứ phục vụ điều tra có quyền và retention |
| **Restore gate** | Chặn serving sau restore trước khi reconciliation với policy hiện hành |
| **Residual risk** | Rủi ro còn lại sau các hành động đã kiểm |
| **Scoped verification** | Kết luận kiểm chứng chỉ trong target/method/time được xác định |
| **Unknown visibility** | Chưa đủ quyền/thông tin để kết luận target |
| **PIR** | Post-incident review, phân tích và cải tiến sau sự cố |

## Ghi nhớ

**Third-party incident là việc phối hợp ứng phó với sự cố trong chuỗi xử lý có vendor, processor, subprocessor hoặc recipient bên ngoài; không thể đóng chỉ bằng một thông báo “resolved”.** Bắt đầu bằng **xác thực cảnh báo và tra processor inventory theo activity, service/account, purpose, data categories, classification, tenant, region và subprocessor graph**. Tách **suspected/confirmed/unknown**, ghi timeline/awareness có nguồn, triển khai **containment kỹ thuật** song song với **đánh giá nghĩa vụ pháp lý/hợp đồng**; không áp một deadline chung cho mọi tình huống. Dừng token/egress sai, giảm payload và quyền, bảo vệ forensic evidence **mà không tạo thêm raw copies qua ticket/chat/APM**, đồng thời xem cả **API/logs, objects/versions, CDN, retries/DLQ, AI/OCR outputs, subprocessors và backups**. Một việc `executed` hay `vendor ACK` chưa phải `verified`; đối soát từng target, nêu `PENDING/UNKNOWN` và retention/hold restrictions. Khi restore, áp **current deletion/classification/access ledger** trước serving; khi fallback, chỉ dùng bên nhận có quyền/purpose được duyệt. Cuối cùng, hoàn thành notifications khi cần, chạy synthetic negative/canary tests, cập nhật inventory/contract/guardrails và đóng incident với **phạm vi đã chứng minh, owner cho residual risks và hành động phòng ngừa có thể kiểm chứng**.
