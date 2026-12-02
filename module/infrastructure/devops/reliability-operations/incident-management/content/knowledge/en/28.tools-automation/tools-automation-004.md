# Tự động tạo kênh, tài liệu và mẫu cập nhật theo chính sách

Khi incident được khai báo, người ứng cứu cần một nơi phối hợp, một hồ sơ chung và nhịp cập nhật rõ ràng. Nếu phải tạo channel, mời đúng người, sao chép template, dựng timeline và viết status update bằng tay trong lúc outage đang diễn ra, nhóm dễ bỏ sót vai trò, dùng nhầm audience hoặc để thông tin giữa các công cụ lệch nhau. Tự động hóa có thể chuẩn bị những thành phần này ngay khi incident được tạo, dựa trên severity, service, môi trường, phạm vi ảnh hưởng và giai đoạn xử lý.

Bài thuộc chương **Công cụ và tự động hóa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn thiết kế automation để tạo incident channel/bridge, thiết lập membership và quyền, tạo incident document từ template, chuẩn bị các mẫu cập nhật theo audience, duy trì cadence, ghi timeline và lưu trữ sau incident. Trọng tâm là policy-driven provisioning, lifecycle, idempotency, access control, approval, privacy, audit, retry/fallback và kiểm thử.

> **Nguyên tắc:** Tạo kênh và tài liệu phải giúp Incident Commander điều phối nhanh, giữ một nguồn thông tin có thẩm quyền và bảo vệ đúng audience. Automation có thể tạo cấu trúc, điền dữ liệu đã xác minh và chuẩn bị bản nháp; quyền mở rộng audience, phát thông báo nhạy cảm, thay đổi severity và tuyên bố khôi phục phải tuân theo policy và thẩm quyền được giao.

Tên công cụ, channel, severity, thời gian và policy trong bài là ví dụ đào tạo. Slack, Microsoft Teams, Google Chat, Zoom, incident platforms và document systems có API, quyền và retention khác nhau. Không áp dụng cấu hình mẫu vào production nếu chưa xác minh schema, connector, identity, approval và chính sách của tổ chức.

## 1. Ba đầu ra cần được tạo tự động

Một incident workflow có thể tạo ba loại tài nguyên:

| Đầu ra | Mục đích | Nội dung chính |
|---|---|---|
| **Incident channel/bridge** | Điều phối người ứng cứu theo vai trò | Incident ID, severity, commander, service, bridge links, pinned instructions |
| **Incident document** | Lưu hồ sơ chung và timeline | Impact, known/unknown, decisions, actions, evidence, handoff, resolution |
| **Status update templates** | Duy trì thông tin nhất quán theo audience | Internal responders, leadership, support, customers/partners nếu được phép |

Ba đầu ra cần tham chiếu cùng incident ID và policy version. Channel không phải hồ sơ chính thức duy nhất; chat có thể bị chỉnh sửa, retention ngắn hoặc có nhiều luồng song song. Document cũng không thay thế live coordination. Status update không phải bản sao toàn bộ timeline.

## 2. Trigger theo severity và lifecycle

### 2.1. Không tạo mọi thứ cho mọi alert

Một warning có thể chỉ cần ticket hoặc dashboard. Việc tạo channel/bridge và incident document thường gắn với điều kiện khai báo incident, severity hoặc yêu cầu điều phối.

| Trigger | Channel | Document | Status templates |
|---|---|---|---|
| Alert informational | Không | Alert record/ticket | Không |
| SEV3, xử lý trong giờ | Theo team policy | Lightweight incident record nếu declared | Internal team |
| SEV2 | Incident channel | Incident document đầy đủ | Internal + leadership draft |
| SEV1 | Channel/bridge khẩn cấp | Incident document ưu tiên | Internal + leadership + support/customer draft theo approval |
| Security/data incident | Restricted channel | Restricted evidence/document template | Audience theo security/privacy policy |

Severity matrix thực tế do tổ chức định nghĩa. Không dùng ví dụ trên làm mặc định cho production.

### 2.2. Trigger theo lifecycle

- **Declared:** tạo channel, document, incident links và role placeholders;
- **Commander assigned:** cập nhật pinned summary, owner và contact;
- **Impact expanded:** thêm service/region context và đánh giá membership;
- **Mitigating:** mở action log, decision log và status cadence;
- **Monitoring:** chuyển template sang validation/recovery status;
- **Resolved:** tạo resolution section, handoff và post-incident review task;
- **Reopened:** tái kích hoạt coordination theo policy, giữ lịch sử cũ;
- **Closed/archived:** khóa hoặc archive tài nguyên theo retention/access policy.

