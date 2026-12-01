# Policy exception: quản trị ngoại lệ chính sách dữ liệu có thời hạn, đúng quyền và kiểm chứng được

## 1. Policy exception là gì?

**Policy exception** là quyết định **cho phép một trường hợp xác định tạm thời hoặc có điều kiện đi lệch khỏi một yêu cầu chính sách nội bộ**, được đưa ra bởi đúng người có thẩm quyền, sau khi đánh giá tính hợp lệ, rủi ro, biện pháp thay thế và thời hạn kết thúc. Trong quản trị phân loại và tối thiểu hóa dữ liệu, ngoại lệ có thể liên quan **nhãn dữ liệu, phạm vi thu thập, masking/redaction, chính sách DLP, giới hạn chia sẻ với bên thứ ba, quyền truy cập tạm thời, retention hoặc cách vận hành dữ liệu thử nghiệm**. Ngoại lệ **không phải** một cờ cho phép tổng quát để loại bỏ mọi kiểm tra.

Ví dụ: một đội hỗ trợ cần xem **một trường định danh đầy đủ trong một hồ sơ cụ thể** để xử lý trường hợp đối soát đã xác minh. Chính sách mặc định chỉ hiển thị dữ liệu đã masking. Nếu phương án xử lý không cần reveal không khả thi, tổ chức có thể cấp một ngoại lệ có **case_ref, field, tenant, actor, purpose, step-up verification, thời hạn ngắn, phê duyệt độc lập và audit**. Ngoại lệ đó không tự cho phép export cả database, chụp màn hình rồi đăng vào chat, hoặc truy cập các khách hàng khác.

Trong chương **Governance** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, bài học gắn trực tiếp với mục tiêu: **kiểm kê, phân loại/gắn nhãn, xác định mục đích và phạm vi chia sẻ; giới hạn thu thập; masking, retention, xóa dữ liệu; bảo vệ logs, backups, test datasets và mọi bản sao trong suốt vòng đời**. Policy exception là cơ chế quản trị khi nhu cầu công việc va chạm một control; ưu tiên vẫn là **đúng mục đích, dữ liệu tối thiểu và tuân thủ kiểm soát**.

> **Nguyên tắc cốt lõi:** Một ngoại lệ phải có **căn cứ được phép áp dụng, phạm vi hẹp nhất, thẩm quyền phê duyệt, rủi ro còn lại, biện pháp bù trừ, thời hạn, thực thi được tại điểm kiểm soát, theo dõi và khả năng thu hồi**. Không thể dùng một quyết định nội bộ để bỏ qua yêu cầu pháp luật, hợp đồng, điều kiện đồng ý hoặc quyền của chủ thể khi những yêu cầu đó vẫn ràng buộc hoạt động xử lý.

### Mục tiêu học tập

1. Phân biệt **policy exception**, policy change, waiver, compensating control, risk acceptance, incident và break-glass.
2. Xác định **điều kiện nào có thể xem xét ngoại lệ, điều kiện nào phải từ chối hoặc xin authority khác**.
3. Thiết kế **request contract** với purpose, data class, tenant, fields/records, recipient, duration, owner và impact.
4. Áp dụng **least privilege, least data, separation of duties, expiry, independent approval và revalidation**.
5. Xây state machine **request → review → approve → enforce → monitor → expire/revoke → verify**.
6. Ngăn **exception sprawl**, cấp quá rộng, gia hạn vô thời hạn, drift và các đường chia sẻ ngoài scope.
7. Thiết kế ngoại lệ cho **DLP, nhãn, masking/reveal, retention, deletion, logs, test data, AI và bên xử lý phụ**.
8. Triển khai mẫu **YAML, JSON, SQL, Java/Spring Boot, Mermaid, kiểm thử và audit/metrics**.
9. Thực hành đánh giá ngoại lệ trong tình huống đa tenant và phản ứng khi vượt phạm vi được duyệt.

## 2. Vì sao cần cơ chế ngoại lệ, và tại sao nó nguy hiểm?

Các chính sách không thể dự báo mọi workflow: khách hàng có yêu cầu khẩn cấp cần xác minh, tổ chức cần điều tra sự cố, hồ sơ bị ràng buộc bởi preservation/hold hợp lệ, vendor chưa hỗ trợ control mong muốn, hoặc hệ cũ cần thời gian sửa để đáp ứng data minimization. Nếu không có quy trình, người dùng có thể tạo workaround không được ghi nhận: **copy raw data vào spreadsheet, gửi email cá nhân, tắt DLP rule hoặc giữ token vĩnh viễn**.

Ngược lại, nếu ngoại lệ được cấp dễ dàng thì nó biến thành **đường đi phụ để bỏ qua default-deny**, tạo exposure vượt kiểm soát:

| Nhu cầu chính đáng có thể phát sinh | Lỗi nếu xử lý sai | Thiết kế hướng tới |
| --- | --- | --- |
| Đọc thông tin bị masking để xác minh khiếu nại. | Reveal toàn bộ khách hàng và lưu plaintext trong log. | Case/record/field-scoped reveal, step-up và audit. |
| Tạm thời lưu evidence cho điều tra. | Đặt retention vô hạn cho toàn database. | Valid hold cho exact targets, expiry/review và access restrictions. |
| Chuyển dữ liệu cho vendor để sửa sự cố. | Gửi raw production export không giới hạn. | Redacted/synthetic trước, verified recipient, short-term access. |
| DLP false positive cản giao dịch hợp lệ. | Tắt rule toàn công ty. | Narrow exception theo file/purpose/recipient, regression. |
| Thiếu label chính xác cho schema mới. | Gán Public để unblocked export. | Hold/review, field projection hoặc temporary safe constraints. |
| Kiểm thử lỗi khó tái hiện trong staging. | Clone production data không có isolation/retention. | Synthetic/masked dataset, controlled exceptional access nếu hợp lệ. |

### Ngoại lệ là nợ rủi ro có ngày hết hạn

Một ngoại lệ cần mô tả **vì sao trạng thái chuẩn chưa đáp ứng**, giải pháp lâu dài là gì, ai chịu trách nhiệm khắc phục và khi nào đánh giá lại. Nếu không có expiry/exit plan, ngoại lệ rất dễ trở thành **permanent policy bypass**. Các ngoại lệ lặp lại có thể là dấu hiệu **chính sách sai, hệ thống thiếu capability hoặc workflow không hợp lý**; lúc đó cần đánh giá sửa **policy hoặc architecture** thay vì phát hành ngoại lệ nối tiếp.

### Rủi ro không chỉ là lộ dữ liệu

Ngoại lệ có thể gây **over-retention, processing ngoài mục đích, sai lifecycle, quản lý key yếu hơn, mất khả năng audit, xóa nhầm khi hold không đúng, gián đoạn business hoặc tạo tập dữ liệu thử nghiệm chứa PII**. Đánh giá luôn **confidentiality, integrity, availability, privacy, legal/contract obligations và operational impact**.

## 3. Phân biệt exception, waiver, override, incident và break-glass

| Khái niệm | Ý nghĩa | Điểm khác |
| --- | --- | --- |
| **Policy exception** | Cho phép có điều kiện sai khác khỏi một yêu cầu nội bộ áp dụng cho scope cụ thể. | Có request, authority, scope, expiry, monitoring. |
| **Policy change** | Sửa quy tắc nền cho một class/workflow rộng hơn. | Đi qua governance policy lifecycle; không phải cấp riêng một case. |
| **Waiver** | Thuật ngữ nhiều tổ chức dùng cho miễn áp dụng một điều khoản nội bộ trong scope. | Có thể là dạng exception; semantics do policy định nghĩa. |
| **Compensating control** | Kiểm soát thay thế nhằm giảm rủi ro khi control chuẩn không khả dụng. | Không tự cấp quyền; phải chứng minh efficacy. |
| **Risk acceptance** | Người có thẩm quyền chấp nhận residual risk có căn cứ. | Không vượt legal/contract authority và không tự thay enforcement grant. |
| **Override** | Hành động kỹ thuật thay policy decision hoặc effective label. | Phải gắn exception/approved change và audit; không phải tự hợp lệ. |
| **Incident** | Sự kiện/vi phạm hoặc nghi ngờ gây tác động cần xử lý. | Vi phạm đã xảy ra không được hợp thức hóa ngược bằng exception. |
| **Break-glass** | Truy cập khẩn cấp với guardrails và post-review. | Có thể là emergency pathway đặc biệt; không mặc nhiên giống approval thường. |
| **Legal hold** | Hạn chế xử lý/xóa trong phạm vi bảo toàn bằng chứng hoặc nghĩa vụ phù hợp. | Quyết định retention có authority; không cấp quyền sử dụng dữ liệu cho mục đích khác. |
| **Access grant** | Quyền thực thi action/object cụ thể. | Có thể là hiện thân của exception nhưng còn cần authorization đầy đủ. |

### Ba tình huống cần kết luận khác nhau

- **Đề xuất ngoại lệ trước khi thao tác:** còn thời gian đánh giá legal/purpose/risk, cấp token/grant hẹp nếu đủ điều kiện.
- **Đã làm trái policy rồi mới xin hợp thức hóa:** ghi nhận **policy violation/incident candidate**, điều tra và khắc phục. Có thể xin một quyền hợp lệ **cho các hành động trong tương lai**, không xóa lịch sử vi phạm.
- **Emergency break-glass:** có thể cho phép quyền rất hẹp theo điều kiện khẩn cấp đã định nghĩa từ trước, có **mạnh xác thực, audit, notification và retrospective review**. Không dùng “khẩn cấp” làm lý do bỏ kiểm soát hoàn toàn.

### Không phải quy trình giấy tờ là đủ

Một ticket có chữ “Approved” nhưng API vẫn cho mọi nhân viên truy cập là **control failure**. Một permission được mở trong IAM nhưng không có owner/expiry là **unmanaged override**. Governance tốt cần **link quyết định và technical enforcement**, sau đó đo **actual use/revocation**.

## 4. Điều kiện nào không thể bị ngoại lệ nội bộ vượt qua?

Không nên có một danh sách “luôn hợp pháp/luôn bất hợp pháp” cho mọi quốc gia, hợp đồng và ngành. Tuy nhiên có một **nguyên tắc phân quyền**: nội bộ chỉ cấp ngoại lệ trong phạm vi **mình có authority**. Những hạn chế xuất phát từ luật, hợp đồng, cam kết với chủ thể, quyền của cá nhân hoặc security obligations có thể đòi **đánh giá pháp lý/đồng ý/điều chỉnh hợp đồng/biện pháp thay thế**; risk acceptance nội bộ không biến hành động bị cấm thành được phép.

| Đề xuất | Vì sao không tự cấp qua exception | Hướng xử lý |
| --- | --- | --- |
| Dùng dữ liệu cho mục đích mới chưa có căn cứ. | Có thể vượt phạm vi xử lý được phép. | Privacy/legal/business review, alternative/scope reduction. |
| Gửi dữ liệu sang recipient chưa được phê duyệt. | Data sharing contract và transfer controls có thể chưa thỏa. | Review recipient, onward processing, region, agreement. |
| Bỏ toàn bộ tenant isolation để hỗ trợ một khách. | Truy cập chéo đối tượng không được quyền. | Repair correct authorization; no tenant-wide bypass. |
| Giữ dữ liệu vô thời hạn vì “có thể hữu ích”. | Mâu thuẫn minimization/retention obligations. | Specific lawful schedule/hold, end date and access restriction. |
| Tắt audit vì muốn tránh phiền. | Làm mất evidence và khả năng giám sát. | Safe/limited audit; escalate control design. |
| Xuất active secrets sang vendor hỗ trợ bằng email. | Không có thẩm quyền/biện pháp bảo vệ tương xứng. | Rotate, use approved diagnostic protocol, synthetic test. |
| Dùng customer PII trong test không có quyền xử lý. | “Test convenience” không phải authority. | Synthetic/reversible masked scope khi được duyệt. |

### Quy tắc hard-deny trước mọi chấm điểm

Thiết kế policy theo thứ tự:

~~~text
1. Verify actor identity and authorization to request.
2. Verify purpose and legitimate processing authority.
3. Check non-waivable legal/contract/tenant/data restrictions.
4. Try normal approved process or less-data alternative.
5. Only then evaluate bounded exception and residual risk.
6. Enforce exception with independent current controls.
7. Audit, monitor and revalidate until expiry/closure.
~~~

**Không dùng risk score thấp** để vượt một điều kiện cấm. Nếu authority chưa rõ, trạng thái phải **LEGAL_REVIEW_REQUIRED / POLICY_UNCERTAIN / DENIED_PENDING_REVIEW**, không tự coi “không có rule cấm” là cho phép.

## 5. Default deny, least data và mô hình ngoại lệ hẹp

Mọi exception phải là **phần giao của quyền hiện hành và điều kiện bổ sung được duyệt**, chứ không phải thay thế toàn bộ hệ authorization. Một ngoại lệ masking có thể cho phép xem một field vốn ẩn, nhưng **tenant/object authorization, purpose, export restrictions, data residency, active hold/revocation và device/session requirements** vẫn phải được kiểm tra.

Mô hình logic:

~~~text
allow_exception_action =
    verified_actor_and_session
  AND current_non_waivable_base_authorization
  AND legal_and_contract_conditions_satisfied
  AND explicit_approved_exception_grant_matches
  AND current_purpose_and_case_matches
  AND tenant_object_field_action_in_scope
  AND valid_time_window_and_nonrevoked
  AND mandatory_step_up_and_compensating_controls
  AND audit_and_enforcement_health_satisfied
~~~

**Lưu ý:** có những ngoại lệ đúng nghĩa yêu cầu nới một điều kiện baseline. Quyền cơ sở không được miễn ở trên gồm **tenant/object ownership, identity, data authority**, không phải chính điều khoản masking đang xin nới. Policy engine cần biểu diễn **điều khoản cụ thể được miễn** và giữ tất cả **non-waived controls**; nếu tác vụ không bị điều khoản đó chặn thì không cần ngoại lệ.

### Hạn chế theo nhiều chiều

| Chiều | Ví dụ giới hạn | Tránh |
| --- | --- | --- |
| **Actor/role** | Một support analyst đang assigned case. | “All support employees”. |
| **Tenant/object** | Tenant-A, ticket-42. | Tất cả tenants, wildcard record. |
| **Field/category** | One masked customer phone. | Full profile và attachments. |
| **Action** | Reveal-in-UI một lần. | Export/print/copy/share mặc định. |
| **Purpose/case** | Customer identity verification case-42. | “Business operations” chung chung. |
| **Recipient/workload** | Approved processor/account hoặc named internal team. | Arbitrary URL, personal mail, unknown SaaS. |
| **Time** | 15 phút, không tự gia hạn. | Vĩnh viễn, không có review date. |
| **Volume** | One case, one object, one request. | Unlimited bulk transfer. |
| **Environment** | Approved production app with managed device. | All regions/test/personal device. |
| **Evidence** | Safe audit receipt và reviewer ref. | Chỉ một lời giải thích trong chat. |

### Exception phải có allowed actions và explicit exclusions

Nếu grant chỉ có **view raw contact**, **download CSV** phải là hành động khác và mặc định bị từ chối. Nếu được phép giữ một subset evidence theo valid hold, **AI model training** không tự được phép. Không dùng generic boolean cho phép bypass mọi security control.

## 6. Policy exception và data classification

Nhãn **Public, Internal, Confidential, Restricted** mô tả risk/content theo taxonomy; external sharing và storage policy còn phụ thuộc context. Có hai trường hợp dễ nhầm:

1. **Nhãn sai:** cần **reclassification/correction** theo reference/owner review, không dùng exception để gắn Public cho dữ liệu thật sự Restricted.
2. **Nhãn đúng nhưng workflow có nhu cầu đặc biệt:** có thể xem xét exception cho **hành động/kiểm soát cụ thể** nếu có authority và safeguards; không cần hạ nhãn để mở quyền.

Ví dụ một file Confidential cần gửi cho đơn vị kiểm toán đã được duyệt trong thời hạn giới hạn: **nhãn vẫn Confidential**, còn quyền chia sẻ là một **purpose/recipient/action-scoped grant**. Nếu gửi full raw customer dataset thay vì số liệu tổng hợp, phải giải thích **necessity** và chứng minh không thể đáp ứng bằng **aggregate/redacted fields**.

### Label downgrade phải có quy trình riêng

Label downgrade từ Restricted → Internal có thể làm giảm **masking, encryption, DLP và sharing restrictions** trên nhiều sản phẩm. Nếu chỉ nhằm tránh alert, phải từ chối hoặc review lại **ground truth/content, taxonomy, effective date, dependencies, recipient/copy impact**. Một exception hợp lệ chỉ nới rule được phép trong case, **không tự sửa source label** và không xóa lineage của bản sao trước đó.

### Unknown label không được suy Public

Nếu scanner không hỗ trợ encrypted archive hoặc schema thêm một field mới, dữ liệu là **UNKNOWN/UNREVIEWABLE**, không tự gán Public để hưởng exception. Có thể **quarantine, restrict flow, request human review hoặc dùng synthetic substitute**; nếu thật sự cần xử lý, authority phải đánh giá rủi ro và khả năng quan sát trước khi cấp bất kỳ quyền nào.