Một lifecycle event có thể đến trùng hoặc sai thứ tự; workflow cần kiểm tra trạng thái hiện tại trước khi áp dụng transition.

## 3. Kiến trúc provisioning tổng thể

```mermaid
flowchart TD
    A["Incident declared / lifecycle event"] --> B["Validate event + resolve policy"]
    B --> C["Enrich service, severity, audience, owners"]
    C --> D["Provision channel / bridge"]
    C --> E["Create incident document"]
    C --> F["Prepare status update templates"]
    D --> G["Apply membership, roles, pinned context"]
    E --> H["Write initial facts, timeline, evidence links"]
    F --> I["Populate audience-specific drafts"]
    G --> J["Write resource IDs back to incident"]
    H --> J
    I --> J
    J --> K["Audit, monitor, retry/fallback"]
    K --> L["Lifecycle updates, archive, review"]
```

Provisioning thường chạy bất đồng bộ sau khi incident được tạo để không chặn paging. Nếu document service hoặc chat API unavailable, incident vẫn phải được khai báo và page theo critical path; trạng thái provisioning phải hiển thị là pending/failed với owner và retry.

### 3.1. Một policy engine, nhiều adapter

Policy engine quyết định loại tài nguyên, template, audience, role, retention và approval. Adapter riêng thực hiện thao tác trên chat, video bridge, document system, incident platform và notification service. Tránh nhúng business policy rải rác trong từng webhook.

### 3.2. Correlation xuyên suốt

Giữ incident ID, provisioning job ID, resource ID, policy version, template version, source event ID và idempotency key. Những ID này giúp retry mà không tạo channel/document trùng.

## 4. Thiết kế policy theo severity, service và classification

### 4.1. Các thuộc tính đầu vào

Policy có thể dựa trên severity và incident type; service ID, service tier và owner team; environment, region và tenant scope; security/privacy/data classification; internal/external audience; incident lifecycle state; business hours và communication cadence; legal/customer notification requirements; retention class và access policy.

Không để alert source tự quyết định toàn bộ membership hoặc audience. Dữ liệu từ service catalog, incident system và policy registry phải có authority rõ.

### 4.2. Policy precedence

Một ví dụ thứ tự ưu tiên:

1. Security/privacy restricted policy;
2. Legal/regulatory/customer notification requirements;
3. Severity-specific incident policy;
4. Service/domain-specific policy;
5. General defaults.

Nếu hai rule mâu thuẫn, fail closed với audience hạn chế hơn và yêu cầu owner xử lý. Không tự mở rộng quyền để thuận tiện.

### 4.3. Version và approval

Mỗi policy cần version, owner, approver, effective date, change reference và test cases. Incident record lưu policy version đã áp dụng để postmortem có thể giải thích vì sao channel/template/audience được chọn.

## 5. Tạo incident channel hoặc bridge

### 5.1. Naming convention

Tên channel nên ngắn, duy nhất, dễ tìm và không để lộ dữ liệu nhạy cảm. Ví dụ:

```text
inc-2026-042-checkout-sev2
inc-2026-043-data-recovery-sev1
```

Tránh đưa tên khách hàng, email, payment reference hoặc thông tin security nhạy cảm vào tên channel.

### 5.2. Nội dung khởi tạo

Tin nhắn/pinned summary ban đầu nên có incident ID và link hồ sơ; severity hiện tại và thời điểm khai báo; service/environment/region; Incident Commander hoặc trạng thái chờ bổ nhiệm; primary technical lead và communications/scribe; known impact và unknowns; link dashboard/runbook/evidence; bridge/conference link nếu được tạo; quy tắc cập nhật và yêu cầu không đưa secrets/PII vào chat.

Không tự gán một người làm IC chỉ vì họ là người tạo channel. Nếu chưa có commander, hiển thị rõ trạng thái pending_assignment và kích hoạt quy trình bổ nhiệm.

### 5.3. Channel riêng tư và audience

Incident channel thường cần restricted membership. Chỉ thêm responder, owner và stakeholder có nhu cầu công việc. Leadership, support, vendor và customer communication có thể cần channel hoặc bản tin riêng với nội dung phù hợp.

Không thêm toàn bộ công ty vào channel SEV1 theo mặc định. Audience rộng làm tăng nguy cơ lộ dữ liệu và nhiễu điều phối.

## 6. Membership và role provisioning

### 6.1. Membership theo vai trò