## 7. Hợp đồng yêu cầu ngoại lệ (exception request)

Một request có thể được gửi qua ITSM/GRC portal, nhưng các trường cốt lõi phải là **dữ liệu kiểm chứng được**, không chỉ mô tả tự do. Người xin ngoại lệ không tự đặt severity thấp hoặc tự chọn người phê duyệt không phù hợp.

| Nhóm trường | Trường ví dụ | Lý do |
| --- | --- | --- |
| **Identity** | exception_ref, request_ref, requester_ref, team/manager, trusted actor. | Có chủ thể chịu trách nhiệm. |
| **Policy** | policy_ref/version, exact control clause, affected system/PEP. | Nới đúng điều khoản, không vô hiệu hóa toàn chính sách. |
| **Business case** | purpose_ref, case_ref, urgency, justification, alternative attempted. | Đảm bảo cần thiết và đúng mục đích. |
| **Data** | data asset, tier, categories, tenant/record/field refs, volume cap. | Giới hạn dữ liệu tối thiểu. |
| **Action** | view, reveal, one-off export, change retention, access, test. | Hành động cụ thể, không generic bypass. |
| **Recipient/environment** | verified destination/workload, account, region, device/session. | Giới hạn nơi data đi tới. |
| **Time** | requested_start, expires_at, max uses, review_due. | Tự hết hạn và kiểm soát reuse. |
| **Risk/evidence** | threat, controls weakened, legal review, residual risk, evidence refs. | Ra quyết định có căn cứ. |
| **Compensation** | masking, step-up, limited schema, JIT, monitoring, key safeguards. | Bù rủi ro phát sinh. |
| **Governance** | data owner, security/privacy reviewers, approvers, SoD, decision_ref. | Đúng thẩm quyền và audit. |
| **Exit** | remediation owner, permanent fix milestone, grant revocation, copy cleanup. | Không biến exception thành nợ vĩnh viễn. |

### Một request tốt và một request không đủ

**Không đủ:** “Cần bỏ DLP để gửi file cho khách, ưu tiên cao, xin cấp một tháng.”

**Đủ để thẩm định:** “Flow customer-support-case-42; gửi hai fields đã redacted cho account của approved support processor; DLP regex đang match nhầm test token; xin narrow bypass riêng rule ID X đối với destination Y, trong một cửa sổ hai giờ, tối đa một file/single request, data tier Confidential; chỉ sau reviewer xác nhận false positive và retention của recipient. Log các lần dùng, auto-expire, sửa detector rule trong sprint.”

Request thứ hai **chưa đồng nghĩa được duyệt**; nó cung cấp dữ liệu để reviewers đánh giá. Nếu payload thực có active secrets hoặc recipient chưa được phê duyệt, phải từ chối hoặc sửa scope.

### Trường dữ liệu của request cũng nhạy cảm

Không dán email, passport, raw customer note, active API key hoặc entire file vào description/attachment chung. Dùng **opaque refs, classification metadata, sanitized sample, protected evidence link** với IAM và TTL. Một request xin ngoại lệ không được tự tạo thêm data leakage.

## 8. Đánh giá nhu cầu: tránh ngoại lệ nếu có con đường ít dữ liệu hơn

Trước khi đề xuất nới policy, hỏi **có thể đạt mục đích mà không tiết lộ/giữ dữ liệu nhiều hơn không**?

| Yêu cầu ban đầu | Phương án ít rủi ro | Khi nào ngoại lệ có thể còn cần? |
| --- | --- | --- |
| Export toàn bộ CRM cho báo cáo. | Aggregates, approved SQL projection, count bands. | Chỉ khi purpose chứng minh cần các field riêng và recipient có quyền. |
| Developer cần bản dump production để test. | Synthetic fixture, reproducible bug case, tokenized test rows. | Ngoại lệ data thật chỉ sau review rất chặt và scope hẹp khi được phép. |
| Support cần biết địa chỉ khách. | Verify bằng last-four/partial mask, one-field reveal. | Đôi khi cần raw field một lần cho case hợp lệ. |
| Vendor cần debug lỗi giao dịch. | Error code, correlation ID, synthetic reproduction. | Nếu vendor hỗ trợ yêu cầu specific sanitized evidence. |
| Audit cần dữ liệu quá hạn. | Retain only scoped evidence theo valid hold. | Hold/retention exception có authority đúng và expiry review. |
| DLP chặn vì regex FP. | Rule tuning, detector exception exact pattern/file. | Temporary per-flow bypass khi tuning chưa kịp và control khác còn hiệu lực. |
| AI muốn raw transcript để summarize. | Redacted task-specific text, local summarization. | Chỉ khi đã được xử lý hợp lệ và các điều kiện vendor đáp ứng. |

### Test necessity

Một đề xuất nên trả lời: **đối tượng tối thiểu là gì; liệu field khác hoặc hash/pseudonym có đáp ứng; có thể thay bằng synthetic; có thể dùng existing approved service; có cần raw data tại vendor hay chỉ input feature; có thể kết thúc sau một lần use**. Nếu không chứng minh được, kết luận **NEED_NOT_ESTABLISHED**, không cấp.

### Hạn chế về dữ liệu đầu ra

Ngay cả khi được xem raw field, kết quả hỗ trợ có thể chỉ cần **verified/failed**. Không phải vì một reviewer được xem bản gốc thì họ cũng được **sao chép toàn bộ record vào ticket hoặc dashboard**. Policy exception cần giới hạn cả **input, derived output, display, logging và exports**.

## 9. Risk assessment có thẩm quyền và dữ liệu đủ căn cứ

Một exception thường có **residual risk** vì control chuẩn bị nới. Đánh giá dựa trên threat model cho từng flow, không chỉ form “low/medium/high”.

| Chiều | Câu hỏi |
| --- | --- |
| **Data sensitivity** | Public/Internal/Confidential/Restricted? Có secret, PII, data trẻ em/sức khỏe/tài chính hoặc inference nhạy cảm theo policy? |
| **Volume/linkability** | Một field một case hay bulk rows? Có liên kết identity/tenant/rare records? |
| **Purpose/legal** | Có được phép cho purpose/action/recipient này không? Cần privacy/legal input? |
| **Authorization** | Actor, tenant, record, field, session, workload và recipient có được xác minh không? |
| **Exposure boundary** | Chỉ UI, API response, file export, public link hay onward vendor processing? |
| **Time/copy lifecycle** | TTL, queue, logs, cache, backup, export, offline/third-party copies tồn tại bao lâu? |
| **Detection/audit** | Có PEP logs/health, DLP, vendor audit, immutable evidence không? |
| **Compensation** | Biện pháp thay thế có được thử và đủ hiệu lực không? |
| **Threat actors** | Accidental misuse, insider, compromised accounts, external recipients, replay/restore? |
| **Business impact** | Nếu từ chối có ảnh hưởng SLA/operations? Nếu cấp có exposure/retention risk? |
| **Reversibility** | Có revoke được grant không? Có thu hồi data đã download hoặc backup không? |
| **Uncertainty** | Có source facts nào chỉ DECLARED/UNKNOWN? Scope nào chưa kiểm chứng? |

### Xếp mức risk không thay decision

Có thể dùng **likelihood × impact**, weighted checklist hoặc threat scenarios. Mọi mô hình chấm điểm đều cần **owner, assumptions, version và rationale**. Hard conditions như **unauthorized tenant/recipient, disallowed purpose, non-waivable obligations** phải được kiểm tra trước. Một điểm trung bình thấp không được dùng bù cho **critical unmitigated breach path**.

### Risk acceptance và người phê duyệt phải tương xứng

Một team lead có thể được phân quyền duyệt low-risk internal processing exception, nhưng không nên tự duyệt export Restricted data hoặc bỏ isolation. Tổ chức cần **risk thresholds, escalation paths, delegation limits, contract/legal review**. Nếu quyết định vượt thẩm quyền mọi approver hiện có, trạng thái **ESCALATED/NOT_AUTHORIZED** chứ không auto-approve.

### Document known unknowns

Ví dụ SaaS chỉ công bố primary storage region nhưng không có backup/diagnostic region: ghi **UNKNOWN** và yêu cầu vendor evidence/mitigation. Không suy “data ở EU” chỉ vì web console hiện EU, không suy “deleted everywhere” từ một API 200.

## 10. RACI và separation of duties (SoD)

Các vai trò có thể thay đổi theo tổ chức nhưng trách nhiệm tối thiểu phải rõ:

| Vai trò | Trách nhiệm chính | Không nên tự làm |
| --- | --- | --- |
| **Requester/business owner** | Mô tả necessity, scope và phương án ít dữ liệu hơn. | Tự phê duyệt request của mình. |
| **Data owner/steward** | Xác minh purpose, fields, subjects và data classification. | Bỏ qua privacy/legal requirement mà không review. |
| **Security risk owner** | Threat model, security controls, residual risk. | Chỉ xem score mà không kiểm enforcement path. |
| **Privacy/legal reviewer** | Điều kiện xử lý, hợp đồng, retention, subject rights khi cần. | Cấp technical IAM role thay cho system owner. |
| **Approval authority** | Quyết định có căn cứ theo delegation và severity. | Approve vượt phạm vi thẩm quyền. |
| **System/PEP operator** | Triển khai scoped policy grant, kiểm test và expiry/revoke. | Tự mở toàn hệ bằng manual flag không audit. |
| **Independent monitor/audit** | Kiểm tra grant usage, expiry, abuse, metrics và evidence. | Tự xóa evidence về exception chưa khắc phục. |
| **Remediation owner** | Sửa root cause để kết thúc ngoại lệ. | Gia hạn vô thời hạn để tránh technical debt. |

### Nguyên tắc SoD cho high-risk

Người **xin** ngoại lệ khác người **duyệt**; nếu dữ liệu Restricted hoặc thay đổi DLP/retention diện rộng, có thể cần **data owner + security/privacy review + approval chain**. Đồng thời người triển khai kỹ thuật không được **mở rộng fields/tenants/time** ngoài decision. SoD có thể được enforce bằng **identity relationships, workflow rules và immutable approvals**, không chỉ checkbox.

### Không nhầm review và approve

Security reviewer xác nhận compensating controls có thể vẫn **không có authority phê duyệt business purpose**. Data owner đồng ý necessity có thể vẫn **không có authority nới legal conditions**. Một request chỉ chuyển sang APPROVED khi **tất cả required gates** thỏa theo risk/role policy.

## 11. Vòng đời ngoại lệ và state machine

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Request completed
    SUBMITTED --> NEEDS_INFO: Missing justification or evidence
    NEEDS_INFO --> SUBMITTED: Resubmitted
    SUBMITTED --> UNDER_REVIEW: Validate scope and authority
    UNDER_REVIEW --> DENIED: Non-waivable condition or risk not approved
    UNDER_REVIEW --> APPROVED: Independent approvals complete
    APPROVED --> ACTIVE: Scoped grant installed and verified
    ACTIVE --> SUSPENDED: Health gap or control violation
    SUSPENDED --> ACTIVE: Revalidated within same grant scope
    ACTIVE --> EXPIRING: Approaching end of grant
    EXPIRING --> EXPIRED: Time limit reached
    ACTIVE --> REVOKED: Owner or security cancels
    SUSPENDED --> REVOKED: Unsafe to resume
    ACTIVE --> USED_UP: Allowed use count exhausted
    EXPIRED --> CLOSURE_REVIEW: Revoke and reconcile copies
    REVOKED --> CLOSURE_REVIEW: Revoke and reconcile copies
    USED_UP --> CLOSURE_REVIEW: Verify controls and evidence
    DENIED --> [*]
    CLOSURE_REVIEW --> CLOSED: All mandatory closeout steps disposed
    CLOSED --> [*]
~~~

### Trạng thái grant và business request khác nhau

Request **APPROVED** không tự có nghĩa kỹ thuật **ACTIVE**; PEP/IAM phải nhận scope đúng, config được test và audit sink healthy. Khi hết hạn, grant có thể **EXPIRED** nhưng external copy vẫn còn; state closure cần theo dõi **revocation, cache, vendor copies, retention và remediation**, không xóa evidence chỉ vì token hết hạn.

### Reapproval và gia hạn

Gia hạn nên tạo **new decision/version** với current purpose/risk/evidence, không sửa expires_at cũ không audit. Nếu scope đổi từ one record sang whole tenant, đó là **material expansion** cần review lại. Không cho gia hạn vô hạn hoặc tự động khi reviewer vắng; near-expiry notifications chỉ là nhắc, không thay approval.

## 12. Quy trình ra quyết định theo các cổng kiểm soát

~~~mermaid
flowchart TD
    REQUEST["Exception requested"] --> AUTH["Verify actor, policy clause, data and action scope"]
    AUTH --> HARD{"Any non-waivable or unapproved processing condition?"}
    HARD -- "Yes / uncertain" --> STOP["Deny or request legal/privacy authority review"]
    HARD -- "No" --> MIN{"Can the purpose be met with less data or existing control?"}
    MIN -- "Yes" --> STANDARD["Use normal minimized workflow"]
    MIN -- "No" --> RISK["Assess risk, threats, copies, compensating controls"]
    RISK --> APPROVE{"Required independent approval and residual risk decision?"}
    APPROVE -- "No" --> STOP
    APPROVE -- "Yes" --> GRANT["Issue scoped versioned expiring grant"]
    GRANT --> TEST["Verify PEP / identity / time / denial and audit"]
    TEST --> HEALTH{"Controls operating as approved?"}
    HEALTH -- "No" --> SUSPEND["Suspend, remediate, or revoke"]
    HEALTH -- "Yes" --> USE["Monitor bounded use and outcomes"]
    USE --> END["Expire / revoke / use-up"]
    END --> CLOSE["Reconcile copies, evidence, permanent fix and closeout"]
~~~

### Không triển khai trước khi approval hoàn tất

Ngoại trừ con đường break-glass được định nghĩa và quản trị riêng, không cấp technical grant trong khi required review chưa đủ rồi hứa “sẽ ký bù”. Nếu nhân viên đã thực thi hành vi không được phép, tiếp nhận như **violation/incident** và tách from new forward-looking exception.

### Default behavior khi service phê duyệt không hoạt động

Nếu GRC/approval service unavailable, không tự chuyển mọi request sang allow. Có thể **queue request, dùng approved fallback reviewers/replicated signed decisions**, hoặc **deny pending** theo mức risk. Break-glass là lộ trình riêng có guardrails, không phải global fail-open của hệ thống.

## 13. Approval design: đúng cấp, không tự phê duyệt

Một organization có thể xác định **approval matrix** theo data tier, loại control được nới, quy mô và recipient. Dưới đây là **mô hình thiết kế minh họa**, không phải quy định chung cho mọi công ty:

| Exception class | Người đánh giá bắt buộc | Authority ví dụ | Chính sách thực thi |
| --- | --- | --- | --- |
| **Low-risk internal report delay** | Data owner và system owner. | Delegated manager nếu được ủy quyền. | One-off report, no new recipient, short expiry. |
| **Confidential single-field reveal** | Data owner, application security. | Appointed data access approver. | Case-scoped, step-up, one-time, no export. |
| **DLP false positive release** | DLP rule owner, data owner, security. | Risk delegate trong scope đã xác nhận. | Exact rule/recipient/object; cannot disable global DLP. |
| **Restricted external transfer** | Security, privacy/legal, data owner, vendor/contract. | Senior risk authority nếu hợp lệ và trong quyền. | High-assurance review; may be denied regardless of score. |
| **Retention legal hold** | Records/privacy/legal, data owner. | Authorized records/hold decision owner. | Target-scoped hold, restricted use, release review. |
| **Use of real data in nonprod** | Security, privacy/legal, system/data owner. | High-risk authority, nếu được phép. | Prefer synthetic; isolated scope, access/TTL/deletion. |
| **Emergency access** | Predefined incident authority with retrospective review. | Break-glass delegated duty roles. | Strict logging, notification, rapid expiry. |

### Effective approval phải kiểm nhiều hơn chữ ký

Một quyết định cần kiểm tra **approver identity, relationship, delegation for risk/tier, conflict of interest, active employment/role, exact version, required reviewers, signature/integrity và expires_at**. Nếu approver mất quyền trước khi quyết định được kích hoạt, xem policy về hiệu lực quyết định và revalidation, không tự hiểu approval token là hợp lệ mãi mãi.

### Kết quả review nên chi tiết

Một review có thể là **APPROVE_WITH_CONDITIONS, REQUEST_CHANGES, DENY, ESCALATE, UNKNOWN_AUTHORITY**. Các điều kiện như “phải redact attachments” hay “chỉ sử dụng approved workspace” phải trở thành **machine-checkable enforcement hoặc verified manual step**, không nằm trong một paragraph không ai theo dõi.

## 14. Technical enforcement: exception không thay thế PDP/PEP

**PDP (Policy Decision Point)** xác định có cho phép hành động trong context hiện hành; **PEP (Policy Enforcement Point)** áp quyết định trước khi access/export. Exception registry là một nguồn quyết định có điều kiện, không phải cửa hậu bypass mọi hệ thống.