| Role | Quyền/nhu cầu |
|---|---|
| Incident Commander | Điều phối, ghim quyết định và phân công |
| Technical/Operations Lead | Cập nhật điều tra và mitigation |
| Scribe | Duy trì timeline, decision/action log |
| Communications Lead | Chuẩn bị và phát thông tin theo audience được phép |
| Service/Data/Security Owner | Xem và đóng góp theo phạm vi chuyên môn |
| Leadership observer | Nhận status summary phù hợp |
| Support liaison | Nhận hướng dẫn phục vụ khách hàng |
| External partner | Chỉ truy cập phần được chia sẻ có kiểm soát |

Tên role phụ thuộc tổ chức. Tách quyền đọc, viết, mời thành viên, export và quản trị channel nếu nền tảng hỗ trợ.

### 6.2. Thêm thành viên có điều kiện

Membership nên được tính từ ownership/schedule đã xác minh. Nếu service owner hoặc on-call schedule không resolve được, route tới fallback coordinator; không tự thêm người dựa trên email hoặc tên suy đoán.

### 6.3. Thu hồi và cập nhật quyền

Khi responder rời incident, chuyển vai trò hoặc incident đóng, cập nhật membership theo policy. Không xóa audit hoặc quyết định cũ khi thành viên bị remove. Break-glass access cần lý do, expiry và audit.

## 7. Tạo incident document từ template

### 7.1. Vì sao cần document riêng?

Document là hồ sơ bền vững hơn chat và có thể chứa executive summary; impact, scope và severity history; timeline; known facts và unknowns; hypotheses và evidence; decisions và approvals; actions, owners và deadlines; communications log; recovery validation; residual risks và handoff; resolution và postmortem references.

### 7.2. Template theo incident type

Có thể có template chuyên biệt cho service availability/performance; data integrity/recovery; security/privacy; dependency/provider outage; deployment/configuration regression; customer-impacting business incident.

Template chung cung cấp cấu trúc; template chuyên biệt bổ sung field cần thiết. Không đưa mọi field nhạy cảm vào template dùng chung.

### 7.3. Nội dung khởi tạo phải phân biệt fact và unknown

Tự động điền dữ liệu có nguồn: incident ID, severity hint/confirmed severity, service, timestamps, alert references, owner và runbook. Các trường chưa xác minh phải mang trạng thái unknown hoặc pending, không điền suy đoán.

### 7.4. Template không nên đóng khung kết luận

Đặt section cho hypotheses, evidence supporting/refuting và confidence. Tránh câu mặc định như “nguyên nhân là deployment gần nhất” hoặc “khách hàng không bị ảnh hưởng” trước khi điều tra.

## 8. Mẫu incident document

```markdown
# Incident INC-2026-042 — Checkout API

## Trạng thái
- Severity: SEV2 (confirmed by IC)
- State: Investigating
- Commander: Pending assignment
- Last updated: 10:25 UTC

## Tóm tắt
- Symptom: Checkout 5xx tăng trên production
- Known impact: Đang xác minh theo region và journey
- Unknowns: Tenant count, payment outcome, causal change

## Phạm vi
- Service/environment/region:
- Affected journeys:
- Start/end time:
- Data/security considerations:

## Timeline
| Time (UTC) | Type | Observation / Action / Decision | Actor | Evidence |
|---|---|---|---|---|

## Known facts and unknowns
- Confirmed:
- Unconfirmed:
- Rejected hypotheses:

## Decisions
| Time | Decision | Rationale | Approver | Result |
|---|---|---|---|---|

## Actions
| Action | Owner | Due | Status | Acceptance evidence |
|---|---|---|---|---|

## Communications
- Internal update:
- Leadership update:
- Support/customer update (approval required):

## Recovery validation
- Service checks:
- Data checks:
- Monitoring window:
- Residual risks:

## Resolution and handoff
- Resolution time:
- IC approval:
- Follow-up work items:
- Postmortem reference:
```

Đây là template huấn luyện. Các hệ thống có thể dùng document sections, custom fields hoặc forms; giữ cùng ý nghĩa dù cấu trúc lưu khác nhau.

## 9. Sinh status update theo audience

### 9.1. Một nguồn facts, nhiều bản diễn đạt

Internal responder update cần chi tiết kỹ thuật, owner và next action. Leadership update cần impact, severity, business risk, mitigation và quyết định cần hỗ trợ. Support update cần triệu chứng người dùng có thể gặp và hướng dẫn đã được duyệt. Customer/partner update cần thông tin xác nhận, tác động, hành động của khách hàng nếu có và thời điểm cập nhật tiếp.

Không gửi cùng một bản raw timeline cho mọi audience. Giữ facts nhất quán, điều chỉnh mức chi tiết và ngôn ngữ theo người nhận.

### 9.2. Mẫu nội bộ

```text
[10:30 UTC] INC-2026-042 | SEV2 | INVESTIGATING

Impact:
- Checkout errors elevated in ap-southeast.
- Exact affected tenant count is still under investigation.

Current status:
- Mitigation candidate is being tested on a limited scope.
- Payment outcomes for timed-out requests are being reconciled.

Next actions:
- Service lead: validate canary.
- Payments owner: reconcile uncertain transactions.
- IC: review scope and next update at 10:45 UTC.

Known unknowns:
- Whether the latest deployment is causal.
- Final customer impact.
```

### 9.3. Mẫu leadership

```text
Incident: INC-2026-042 | Severity: SEV2
Status: Investigating

Business impact:
Checkout is degraded for a subset of traffic in one region.
The exact customer count is not yet confirmed.

Response:
The response team is testing a bounded mitigation and validating payment outcomes.

Risk / decision needed:
No additional decision is requested at this time.
Next update: 10:45 UTC.
```

### 9.4. Mẫu support/customer

```text
We are investigating an issue affecting checkout for some users in a limited region.

Our team is working to restore normal service. If a payment attempt timed out, please check the transaction status before trying again.

We will provide another update by the stated update time.
```

Chỉ dùng mẫu customer-facing sau khi communications/legal/business approver cho phép. Không yêu cầu khách hàng retry payment nếu trạng thái giao dịch chưa được xác minh.

## 10. Trường dữ liệu bắt buộc trong status update

Một update tốt cần incident ID, severity và state; timestamp/timezone và update sequence; audience/classification; confirmed impact và phạm vi; mitigation đang thực hiện; known unknowns; next action và owner; next update time; approval state và approver nếu cần; source facts/version hoặc snapshot reference.

Không tự điền “no customer impact”, “fully recovered” hoặc “root cause confirmed” khi chưa có evidence và approval tương ứng.

## 11. Cadence và trigger cập nhật

### 11.1. Cadence theo policy

Cadence có thể phụ thuộc severity, incident type, business impact và audience. SEV1 thường cần nhịp cập nhật dày hơn SEV3; customer notice có thể theo mốc riêng. Các khoảng thời gian phải được định nghĩa trong policy nội bộ, không sao chép một con số chung.

### 11.2. Event-driven updates

Ngoài cadence định kỳ, tạo bản nháp khi severity/scope thay đổi; mitigation bắt đầu hoặc thất bại; data/security impact được xác nhận; customer journey phục hồi; residual risk xuất hiện; decision/approval cần leadership; monitoring window hoàn tất; incident resolved hoặc reopened.

Không gửi update cho mọi metric fluctuation. Dùng materiality rule để tránh spam.

### 11.3. Missed update detection

Theo dõi trường next_update_due. Nếu quá hạn, nhắc communications lead/IC và ghi overdue event. Không tự phát một thông điệp cũ hoặc suy đoán trạng thái hiện tại chỉ để lấp cadence.

## 12. Approval workflow và quyền phát hành

### 12.1. Phân loại nội dung

| Nội dung | Cách xử lý |
|---|---|
| Internal technical notes | Responder/role được phép cập nhật |
| Leadership status | Communications lead/IC review theo policy |
| Support guidance | Support owner và communications approval |
| Customer/public statement | Người có thẩm quyền business/legal/comms duyệt |
| Security/privacy notification | Security/privacy/legal process |
| Regulatory notification | Theo quy trình pháp lý và compliance |

### 12.2. Draft không phải published

Automation có thể tạo draft, lưu version và yêu cầu approval. Trạng thái cần phân biệt DRAFT, PENDING_APPROVAL, APPROVED, PUBLISHED, REJECTED và SUPERSEDED.

Không đánh dấu approved chỉ vì document được tạo hoặc webhook thành công. Lưu approver, timestamp, version và nội dung đã duyệt.

### 12.3. Chống phát hành nhầm audience

Trước publish, kiểm tra audience, channel/list, classification, redaction, incident state, freshness và approval reference. Một internal update không được tự động forward sang customer channel.

## 13. Tạo tài nguyên idempotent và xử lý race conditions

### 13.1. Vì sao cần idempotency?

Lifecycle webhook có thể gửi lại; API timeout sau khi tạo channel; hai worker có thể xử lý cùng event; incident có thể được declare/reopen gần như đồng thời. Không có idempotency, workflow tạo nhiều channel, document hoặc status draft.

Dùng key theo incident ID + resource type + lifecycle generation, ví dụ một channel chính và một incident document cho mỗi incident generation. Với reopened incident, policy quyết định dùng lại tài nguyên hay tạo generation mới; không tự tạo channel mới mỗi lần state đổi.