~~~mermaid
flowchart LR
    U["Verified user or workload"] --> API["Application / API enforcement point"]
    API --> PDP["Data policy decision engine"]
    PDP --> BASE["Identity / tenant / object / field / purpose rights"]
    PDP --> HARD["Non-waivable controls and legal/contract gates"]
    PDP --> GRANT["Approved exception registry"]
    GRANT --> AUD[("Decision and usage audit ledger")]
    PDP --> HEALTH["Compensating-control health / step-up / device"]
    PDP -- "ALLOW scoped decision" --> API
    API --> DATA[("Minimal authorized data projection")]
    API --> EGRESS["DLP / egress / recipient policy"]
    EGRESS --> COPY[("Recipient and copy lifecycle ledger")]
    API -. "Safe usage metadata" .-> AUD
    COPY -. "Outcomes / open copies" .-> AUD
~~~

### Check trước khi đọc dữ liệu

Nếu API **load entire customer profile**, serialize log và mới cuối cùng hỏi PDP, kiểm soát có thể đã thất bại dù trả HTTP 403. PEP phải thực thi **trước source read**, sử dụng **narrow SQL projection, verified tenant/record scope, trusted server-side purpose**, và kiểm lại tại điểm egress khi data chuẩn bị đi ra ngoài.

### Không nới nhiều điều khoản cùng lúc

Một exception để bỏ **DLP false-positive rule X** không có nghĩa được bỏ **recipient authorization, data classification, antivirus/quarantine, log restrictions, file size/volume**. Hệ phải xác định **waived_control_refs** và giữ phần còn lại; default reject unrecognized waived controls.

### Enforce khả năng thu hồi

Một ticket được duyệt nhưng technical grant vẫn có wildcard phải được đánh **ENFORCEMENT_MISMATCH**. Có thể dùng **policy-as-code, short-lived signed capability, scoped database grant, approval-aware field reveal service, network egress allowlist**; lựa chọn cụ thể phụ thuộc ứng dụng, nhưng cần **verified test và audit evidence**.

## 15. JIT grants, expiry, single-use và chống race condition

Đối với ngoại lệ có nguy cơ cao, grant nên được cấp **Just-in-Time (JIT)** với:

- **Bounded validity:** not_before, expires_at, time zone/clock sync, max duration.
- **Actor/session binding:** verified principal, MFA/step-up status, device/session context.
- **Object/field binding:** tenant, record, field category và exact action.
- **Purpose/recipient binding:** case_ref, approved task/recipient account/version.
- **Use limit:** số lần dùng, volume/row cap; atomic counter nếu single-use.
- **Revocation:** immediate cancel path, cache invalidation/short TTL và deny on unknown.
- **Revalidation:** current object assignment, label, hold, deletion, recipient consent/authority.
- **Safe audit:** event reference và outcome, không ghi raw payload.

### Các lỗi TOCTOU

**TOCTOU (Time of Check to Time of Use)** là tình huống quyền được kiểm tra trước, nhưng context thay đổi trước lúc hành động:

1. Người dùng được approved cho ticket A, sau đó ticket được chuyển cho nhóm khác.
2. File được gắn Confidential khi review, sau đó phát hiện active secret và nâng Restricted.
3. Recipient vendor bị thu hồi hợp đồng nhưng queue job vẫn giữ request cũ.
4. DSAR/deletion decision mới xuất hiện sau khi export đã enqueue.
5. Grant bị revoke nhưng PEP cache decision allow quá lâu.

Khắc phục bằng **current-state checks tại use time**, **versioned scope, short TTL, atomic claim và revocation watermark**. Với queue, cần **re-check tại worker execution**, không dùng approval ở lúc enqueue làm authority vô thời hạn.

### Atomic single-use minh họa

~~~sql
UPDATE exception_grants
SET remaining_uses = remaining_uses - 1,
    last_used_at = :trusted_now
WHERE grant_ref = :trusted_grant_ref
  AND state = 'ACTIVE'
  AND valid_from <= :trusted_now
  AND valid_until > :trusted_now
  AND remaining_uses > 0
RETURNING grant_ref, remaining_uses;
~~~

Đoạn SQL này **chỉ minh họa atomic use claim** trong grant store; nó chưa kiểm **actor, tenant, field, purpose, recipient và current data state**. Các cổng đó cần chạy trong cùng kiến trúc nhất quán/transaction phù hợp; không coi chỉ trừ counter thành công là đủ cho phép đọc dữ liệu.

### Atomicity giữa grant và side effect

Nếu consume grant xong nhưng external API lỗi, phải có chính sách **có hoàn lại lần dùng hay không**. Hoàn lại mù có thể bị lạm dụng vì request đã gửi một phần dữ liệu; với data egress high-risk có thể chọn **at-most-once claim + outcome reconciliation** hoặc idempotent execute based on action_ref. Tránh double-use khi client retry hoặc consumer chạy song song.

## 16. Masking và approved reveal: ngoại lệ xem dữ liệu gốc

Một yêu cầu reveal thường xuất hiện vì **UI chỉ hiển thị dữ liệu đã che**, nhưng nhu cầu hỗ trợ/đối soát cần một phần plaintext. Không thiết kế exception bằng cách **tắt masking toàn ứng dụng**.

### Scope mẫu

~~~text
exception_type = MASKED_FIELD_REVEAL
actor = assigned_support_analyst
tenant = verified_tenant_A
record = ticket_0042
field = customer_phone
action = VIEW_IN_APPROVED_UI
purpose = identity_verification_case_0042
validity = 10 minutes
max_uses = 1
export_allowed = false
approval = independent_data_access_reviewer
audit = safe_reveal_metadata_only
~~~

### Luồng đúng

1. Xác minh **requester/session + case assignment** và customer consent/authority nếu cần.
2. Kiểm tra có thể xác minh bằng **partial match, last-four hoặc tokenized comparison** mà không reveal không.
3. Reviewer đúng quyền duyệt exact field/record và purpose.
4. Tại use time, PEP kiểm **tenant, object, field, classification, current policy, valid grant**.
5. Chỉ query **column cần thiết**; không load full record rồi ẩn bằng CSS.
6. Không gửi plaintext vào **general logs, traces, notification/email, browser cache hoặc copy clipboard** mặc định.
7. Ghi **safe audit event** (actor/case/field_ref/result), tiêu thụ grant, expire.
8. Kiểm tra revoke và suspicious repeated requests.

### Reveal khác decryption permission

Key/KMS authorization và business reveal authorization là **hai cổng độc lập**. Actor được quyền decrypt ở service không tự được quyền xem mọi record; ngược lại một grant business không cho phép gọi KMS ngoài service boundary. Nếu copy/export/print là action khác, yêu cầu policy riêng, không kế thừa từ VIEW.

### Khi có lạm dụng

Nếu người dùng reveal hàng trăm số điện thoại bằng cách xin nhiều exceptions liên tiếp, monitoring cần **rate/volume/aggregation impact** và khả năng phát hiện **exception chaining**. Một grant có scope hẹp chưa chắc rủi ro nhỏ khi có 1.000 grants liên tiếp; đánh giá theo actor/team/tenant/purpose over time với privacy safeguards.

## 17. DLP exception: false positive và việc nới chặn egress

DLP rule có thể đánh nhầm một tài liệu hợp lệ là chứa secret/PII; nhưng bypass global DLP để hoàn thành một giao dịch là lựa chọn dễ gây rủi ro. Một ngoại lệ phù hợp phải nhắm **exact rule + exact channel + exact recipient + verified content/scope**, thời hạn rất ngắn và có compensating controls.

| Nhóm DLP override | Đánh giá |
| --- | --- |
| **Bypass one regex for one approved synthetic file** | Có thể cân nhắc nếu reviewer xác định FP, destination/purpose hợp lệ. |
| **Bypass all content scanning for a vendor account** | Rủi ro cao; thường cần thiết kế khác/denial. |
| **Allow Restricted to public file-sharing link** | Không được tự cấp chỉ vì “business urgent”. |
| **Suppress alerts but keep block control** | Vẫn ảnh hưởng visibility, cần review monitoring/incident implications. |
| **Warn-only for previously blocked sensitive category** | Thay đổi enforcement mode, đánh giá như control weakening. |

### Test và evidence cần có

- Lưu **rule_id/version, detector confidence/FP reviewer outcome, bounded object fingerprint/asset ref**; không lưu raw secret.
- Xác nhận **actual data classification, business authorization và recipient**.
- Chỉ whitelist **specific approved source/destination/action**; tránh wildcard domain hoặc entire tenant.
- Kiểm tra những detectors khác **vẫn chạy**, malware/secret guard vẫn phù hợp.
- Test **negative cases**: cùng rule match nhưng khác file, tenant, recipient, expired grant phải bị chặn.
- Monitor **bypass uses, new DLP matches, volume, changed policy/sensor health**.
- Close sau khi **rule tuning/root-cause fix**, không gia hạn vô hạn.

### DLP visibility gap

Một hệ đang ở **MONITOR_ONLY** không phải đang chặn. Một DLP exception không chứng minh đã thực transfer nếu gateway từ chối trước gửi; ngược lại một API 202 từ recipient không chứng minh mọi downstream copies đã xóa khi grant hết hạn. Tách **policy decision, enforcement outcome, observed transfer và copy disposition**.

## 18. Ngoại lệ cho data collection và field-level sharing

**Tối thiểu hóa dữ liệu** yêu cầu không thu thập/xử lý/chia sẻ nhiều hơn cần thiết. Nếu một đối tác yêu cầu thêm trường, không chỉ thêm field vào response vì “request exception đã approved”.

### Thiết kế purpose-to-field exception

Một message contract đang cho phép:

~~~text
purpose: DELIVERY_NOTIFICATION
allowed_fields:
  - scoped_order_ref
  - delivery_window
  - customer_notification_route
prohibited_fields:
  - date_of_birth
  - payment_card_data
  - all_support_notes
~~~

Nếu customer service muốn bổ sung field **delivery_contact_phone**, cần đánh giá **necessity**, xem có thể chuyển thông báo qua **internal relay** mà recipient không nhận số không, và chỉ allow field trong case/channel được phê duyệt. Contract update phải có **schema version, purpose/recipient match, regression tests và retirement plan**.

### Unapproved fields mặc định không được truyền

Đối với API/ETL, sử dụng **allowlisted DTO/SQL projection**; không SELECT * hoặc serialize toàn entity rồi “lọc ở downstream”. Một exception cho **field A** không tự cho phép **field B** khi schema thêm cột mới. Nested JSON, free-text, hidden attachments và derived output cũng phải inspect theo khả năng.

### Purpose limitation là điều kiện cứng

Nếu processor đang nhận data cho **customer support**, một ngoại lệ nội bộ không tự cho vendor dùng dữ liệu cho **marketing profiling hoặc model training** ngoài phạm vi được phép. Cần phân biệt **role of recipient, onward processors, contract terms, account feature settings và data-use evidence**.

## 19. Retention, deletion và legal hold exceptions

Giữ dữ liệu quá lịch chuẩn là loại ngoại lệ dễ phát sinh trong **security incident, kiểm toán, tranh chấp, nghĩa vụ bảo toàn hồ sơ hoặc investigation**. Tuy nhiên **retention exception** phải khác **permission to reuse**: dữ liệu được giữ vì một hold hợp lệ không tự được phép dùng cho marketing, training AI hoặc báo cáo không liên quan.

### Mô hình hold có phạm vi

~~~text
hold_ref: legal_preservation_case_demo
eligible_scope:
  tenant_ref: verified_tenant_A
  source_asset: approved_case_evidence
  target_refs: [case_0042, case_0043]
  data_categories: [AUDIT_METADATA, APPROVED_EVIDENCE]
reason_ref: reviewed_preservation_purpose
decision_authority: authorized_records_legal_owner
effective_start: approved_timestamp
review_due: scheduled_review_timestamp
release_condition: explicit_authority_release
use_restriction: preservation_only
deletion_disposition: defer_only_matching_targets
~~~

### Giữ và xóa cùng tồn tại trong một dataset

Nếu dataset có 1 triệu records và chỉ **hai records đang under valid hold**, không giữ toàn bộ dataset theo một cờ ngoại lệ ở cấp database trừ khi authority/scope thực sự yêu cầu và có căn cứ. Dùng **record/group-specific hold manifest**, hạn access, encryption, retention lineage và ghi **tại sao cần scope đó**. Những records khác vẫn áp lịch xóa phù hợp.

### Xóa dữ liệu đã phát sinh bản sao

Khi exception hết hạn, cần xem **active database, cache, queue/DLQ, search index, preview, export, logs, AI prompt/output, vendor copies và backup** có cần xóa/expire/restrict không. Một hành động “revoke exception” **không xóa được CSV đã tải** hoặc backup immutable. Dùng **target manifest và per-copy outcome** với trạng thái:

~~~text
ACTIVE_COPY_VERIFIED_WITHIN_SCOPE
DELETE_REQUEST_ACCEPTED
SEARCH_REINDEX_PENDING
BACKUP_EXPIRY_PENDING
VALID_HOLD_DEFERRED
EXTERNAL_COPY_UNKNOWN
UNSUPPORTED_VENDOR_DELETE
ESCALATED_FOR_REVIEW
~~~

**DELETE_REQUEST_ACCEPTED** không bằng **physically erased**. Có thể tồn tại immutable recovery window được duyệt cùng restore guard; phải ghi evidence **OBSERVED, TESTED, DECLARED, PARTIAL hoặc UNKNOWN** và giới hạn của từng kết luận.

### Hold release và race conditions

Khi hold được giải phóng, hệ phải **recompute current retention/deletion eligibility**, không chỉ đổi held=false rồi bỏ quên target. Nếu backup cũ được restore, cần **current independent deletion/hold ledger**, apply restrictions trước khi phục vụ hoặc egress. Một exception hết hạn không được hồi sinh nhờ snapshot cũ.

## 20. Logging, observability và exception evidence

Sự kiện exception là **sensitive governance metadata**: nó cho biết người dùng nào truy cập field nào, trường dữ liệu nào nhạy cảm và lúc nào có policy bypass. Cần audit để kiểm soát lạm dụng, nhưng audit không nên chứa toàn bộ plaintext.

### Safe audit event

~~~text
event_type: EXCEPTION_GRANT_USED
exception_ref: exception_demo_007
grant_ref: scoped_grant_demo_007
policy_ref: masked_field_reveal
policy_version: v5
actor_ref: verified_support_actor
tenant_scope_ref: tenant_demo_A
resource_ref: case_0042
field_class_ref: CONTACT_PHONE
action: VIEW
result: ALLOWED_SCOPED
event_time: trusted_utc_timestamp
evidence_ref: protected_decision_evidence
raw_field_value: NOT_STORED
~~~

### Audit event lifecycle

Ghi **REQUESTED, REVIEWED, APPROVED, DENIED, ACTIVATED, USED, USAGE_DENIED, REVOKED, EXPIRED, CLEANUP_PENDING, CLOSED**, actor/system origin, decision version, timestamp và evidence refs. Audit **ai xem/sửa exception registry và thay retention thresholds**, không chỉ ai dùng grant. Reconciliation kiểm tra **technical grants tồn tại mà không có approved decision** và **decisions đã revoke nhưng grants còn active**.

### Monitoring failure là trạng thái rủi ro

Nếu một grant yêu cầu **audit sink healthy** mà collector ngừng hoạt động, policy phải xác định **fail-closed/suspend** hoặc approved durable local buffer tùy ngữ cảnh. Không tắt log để giảm noise. Nếu cần forensic raw sample, chỉ lưu ở **restricted evidence store, case access, expiry/hold**; không gửi raw values qua chat/email/pager.

### Retention và audit-of-audit

Safe metadata vẫn có thể liên kết tới cá nhân. Áp **purpose limitation, least privilege, retention schedule, small-cohort reporting và secure deletion**. Legal hold hợp lệ có thể gia hạn evidence subset, không làm toàn dashboard thành kho raw customer data vô thời hạn. Backup/log copies phải có lifecycle như business data.

## 21. Production data trong development/testing exceptions

Yêu cầu “cho phép dùng một bản production dump trong staging” thường mang rủi ro cao vì môi trường non-production có **dev accounts, CI logs, third-party tools, test artifacts, long-lived snapshots và yếu hơn về audit**.

### Alternative-first sequence

1. **Synthetic data** tái hiện cấu trúc và logic bug.
2. **Generated fixtures** mang edge cases về field/format/constraint nhưng không dùng real identities.
3. **Tokenized/masked copy** có verified residual risk, permissions và linkage handling.
4. **Controlled subset** được phê duyệt khi vẫn còn nhu cầu hợp lệ, với tenant isolation và data minimization.
5. Chỉ xem xét **raw real data** nếu có authority rõ ràng và alternatives được chứng minh không đủ, kèm safeguards cao hơn; nhiều trường hợp phải từ chối.

### Nếu trường hợp được phép đánh giá

Request phải chỉ rõ **exact fields/record cohort, environment, developer accounts, purpose, one-off transfer channel, encryption/key access, monitoring, TTL, cleanup owner**. **Không** tự kế thừa quyền từ production sang staging. Bảo đảm **ngăn accidental outbound webhooks/email/AI calls, network egress allowlist, synthetic recipient accounts, safe CI artifacts, separate keys, no database cloning rộng**, cùng post-test deletion/backup reconciliation.

### Test data label phải trung thực

Một dataset chứa real customer email dù các tên bảng là TEST không tự trở thành Synthetic. Classification và data provenance phải theo **nội dung và khả năng tái nhận dạng**, không theo tên môi trường. Một ngoại lệ không thể biến dữ liệu thật thành đã ẩn danh bằng cách gán nhãn Public.

### Cleanup không chỉ xóa test DB

Data có thể vào **CI logs/artifacts, developer downloads, search indexes, snapshots, debug APM, vendor sandboxes và backups**. Đặt **copy inventory và deletion manifest** từ trước khi chuyển dữ liệu; nếu không thể kiểm soát nơi data sẽ lan, từ chối hoặc chọn alternative.

## 22. Cloud/SaaS, subprocessor và AI exceptions

Một ngoại lệ cho phép gửi dữ liệu tới một nhà cung cấp cần đánh giá nhiều tầng: **controller/processor/subprocessor roles theo activity, source→recipient purpose, account/feature/plan settings, data categories, onward sharing, region, retention, logs và backup**. Vendor được approve cho một use case không đồng nghĩa được phép sử dụng cho mọi dataset.

| Tình huống | Đánh giá bắt buộc |
| --- | --- |
| **Support SaaS cần attachment Confidential** | Có cần raw file, ai có quyền support access, storage/index/backup copy? |
| **AI summarizer nhận ticket** | Có thể redact, suppress identifiers, giữ prompt/output ở đâu, secondary use/feature config? |
| **Analytics partner muốn full customer export** | Purpose, approved field contract, recipient, risk of linkage/aggregates, transfer controls. |
| **Cloud storage backup vượt region đã duyệt** | Processing/storage/diagnostic/backup locations, transfer/contract conditions, evidence. |
| **Vendor cần debug logs** | Safe error codes/correlation trước, minimal scoped raw evidence nếu được phép. |
| **Connector bật full sync tạm thời** | Volume/tenant/field cap, logs, failure/retry queue và historical copies. |

### Exception không tạo hợp đồng với subprocessor mới

Nếu service đột ngột có nested AI/logging vendor, approval cho primary SaaS không tự bao trùm onward recipient mới. Cần **role/contract/change review** và nếu cần, sửa approved flow version. Không nhận “có DPA” như bằng chứng toàn bộ copies có **per-record deletion API** hay được xử lý tại region cụ thể.

### Derived content vẫn có thể nhạy cảm

AI summary, embeddings và analytics output có thể giữ **linkable identity, rare inference hoặc membership information**, dù input đã redacted. Nếu exception cho phép use raw input trong một task, output và downstream recipients vẫn phải có **classification/purpose/retention/access**. Một exception không tự cho derived output thành Public.

### Containment sau khi hết ngoại lệ

Revoke **OAuth/token/feature/connector** có thể ngăn future ingestion; nó **không xóa các bản copy đã được lưu** trong vendor, logs, backups hoặc offline exports. Closure phải đối soát **vendor acknowledgments, evidence scope, expiry and unknowns**, không báo full purge nếu chưa có căn cứ.

## 23. Break-glass: khẩn cấp nhưng không vô kiểm soát

Break-glass khác exception thường về thời gian và thẩm quyền; nhiều tổ chức cho một role khẩn cấp được **kích hoạt ngay** khi không chờ được approval trước, nhưng chính điều đó đòi **pre-approved policy, emergency-specific safeguards, notification và retrospective validation**.

### Guardrails tối thiểu

- **Predefined eligible reasons:** emergency incident containment, critical service recovery hoặc safety-critical need trong authority.
- **Strong identity and session:** MFA/step-up, trusted device, restricted network, named duty role.
- **Mandatory reason and incident ref:** không chấp nhận generic “urgent”.
- **Narrowest possible capabilities:** exact system/tenant/action, no bulk export nếu không cần.
- **Short TTL and single-use** khi phù hợp, auto revoke khi expiry/incident end.
- **Real-time monitoring and independent notification**, no silent activation.
- **Retrospective review** bởi người độc lập theo quy trình và thời hạn nội bộ.
- **Safe evidence and per-copy reconciliation**, đặc biệt khi data được chia sẻ ra ngoài.
- **Follow-up accountability:** misuse/violation được điều tra, không tự được hợp thức hóa sau khi sự việc xảy ra.

### Một emergency path không phải global allow

Nếu hệ database down và cần đọc một tài liệu khôi phục, không tự mở permission tất cả tenants. Nếu không thể thực hiện audit realtime nhưng còn có protected durable log, policy cần nêu cách xử lý; nếu không có cách chứng minh dùng đúng, cân nhắc **suspend hoặc manual escalation**. Break-glass không vượt legal/contract authority vì có tên “emergency”.

### Emergency outcome

Một sự kiện hợp lệ có thể kết thúc ở **USED_AND_REVIEWED**, **USED_BUT_SCOPE_UNKNOWN**, **MISUSE_CONFIRMED** hoặc **REMEDIATION_PENDING**. Không coi mọi break-glass invocation là abuse, cũng không xem thiếu alert là chứng minh không có misuse.

## 24. Thu hồi, hết hạn và tác động tồn đọng

Hết hạn hoặc revoke chỉ là **quyết định policy/grant**, không tự chắc chắn ngăn mọi hành động đã enqueue hoặc xóa mọi copies.

### Closeout phải kiểm tra

1. **PEP/IAM/token:** grant bị revoke, cache invalidated hoặc TTL hết, deny new calls.
2. **Outstanding sessions:** current session/step-up còn quyền không?
3. **Queued actions:** events/jobs tạo trong thời gian grant active nhưng tới sau expiry.
4. **Source data:** temporary outputs, data projections, downloaded files, local caches.
5. **Destination copies:** SaaS objects, email attachments, shared links, analytics exports.
6. **Logs and forensic:** safe audit và raw evidence exceptions có schedule riêng.
7. **Backups/recovery:** immutable expiry, restore anti-resurrection, key access.
8. **Open incidents/holds:** đánh giá obligation/authority trước deletion.
9. **Root-cause fix:** exception còn cần không? Có regression test chứng minh normal flow hoạt động?
10. **Evidence:** kết luận per-target VERIFIED/PENDING/UNKNOWN, owner, review due.

### Không báo full closure nếu chỉ revoke kỹ thuật

Ví dụ một support analyst được cấp quyền export một file cho auditor bên ngoài trong 20 phút. Grant hết hạn sau 20 phút, nhưng auditor có thể đã tải file. Closure cần nói **export đã đi tới recipient nào, copy nào còn được phép giữ, return/delete schedule, offline copy visibility**. Nếu không có API để xác minh file offline đã bị xóa, ghi **EXTERNAL_COPY_UNKNOWN** và dùng contractual follow-up, không tạo bằng chứng giả.

### Chống data resurrection

Nếu restore một snapshot cũ có exception grant ACTIVE hoặc dữ liệu lẽ ra đã xóa, phải **so sánh current independent revocation/deletion ledger** trước khi cho hệ phục vụ hoặc egress. Không để state của backup cũ lật ngược policy hiện hành.

## 25. Governance metrics: đo ngoại lệ nào đang gây rủi ro

Đo hiệu quả exception program không phải là **càng ít requests càng tốt** hoặc **càng nhiều approvals càng tốt**. Một team có nhiều requests có thể vì policy quá cứng, vì hoạt động có risk thật, hoặc vì họ quản trị minh bạch hơn team dùng shadow workarounds. Cần theo dõi **scope, risk, time, approval quality, actual use, control health và remediation**.

| Metric | Tử số/mẫu số hoặc đơn vị | Ý nghĩa và bẫy |
| --- | --- | --- |
| **Active exceptions by risk tier** | Count grants ACTIVE theo class/risk. | Không tương đương số violations. |
| **Exception request rate** | Requests trên eligible workflows/time window. | Volume hoạt động/coverage khác nhau. |
| **Approval fraction** | Approved decisions / conclusive decisions. | Cao/thấp không tự là governance tốt. |
| **Scope minimization** | Granted scope so requested / actual used fields/rows. | Không khuyến khích request rộng rồi approval hẹp chỉ để đẹp số. |
| **Expiry compliance** | Grants revoked/expired on time / grants due to expire. | Cần verified PEP status, không chỉ DB state. |
| **Overdue exceptions** | Active vượt review_due/expiry. | Hard policy phải tự deny dù ticket chưa đóng. |
| **Exception extension count** | Số renewals theo same root cause/policy. | High recurrence → fix policy/system. |
| **Unauthorized usage attempts** | Denied attempts ngoài approved scope. | Không tự gọi mỗi denied attempt thành incident. |
| **High-risk open age** | Days since approval for unresolved high-risk grants. | Có hold/valid reason cần phân biệt. |
| **Compensating-control health** | Verified healthy checks / required checks. | Missing sensor không được tính healthy. |
| **Orphan grants** | Technical grants không match approved active decision. | Critical governance and enforcement gap. |
| **Audit coverage** | Approved uses with complete safe audit / observed uses. | Không thấy unknown actions thì không báo 100%. |
| **Closure reconciliation** | Required targets with verified disposition / required targets. | Vendor ACK ≠ physical purge. |
| **Permanent fixes** | Exceptions closed due to verified root-cause correction. | Ticket closed không chứng minh fix. |
| **Broad/wildcard exposure** | Exceptions containing wildcard scopes. | Cần review/deny theo policy, không chỉ count. |
| **Break-glass reviewed on time** | Emergency uses reviewed within SLA / uses due. | Bỏ sót silent emergency activation nếu telemetry gap. |

### KPI theo risk và data class

Không gộp **Restricted external transfers** với low-risk internal read exception. Cần breakout theo **policy clause, tier, tenant/data category, control type, approver, environment, recipient, owner, vendor, duration**, nhưng dashboard có **small-cell suppression và role-scoped drill-down** vì metadata có thể nhạy cảm.

### Công thức cần mẫu số thật

~~~text
expiry_enforcement_rate =
  technically_verified_expired_grants_no_longer_usable
  / grants_due_for_expiry_in_scope

orphan_grant_rate =
  active_technical_grants_without_current_approved_decision
  / discovered_active_technical_grants

exception_usage_audit_coverage =
  observed_grant_uses_with_safe_complete_audit_event
  / observed_grant_uses_in_covered_systems

high_risk_extension_rate =
  high_risk_exceptions_renewed_during_review_window
  / high_risk_exceptions_due_for_closure_in_window
~~~

Nếu denominator không quan sát được, metric là **NO_DATA/UNKNOWN**, không tự 0%. Nếu một grant có expiry đúng trong registry nhưng IAM key vẫn hiệu lực vì cache, **expiry enforcement không PASS**. Đối với copy closure, phân biệt **active-copy restriction, backup expiry và external/offline copies**.

## 26. Audit, evidence assurance và governance reviews

Một ngoại lệ được chứng minh bằng một chuỗi evidence có phạm vi rõ:

~~~text
Business request and approved purpose
 -> risk / necessity / non-waivable review
 -> independent approver decision
 -> signed/versioned scope and expiry
 -> technical grant activation
 -> actual scoped action / denial
 -> audit and sensor health
 -> revocation / expiry
 -> copy cleanup and permanent fix
 -> closure with evidence limitations
~~~

### Mức bằng chứng

| Mức | Ví dụ | Điều không được suy |
| --- | --- | --- |
| **OBSERVED** | PEP log cho thấy grant dùng đúng case và deny ngoài scope. | Không chứng minh những kênh khác không có hành động. |
| **TESTED** | Synthetic test kiểm confirm single-use/expiry. | Không chứng minh mọi production path đều an toàn. |
| **DECLARED** | Vendor xác nhận theo tài liệu/contract rằng logs expire sau window. | Không phải quan sát physical purge từng record. |
| **INFERRED** | Có thể đã có external download dựa role/object access. | Không tự là observed download. |
| **PARTIAL** | Primary copy verified, backup pending. | Không gọi all copies erased. |
| **UNKNOWN** | Không có evidence location/recipient/actual use. | Không điền FALSE hoặc zero. |

### Review cadence

Review có thể được kích hoạt bởi **calendar-based due date** hoặc **risk events**: classification upgrade, account/role change, contract termination, new subprocessor, detector disabled, increase in volume, credential compromise, deletion/DSAR request, schema change, legal hold release. Nếu review phát hiện scope không còn hợp lệ, **suspend/revoke**, không đợi tới expiry.

### Evidence integrity

Sử dụng **immutable/versioned decision records, tamper-evident audit khi khả thi, independent audit store và signed/source-authenticated receipts**. Một hash trên cùng database mà admin có thể viết lại không tự chống sửa xóa; phải xem **failure domains, access, export và backups**. Integrity event không chứng minh collector đã ghi đủ mọi action.

### Quyền riêng tư của exception registry

Registry có thể liên kết **ai xin reveal field nhạy cảm, khi nào cần điều tra một khách, tenant/case nào có hold**. Bảo vệ bằng **RBAC/ABAC, case-scoped queries, encryption, audit-of-audit, retention**; report management bằng **aggregated counts**, không có raw subject identifiers hoặc case text mặc định.

## 27. YAML: policy-as-code cho ngoại lệ có giới hạn

YAML sau chỉ là **mẫu governance contract**; không tự vận hành trong Spring Boot, IAM, DLP hoặc SaaS nếu không có enforcement adapters và approval service. Những reference/giới hạn là giả lập, cần chủ chính sách đánh giá theo yêu cầu thực.

~~~yaml
policy_ref: scoped_data_policy_exception_demo
policy_version: 8
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Governance
topic: Policy exception
default_decision: deny
hard_rules:
  cannot_override_legal_or_contract_authority: true
  require_verified_processing_purpose: true
  require_base_tenant_and_object_authorization: true
  no_blanket_disable_of_security_audit: true
  no_unapproved_recipient_or_secondary_data_use: true
  disallow_unbounded_wildcard_tenant_or_field_scope: true
  unknown_sensitive_content_requires_review: true
workflow:
  request_requires:
    - requester_ref
    - exact_policy_clause_ref
    - target_data_asset_ref
    - tenant_record_field_scope
    - action_and_business_purpose_ref
    - time_and_use_bound
    - necessity_and_alternatives_review
    - residual_risk_and_compensating_controls
    - designated_exit_owner
  states:
    - DRAFT
    - SUBMITTED
    - UNDER_REVIEW
    - DENIED
    - APPROVED
    - ACTIVE
    - SUSPENDED
    - EXPIRED
    - REVOKED
    - USED_UP
    - CLOSURE_REVIEW
    - CLOSED
  approval:
    require_independent_approver: true
    requester_must_not_approve_self: true
    enforce_role_delegation_and_risk_limits: true
    high_risk_requires_data_security_privacy_review: true
    approval_is_not_technical_activation: true
  renewals:
    require_new_decision_version: true
    prohibit_silent_auto_extend: true
    scope_expansion_triggers_full_reapproval: true
grant:
  grant_type: ACTION_SCOPED
  allowed_actions:
    - VIEW_IN_APPROVED_UI
  explicitly_forbidden_actions:
    - BULK_EXPORT
    - UNAPPROVED_RECIPIENT_SHARE
    - DISABLE_AUDIT
  exception_class: MASKED_FIELD_REVEAL
  waived_control_refs:
    - field_masking_for_approved_case
  scope:
    tenant_ref: tenant_demo_A
    resource_ref: case_demo_0042
    allowed_fields:
      - customer_phone
    actor_ref: assigned_support_reviewer
    purpose_ref: customer_identity_verification
    case_ref: approved_case_demo_0042
  allowed_environment_ref: managed_support_application
  recipient_class: INTERNAL_APPROVED_UI_ONLY
  time:
    max_duration_minutes: 15
    max_uses: 1
    require_current_not_before_and_expires_at: true
  session:
    require_verified_identity: true
    require_step_up_authentication: true
    bind_to_session_and_device_if_supported: true
  execution:
    require_current_assignment_and_classification: true
    require_current_deletion_hold_and_revocation_checks: true
    fail_closed_on_critical_policy_context_unavailable: true
    check_before_source_read_and_egress: true
    enforce_atomic_use_claim: true
    no_arbitrary_destination: true
compensating_controls:
  minimal_field_projection: true
  no_raw_payload_in_general_logs: true
  monitoring_and_safe_usage_audit: true
  notify_relevant_independent_owner: true
  detect_repeated_grants_for_same_actor: true
retention_and_copies:
  register_new_outputs_or_external_copies: true
  require_target_specific_cleanup: true
  treat_vendor_ack_as_scoped_ack_only: true
  reconcile_backup_expiry_and_restore_guards: true
  represent_unknown_or_unverifiable_external_copies: true
assurance:
  require_negative_tests_for_scope_and_expiry: true
  verify_pep_configuration_before_activation: true
  review_due_before_or_at_expiry: true
  preserve_versioned_decision_and_usage_evidence: true
  evidence_states:
    - OBSERVED
    - TESTED
    - DECLARED
    - PARTIAL
    - UNKNOWN
monitoring:
  alert_on_out_of_scope_attempts: true
  alert_on_broadening_or_unapproved_config_changes: true
  alert_on_approval_grant_mismatch: true
  alert_on_missing_audit_or_sensor_health: true
  alert_on_overdue_renewals_and_orphan_grants: true
owners:
  business_owner_ref: customer_support_owner
  data_owner_ref: customer_data_owner
  security_owner_ref: security_policy_owner
  privacy_reviewer_ref: data_protection_reviewer
  technical_enforcer_ref: support_application_owner
  remediation_owner_ref: data_minimization_backlog_owner