### 13.2. Lock và compare-and-set

Nếu nhiều worker cùng provision, dùng distributed lock/lease hoặc unique constraint theo idempotency key. Trước khi tạo mới, kiểm tra incident resource registry. Khi cập nhật lifecycle, so version/state hiện tại để tránh áp event cũ.

### 13.3. Partial success

Channel có thể tạo thành công nhưng document thất bại. Ghi riêng trạng thái từng resource: channel ready, document pending, templates ready. Retry chỉ phần thất bại; không tạo lại tài nguyên đã có.

## 14. Tự động cập nhật channel và document

### 14.1. Nội dung có thể tự đồng bộ

Severity/state snapshot; commander/role assignment; service/region/impact đã xác nhận; dashboard/runbook/evidence links; timeline event; next update due; work item/action references; resolution/handoff status.

### 14.2. Nội dung cần bảo vệ khỏi overwrite

Không ghi đè thủ công các quyết định IC, hypotheses đã được ghi nhận, resolution summary đã duyệt, communications đã publish hoặc note do owner cập nhật. Dùng append-only timeline, field ownership và version history.

### 14.3. Chống channel noise

Pin summary và links quan trọng; gộp các update không trọng yếu; không post từng metric sample. Ghi nguồn automation và event ID để responder phân biệt bot update với quyết định của con người.

## 15. Retention, archival và lifecycle sau incident

### 15.1. Khi incident resolved

Có thể cập nhật channel topic/pinned summary, ghi resolution time và monitoring result, tạo postmortem/work items, nhắc owner nhận residual tasks và đặt archive schedule theo policy.

Không archive ngay nếu monitoring window chưa kết thúc hoặc action/handoff chưa hoàn tất.

### 15.2. Retention theo classification

Security, privacy, customer data và regulatory incident có thể có retention/legal hold khác incident vận hành thông thường. Channel deletion, document archive và evidence retention phải theo policy; không tự xóa để làm sạch workspace.

### 15.3. Reopened incident

Giữ timeline trước đó và ghi rõ reopen reason, generation, state transition và owner. Nếu tái sử dụng channel/document, tạo section mới cho lần ứng cứu tiếp theo; nếu tạo tài nguyên mới, liên kết với incident gốc.

## 16. Security, privacy và access control

### 16.1. Least privilege

Dùng integration identity riêng cho channel provisioning, document creation và notification. Chỉ cấp quyền tạo tài nguyên, mời đúng nhóm, ghi template sections và append timeline cần thiết. Không cấp workspace admin chỉ để tạo channel.

### 16.2. Sensitive incidents

Security/privacy/data incidents có thể cần restricted channel, document classification, membership approval, hạn chế export và break-glass access. Không sao chép raw evidence hoặc customer payload sang channel thường.

### 16.3. Secrets và personal data

Không đưa token, password, cookie, payment data hoặc PII vào channel name, document title, pinned summary hay status update. Dùng evidence reference có access control; redaction trước khi publish.

### 16.4. Audit

Ghi actor/system identity, resource ID, policy/template version, membership changes, approval, publish, archive/delete và kết quả API. Audit phải đủ để xác định ai đã thêm ai, gửi gì, vào lúc nào và theo quyền nào.

## 17. Failure handling và manual fallback

| Failure | Hậu quả | Xử lý |
|---|---|---|
| Chat API unavailable | Không tạo channel | Retry bền vững, fallback bridge đã duyệt, ghi pending |
| Document API unavailable | Thiếu hồ sơ chung | Dùng incident record fallback, retry document creation |
| Membership lookup lỗi | Có nguy cơ thêm sai người | Fail closed, route owner/coordinator |
| Template version missing | Tài liệu sai cấu trúc | Quarantine provisioning, dùng fallback template được duyệt |
| Status generator thiếu facts | Draft không đáng tin | Đánh dấu unknown, yêu cầu human review |
| Approval service unavailable | Không phát hành được thông báo | Giữ draft pending, dùng manual approval path |
| Duplicate lifecycle event | Tạo resource trùng | Idempotency key/resource registry |
| Partial provisioning | Một số tài nguyên chưa tạo | Retry riêng phần lỗi, hiển thị trạng thái từng resource |
| Permission revoked | Bot không thể cập nhật | Credential alert, owner và controlled rotation |
| Audit sink unavailable | Không truy vết được | Durable spool; hạn chế mutation nhạy cảm |

Manual fallback cần template và nơi lưu được phê duyệt trước. Ghi resource ID, actor, timestamp và sync status để reconcile sau khi automation phục hồi.