~~~

### Không chạy YAML như một “permit all”

Trước production cần map từng rule vào **GRC decision store, PDP, API PEP, IAM/KMS, DLP/egress gateway, log access policies, TTL/revocation service và reconciliation jobs**. Nếu một kênh không thể áp bound/expiry, đó là **implementation gap**; không báo ACTIVE_VERIFIED dựa trên YAML text.

### Các quyết định có thể khác policy example

Không phải mọi exception là MASKED_FIELD_REVEAL; một hold hoặc DLP rule bypass có **action/recipient/expiry/evidence** riêng. Tạo **policy type-specific schema và approval matrix** thay vì một mẫu generic tự cho quyền cao.

## 28. JSON: request, approval grant và closure manifest

### Request giả lập

~~~json
{
  "schema": "PolicyExceptionRequest:v3",
  "exception_ref": "exc-demo-0042",
  "requester_ref": "employee-demo-support-01",
  "policy_clause_ref": "field_masking_for_approved_case",
  "business_purpose_ref": "customer_identity_verification",
  "case_ref": "support-case-demo-0042",
  "tenant_scope_ref": "tenant-demo-A",
  "resource_refs": ["ticket-demo-0042"],
  "field_refs": ["customer_phone"],
  "requested_actions": ["VIEW_IN_APPROVED_UI"],
  "external_recipient_ref": null,
  "requested_duration_minutes": 15,
  "requested_max_uses": 1,
  "necessity_ref": "reviewed-support-necessity-demo",
  "alternative_attempted": ["partial_identifier_verification"],
  "classification_ref": "Confidential",
  "risk_assessment_ref": "risk-assessment-demo-0042",
  "raw_customer_value_included": false,
  "request_state": "UNDER_REVIEW"
}
~~~

### Approved decision là bản có version và bound

~~~json
{
  "schema": "PolicyExceptionGrant:v3",
  "grant_ref": "grant-demo-0042-v2",
  "exception_ref": "exc-demo-0042",
  "decision_version": 2,
  "decision_state": "APPROVED",
  "technical_state": "ACTIVE_VERIFIED",
  "approver_ref": "approved-data-access-reviewer",
  "data_owner_review_ref": "protected-owner-review-demo",
  "security_review_ref": "protected-risk-review-demo",
  "legal_conditions_state": "REVIEWED_WITHIN_SCOPE",
  "waived_control_refs": ["field_masking_for_approved_case"],
  "retained_mandatory_controls": [
    "tenant_object_authorization",
    "approved_business_purpose",
    "audit_and_no_raw_logging",
    "source_field_projection"
  ],
  "actor_ref": "employee-demo-support-01",
  "tenant_scope_ref": "tenant-demo-A",
  "resource_refs": ["ticket-demo-0042"],
  "field_refs": ["customer_phone"],
  "actions": ["VIEW_IN_APPROVED_UI"],
  "not_before": "2026-11-30T09:00:00Z",
  "expires_at": "2026-11-30T09:15:00Z",
  "max_uses": 1,
  "remaining_uses": 1,
  "require_step_up": true,
  "allowed_environment_ref": "managed-support-app",
  "technical_verification_evidence_ref": "protected-pep-test-demo",
  "grant_state": "ACTIVE"
}
~~~

### Closure không được che external copy pending

~~~json
{
  "schema": "PolicyExceptionCloseout:v2",
  "exception_ref": "exc-demo-0042",
  "decision_version": 2,
  "grant_state": "EXPIRED",
  "pep_revocation": "VERIFIED",
  "usage_audit_state": "RECONCILED_WITHIN_APPROVED_SCOPE",
  "temporary_local_artifacts": "NONE_VERIFIED",
  "external_copy_state": "NOT_APPLICABLE_FOR_UI_VIEW_ONLY",
  "backup_copy_state": "NOT_APPLICABLE_FOR_NEW_GRANT_DATA",
  "permanent_fix_ref": "root-cause-fix-demo",
  "closure_result": "CLOSED_WITH_EVIDENCE",
  "owner_ref": "customer-support-data-owner",
  "closed_at": "2026-11-30T10:00:00Z",
  "limitations": [
    "screen_capture_on_unmanaged_device_not_independently_observable"
  ],
  "evidence_refs": [
    "protected-grant-audit-demo",
    "protected-revocation-test-demo"
  ]
}
~~~

### Không suy từ JSON rằng kiểm soát đã chạy

Các giá trị **ACTIVE_VERIFIED** hoặc **RECONCILED** chỉ được gán nếu có **evidence/test**. Chỉ vì payload có object_refs hoặc expires_at không chứng minh server đã enforce, đồng hồ source đáng tin hay queue đã bị ngăn. Với ngoại lệ export/partner, external_copy_state có thể là **PENDING/UNKNOWN**, không copy ví dụ VIEW_ONLY để đánh dấu N/A.

## 29. PostgreSQL: registry cho quyết định và technical grants

Mẫu schema dưới dùng cú pháp **gần PostgreSQL** cho governance metadata, không phải migration production hoàn chỉnh. Hệ thực tế cần **IAM/RLS, tenant isolation, row limits, audit/transaction log độc lập, encryption, storage retention, schema migrations, integrity controls** và integration với application PEP.

~~~sql
CREATE SCHEMA IF NOT EXISTS data_governance;

CREATE TABLE data_governance.exception_requests (
    exception_ref VARCHAR(140) PRIMARY KEY,
    requester_ref VARCHAR(120) NOT NULL,
    business_owner_ref VARCHAR(120) NOT NULL,
    policy_ref VARCHAR(120) NOT NULL,
    policy_version VARCHAR(60) NOT NULL,
    waived_clause_ref VARCHAR(120) NOT NULL,
    exception_type VARCHAR(60) NOT NULL,
    purpose_ref VARCHAR(120) NOT NULL,
    case_ref VARCHAR(160),
    tenant_scope_ref VARCHAR(120) NOT NULL,
    resource_scope_ref VARCHAR(160) NOT NULL,
    data_classification_ref VARCHAR(60) NOT NULL,
    necessity_evidence_ref VARCHAR(160),
    alternatives_review_ref VARCHAR(160),
    risk_assessment_ref VARCHAR(160),
    remediation_owner_ref VARCHAR(120) NOT NULL,
    request_state VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    CHECK (request_state IN (
      'DRAFT', 'SUBMITTED', 'NEEDS_INFO',
      'UNDER_REVIEW', 'DENIED', 'APPROVED',
      'CLOSURE_REVIEW', 'CLOSED'
    ))
);

CREATE TABLE data_governance.exception_request_scope (
    exception_ref VARCHAR(140) NOT NULL
      REFERENCES data_governance.exception_requests(exception_ref),
    action_ref VARCHAR(100) NOT NULL,
    field_ref VARCHAR(160) NOT NULL,
    recipient_ref VARCHAR(160) NOT NULL,
    environment_ref VARCHAR(120) NOT NULL,
    PRIMARY KEY (
      exception_ref, action_ref, field_ref, recipient_ref
    )
);

CREATE TABLE data_governance.exception_decisions (
    exception_ref VARCHAR(140) NOT NULL
      REFERENCES data_governance.exception_requests(exception_ref),
    decision_version BIGINT NOT NULL,
    decision_state VARCHAR(40) NOT NULL,
    approver_ref VARCHAR(120) NOT NULL,
    approval_authority_ref VARCHAR(120) NOT NULL,
    approved_scope_digest VARCHAR(160) NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ NOT NULL,
    max_uses INTEGER NOT NULL,
    residual_risk_ref VARCHAR(160) NOT NULL,
    evidence_ref VARCHAR(160) NOT NULL,
    PRIMARY KEY (exception_ref, decision_version),
    CHECK (decision_state IN (
      'APPROVED', 'DENIED', 'REVOKED', 'SUPERSEDED'
    )),
    CHECK (valid_until > valid_from),
    CHECK (max_uses > 0)
);

CREATE TABLE data_governance.exception_reviews (
    exception_ref VARCHAR(140) NOT NULL,
    decision_version BIGINT NOT NULL,
    reviewer_ref VARCHAR(120) NOT NULL,
    review_role VARCHAR(80) NOT NULL,
    review_outcome VARCHAR(40) NOT NULL,
    evidence_ref VARCHAR(160) NOT NULL,
    reviewed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      exception_ref, decision_version, reviewer_ref, review_role
    ),
    FOREIGN KEY (exception_ref, decision_version)
      REFERENCES data_governance.exception_decisions(
        exception_ref, decision_version
      )
);

CREATE TABLE data_governance.exception_grants (
    grant_ref VARCHAR(160) PRIMARY KEY,
    exception_ref VARCHAR(140) NOT NULL,
    decision_version BIGINT NOT NULL,
    actor_ref VARCHAR(120) NOT NULL,
    verified_session_scope_ref VARCHAR(160),
    tenant_scope_ref VARCHAR(120) NOT NULL,
    resource_scope_ref VARCHAR(160) NOT NULL,
    allowed_action_ref VARCHAR(100) NOT NULL,
    field_ref VARCHAR(160) NOT NULL,
    allowed_recipient_ref VARCHAR(160) NOT NULL,
    policy_control_ref VARCHAR(160) NOT NULL,
    grant_state VARCHAR(40) NOT NULL,
    remaining_uses INTEGER NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ NOT NULL,
    activation_evidence_ref VARCHAR(160),
    last_used_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    FOREIGN KEY (exception_ref, decision_version)
      REFERENCES data_governance.exception_decisions(
        exception_ref, decision_version
      ),
    CHECK (grant_state IN (
      'PENDING', 'ACTIVE', 'SUSPENDED',
      'EXPIRED', 'REVOKED', 'USED_UP'
    )),
    CHECK (remaining_uses >= 0),
    CHECK (valid_until > valid_from)
);

CREATE TABLE data_governance.exception_safe_events (
    source_ref VARCHAR(120) NOT NULL,
    source_event_ref VARCHAR(160) NOT NULL,
    grant_ref VARCHAR(160),
    exception_ref VARCHAR(140) NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    decision_version BIGINT,
    safe_actor_ref VARCHAR(120),
    event_time TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    safe_outcome_ref VARCHAR(80) NOT NULL,
    evidence_ref VARCHAR(160),
    PRIMARY KEY (source_ref, source_event_ref)
);

CREATE TABLE data_governance.exception_closeout_targets (
    exception_ref VARCHAR(140) NOT NULL,
    target_ref VARCHAR(160) NOT NULL,
    target_version BIGINT NOT NULL,
    target_kind VARCHAR(60) NOT NULL,
    required_disposition VARCHAR(80) NOT NULL,
    target_state VARCHAR(60) NOT NULL,
    owner_ref VARCHAR(120) NOT NULL,
    evidence_ref VARCHAR(160),
    review_due_at TIMESTAMPTZ,
    PRIMARY KEY (exception_ref, target_ref, target_version)
);
~~~

### Những gì schema làm được và không làm được

Schema tách **business request, quyết định theo version, reviewers, technical grant, safe usage events và cleanup targets**. Nó hỗ trợ đối soát orphan grants và renewal drift. Nó **chưa tự enforce** legal authority, real IAM state, tenant ownership hay vendor deletion; approval_authority_ref phải được validate qua **trusted access policy**, không chỉ là string.

### Lưu approved scope đúng version

Nếu request có scope rộng nhưng reviewer duyệt hẹp, **approved_scope_digest** cần trỏ tới **versioned immutable normalized scope snapshot**, không trỏ current request mutable. Grant phải match exact **approved snapshot**; không được đổi request scope sau duyệt rồi tự mở rộng grant. Ngoài hash, cần lưu được **resolved scope** ở registry đã bảo vệ để PEP kiểm thực.

### Chi tiết thiết kế không thể bỏ qua

- **Constraint SoD:** requester khác approver, theo current organizational relationships; không chỉ so chuỗi ID nếu có delegated accounts.
- **Transaction/audit:** decision và grant activation/revocation đồng bộ hoặc có outbox/idempotent reconciliation.
- **Denial/expiry regardless of stale state:** valid_until kiểm ở trusted server use time; không phụ thuộc cleanup job đổi state.
- **Session/tenant verification:** các ref từ client chưa đủ để chứng minh.
- **Review/evidence retention:** logs và metadata có lịch giữ/hold và quyền truy cập riêng.
- **Recipient/field sets:** bảng scope minh họa cần mở rộng để hỗ trợ multiple allowed objects/record version và explicit deny exclusions trong production.
- **State machine transitions:** DB CHECK enum không đủ kiểm transaction transitions; application/domain service cần enforce.

## 30. SQL: orphan grants, expired permissions, renewals và closeout gaps

### 30.1. Tìm technical grants vẫn active dù decision không còn hiệu lực

~~~sql
SELECT
    g.grant_ref,
    g.exception_ref,
    g.decision_version,
    g.grant_state,
    g.valid_until,
    d.decision_state
FROM data_governance.exception_grants AS g
LEFT JOIN data_governance.exception_decisions AS d
  ON d.exception_ref = g.exception_ref
 AND d.decision_version = g.decision_version
WHERE g.grant_state = 'ACTIVE'
  AND (
       d.exception_ref IS NULL
       OR d.decision_state <> 'APPROVED'
       OR g.valid_until <= :trusted_now
       OR d.valid_until <= :trusted_now
  );
~~~

Đây là **reconciliation candidate list**, không chứng minh exact PEP permissions đã bị khai thác; cần kiểm **actual IAM/PEP grant**. Nếu missing decision trong SQL vì replication lag, điều tra và **fail closed tại use time** theo policy.

### 30.2. Kiểm tra scope grant so request không đủ

Một query chỉ so **request scope** không đủ vì reviewer có thể **approve narrower scope**. Phải so grant với **immutable approved decision scope version**, bao gồm **actor, tenant, object/field, action, recipient, environment, time, max uses**. Nếu không có bảng approved scope chuẩn hóa, một stored digest cần verification bằng service; SQL join đơn giản không nên tự đưa ra kết luận MATCH.

### 30.3. Danh sách exceptions cần review/gia hạn

~~~sql
SELECT
    g.exception_ref,
    g.grant_ref,
    g.valid_until,
    r.remediation_owner_ref,
    r.policy_ref,
    r.data_classification_ref
FROM data_governance.exception_grants AS g
JOIN data_governance.exception_requests AS r
  ON r.exception_ref = g.exception_ref
WHERE g.grant_state IN ('ACTIVE', 'SUSPENDED')
  AND g.valid_until <= :review_cutoff
ORDER BY g.valid_until ASC;
~~~

Đây là danh sách owner cần hành động, **không tự gia hạn**. Nếu grant đã hết hạn theo trusted_now, PEP phải deny dù vẫn ghi ACTIVE do cleanup job chậm.

### 30.4. Thống kê renewals theo cùng policy và requester

~~~sql
SELECT
    r.policy_ref,
    r.requester_ref,
    COUNT(*) AS approved_decision_versions,
    COUNT(DISTINCT r.exception_ref) AS distinct_requests
FROM data_governance.exception_decisions AS d
JOIN data_governance.exception_requests AS r
  ON r.exception_ref = d.exception_ref
WHERE d.approved_at >= :window_start
  AND d.approved_at < :window_end
  AND d.decision_state = 'APPROVED'
GROUP BY r.policy_ref, r.requester_ref
HAVING COUNT(*) > :renewal_review_threshold
ORDER BY approved_decision_versions DESC;
~~~

**Nhiều decisions** không đồng nghĩa mọi decision là renewal; bảng production cần **supersedes_ref, root_cause_ref, renewal_reason** nếu muốn đo true extension rate. Một requester chạy nhiều separate customer cases cũng không nhất thiết vi phạm; review **scope/volume/business context và privacy**.

### 30.5. Closeout còn pending

~~~sql
SELECT
    exception_ref,
    target_kind,
    target_ref,
    target_state,
    required_disposition,
    owner_ref,
    review_due_at
FROM data_governance.exception_closeout_targets
WHERE exception_ref = :approved_exception_ref
  AND target_state NOT IN (
    'VERIFIED_WITHIN_SCOPE',
    'NOT_APPLICABLE_VERIFIED'
  )
ORDER BY target_kind, target_ref;
~~~

**Backup expiry pending/valid hold deferred** có thể là trạng thái được phép trong lifecycle, nhưng cần báo riêng và ghi owner/evidence. Không tự dùng truy vấn lọc pending để tuyên bố tất cả targets đều phải physical purge ngay.

### 30.6. Atomic single-use trong transaction

~~~sql
UPDATE data_governance.exception_grants
SET remaining_uses = remaining_uses - 1,
    last_used_at = :trusted_now,
    grant_state = CASE
      WHEN remaining_uses = 1 THEN 'USED_UP'
      ELSE grant_state
    END
WHERE grant_ref = :trusted_grant_ref
  AND actor_ref = :verified_actor_ref
  AND tenant_scope_ref = :verified_tenant_ref
  AND allowed_action_ref = :approved_action_ref
  AND grant_state = 'ACTIVE'
  AND valid_from <= :trusted_now
  AND valid_until > :trusted_now
  AND remaining_uses > 0
RETURNING grant_ref, exception_ref, decision_version,
          remaining_uses, grant_state;
~~~

Đoạn này cố ý mới chỉ kiểm một phần điều kiện. **Full current-state decision** còn cần resource/field/purpose/recipient/session/identity/decision version, legal policy, hold/deletion, compensating-control health và audit. Với high-risk use, cần **transactional authorization boundary hoặc signed scoped claim plus revalidation** để không race giữa check và source read. Không coi row returned là toàn bộ bằng chứng cho phép.

## 31. Java/Spring Boot: đánh giá và sử dụng ngoại lệ đúng scope

Trong ứng dụng Spring Boot, có thể xây service **exception-aware policy enforcement** để đảm bảo **không đọc dữ liệu trước khi kiểm được quyền**, không tin client-supplied tenant/purpose và không tạo global bypass. Ví dụ dùng records và interface abstractions, **không phải mã ứng dụng biên dịch độc lập**; implement các dependencies, auth, DB consistency và policy connectors trước khi chạy thật.

### Hợp đồng request không cho caller tự nới grant

~~~java
package com.example.governance;

public record ExceptionUseRequest(
    String approvedCaseRef,
    String requestedResourceRef,
    String requestedFieldRef,
    String requestedActionRef,
    String grantRef
) {}

public record ScopedFieldReadResult(
    String resourceRef,
    String fieldRef,
    String safeResultReference,
    String usageReceiptRef
) {}
~~~

**Không nhận** arbitrary tenant_override, wildcard_resource, waived_controls, actor_role, custom_destination_url hay expires_at từ client tại lúc sử dụng. Tenant và actor lấy từ **trusted authenticated context**; approved purpose/grant lấy từ **versioned decision store**.

### Service sử dụng exception

~~~java
package com.example.governance;

import org.springframework.stereotype.Service;

@Service
public class ScopedExceptionUseService {

    private final TrustedContextVerifier identity;
    private final CurrentMandatoryDataPolicy mandatoryPolicy;
    private final ExceptionGrantAuthorizer grants;
    private final MinimalAuthorizedFieldRepository fields;
    private final ProtectedExceptionAuditWriter audit;

    public ScopedExceptionUseService(
        TrustedContextVerifier identity,
        CurrentMandatoryDataPolicy mandatoryPolicy,
        ExceptionGrantAuthorizer grants,
        MinimalAuthorizedFieldRepository fields,
        ProtectedExceptionAuditWriter audit
    ) {
        this.identity = identity;
        this.mandatoryPolicy = mandatoryPolicy;
        this.grants = grants;
        this.fields = fields;
        this.audit = audit;
    }

    public ScopedFieldReadResult useForView(
        TrustedRequestContext requestContext,
        ExceptionUseRequest request
    ) {
        VerifiedActorSession actor =
            identity.requireCurrentStrongSession(requestContext);

        VerifiedBusinessScope scope =
            mandatoryPolicy.requireCurrentBaseAuthority(
                actor,
                request.approvedCaseRef(),
                request.requestedResourceRef(),
                request.requestedFieldRef(),
                request.requestedActionRef()
            );

        // Checks decision version, purpose, case, tenant, field,
        // environment, time, revocation and compensating controls.
        VerifiedOneTimeGrant grant =
            grants.requireApprovedScopedAtomicClaim(
                actor, scope, request.grantRef()
            );

        mandatoryPolicy.requireAllNonWaivedControlsStillSatisfied(
            actor, scope, grant
        );

        // Query only approved row and column, not the full profile.
        ProtectedFieldValue value =
            fields.readVersionedSingleAuthorizedField(scope, grant);

        // UI delivery is separately controlled; no export rights implied.
        ScopedFieldReadResult result =
            value.toRestrictedUiResultWithoutGeneralLogging(
                scope, grant
            );

        audit.recordSafeUse(
            grant.grantRef(), scope.safeCaseRef(),
            scope.safeFieldRef(), "VIEW_IN_APPROVED_UI"
        );

        return result;
    }
}
~~~

### Ví dụ cố ý không trả raw value trong DTO tổng quát

Trong production, một UI reveal hợp lệ có thể cần plaintext **qua kênh trình bày đã bảo vệ**; ví dụ dùng ProtectedFieldValue và safe result reference để nhấn mạnh **không log, không đưa value vào generic DTO/public cache**. Implementation thật cần thiết kế **sealed payload/session-bound response, no-store headers, server-side field projection, client restrictions, use-time policy revalidation**, và xử lý output đúng một lần. Không nhầm response-safe wrapper với mã hóa tự động.

### Các abstractions cần triển khai

TrustedContextVerifier, CurrentMandatoryDataPolicy, ExceptionGrantAuthorizer, MinimalAuthorizedFieldRepository, ProtectedExceptionAuditWriter, VerifiedActorSession, VerifiedBusinessScope, VerifiedOneTimeGrant và ProtectedFieldValue là interfaces/records **chưa có implementation**. Để production cần **Spring Security authentication, ABAC/RBAC/ReBAC, transactional grant usage, revocation/cache, step-up freshness, trusted time, KMS permission boundary, audit durability, per-field SQL projection, fail-safe errors, integration tests**.

### Điều kiện phải enforce tại downstream

Nếu action là **SEND_TO_APPROVED_VENDOR**, service phải kiểm thêm **recipient/account/contract, permitted fields, DLP scan mode, delivery outcome, exact data copies and retention**. Không tái sử dụng VIEW grant để export. Nếu request đi queue, worker phải **revalidate current grant, data label, deletion ledger và recipient** khi chạy.

## 32. Java: workflow approve, activate và revoke

Quy trình approve phải phân biệt **business decision** và **technical grant**. Code sau diễn tả orchestration; quyền phê duyệt và sự thật source data phải đến từ trusted services.

~~~java
package com.example.governance;

import org.springframework.stereotype.Service;

@Service
public class PolicyExceptionDecisionService {

    private final ExceptionRequestRegistry requests;
    private final IndependentApprovalPolicy approvals;
    private final MandatoryProcessingAuthority authority;
    private final RiskAndCompensatingControlAssessment risk;
    private final ScopedGrantProvisioner provisioner;
    private final ExceptionDecisionLedger ledger;

    public PolicyExceptionDecisionService(
        ExceptionRequestRegistry requests,
        IndependentApprovalPolicy approvals,
        MandatoryProcessingAuthority authority,
        RiskAndCompensatingControlAssessment risk,
        ScopedGrantProvisioner provisioner,
        ExceptionDecisionLedger ledger
    ) {
        this.requests = requests;
        this.approvals = approvals;
        this.authority = authority;
        this.risk = risk;
        this.provisioner = provisioner;
        this.ledger = ledger;
    }

    public ScopedGrantReceipt approveAndActivate(
        TrustedReviewer reviewer,
        String approvedRequestRef
    ) {
        VersionedExceptionRequest request =
            requests.requireCompleteImmutableSubmission(
                approvedRequestRef
            );

        authority.requireAllowedProcessingAndRecipient(request);
        approvals.requireIndependentAuthorizedReviewers(
            reviewer, request
        );
        risk.requireNecessityAndCompensatingControls(request);

        ApprovedExceptionDecision decision =
            ledger.recordVersionedApproval(request, reviewer);

        // Grant must be narrower than or equal to decision scope.
        ScopedGrantReceipt receipt =
            provisioner.installVerifyAndBindGrant(decision);

        ledger.recordActivationEvidence(
            decision.decisionRef(),
            receipt.technicalEvidenceRef()
        );
        return receipt;
    }

    public void revoke(
        TrustedRevocationAuthority authorityActor,
        String grantRef
    ) {
        ApprovedRevocation revocation =
            ledger.recordApprovedRevocation(
                authorityActor, grantRef
            );

        provisioner.revokeAndVerifyCurrentGrant(revocation);
        ledger.recordReconciliationRequired(
            revocation.exceptionRef()
        );
    }
}
~~~

### Atomicity và failure semantics

Nếu ghi decision APPROVED thành công nhưng technical grant install lỗi, **state phải là APPROVED_NOT_ACTIVE/ACTIVATION_FAILED**, không báo exception usable. Nếu revoke được ghi nhưng IAM provider unavailable, **block use tại PEP qua independent revocation ledger và escalate**, không im lặng coi CLOSED. Dùng **outbox, retries, idempotency, compensation và reconciliation** khi operation trải qua nhiều hệ, tránh distributed transaction giả.

### Approval service không được tự cấp mọi quyền

Một reviewer có thể approve policy exception trong boundary nhưng không có quyền chạm data plaintext; provisioner dùng **least-privilege workload** để tạo narrow grant. Không để approver gọi arbitrary SQL, đổi source labels, tắt DLP global hoặc cấp key admin chỉ vì request được duyệt.

## 33. Test matrix: chứng minh ngoại lệ không tạo đường vượt kiểm soát

Kiểm thử bằng **synthetic data, trusted test tenants và approved integration environments**. Những test high-risk nên xác minh **tác dụng kỹ thuật ở PEP** và **không có side effects downstream khi deny**, không chỉ nhìn response code. Không dùng raw customer records hoặc live secrets làm fixtures.

| Nhóm | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **No exception** | Client xin xem field masking mà không có grant. | Default deny, no raw field read. |
| **Unsubmitted request** | Request DRAFT được tham chiếu. | Cannot activate or use. |
| **Approval pending** | Một required review chưa hoàn tất. | No grant active, no data egress. |
| **Denied request** | Policy/recipient bị từ chối. | No technical grant can be created. |
| **Self-approval** | Requester ký approval của mình. | SoD failure, deny. |
| **Wrong approver tier** | Team manager duyệt Restricted external transfer ngoài delegation. | Reject/ESCALATE. |
| **Conflicted reviewer** | Approver đồng thời có relationship làm mất độc lập. | SoD policy review and escalation. |
| **Stale approver role** | Approver đã bị thu hồi quyền. | Verify current delegation/decision semantics. |
| **Legal authority unknown** | Purpose chưa được đánh giá hợp lệ. | Hold and legal/privacy review, no fail-open. |
| **Unauthorized purpose** | Customer support data xin marketing reuse. | Deny unless separate processing authority verified. |
| **Non-waivable tenant isolation** | Support A muốn read tenant B. | Deny irrespective of exception approval. |
| **Approved object mismatch** | Grant cho record A dùng trên record B. | Deny, no B read. |
| **Approved field mismatch** | VIEW phone grant dùng VIEW passport field. | Deny. |
| **Action mismatch** | VIEW grant dùng EXPORT CSV. | Deny and audit attempt. |
| **Recipient mismatch** | Vendor X grant dùng destination Y. | Deny before transfer. |
| **Environment mismatch** | Production grant dùng staging/dev or personal device. | Deny by scope. |
| **Wrong actor** | Another employee reuses grant_ref. | Session/actor binding reject. |
| **Session replay** | Copied grant token in a new session. | Deny if session-bound, no plaintext. |
| **Expired grant** | now >= expires_at, DB state still ACTIVE. | Server denies based on trusted time. |
| **Not-before** | Grant used early. | Deny. |
| **Revoked grant** | Token has cached allow after revocation. | Current revocation gate denies. |
| **Single-use race** | Two concurrent uses. | At most one authorized claim, no duplicate disclosure. |
| **Retry after timeout** | Unclear whether first export happened. | Idempotent outcome/reconcile; no blind extra grant. |
| **Wildcard scope** | All tenants, all fields requested for one case. | Reject or require fundamentally different review. |
| **Scope expansion** | Approved file A, request edited to add B. | Immutable approved scope; new review. |
| **Unrecognized waived clause** | Client supplies disable_all_security. | Reject unknown control ID. |
| **Policy version change** | Mandatory control tightened after approval. | Revalidate; suspend/deny if not compatible. |
| **Classification upgrade** | File Confidential now Restricted. | Reevaluate grant with current label. |
| **Case reassignment** | Support actor no longer assigned. | Deny at use time. |
| **Deletion decision** | Source record no longer eligible for use. | Deny, no stale queued export. |
| **Valid hold** | Evidence preserved but requested for unrelated analytics. | Hold does not grant analytics use. |
| **Legal hold release** | Deletion needed after hold ends. | Recompute lifecycle and cleanup. |
| **Audit sink failure** | Required audit unavailable. | Approved failure policy suspend/deny, health alert. |
| **DLP disabled** | Bypass would remove multiple detectors. | Enforce explicit waived rule only, flag others. |
| **DLP false positive** | Synthetic file matches known regex. | Exact reviewed grant can allow approved channel/action. |
| **Real secret in same format** | Another file contains synthetic active-secret canary. | Still blocked by mandatory secret rule. |
| **New JSON field** | Connector adds sensitive field not in grant. | Unknown field rejected before outbound transfer. |
| **Over-volume attempt** | Actor exceeds approved row/bytes cap. | Deny over cap, audit. |
| **Queue after expiry** | Job queued when active, runs after TTL. | Revalidate/deny at execution. |
| **Cached PEP decision** | Decision cache TTL longer than revocation SLA. | Invalidation or independent revocation check. |
| **Reactivation by restore** | Old backup has ACTIVE grant. | Current revocation ledger applied before access. |
| **Orphan IAM grant** | Technical permission has no approved decision. | Reconciliation alert and revoke/contain. |
| **Duplicate decision** | Same request approved twice after retry. | Idempotent decision version, no scope enlargement. |
| **Unknown vendor region** | Primary region known, diagnostics unknown. | Record gap and review; no false verified status. |
| **External transfer accepted** | Vendor returns 202 for scoped data. | ACCEPTED != delivered/erased; copy lifecycle follows. |
| **Offline exported copy** | Export downloaded before grant expired. | Expiry does not claim remote copy erased. |
| **Immutable backup** | Per-record purge unavailable. | Approved expiry/restore guard and truthful outcome. |
| **Technical activation failure** | Approval recorded but PEP install fails. | APPROVED_NOT_ACTIVE, no usable grant. |
| **Cleanup failure** | Revoke succeeds but vendor delete fails. | Pending target/escalation, not complete. |
| **Emergency activation** | Break-glass without preapproved reason/duty role. | Deny and incident/policy review. |
| **Emergency retrospective review** | Genuine emergency grant used. | Independent review and evidence/expiry. |
| **Repeated micro grants** | Actor requests 100 single-use reveals. | Aggregated risk/volume anomaly alert. |
| **Override downgrade** | User lowers Restricted label to Public to avoid DLP. | Label-review route, cannot auto-approve. |
| **Unmanaged device** | UI reveal accessed by unsupported endpoint. | Device/session policy denies if required. |
| **General log leak** | Exception handler logs raw phone or token. | Safe metadata only; test fails if raw leaked. |
| **Small-team metrics** | Dashboard singles out one employee with sensitive field. | Suppression/access-scoped drilldown. |
| **Approval ticket raw PII** | Request body includes customer documents. | Data minimization/protected evidence, reject unapproved uploads. |
| **Exception repeat renewals** | Same root cause renewed monthly. | Escalate policy/architecture fix; no silent auto extension. |
| **Post-fix closure** | Root cause fixed, grant remains active. | Revoke and verify, complete closeout. |
| **Test data copy** | Production snapshot placed in staging. | Must have authority/isolation/retention or reject; prefer synthetic. |
| **Unsupported control** | Vendor cannot implement per-item expiry. | Flag limitation/risk, no imaginary enforcement. |

### Test âm tính phải xem side effects

Khi một action bị từ chối, cần kiểm trong phạm vi có thể rằng **không có data read, outbound API call, email, queue event, temporary upload, cache artifact, AI inference, new copy hoặc raw log**. Một HTTP 403 được trả sau khi đã gửi file cho vendor vẫn là lỗi. Với vendor closed-box, ghi **DECLARED/UNKNOWN** nếu không thể quan sát tất cả side effects.

### Chính sách test production

Sử dụng canary synthetic ở test tenant để thử **expiry, wrong scope, recipient mismatch, no raw logs**. Không giả lập incident bằng cách gửi **active secret, real national ID hoặc full production database** ra ngoài. Nếu cần end-to-end production monitoring test, dùng **approved synthetic record** với trust boundary cụ thể.

## 34. Gherkin: tiêu chí nghiệm thu Policy exception