## 18. Runbook vận hành provisioning

1. Xác nhận incident ID, severity, lifecycle generation và policy version.
2. Kiểm tra provisioning job/resource registry để tránh tạo trùng.
3. Resolve service owner, on-call, audience và classification.
4. Tạo channel/bridge theo naming, privacy và membership policy.
5. Tạo incident document từ template phù hợp.
6. Gắn incident ID, dashboard/runbook/evidence và timeline seed.
7. Tạo status drafts theo audience và cadence.
8. Đánh dấu draft/pending approval; không publish nếu thiếu approval.
9. Ghi resource IDs, result, errors và next update due vào incident record.
10. Kiểm tra quyền, link và membership; thông báo IC/communications lead.
11. Khi lifecycle thay đổi, cập nhật đúng field và giữ version/history.
12. Khi resolved/closed, handoff residual work và archive theo policy.

### 18.1. Stop conditions

Pause provisioning hoặc publish khi incident identity không xác thực; service/audience classification mâu thuẫn; membership không resolve; template/policy hết hiệu lực; document chứa secrets/PII; approval thiếu; duplicate resource mutation tăng; audit không ghi được; lifecycle event cũ hơn state hiện tại.

## 19. Ví dụ policy cấu hình

YAML minh họa:

```yaml
policy_version: incident-comms-provisioning-v1

defaults:
  create_channel: false
  create_document: true
  status_updates: draft_only
  unknown_audience: restricted_internal
  require_audit: true

rules:
  - match:
      severity: SEV1
      environment: production
    resources:
      channel:
        enabled: true
        visibility: private
        template: sev1-response-channel
      document:
        enabled: true
        template: major-incident-record
      updates:
        - audience: responders
          template: internal-technical
          mode: draft
        - audience: leadership
          template: executive-summary
          mode: pending_approval
        - audience: customers
          template: customer-status
          mode: approval_required

  - match:
      severity: SEV2
      environment: production
    resources:
      channel:
        enabled: true
        visibility: private
        template: sev2-response-channel
      document:
        enabled: true
        template: standard-incident-record
      updates:
        - audience: responders
          template: internal-technical
          mode: draft
        - audience: leadership
          template: executive-summary
          mode: pending_approval

controls:
  idempotency_required: true
  membership_fail_closed: true
  publish_requires_approval: true
  preserve_history: true
  archive_by_retention_policy: true
```

Policy thực cần schema validation, precedence, owner/approver, version pinning, effective date, environment separation và test cases. Ví dụ không quy định cadence hay quyền production cụ thể.

## 20. Mẫu status update có cấu trúc

JSON minh họa một bản nháp:

```json
{
  "incident_id": "INC-2026-042",
  "update_id": "UPD-004",
  "sequence": 4,
  "audience": "leadership",
  "classification": "internal",
  "severity": "SEV2",
  "state": "INVESTIGATING",
  "as_of": "2026-12-01T10:30:00Z",
  "confirmed_impact": [
    "Checkout errors elevated in one region"
  ],
  "unknowns": [
    "Exact affected tenant count",
    "Payment outcome for timed-out attempts"
  ],
  "mitigation": [
    "Testing a bounded traffic mitigation"
  ],
  "next_actions": [
    {
      "owner_role": "service-lead",
      "action": "Validate canary",
      "due_at": "2026-12-01T10:45:00Z"
    }
  ],
  "next_update_due": "2026-12-01T10:45:00Z",
  "approval": {
    "state": "PENDING_APPROVAL",
    "approver_role": "communications-lead"
  }
}
```

Status update thật phải lấy facts từ nguồn có thẩm quyền, ghi rõ as-of time và không phát hành khi approval còn pending.

## 21. Mã giả provisioning

```text
event = receive_incident_lifecycle_event()
validate_signature_schema_and_source(event)

incident = load_authoritative_incident(event.incident_id)
if event.version <= incident.last_processed_version:
    record_duplicate_or_stale_event()
    stop

policy = resolve_policy(
    severity=incident.severity,
    service=incident.service,
    classification=incident.data_classification,
    lifecycle=incident.state
)

job = acquire_idempotent_provisioning_lease(incident.id, event.generation)

channel = ensure_channel_exists(policy.channel, incident, job)
document = ensure_document_exists(policy.document, incident, job)

apply_membership_fail_closed(channel, policy.membership)
populate_document_with_confirmed_facts(document, incident)
append_timeline_and_evidence(document, incident)

drafts = render_audience_specific_updates(policy.updates, incident)
store_drafts_and_approval_requirements(drafts)

record_resource_ids_and_partial_status(incident, channel, document, drafts)
audit_every_mutation_and_notify_incident_commander()
```

Mã giả mô tả logic, không phải code production. Mỗi connector cần timeout, retry, idempotency, permission check, audit, rate limit và fallback.

## 22. Kiểm thử trước production

### 22.1. Policy/template tests

Kiểm tra severity và incident type chọn đúng template; security/privacy classification giới hạn audience; unknown service/team không thêm thành viên ngẫu nhiên; template version cũ bị từ chối hoặc migrate có kiểm soát; status generator không tự điền fact chưa xác minh; approval bắt buộc với audience tương ứng.

### 22.2. Integration tests

Dùng sandbox/test workspace để xác minh một incident chỉ tạo đúng channel/document theo generation; duplicate webhook không tạo resource trùng; membership đúng role và quyền; channel/document links được ghi về incident; lifecycle update thay đúng field và giữ history; status draft đúng audience, sequence và as-of time; pending approval không được publish; API timeout sau partial success được reconcile; archive không xảy ra trước monitoring/handoff gate; audit ghi actor, policy/template version và result.

### 22.3. Failure injection

Thử chat API 429/500, document API timeout sau khi tạo, membership lookup rỗng, approval service unavailable, audit sink outage, template bị xóa, event đến sai thứ tự, reopen generation và rate limit. Đảm bảo paging/incident declaration không bị chặn bởi provisioning.

## 23. Metrics đánh giá automation

| Metric | Ý nghĩa | Cách dùng |
|---|---|---|
| **Provisioning latency** | Từ incident declared tới resource ready | Tách channel/document/drafts |
| **Provisioning success rate** | Tỷ lệ resource tạo đúng | Không tính chỉ HTTP success |
| **Duplicate resource rate** | Channel/document trùng | Đo theo incident generation |
| **Membership accuracy** | Thành viên đúng role/audience | Theo security classification |
| **Template completeness** | Các field bắt buộc được tạo đúng | Unknown phải thể hiện rõ |
| **Draft freshness** | Độ tuổi của status draft so với facts | Không phát hành bản cũ |
| **Approval latency** | Thời gian chờ duyệt | Phân theo audience/severity |
| **Update cadence adherence** | Tỷ lệ update đúng hạn | Đo overdue, không khuyến khích spam |
| **Access violations** | Thêm sai người hoặc lộ dữ liệu | Theo dõi security events |
| **Archive/retention compliance** | Tài nguyên được lưu/xóa đúng policy | Có legal hold handling |

Không tối ưu số lượng update. Mục tiêu là đúng người, đúng thông tin, đúng thời điểm và có thể truy vết.

## 24. Tám tình huống luyện tập

### Tình huống A — SEV1 được khai báo nhưng channel API timeout

**Quan sát:** Incident đã tạo và primary on-call đã được page; chat API không phản hồi.

**Xử lý:** Không retry tạo mù; kiểm tra resource registry/idempotency, dùng bridge fallback được duyệt, ghi provisioning pending và tiếp tục ứng cứu.

### Tình huống B — Security incident bị thêm người ngoài scope

**Quan sát:** Service catalog trả về team rộng, trong khi classification yêu cầu restricted access.

**Xử lý:** Fail closed, giới hạn membership, báo security owner, audit access và đánh giá exposure theo policy.

### Tình huống C — Template điền impact chưa xác minh

**Quan sát:** Generator lấy alert count làm số khách hàng bị ảnh hưởng.

**Xử lý:** Chuyển thành unknown/estimate có nhãn, chỉ dùng confirmed impact sau khi owner xác minh.

### Tình huống D — Customer update được tạo nhưng chưa duyệt

**Quan sát:** Draft có nội dung hợp lý nhưng communications approver chưa phản hồi.

**Xử lý:** Giữ PENDING_APPROVAL, không publish; nhắc approver theo cadence/escalation policy.

### Tình huống E — Duplicate lifecycle event tạo hai document

**Quan sát:** Webhook retry sau timeout tạo tài liệu thứ hai.

**Xử lý:** Tìm theo idempotency key, xác định canonical document, giữ audit, cập nhật registry và xử lý duplicate theo quyền.

### Tình huống F — Incident reopened sau archive

**Quan sát:** Service tái lỗi sau khi channel đã archive.

**Xử lý:** Tạo generation/reopen section theo policy, giữ liên kết và lịch sử trước đó, khôi phục đúng membership.

### Tình huống G — Status update quá hạn nhưng facts đã cũ

**Quan sát:** Scheduler phát hiện next_update_due đã qua, nhưng service lead chưa cập nhật.