~~~gherkin
Feature: Bounded, independently approved data policy exceptions

  Scenario: A business need without an approved exception does not bypass masking
    Given a support analyst is authorized to read a masked customer record
    But no active approved field reveal grant exists
    When the analyst requests the unmasked phone field
    Then the default masking rule remains effective
    And no raw phone value is returned or written to general logs

  Scenario: A requester cannot approve their own exception
    Given an employee creates an exception request for one support case
    When the same employee attempts to approve the request
    Then the approval workflow rejects the decision
    And no technical grant is activated

  Scenario: A reviewed request does not become active before technical verification
    Given required reviewers have approved a narrow exception
    But the application enforcement point has not installed it
    When a requester tries the privileged action
    Then the action is denied until the grant is verified active
    And approval and technical states remain distinct

  Scenario: Mandatory tenant authorization survives the exception
    Given a grant permits viewing a phone field on one ticket in tenant A
    When the actor requests the same field in tenant B
    Then tenant authorization denies the request
    And the grant cannot waive cross-tenant isolation

  Scenario: The approved action does not authorize export
    Given a grant permits one case-scoped view in an approved UI
    When the actor requests a CSV export of the same record
    Then the export is denied unless independently authorized
    And the attempted action is audited using safe metadata

  Scenario: A field outside the approval cannot be read
    Given an exception grants access to customer phone only
    When the actor requests identity_document or payment fields
    Then the service rejects that field scope
    And no unnecessary record fields are loaded or logged

  Scenario: An expired grant is denied despite a stale database state
    Given the trusted current time is after the grant expiration
    But a cleanup job has not marked the grant EXPIRED
    When the actor tries to use the grant
    Then the policy enforcement point denies the action
    And a grant state reconciliation task is recorded

  Scenario: A revoked grant cannot be reused from a stale session
    Given a security owner revokes an active exception
    When a session with a cached token retries the action
    Then current revocation state denies the request
    And no new sensitive data is read or transferred

  Scenario: One-time reveal is protected against concurrency
    Given one approved grant has a remaining use count of one
    When two requests claim the grant concurrently
    Then at most one use claim succeeds
    And no duplicate unauthorized disclosure occurs

  Scenario: A grant is revalidated before delayed queue execution
    Given an approved export message is queued during grant validity
    And the grant expires before the worker executes it
    When the worker checks the current grant and data decisions
    Then it denies the stale export
    And no recipient receives a new copy from that message

  Scenario: Sensitive content downgrade cannot be used as an exception bypass
    Given a document has a confirmed Restricted label
    And the user requests to relabel it Public to avoid DLP
    When the exception workflow reviews that request
    Then label correction and content policy are evaluated independently
    And an unsubstantiated downgrade is not permitted

  Scenario: An unapproved external recipient cannot be added by free text
    Given an exception is approved for one verified processor account
    When the requester changes the recipient URL at execution time
    Then recipient authorization denies the transfer
    And the immutable approved scope is not modified

  Scenario: A DLP false positive exception remains rule-specific
    Given a reviewed synthetic file has a confirmed detector false positive
    And one exact destination and action are approved temporarily
    When the file is sent through the approved channel
    Then only the explicitly waived detector condition is bypassed
    And mandatory secret and unauthorized-recipient controls still apply

  Scenario: A legal hold does not authorize unrelated data processing
    Given an authorized preservation hold covers two incident records
    When a marketing workflow requests reuse of those records
    Then the hold does not grant marketing permission
    And access and purpose restrictions remain effective

  Scenario: Hold release triggers retention and deletion reconciliation
    Given a preservation hold has been formally released
    When the lifecycle workflow evaluates the held targets
    Then current retention and deletion decisions are recomputed
    And eligible targets proceed to controlled disposition with evidence

  Scenario: A production test data request considers synthetic alternatives
    Given a developer requests a full production customer snapshot for debugging
    And a synthetic fixture can reproduce the bug
    When the reviewer checks necessity
    Then the raw snapshot request is denied or narrowed
    And the approved synthetic workflow is recommended

  Scenario: A new subprocessor requires its own onward-processing review
    Given an approved SaaS vendor adds a new AI diagnostics subprocessor
    When the active data flow and contracts are reconciled
    Then the new recipient, use, region and copies require review
    And a previous generic vendor approval is not silently expanded

  Scenario: Break-glass access is audited and retrospectively reviewed
    Given a trusted incident role activates a predefined emergency capability
    When the short-lived capability is used
    Then the exact purpose, actor, scope and usage are recorded safely
    And independent retrospective review is required

  Scenario: A disallowed purpose cannot be made legal through risk acceptance
    Given the proposed processing has no verified lawful or contractual authority
    When an approver records a low residual risk score
    Then the system still denies or escalates the request
    And the risk score does not override mandatory authority

  Scenario: Technical revocation does not certify deletion of offline exports
    Given an authorized analyst downloaded a file while the grant was active
    When the grant expires and access tokens are revoked
    Then future requests are denied within the supported controls
    And retained external copies remain subject to separate reconciliation

  Scenario: Expired grant in a restored backup does not become active
    Given a backup snapshot contains an older ACTIVE grant state
    But the independent current revocation ledger shows it expired
    When the backup is restored into an isolated environment
    Then current policy and revocation state are applied before serving
    And the historical grant remains unusable

  Scenario: Exception request metadata does not leak customer content
    Given a support analyst submits a request referring to a sensitive case
    When the GRC ticket and notifications are generated
    Then they contain safe asset, field and evidence references only
    And raw customer values are not copied into ordinary tickets

  Scenario: A grant without the approved immutable scope is orphaned
    Given a technical IAM permission exists with no valid approved decision version
    When scheduled reconciliation runs
    Then the permission is flagged as orphaned and contained
    And its mere presence does not count as approved business authority

  Scenario: A fixed root cause closes the need for an exception
    Given a false-positive DLP rule has been corrected and tested
    When the remediation owner requests exception closeout
    Then the obsolete grant is revoked and verified
    And the related audit and copy disposition states are reconciled

  Scenario: Recurring small grants are evaluated for cumulative exposure
    Given one actor uses many individually valid short-lived reveal grants
    When the monitoring service aggregates safe usage metadata
    Then unusual cumulative volume and purpose patterns are reviewed
    And the individual case scopes are not treated as proof of zero risk
~~~

**Những scenarios trên là acceptance criteria minh họa, không phải tests đã chạy.** Với mỗi test cần **synthetic fixtures, verified actor/tenant/case, policy/grant version, expected authorization decision, evidence state, side-effect assertions, source timing và data lifecycle checks**. Các kết quả vendor không quan sát được phải giữ **DECLARED/UNKNOWN**.

## 35. Tình huống xuyên suốt: ngoại lệ chia sẻ dữ liệu cho đối tác hỗ trợ

### 35.1. Bối cảnh

Một nền tảng thương mại đa tenant xử lý **order, delivery, support ticket, customer contact và payment-related metadata**. Hệ có:

- **Order Service** với records theo tenant, một số trường Confidential.
- **Support Service** chỉ xem contact details đã masking.
- **Helpdesk SaaS Processor A**, có **Object Storage B, Search C, AI summarizer D, Diagnostics E và Backup F** là những recipients/copy groups có thể tham gia theo feature và account.
- **Email Delivery Provider G** gửi thông báo giao dịch tối thiểu.
- **Data catalog** quản lý Public/Internal/Confidential/Restricted và purpose-to-field rules.
- **DLP gateway** chặn unapproved external egress.
- **Exception/GRC service** ghi request, reviewers, grants và audit.
- **Retention/deletion ledger** quản lý data subject requests, hold và current state.

Một khách hàng phản ánh đơn giao sai địa điểm. Support analyst cần xác minh một **địa chỉ giao hàng đầy đủ** trong ticket cụ thể, trong khi UI chỉ hiện địa chỉ che một phần. Đồng thời vendor Helpdesk A yêu cầu **full support ticket export** để điều tra một lỗi indexing, viện dẫn “khẩn cấp”.

### 35.2. Hai đề xuất không tương đương

| Request | Dữ liệu/mục đích | Đánh giá sơ bộ |
| --- | --- | --- |
| **R1: Reveal address một case** | Actor được assigned case, cần so địa chỉ được ghi với cuộc gọi hợp lệ. | Có thể thẩm định một ngoại lệ hẹp, thử partial verification trước. |
| **R2: Export toàn bộ ticket database cho vendor** | Vendor muốn debug index, nhiều tenants, free text, attachments. | Không tương xứng với mục đích; đề nghị synthetic reproduction, safe logs, single-case sanitized sample. |

Nếu R1 được duyệt, không làm R2 trở nên hợp lệ. Nếu R2 chứa active secrets trong notes, phải **loại bỏ/redact hoặc dùng synthetic data**, không đưa vào ngoại lệ DLP một cách chung chung. Các contracts/regions/secondary uses của vendor cần review nếu có onward processing.

### 35.3. Request R1

~~~text
exception_ref: exc-support-0042
type: APPROVED_FIELD_REVEAL
policy_clause: mask_delivery_address
actor: verified_assigned_support_actor
tenant: tenant_demo_A
resource: ticket_0042
field: delivery_address
purpose: verified_delivery_dispute_case_0042
action: VIEW_IN_MANAGED_UI
max_uses: 1
validity: 10 minutes
step_up: required
export: prohibited
compensation: safe audit + no-store + narrow source projection
closure: automatic grant expiry + root cause / copy review
~~~

**Trước approval:** app đánh giá cách **match một đoạn địa chỉ hoặc binary verification**; nếu đáp ứng mục đích, không cần reveal. Nếu không, data owner/security assessor xác minh **tenant/object authorization và purpose**, reviewer được ủy quyền ký phạm vi. System operator chỉ bật grant khi technical PEP đã test denial cho wrong field/tenant/actor/action.

### 35.4. R1 thực thi và hết hạn

~~~mermaid
sequenceDiagram
    actor User as Support analyst
    participant APP as Support API PEP
    participant GRC as Exception registry
    participant PDP as Mandatory data policy
    participant DB as Scoped data projection
    participant AUD as Protected audit ledger
    User->>APP: Request one-field reveal with case and grant refs
    APP->>PDP: Verify actor, tenant, case, purpose, current label
    PDP-->>APP: Base authority verified
    APP->>GRC: Claim approved one-time grant atomically
    GRC-->>APP: Grant scope, time, decision version verified
    APP->>DB: Read only approved field from approved record
    DB-->>APP: Restricted field value
    APP-->>User: Controlled view response in approved session
    APP->>AUD: Safe metadata, action and outcome
    User->>APP: Attempt export with same grant
    APP-->>User: DENIED action out of scope
    APP->>AUD: Safe denied attempt metadata
    GRC->>AUD: Grant used up / expired, revocation evidence
~~~

**Không có cột raw address trong safe audit log**, dù UI có thể tạm hiển thị đúng một field trong authorized session. Nếu người dùng muốn chụp ảnh, copy clipboard hoặc chuyển tiếp, đó là hành động/rủi ro khác cần control theo khả năng nền tảng. Không thể tuyên bố hệ hoàn toàn ngăn **camera chụp màn hình**; cần scope/compensation/risk.

### 35.5. R2 được thiết kế lại thay vì bypass

Vendor có thể debug lỗi bằng:

1. **Synthetic reproduction** với file và index entries không có PII.
2. **Safe error code, log correlation và schema sample** không chứa raw ticket content.
3. Nếu vẫn cần, một **approved sanitized ticket sample**, không full database.
4. Vendor account/recipient verified, controls cho support access, retention, request trace.
5. DLP policy chỉ allow **đúng field/record/channel**, không disable global.
6. Với copy được tạo tại vendor, theo dõi **object, index, diagnostic, backup, AI output nếu active**, và expiry/deletion evidence.

Nếu vendor không chứng minh được **processing purpose, retention hoặc safe data-use**, request phải chờ review hoặc bị từ chối, bất kể “debug urgent”.

### 35.6. Một sự cố phát sinh ngoài phạm vi

Giả sử analyst đã có R1 và cố sửa URL sang **ticket của tenant B**. PEP từ chối, tạo **out-of-scope attempt**. Điều này **chưa tự chứng minh data tenant B đã lộ**; kiểm tra xem source read xảy ra trước PDP hay không. Nếu log chỉ có denied attempt, báo attempted misuse; nếu actual data response đã được gửi do application bug, mở incident và tra copies.

Nếu một khác lệch do **R2 bị vận hành ngoài quy trình** và upload full ticket DB đã xảy ra, không phê duyệt ngoại lệ hồi tố. Ghi **confirmed/potential exposure theo evidence**, revoke recipient link, xác định vendor copies, xử lý incident/deletion theo contract và sửa source authorization.

### 35.7. Timeline và các trạng thái không được gộp

~~~text
T0   R1 SUBMITTED, request metadata safe, review necessity
T1   R1 APPROVED version 1, not yet technical ACTIVE
T2   PEP verified / scoped one-time grant ACTIVE
T3   One field view used, grant USED_UP, safe audit
T4   Second/out-of-scope use denied, security review if suspicious
T5   Technical grant expired/revoked, no new access
T6   Local temporary output/forensic evidence lifecycle reconciled
T7   R1 CLOSED only after mandatory closeout evidence

R2   FULL_EXPORT request rejected; alternative synthetic repro used
R2   If any external sample transferred, copy lifecycle reported separately
~~~

### 35.8. Báo cáo quản trị

Một báo cáo phù hợp:

> “Đã cấp một ngoại lệ VIEW một field trong case đã xác minh, actor và tenant được scope rõ, thời hạn mười phút, dùng một lần và được audit; thử export ngoài phạm vi bị từ chối. Request full ticket export cho vendor không được chấp nhận; workflow dùng synthetic reproduction. Các bản copy phát sinh từ mọi chuyển giao được theo dõi theo recipient/retention riêng; các kết quả chưa xác minh được đánh dấu UNKNOWN thay vì coi đã xóa.”

Tránh báo “đã xử lý xong mọi rủi ro” khi còn **audit gaps, unsupported device controls hoặc pending vendor copies**. Thành công chính là **đạt nhu cầu nghiệp vụ với ít dữ liệu hơn**, không phải càng nhiều tickets APPROVED.

## 36. Bài tập thực hành: Governance ngoại lệ cho hệ nhân sự và logistics

### 36.1. Đề bài

Một tổ chức dùng **HRIS, ATS, payroll SaaS, document signing provider, customer/parcel logistics, email, cloud storage, AI summary service, analytics warehouse và development/testing pipeline**. Hệ áp policies:

~~~text
P1: Payroll bank references are Restricted and never general-logged.
P2: HR records may only be used for approved HR/payroll purposes.
P3: Support screens mask personal contact data by default.
P4: External sharing requires approved recipient/purpose/field contract.
P5: Production customer data does not enter nonprod by default.
P6: Retention and deletion follow per-record policy and scoped holds.
P7: DLP and audit controls must remain operational.
P8: Every AI/vendor copy has owner, purpose and retention disposition.
~~~

Có tám request:

1. Payroll manager xin **giữ mọi bank records vĩnh viễn** vì đôi khi có audit.
2. HR analyst xin **export hợp đồng của một nhân viên** cho approved signing provider.
3. Recruiter xin **gửi toàn bộ resumes tới AI vendor mới** để tóm tắt, không có contract review.
4. Support nhân viên xin **reveal một số điện thoại** cho case xác minh đã được assigned.
5. Developer xin **clone production payroll DB vào staging** để kiểm một lỗi tính lương.
6. SRE xin **tắt audit logs** trong một giờ vì high ingest latency.
7. Security investigator xin **giữ một subset event evidence theo hold hợp lệ** và từ chối deletion trên subset đó.
8. Incident duty officer kích hoạt **break-glass** để cô lập một hệ chứa active secrets có nguy cơ bị lộ.

### 36.2. Nhiệm vụ người học

1. Lập **data inventory và classification** cho từng request: source/fields/tier, actor, tenant, recipient, purpose.
2. Xác định điều nào là **policy exception, correction, legitimate hold, new processing purpose hoặc prohibited bypass**.
3. Vẽ **hard-deny gates và alternative-first decision tree**.
4. Xác định **non-waivable conditions theo authority**; đánh dấu các mục cần privacy/legal review, không tự khẳng định luật cụ thể.
5. Đề xuất **synthetic/masked/aggregate alternative** cho mỗi request.
6. Viết **approved scope contract** cho ít nhất hai request được cân nhắc.
7. Thiết kế **approval/SoD matrix** theo risk và điều khoản bị nới.
8. Viết **YAML policy** cho một JIT reveal và một hold scoped.
9. Tạo **JSON request/decision/grant/closeout** có version, expiry, evidence refs.
10. Thiết kế **SQL registry** requests/decisions/reviews/grants/audit/closeout.
11. Viết query tìm **orphan grants, expired active grants, high-risk renewals, pending copies**.
12. Thiết kế **Java/Spring Boot PDP/PEP** kiểm tenant/record/action/purpose trước source read.
13. Giải thích cách tránh **TOCTOU, session replay, queue after expiry, cache and atomic-use races**.
14. Tạo **synthetic test** chứng minh R4 chỉ VIEW field một lần, không EXPORT/wrong tenant.
15. Đối chiếu **DLP exception** với việc tắt scanner global khi P7 có lỗi hiệu năng.
16. Thiết kế **retention hold/release** cho subset R7, cập nhật deletion ledger đúng phạm vi.
17. Xử lý **HRIS/ATS/AI vendor/subprocessor copies** và location/data-use uncertainty.
18. Đề xuất **break-glass monitoring/retrospective review** cho R8.
19. Thiết kế **safe audit** không lưu bank account values, payroll data, raw secret.
20. Lập **closure manifest** cho R2/R3/R4/R7 với active/backup/external states.
21. Đề xuất **governance metrics** và denominator, bao gồm recurrence/expiry/orphan grants.
22. Xây **ít nhất 20 test cases** với negative side effects và status missing evidence.
23. Viết **Gherkin** cho self-approval denial, wrong action, expired grant, legal hold scope và orphan permissions.
24. Tạo **exception risk register** với owner, due date, residual risk và permanent fix plan.
25. Giải thích **vì sao approval sau vi phạm không xóa lịch sử vi phạm**.
26. Nêu **những điều không thể kết luận** từ grant expiry hoặc vendor deletion acknowledgement.

### 36.3. Gợi ý kết quả, không thay quyết định review thực tế