**Xử lý:** Nhắc IC/communications lead và đánh dấu update overdue; không tự phát nội dung stale.

### Tình huống H — Document service unavailable

**Quan sát:** Channel đã sẵn sàng nhưng document API lỗi kéo dài.

**Xử lý:** Dùng incident record/fallback document được phê duyệt, lưu timeline tối thiểu, retry riêng document và reconcile sau.

## 25. Diễn tập và postmortem

### 25.1. Sáu bài tabletop

**Bài tập A — Provisioning SEV1.** Nhóm kiểm tra channel, document, role, pinned context và status drafts trong thời gian mục tiêu của policy.

**Bài tập B — Restricted security incident.** Nhóm xác định audience, access approval, evidence classification và audit.

**Bài tập C — Leadership/customer updates.** Nhóm tạo hai bản khác nhau từ cùng facts, xác định approval và next update time.

**Bài tập D — Partial provisioning.** Channel tạo thành công nhưng document lỗi; nhóm retry riêng phần thất bại và giữ idempotency.

**Bài tập E — Incident reopened.** Nhóm quản lý generation, channel/document history, membership và cadence.

**Bài tập F — Status facts chưa chắc chắn.** Nhóm phân biệt confirmed/unknown, chống stale update và không tự tuyên bố recovery.

### 25.2. Câu hỏi postmortem

- Policy có chọn đúng resource/template/audience theo severity và classification?
- Channel membership có đúng owner và least privilege?
- Incident document có tách fact, hypothesis và unknown?
- Status update có audience, as-of time, next update và approval?
- Automation có tạo resource trùng khi webhook retry hoặc incident reopen?
- Partial success có được ghi và retry riêng?
- Provisioning có làm chậm paging/incident declaration?
- Chat/document/approval/audit outage có fallback?
- Retention/archive có tuân thủ legal/security hold?
- Responder có biết ai là IC, technical lead, scribe và communications lead?
- Có metrics về provisioning, membership, draft freshness và cadence?
- Template/policy có owner, version và test coverage?

Hành động cải tiến cần owner, deadline và acceptance criteria: policy registry, service catalog, role mapping, template governance, idempotency/resource registry, approval workflow, audit, retention, manual fallback và tabletop định kỳ. Tập trung vào cải tiến hệ thống, không quy lỗi cho cá nhân.

## 26. Checklist triển khai

- [ ] Trigger tạo channel/document/status drafts được định nghĩa theo severity, incident type và lifecycle.
- [ ] Policy có owner, approver, version, precedence và effective date.
- [ ] Security/privacy classification có quyền ưu tiên và fail-closed.
- [ ] Channel naming không chứa PII/secrets; resource được tạo idempotent.
- [ ] Membership dựa trên service ownership/on-call và role đã xác minh.
- [ ] Commander, technical lead, scribe và communications role được thể hiện rõ.
- [ ] Incident document có impact, timeline, facts, unknowns, decisions, actions, evidence và handoff.
- [ ] Template không tự suy diễn impact, cause hoặc recovery.
- [ ] Status update có audience, sequence, as-of time, known/unknown, next action và next update.
- [ ] Internal, leadership, support và customer templates tách riêng.
- [ ] Draft, pending approval, approved và published là các trạng thái khác nhau.
- [ ] Customer/security/regulatory messages có đúng approval workflow.
- [ ] Cadence và event-driven triggers có materiality rule, missed-update alert.
- [ ] Duplicate/out-of-order lifecycle events không tạo resource trùng hoặc ghi đè.
- [ ] Partial provisioning có trạng thái riêng và retry riêng.
- [ ] Channel/document updates giữ history và audit.
- [ ] Membership/access được cập nhật và thu hồi theo policy.
- [ ] Retention, archive, reopen và legal hold được định nghĩa.
- [ ] Automation có least privilege, secret handling, privacy/redaction và audit.
- [ ] Failure có durable retry, fallback và owner; không chặn paging.
- [ ] Metrics đo provisioning, membership, freshness, approval và cadence.
- [ ] Có policy tests, integration tests, failure injection và tabletop.
- [ ] Postmortem action có owner, deadline và tiêu chí nghiệm thu.

**Ghi nhớ:** Tự động tạo kênh, tài liệu và status update giúp incident response bắt đầu có tổ chức ngay khi sự cố được khai báo. Chọn đúng tài nguyên theo policy, thiết lập đúng người và quyền, điền facts có nguồn, tách draft khỏi published, giữ cadence và audit. Khi provisioning hoặc approval lỗi, trạng thái phải hiển thị rõ và có fallback để nhóm tiếp tục ứng cứu an toàn.