| Request | Hướng xử lý gợi ý | Lý do |
| --- | --- | --- |
| **R1** | Từ chối retention vô hạn; đánh giá lịch giữ/hold theo nghĩa vụ cụ thể. | “Có thể cần” không chứng minh necessity. |
| **R2** | Phê duyệt theo workflow chuẩn hoặc scoped exception nếu thật cần. | Approved recipient/purpose, minimum contract file and evidence. |
| **R3** | Hold/deny cho tới khi review purpose, contract, AI use, files, copies. | New external recipient chưa được duyệt. |
| **R4** | Có thể cân nhắc one-field JIT reveal sau alternative test. | Case/actor/field/time scope rõ, không export. |
| **R5** | Ưu tiên synthetic; raw clone thường bị từ chối. | Nonprod security/copy leakage cao. |
| **R6** | Không tắt audit blanket; sửa pipeline/buffer theo approved failure policy. | Mất governance evidence và control coverage. |
| **R7** | Hold subset theo authority, giữ mục đích và access restrictions. | Preservation không cho general processing. |
| **R8** | Dùng predefined break-glass guardrails, post-review. | Emergency nhưng phải đúng role/scope/audit. |

Các kết luận minh họa **không thay review legal/security/data owner** trong tổ chức thật. Một request có đủ form chưa chắc được phép; thẩm quyền/risk/alternatives mới quyết định.

### 36.4. Sản phẩm nộp

Học viên nộp **decision matrix, request and approval schemas, state machine, RACI, YAML/JSON/SQL/Java pseudocode, synthetic test matrix/Gherkin, copy deletion manifest, risk register, governance dashboard and incident/break-glass runbook**. Một bài đạt phải phân biệt **mục đích hợp lệ, thẩm quyền, scope, technical enforcement, actual usage, residual copies và evidence quality**; không chấm PASS chỉ vì ticket được phê duyệt.

## 37. Anti-pattern phổ biến về Policy exception

| Anti-pattern | Vì sao rủi ro | Hướng đúng |
| --- | --- | --- |
| **Ticket APPROVED là có mọi quyền.** | Quyết định không thay technical PEP. | Scoped grant activation và technical verification. |
| **Approval chỉ bằng emoji/chat.** | Không có authority/scope/audit version. | Trusted signed/versioned decision. |
| **Requester tự approve.** | Xung đột lợi ích/SoD. | Independent authority and delegation checks. |
| **Reviewer có role nhưng không có thẩm quyền risk tier.** | Approval ngoài mandate. | Role/risk/action/data-tier matrix. |
| **Mọi exception là một boolean bypass.** | Tắt nhiều controls không liên quan. | Exact waived clause và mandatory non-waived controls. |
| **Nới tenant isolation để sửa support ticket.** | Cross-tenant unauthorized access. | Fix object/tenant authorization, no bypass. |
| **Risk score thấp cho phép mọi purpose.** | Không tạo processing authority. | Hard legal/contract/purpose gates trước risk. |
| **Cần gấp nên bỏ qua hợp đồng vendor.** | Unreviewed recipient/data-use. | Contract/privacy/security review hoặc synthetic alternative. |
| **Một approval vendor bao trùm mọi subprocessor tương lai.** | Recipient chain thay đổi. | Activity/versioned onward review. |
| **Request “all records” cho một use case.** | Excess data/aggregate impact. | Exact tenant/record/field/volume. |
| **Khách hàng thuộc tenant A nhưng grant dùng cho mọi tenants.** | Unauthorized cross-scope access. | Verified tenant binding and deny negative tests. |
| **VIEW grant = EXPORT permission.** | Offline copy risk không được duyệt. | Action-specific scopes. |
| **Bật quyền bằng wildcard domain.** | Exfil qua nhiều endpoints. | Verified destination account/path. |
| **Xin phép hạ nhãn để tránh DLP.** | Sai classification lan sang nhiều controls. | Correct label via review, narrow egress decision. |
| **Gán Public cho source không inspect được.** | Blind spot thành quyền chia sẻ. | UNKNOWN/REVIEW_REQUIRED. |
| **Giữ full record vì chỉ cần một field.** | Raw data lộ qua memory/log/queue. | Narrow source query/field projection. |
| **Mask bằng CSS sau khi đã gửi raw JSON.** | Browser có plaintext dù UI che. | Server-side field masking. |
| **Phê duyệt một lần dùng nhưng không atomic.** | Concurrency/retry tạo nhiều uses. | Atomic claim/idempotent outcomes. |
| **Grant không bind actor/session.** | Token reuse/replay. | Strong identity/session/grant binding. |
| **Không xác minh current case assignment.** | Quyền vẫn còn sau khi case chuyển. | Revalidation at use time. |
| **Gửi queue khi active nên mọi lúc đều được gửi.** | Stale action sau expiry/deletion. | Execution-time current policy check. |
| **Job cleanup chậm nên expired grant vẫn hoạt động.** | Time window trở thành vô hạn. | Trusted clock check at PEP. |
| **Thu hồi token nhưng không invalidate cache.** | Old allow còn hiệu lực. | Revocation version/watermark và bounded cache TTL. |
| **Old backup restore quyền ACTIVE.** | Policy bị hồi sinh. | Independent current revocation ledger. |
| **Gia hạn bằng đổi expires_at không log.** | Không có reapproval/cause review. | New decision version, new risk review. |
| **Một exception lặp nhiều tháng không sửa root cause.** | Debt trở thành thường trực. | Trend/renewal triggers and permanent fix. |
| **DLP FP thì tắt tất cả rules.** | Active secret thực lọt qua. | Exact-rule object/recipient/time exception. |
| **MONITOR_ONLY báo như đã chặn.** | Misleading preventive coverage. | Enforcement mode và actual outcome. |
| **Chặn ở UI rồi thôi, API vẫn unrestricted.** | Alternate path bypass. | PEP across all access/egress paths. |
| **Không kiểm nguyên nhân từ nguồn.** | Exceptions thay vì sửa full DTO. | Purpose-to-field contract fix. |
| **Approval cho field mới tự mở mọi field về sau.** | Schema drift bất ngờ. | Unknown field deny; versioned allowlist. |
| **Một valid hold được dùng cho analytics.** | Preservation không cho unrelated processing. | Hold purpose/access restriction. |
| **Giữ toàn database vì một record đang hold.** | Excessive retention. | Target/record-scoped hold manifest. |
| **Release hold nhưng không xóa eligible copies.** | Over-retention kéo dài. | Recompute retention/deletion. |
| **Revoke exception = đã xóa file gửi đối tác.** | Offline copy còn tồn tại. | Recipient copy lifecycle/evidence. |
| **Vendor API accepted = physically erased everywhere.** | Backup/search/log có thể còn. | Per-target semantic outcomes. |
| **Data test có nhãn Synthetic là chắc chắn an toàn.** | Có thể chứa real identifiers. | Provenance and content review. |
| **Copy production DB vào staging một lần rồi quên.** | CI/log/backup/test vendor copies tồn tại. | Synthetic-first; if authorized, copied-data manifest. |
| **Bật AI summarizer qua exception không review model-use settings.** | Prompt/log/secondary-use risk. | Feature/plan/contract/recipient review. |
| **Grant không có exit owner.** | Không ai xử lý permanent fix/cleanup. | Named remediation and closeout responsibilities. |
| **Người triển khai mở scope rộng hơn approval.** | Decision và enforcement mismatch. | Immutable approved scope binding/test. |
| **Legal reviewer approved nên technical security đủ.** | Contexts khác nhau. | Required gates, independent responsibilities. |
| **Security approved nên purpose hợp lệ.** | Bỏ qua processing authority. | Purpose/data owner/privacy/legal review. |
| **Break-glass không cần thời hạn.** | Emergency thành permanent admin. | Short TTL, monitoring và post-review. |
| **Break-glass có thể thay mọi legal/contract duty.** | Vượt authority. | Emergency remains bounded by mandatory conditions. |
| **Incident đã xảy ra nên xin exception hồi tố.** | Xóa accountability không hợp lệ. | Incident/violation review riêng. |
| **Không log vì record nhạy cảm.** | Không điều tra được abuse. | Safe metadata audit, protected evidence. |
| **Log raw phone/token để có evidence.** | Audit thành kho dữ liệu nhạy cảm. | Safe refs/codes, separate forensic access. |
| **Không audit người đọc exception registry.** | Governance metadata có thể bị lộ. | Audit-of-audit, role/case controls. |
| **Có event log nên mọi hành động đều được quan sát.** | Collector gap/unmanaged paths. | Telemetry health/coverage assertions. |
| **Không có expired-use alerts nên expiry an toàn.** | Missing telemetry khác zero misuse. | Independent PEP negative tests/reconciliation. |
| **Request ticket chứa full customer PDF.** | Ticket tạo bản sao mới. | Minimal safe metadata + protected evidence. |
| **Dashboard công khai tên nhân viên xin reveal.** | Tiết lộ hành vi và dữ liệu nhạy cảm. | Aggregation/small-cell access. |
| **Mọi exception số lượng nhỏ đều low risk.** | Một active secret cũng high-impact. | Sensitivity/privilege/recipient-first assessment. |
| **100 single-use grants không gây aggregate exposure.** | Chia nhỏ để tránh volume cap. | Aggregate actor/tenant/purpose monitoring. |
| **Bỏ qua external file backups khi closeout.** | Dữ liệu có thể phục hồi. | Backup expiry/restore guard. |
| **Closed ticket = technical permission đã revoke.** | Orphan grants còn tồn tại. | IAM/PEP reconciliation. |
| **Approved policy text = enforced automatically.** | YAML không chặn API/SaaS. | Test exact implementation/evidence. |
| **Một điều kiện unavailable thì fail-open.** | Approval/monitoring outage gây bypass. | Approved fallback/deny/break-glass riêng. |
| **Risk acceptance không có expiry.** | Không xem lại khi system/contract thay đổi. | Review due, trigger-based reassessment. |
| **Gọi UNKNOWN là VERIFIED để chốt SLA.** | Sai bằng chứng. | Explicit limitations and accountable next action. |

## 38. Checklist triển khai và vận hành Policy exception

### A. Authority, mục đích và scope

1. **Đã ghi chính xác policy/control clause cần ngoại lệ và version chưa?**
2. **Đã xác minh actor/requester và owner có quyền yêu cầu chưa?**
3. **Có purpose và căn cứ xử lý phù hợp với đối tượng/recipient không?**
4. **Đã kiểm legal/contract/consent/subject-rights conditions, không vượt thẩm quyền chưa?**
5. **Đã thử synthetic, masked, aggregate hoặc normal flow trước ngoại lệ chưa?**
6. **Có data asset, tenant, record/field/category/classification scope chưa?**
7. **Có allowed action cụ thể và excluded actions rõ ràng không?**
8. **Có recipient/account/region/environment/device restrictions phù hợp không?**
9. **Có volume, time, max uses, case/job scope không?**
10. **Không có wildcard/all-tenants/bypass-all controls mặc định chứ?**

### B. Risk, review và phê duyệt

11. **Có necessity/risk assessment evidence, threats, residual-risk rationale không?**
12. **Có compensating controls và owner kiểm hiệu quả không?**
13. **Có data owner, security, privacy/legal review khi risk/authority yêu cầu không?**
14. **Có approval authority phù hợp data tier, action và delegation không?**
15. **Có SoD: requester khác approver, không xung đột lợi ích không?**
16. **Có review stage trạng thái NEEDS_INFO/DENIED/ESCALATED khi chưa đủ không?**
17. **Có immutable approved scope/version và evidence quyết định không?**
18. **Có exit/remediation owner, deadline/root-cause fix plan không?**
19. **Có kế hoạch reapproval khi gia hạn hoặc đổi scope không?**
20. **Không dùng approval nội bộ để hợp thức hóa vi phạm quá khứ chứ?**

### C. Technical enforcement và lifecycle

21. **PDP/PEP có kiểm non-waived controls trước source read không?**
22. **Có lấy actor/tenant/purpose từ trusted context thay client-supplied refs không?**
23. **Có action/field/record/recipient/environment checks tại use time không?**
24. **Có versioned grant, not_before, expires_at và trusted clock không?**
25. **Có single-use atomic claim hoặc bounded idempotency không?**
26. **Có step-up/session/device binding theo risk không?**
27. **Có revalidation khi record assignment, label, legal hold, deletion hoặc recipient thay đổi không?**
28. **Có kiểm queue jobs tại execution time, không dùng stale approval không?**
29. **Có revocation ledger/cache invalidation và fail-closed khi critical policy unavailable không?**
30. **APPROVED chưa bị coi ACTIVE khi technical grant chưa verify chứ?**
31. **Có test negative paths: wrong tenant, wrong field, wrong action, expired, revoked và replay không?**
32. **Nếu block, có kiểm tra không có unnecessary read/egress/queue/log/copy side effects không?**

### D. Dữ liệu nhạy cảm, đối tác và retention

33. **Ngoại lệ classification có tránh việc hạ nhãn chỉ vì muốn bypass DLP không?**
34. **Có default UNKNOWN/UNREVIEWABLE handling và data minimization không?**
35. **Có source-side field projection, masking/reveal đúng quyền và no raw logging không?**
36. **Có giữ DLP controls khác khi waive một rule cụ thể không?**
37. **Có kiểm tra source-to-recipient purpose và field-level sharing contracts không?**
38. **Có review SaaS/AI/vendor account, features, subprocessors và external data-use không?**
39. **Có phân loại/giữ nhãn phù hợp trên outputs, logs, indexes và copies không?**
40. **Có strict controls/synthetic-first cho production data trong test/nonprod không?**
41. **Nếu retention/hold exception, có target scope, decision authority, release review và limited use không?**
42. **Khi hết hold, có recompute deletion eligibility và copy cleanup không?**
43. **Đã phân biệt token revoke với xóa external/offline copies chưa?**
44. **Có versioned copy target manifest và per-target status/evidence không?**
45. **Có bảo vệ backup/restore khỏi khôi phục old grants và dữ liệu đã hết quyền không?**

### E. Monitoring, metrics, audit và closure

46. **Mọi lifecycle event REQUESTED→CLOSED có safe audit và evidence refs không?**
47. **Có audit-of-audit cho người đọc/sửa exception registry và approvals không?**
48. **Có monitoring sensor/PEP health, denial attempts, bypass uses và unusual cumulative volume không?**
49. **Có phát hiện orphan technical grants, stale approvals và overdue renewals không?**
50. **Có exception usage/expiry/revocation KPIs với mẫu số và source coverage rõ không?**
51. **Có separate metrics theo risk/data tier/control type, không gộp sai contexts không?**
52. **Có chuẩn evidence OBSERVED/TESTED/DECLARED/PARTIAL/UNKNOWN không?**
53. **Có alert khi grant/decision/PEP configuration drift hoặc nới scope sai không?**
54. **Có safe escalation khi audit/approval/identity dependencies unavailable không?**
55. **Có closeout checklist cho active, queue, cache, logs, vendor, backup và offline copies không?**
56. **Có xác minh permanent fix và normal flow regression trước khi close không?**
57. **Có retention/hold cho chính exception evidence và forensic artifacts không?**
58. **Có giới hạn quyền xem, small-cell suppression và audit access cho governance dashboards không?**
59. **Có audit/technical proof khi break-glass được kích hoạt và retrospective review không?**
60. **Có ghi UNKNOWN/pending evidence owner/due date, không kết luận quá mức không?**

## 39. Tổng kết

**Policy exception** là một công cụ governance để xử lý nhu cầu đặc thù **trong phạm vi có thẩm quyền**, không phải cánh cửa phụ cho phép bỏ qua mọi bảo vệ. Một ngoại lệ tốt luôn có **purpose và necessity đã xác minh, phương án ít dữ liệu hơn đã xem xét, exact policy clause được nới, phạm vi actor/tenant/object/field/action/recipient, approval độc lập, residual risk, compensating controls, thời hạn, monitoring và exit owner**.

Quyết định **APPROVED** cần tách khỏi grant **ACTIVE_VERIFIED**. PDP/PEP vẫn phải thực thi **non-waived authorization, legal/contract/purpose gates, current classification và deletion/hold state** tại thời điểm sử dụng. **TOCTOU, session replay, stale queues, cache, concurrency và restore cũ** phải được xử lý; hết hạn grant không chứng minh dữ liệu đã được thu hồi khỏi mọi recipient hay backup.

Trong **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, cách quản trị ngoại lệ phải nhất quán với **data classification, field-level minimization, masking, DLP, key/IAM, retention, deletion, log protections, synthetic test data, AI processing và subprocessor copies**. Một exception chỉ nới đúng control đã được phép nới; nó **không tự đổi nhãn thực của dữ liệu, không tạo processing authority mới, không cấp quyền chéo tenant và không biến một access grant thành quyền export/reuse**.

Để vận hành lâu dài, cần **exception registry, immutable scope/decision versions, SoD, technical grant reconciliation, safe evidence, metrics theo risk và root-cause fix plan**. Các ngoại lệ lặp lại nên dẫn tới **sửa policy/architecture** hoặc workflow thay thế, không gia hạn tự động. Khi không thể kiểm chứng actual use, downstream copies, backup expiry hoặc vendor deletion, báo **PARTIAL/UNKNOWN với owner và next action**; không tuyên bố rủi ro đã được loại bỏ chỉ vì ticket đóng hoặc quyền đã hết hạn.
