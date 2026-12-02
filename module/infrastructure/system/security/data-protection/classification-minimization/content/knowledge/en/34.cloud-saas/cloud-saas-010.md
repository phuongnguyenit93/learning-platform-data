# Cloud access review

Trong chương **Cloud và SaaS** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **Cloud access review** là hoạt động rà soát định kỳ và theo sự kiện để xác định **ai hoặc workload nào thực sự có thể đọc, sửa, sao chép, xuất, chia sẻ, xóa hay cấp quyền đối với dữ liệu và tài nguyên trên cloud/SaaS**, rồi đối chiếu với vai trò, mục đích sử dụng, phân loại dữ liệu và các phê duyệt còn hiệu lực.

Một hệ thống giao hàng có thể dùng object storage, warehouse, managed database, backup vault và SaaS hỗ trợ khách hàng. Sau khi nhân viên chuyển nhóm, họ không còn trong nhóm Support nhưng vẫn có **grant trực tiếp, inherited permission, OAuth token, external guest access, signed URL, service credential hoặc quyền đọc backup**. Access review chỉ nhìn tên nhóm hoặc last login có thể kết luận sai. Bài này hướng tới **effective access** và bằng chứng khắc phục thực tế, đồng thời thừa nhận những đường truy cập chưa được quan sát.

Phạm vi gắn với mô tả module: thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm đến mục đích và phạm vi chia sẻ**; thực hành masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu test. Các tên roles, policies và thời gian trong bài là minh họa, **không thay** quyền hạn, lịch retention hoặc quy tắc pháp lý áp dụng trong một tổ chức cụ thể.

> **Nguyên tắc:** Review chỉ có ý nghĩa khi biết **resource/data scope, principal, quyền thực tế, mục đích được duyệt, owner, quyết định, remediation, xác minh sau thay đổi và giới hạn kiểm chứng**. Một checkbox Approved hoặc một ảnh chụp giao diện không chứng minh quyền đã được thu hồi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt access review, access request, provisioning, certification, IAM audit, security monitoring và data deletion.
2. Kiểm kê **users, groups, contractors, guests, admins, service accounts, workload identities, API tokens, OAuth apps, partner identities và break-glass accounts**.
3. Phân biệt **assigned, inherited, effective, potential và actual-used privileges**, biết khi nào dữ liệu quan sát không đủ.
4. Rà soát **control-plane, data-plane, resource policies, SaaS shares, delegated scopes, encryption/key access và backup access**.
5. Thiết kế review campaign theo classification, purpose, người chịu trách nhiệm, rủi ro và thời hạn.
6. Phát hiện **overprivileged access, public links, orphan users, standing admins, token tồn lâu, external shares và escalation paths**.
7. Đánh giá quyền ở cấp dataset, tenant, record, field, masking và export thay vì chỉ role name.
8. Tách access revocation khỏi xử lý những bản đã tải hoặc recipient-controlled copies.
9. Thiết kế attestation, exceptions, revoke/reduce, post-change verification, audit và drift monitoring.
10. Thực hành với **Mermaid, JSON, YAML, SQL, Java/Spring Boot và pseudocode**.
11. Kiểm thử effective access, separation of duties, JIT elevation, service principals và offboarding.
12. Theo dõi coverage, owner review, SLA, exposure và actual outcomes mà không làm rò metadata nhạy cảm.

## 2. Access review là gì, không phải là gì?

Cloud access review là quy trình đối chiếu **access đang tồn tại** với **access được phép và còn cần cho mục đích hiện tại**. Bốn câu hỏi trọng tâm:

- **Ai** có thể thực hiện action nào trên resource/dataset và theo context nào?
- **Vì sao** quyền đó được cấp, có còn cần để làm việc không?
- **Nó có phù hợp** với nhãn dữ liệu, tenant, thời hạn, hợp đồng và separation of duties không?
- **Đã khắc phục và kiểm chứng** các quyền thừa hoặc không phù hợp thế nào?

### 2.1. Khác access request

Access request xin quyền mới; review kiểm tra quyền đang tồn tại, kể cả quyền được cấp qua nhóm cha, chính sách tài nguyên, third-party apps hoặc tokens.

### 2.2. Khác điều tra last-used

Last-used logs giúp ưu tiên review nhưng không chứng minh quyền còn cần, an toàn hoặc đã hết. Logs có thể thiếu coverage. Một quyền khôi phục backup quan trọng có thể rất hiếm được dùng.

### 2.3. Khác khóa SSO account

Disable IdP login không bảo đảm mọi SaaS-local account, active session, API key hoặc OAuth refresh token đều hết hiệu lực ngay. Cần kiểm tra đường vào còn sống theo semantics nhà cung cấp.

### 2.4. Khác xóa dữ liệu

Revoke permission ngăn truy cập mới trong phạm vi kiểm soát; không xóa file đã tải hoặc bản đã gửi đối tác. Copy inventory, deletion và recipient workflow là quy trình bổ sung.

## 3. Vì sao review gắn với vòng đời dữ liệu?

Access đúng không chỉ là “có quyền Reader”. Một support agent có thể cần xem phone dạng masked theo case, nhưng không cần export raw contacts; BI analyst có thể xem aggregate, không đọc support notes.

| Sự kiện | Rủi ro | Câu hỏi rà soát |
|---|---|---|
| Tạo cloud account/project | Default role rộng | Có standing admin và public resources? |
| Onboarding | Cấp quá quyền | Role gắn nhiệm vụ và dữ liệu cụ thể? |
| Chuyển nhóm | Quyền cũ còn | Old role/direct shares đã gỡ? |
| Offboarding | Token/session còn | Đã xử lý IdP, SaaS, keys, grants? |
| Dataset mới | Chưa rõ label/purpose | Ai được xem raw/field/export? |
| Nâng label Restricted | ACL cũ quá rộng | Có cần thu hẹp ngay? |
| New SaaS/OAuth integration | Bên nhận mới | App có scopes nào và purpose gì? |
| Partner contract kết thúc | Guest/cross-account trust còn | Có revoke và xử lý copies? |
| Backup/replica mới | Data duplication | Ai có restore/decrypt access? |
| Incident hoặc anomaly | Exposure đang diễn ra | Có containment trước review sâu? |
| Retention/hold thay đổi | Delete/restore powers nguy hiểm | Có SoD và approval? |
| Review định kỳ | Standing grants lâu ngày | Ai chứng nhận và bằng chứng nào? |

### 3.1. Access review là liên tục

Một chiến dịch hàng quý không thay event-driven triggers như leaver, new public link, new credential hoặc critical classification upgrade.

### 3.2. Owner theo nghiệp vụ

Platform admin biết IAM và provider behavior, nhưng **data owner** mới xác nhận nhu cầu đọc raw phone hoặc export một tập hồ sơ. Review kết hợp cả hai.

## 4. Phạm vi Cloud và SaaS phải bao phủ

| Bề mặt | Các quyền cần kiểm tra |
|---|---|
| Cloud organization/account/project | Org/admin role, delegated policies, federation |
| IAM/IdP | Users, groups, nested groups, role trust, SSO/SCIM |
| Compute/serverless | Workload identity, deploy/impersonation và secrets |
| Object storage | Bucket/object ACL, public access, signed URLs, versions |
| Managed DB | DB users/roles, SQL grants, RLS, field views |
| Warehouse/BI | Dataset/table/report grants, extracts/exports |
| KMS/secrets | Decrypt/read key/secret grants, key policies |
| Backup vault/snapshots | Restore/download/export/retention changes |
| Logs/observability | Raw trace/log query, downloads, alert exports |
| SaaS CRM/support | Object/record access, agent role, reports |
| SaaS collaboration | Document/folder shares, guests, public links |
| OAuth/integrations | Delegated scopes, app permissions, consent |
| CI/CD | Runner/deployment service principals và credentials |
| Third-party/vendor | Cross-account trust, guest accounts, API keys |
| AI/RAG | Uploaded corpora, embeddings, prompt logs, model projects |
| Device/endpoint | Sync folders, downloads, endpoint managed copies |

### 4.1. Một resource có nhiều con đường truy cập

Một file có inherited group read, direct guest share và anonymous link. Gỡ một entitlement không chắc xóa mọi đường hiệu lực.

### 4.2. Cloud IAM không có toàn bộ sự thật

Ứng dụng có thể tự kiểm tra role/record ở data plane; một operator có resource-level IAM nhưng không query được dữ liệu do RLS. Ngược lại một exported CSV ở cloud drive có thể cho quyền ngoài DB ACL.

### 4.3. Bản sao ngoài kiểm soát

Local files trên thiết bị unmanaged và recipient forward có thể không quan sát. Kết quả đúng là Unknown/Outside Control, không tuyên bố mọi bản đã bị thu hồi.

## 5. Control plane, data plane và escalation paths

### 5.1. Control plane

Thay IAM policy, role assignment, key policy, storage ACL, tạo API key, deploy workload, chỉnh retention, restore snapshot hoặc bật public sharing.

### 5.2. Data plane

Đọc/query records, tìm kiếm, xuất dữ liệu, download attachments, decrypt, sửa/xóa records.

### 5.3. Privilege gián tiếp

Một actor không có READ trực tiếp nhưng có quyền **update permissions, impersonate service account, deploy code under powerful role, issue token hoặc restore/export backup** có thể đạt effective access. Review chỉ xét READ bỏ lọt escalation.

### 5.4. Read-only có thể gây phơi nhiễm

Một role tên ReadOnly có thể xem raw audit logs, query metadata nhạy cảm hoặc tải dashboards. Cần nhìn **actual actions/resources/data labels**, không tin tên role.

### 5.5. KMS là lớp bổ sung, không thay IAM

Quyền read object và quyền decrypt có thể là hai điều kiện khác nhau. Review key grants/key policy theo ngữ cảnh; encrypted storage không đồng nghĩa người giữ decrypt grant là được phép đọc toàn bộ dữ liệu.

## 6. Assigned, inherited, effective, potential và actual use

| Khái niệm | Giải thích | Ví dụ |
|---|---|---|
| Assigned | Quyền được cấp trực tiếp | Alice được gán role Editor |
| Inherited | Qua group/folder/org | Group Support kế thừa project access |
| Effective | Quyền sau evaluator/conditions | Có thể đọc dataset X hiện tại |
| Potential | Có thể giành quyền qua trust/grant/deploy | Có thể assume role privileged |
| Actual use | Hành động ghi trong logs được quan sát | Đã export report |
| Approved need | Scope được owner phê duyệt | Xem masked contact của case |
| Residual access | Những đường và bản còn sau revoke | API token, downloaded copy |

### 6.1. Evaluator khác nhau theo provider

Identity policies, resource policies, explicit denies, org constraints, session permissions, boundaries, trust, conditional rules và SaaS app-local grants có thể tương tác phức tạp. **Không tính effective access bằng cách chỉ cộng các role grants** cho mọi nền tảng. Dùng engine/API simulation đúng sản phẩm và kiểm tra thực.

### 6.2. Context thay đổi

MFA, IP/device, thời gian, session, principal attributes và delegated context có thể làm kết quả đổi. Một quyền chỉ được phép trong một điều kiện vẫn cần review về rủi ro và khả năng điều kiện bị nới.

### 6.3. Last-used không chứng minh không cần quyền

Một service role chưa dùng 90 ngày có thể là DR break-glass; một grant vừa dùng có thể trái purpose. Dùng usage signal cùng owner approval và incident/recovery plan.

### 6.4. Evidence phải có phạm vi quan sát

Nếu CloudTrail/audit logs hoặc SaaS event API không ghi data-plane reads, thiếu sự kiện không chứng minh quyền chưa từng được sử dụng.

## 7. RBAC, ABAC, ReBAC và separation of duties

### 7.1. RBAC

Roles gắn với duties và permissions. Ưu điểm là dễ quản trị theo nhóm; rủi ro role explosion, wildcard grants, roles bị gán nhiều nơi và privilege creep.

### 7.2. ABAC

Quyết định từ attributes như tenant, classification, purpose, project, environment, device, region, case assignment. Cần nguồn attribute đáng tin, điều kiện rõ và fallback khi nhãn Unknown.

### 7.3. ReBAC

Phân quyền theo quan hệ: agent được assign support case, thành viên dự án, partner hiện có hợp đồng. Quan hệ cần owner, thời hạn, và xử lý khi chuyển role/offboarding.

### 7.4. Authentication không tự là authorization

SSO/MFA xác minh actor/phiên; không trao quyền đọc mọi file. Quyền field/record/tenant vẫn phải được enforcement ở data plane.

### 7.5. Separation of duties

Người request quyền khác người approve; operator thay grant khác người kiểm chứng đối với sensitive resources. Người có quyền đổi legal hold không tự được quyền xóa evidence trong case.

## 8. Khác biệt nền tảng cloud và SaaS

Phải sử dụng documentation và API theo **phiên bản và provider thực** khi triển khai; bảng sau chỉ nêu các lớp cần đánh giá, không thay evaluator.

### 8.1. AWS-style

Xem IAM identity-based grants, resource policy, role trust/assume-role, organization guardrails, permission boundary, session policy, explicit deny, S3 object/bucket versions và KMS key permissions. Một allow policy không tự chứng minh một principal có thể truy cập đúng object trong đúng context.

### 8.2. Azure/Entra-style

Xem management-plane role assignments, data-plane permissions, Entra groups/service principals, privileged elevation, conditional access, app consent, storage/SQL data roles và inherited scopes.

### 8.3. Google Cloud-style

Xem org/folder/project policies, allow/deny/conditions, service accounts/service agents, workload federation/impersonation, per-resource permissions, storage/warehouse IAM và organization constraints.

### 8.4. SaaS app-local

SSO chỉ kiểm soát một đường đăng nhập. SaaS có thể có local admin, OAuth grants, document owner shares, guests, public links và record-based permissions. Phải rà chính các lớp ứng dụng.

### 8.5. Kết quả phải có limitations

Nếu reviewer chưa lấy được previous file versions, effective nested groups hoặc app-local permissions, ghi UNKNOWN_COVERAGE và escalation. Không coi inventory API thiếu quyền là evidence sạch.

## 9. Identity inventory: người và workload

| Principal | Câu hỏi cần review |
|---|---|
| Employee | Có còn đúng vai trò, phòng ban, project, case? |
| Contractor | Sponsor, contract expiry, guest account status? |
| Privileged admin | Standing role có cần, có JIT thay được? |
| Break-glass | Được kiểm soát, audit và thử khôi phục đúng? |
| Shared account | Có attribution hay loại bỏ được? |
| Service account | Workload owner, purpose và auth method? |
| Managed/workload identity | Trust binding, runtime, allowed resource scope? |
| OAuth application | Admin/user consent, scopes, refresh tokens? |
| API credential | Issuer, audience, expiry/rotation và revoke path? |
| CI/CD runner | Có thể deploy/assume role, đọc secrets không? |
| External guest | Sponsor, last approved purpose, link/share paths? |
| Third-party federated principal | Trust/contract scope và expiry? |
| SaaS bot user | Quyền export và hệ thống tự động nào cần? |
| Dormant/orphan | Owner xác nhận chưa, active sessions còn không? |

### 9.1. Joiner–mover–leaver

Mover phải gỡ quyền của công việc cũ, không chỉ cấp quyền mới. Leaver cần rà direct grants, SaaS-local accounts, long-lived tokens, OAuth grants và các service credentials người đó quản lý.

### 9.2. Service account không có quản lý nhân sự

Owner/purpose, expiration review, credential rotation và last-use evidence cần được quy định. Đừng xóa role quan trọng cho backup/DR chỉ vì không dùng thường xuyên, cũng không giữ nguyên vì “hệ thống”.

### 9.3. Break-glass có chính sách riêng

Bảo vệ nghiêm ngặt, alerts và test định kỳ; không tự vô hiệu hóa toàn bộ đường recovery nếu có sự cố. Review independent approval và actual use.

## 10. Data inventory, classification và nghĩa vụ truy cập

Mỗi tài nguyên cần được gắn với **dữ liệu thực tế** chứ không chỉ owner của cloud account.

### 10.1. Record cần có

- ResourceRef và location (org/account/tenant/project).
- Dataset/assetRef, owner, steward.
- Classification, version, C/I/A/compartment.
- Field/record scope và data labels.
- Approved purpose và acceptable recipients.
- IAM/data-plane access policy refs.
- Retention/hold/deletion obligations.
- Backup, replica, exported copy và vendor location refs.
- Risk tier, next review trigger/cadence.

### 10.2. Bucket đa loại dữ liệu

Một bucket được tag Internal vẫn có thể chứa object Restricted. Nếu ACL áp ở bucket, phải xét mức bảo vệ thực của objects cùng prefix; không tự lấy tag dễ nhất làm kết quả.

### 10.3. Unknown label

Không tự hạ nhãn vì DLP scan không phát hiện phone. Giao data owner review, hạn quyền bảo thủ theo chính sách và sửa data map.

### 10.4. C/I/A

Confidentiality tập trung ai xem dữ liệu; Integrity xem ai sửa/xóa/đổi policies; Availability xem ai có thể disable service, delete backup, revoke key. Review dữ liệu nhạy cảm cần cân bằng cả ba.

## 11. Actions cần phân loại thay vì một role “Admin”

| Action | Ý nghĩa đối với bảo vệ dữ liệu |
|---|---|
| LIST/METADATA | Có thể lộ schema, tên tài nguyên, dataset existence |
| READ/QUERY | Xem nội dung raw/masked/aggregate |
| SEARCH | Tìm records/khả năng suy luận |
| EXPORT/DOWNLOAD | Tạo bản sao mới |
| SHARE/INVITE | Mở recipient mới |
| CREATE_TOKEN/KEY | Sinh credential có vòng đời riêng |
| IMPERSONATE/ASSUME_ROLE | Đạt privilege qua trust |
| ALTER_POLICY | Thay authorization boundary |
| DECRYPT | Truy cập plaintext khi có quyền đối tượng |
| RESTORE/SNAPSHOT | Dùng dữ liệu lịch sử hoặc tạo copy |
| WRITE | Sửa dữ liệu/integrity |
| DELETE/PURGE | Hủy dữ liệu/backup/hold |
| CHANGE_RETENTION | Thay nghĩa vụ giữ |
| OWNER/ADMIN | Bao gồm quyền gián tiếp cần review |

### 11.1. Masked-view read không là raw export

Một support agent được phép xem masked phone theo case không tự có quyền query full table hoặc export raw CSV. Thiết kế separate actions, field projection và decision logging.

### 11.2. Backup restore là quyền dữ liệu

Quyền restore snapshot có thể đưa dữ liệu lịch sử vào test environment hoặc file tải xuống. Xem trust, nơi phục hồi, quyền đọc và policy current deletion/tombstones.

## 12. Graph principal → entitlement → resource → data

~~~mermaid
flowchart TD
    A["People, groups, guests, workloads"] --> B["Direct grants, roles, nested groups, OAuth"]
    B --> C["Policy/context evaluator"]
    C --> D["Cloud/SaaS resources"]
    D --> E["Datasets, fields, versions, copies"]
    F["HR/contract + purpose approvals"] --> G["Expected access"]
    H["Classification, retention, holds"] --> G
    E --> G
    C --> I["Effective-access diff"]
    G --> I
    I --> J{"Review decision"}
    J -->|Keep justified| K["Attestation + validity/expiry"]
    J -->|Revoke/reduce| L["Authorized remediation"]
    J -->|Unknown| M["Escalate, containment, coverage gap"]
    L --> N["Post-change rescan and negative test"]
    K --> O["Evidence and next review"]
    N --> O
    M --> O
~~~

### 12.1. Nhiều đường đến cùng resource

Principal có thể được cấp quyền qua group A và share trực tiếp. Review cần duyệt mọi path quan trọng; thu hồi một group có thể chưa chặn user.

### 12.2. Context và confidence

Graph role membership cần version/timestamp. Không có đủ resource policy hoặc nested groups thì effective evaluation là partial; báo giới hạn.

### 12.3. Graph không là proof xóa data

Sau revoke, dữ liệu có thể vẫn tồn tại trong Downloads, BI extract, email và partner stores; graph phục vụ xác định recipient/copy, deletion workflow mới xử lý disposition.

## 13. Quy trình Cloud access review end-to-end

Một chiến dịch review có thể theo lịch hoặc được kích hoạt khi có rủi ro. Đầu vào gồm **phạm vi tài nguyên, identity snapshot, approved access baseline, data classification và review owner**.

~~~mermaid
flowchart TD
    A["Define scope, risk, review window"] --> B["Inventory identities/resources and copies"]
    B --> C["Collect grants, shares, sessions and OAuth"]
    C --> D["Resolve effective/potential access"]
    D --> E["Attach owner, purpose and data labels"]
    E --> F["Create review items with evidence"]
    F --> G{"Reviewer decision"}
    G -->|Approve with scope| H["Attestation and next review"]
    G -->|Reduce/revoke| I["Authorized change request"]
    G -->|Unknown/hold| J["Owner escalation and containment"]
    I --> K["Apply via provider/SaaS API"]
    K --> L["Re-enumerate paths and verify denial"]
    H --> M["Close with factual findings"]
    L --> M
    J --> M
    M --> N["Continuous monitoring and triggers"]
~~~

### 13.1. Campaign scope

Xác định organization/tenant/accounts, resources/data tiers, time window, principal classes và hành động. Một review “all users” nhưng không có machine identities/OAuth apps không nên được gọi là toàn bộ access.

### 13.2. Snapshot consistency

Một user có thể chuyển nhóm trong khi review đang diễn ra. Lưu snapshotAt, entitlements version, observedAt, provider API coverage; trước khi revoke phải đối chiếu trạng thái mới để tránh xóa quyền hợp lệ vừa được cấp.

### 13.3. Review không dừng ở phê duyệt

Từ quyết định REVOKE đến actual provider change có thể có queue, API failure hoặc owner delay. Chỉ báo verified resolved sau recheck effective paths; không coi ticket Closed là đã gỡ quyền.

### 13.4. Unknown là trạng thái có chủ sở hữu

Nếu quyền/owner không xác định, không tự approve vì thiếu thông tin. Giao owner, deadline, containment khi cần và báo limit cho campaign.

## 14. RACI và người có thẩm quyền

| Vai trò | Trách nhiệm | Không tự cấp |
|---|---|---|
| Data owner | Purpose và nhu cầu raw/field/export | Bypass hold/tenant policy |
| Resource/cloud owner | Tài nguyên, uptime, tech scope | Quyền business cho mọi dữ liệu |
| Line manager | Vai trò nhân sự thực tế | Data declassification |
| IAM operator | Enumerate, implement revoke/grant | Tự approve quyền của mình |
| SaaS app owner | Local roles, shares, OAuth integrations | Quyền vượt approved data profile |
| Workload owner | Service identities, auth flows | Raw dataset để debug tùy ý |
| Security/privacy | High-risk review, data labels, threat model | Thay mọi business decision |
| Legal/compliance khi áp dụng | Retention/hold/contract scope | Bypass IAM controls |
| Internal audit | Đánh giá control và evidence | Thực thi grant rồi tự chứng nhận |
| Partner sponsor | Guest/contract scope | Mở quyền cho mọi partner user |

### 14.1. Tách chứng nhận và thực thi

Một người không nên vừa request standing admin, tự approve, tự cấp và tự verify. Với rủi ro cao, dùng người phê duyệt độc lập và provider output.

### 14.2. Attestation không chỉ là nút Keep

Decision giữ quyền phải ghi resource/action/field scope, purpose, owner, justification, effectiveUntil, approver, điều kiện và evidenceRef. Nếu thiếu thời hạn, có ít nhất trigger/cadence review được phê duyệt.

### 14.3. Khi reviewer bất đồng

Manager có thể nói “cần truy cập” nhưng data owner nói “không được xem raw”. Xử lý theo policy authority, dùng masked view/temporary access hoặc escalation; không tự chọn grant rộng nhất.

## 15. Nhóm lồng nhau, inherited access và direct grants

Một access review phải phân giải chuỗi membership và grant.

### 15.1. Ví dụ

- User U thuộc nhóm Support East.
- Support East thuộc nhóm Operations Global.
- Operations Global có Reader trên storage container.
- File F có direct share riêng cho U.
- U cũng có OAuth delegated app được phép đọc file.
- U có break-glass role chỉ dùng khi nâng quyền hợp lệ.

Nếu xóa U khỏi Operations Global nhưng chưa revoke direct share và OAuth grant, U có thể vẫn truy cập F.

### 15.2. Chuỗi quan hệ không luôn là cây

Nested groups và cross-tenant role assignments có thể tạo graph với nhiều đường. Cần chống cycles, giới hạn độ sâu, xem tình trạng guest, group membership delays và quyền inherited theo mỗi resource.

### 15.3. Dynamic groups

Một nhóm được cập nhật tự động theo attributes nhân sự. Review cần điều kiện membership, dữ liệu thuộc tính nguồn, last evaluation và rủi ro change attribute làm privilege mở rộng.

### 15.4. Role permission changes

Một role được phê duyệt hôm qua nhưng administrator thêm permission hôm nay khiến các assignees cùng tăng quyền. Review nên trigger trên role definition changes, không chỉ user membership.

### 15.5. Service identities qua nhóm

Một app service principal có thể được gán role qua tổ chức và có trust path khác user. Không tự xử lý machine access bằng logic user termination.

## 16. File/folder sharing, signed URLs và public access

Cloud storage và SaaS collaboration thường có quyền share ở cấp tài liệu, folder hoặc link.

### 16.1. Các kiểu share

- Direct user email/identity.
- Guest hoặc external tenant.
- Group/inherited folder permissions.
- Anyone-with-link/anonymous access.
- Domain-wide sharing.
- Public object/bucket policy.
- Signed URL hoặc bearer link có hạn.
- Embed/public publish/report subscriptions.
- SaaS app connector được owner cấp quyền.
- Local sync/downloads.

### 16.2. Anonymous và public phải ưu tiên

Một object chứa Confidential raw data có public link cần containment theo incident/policy authority. Không chờ hết chu kỳ quarterly review nếu exposure đang hoạt động.

### 16.3. Signed URL không là RBAC theo người dùng

Ai có link còn hợp lệ có thể dùng trong thời gian/điều kiện được hỗ trợ. Revoke/expire khác với xóa object, và không thu hồi bản đã tải.

### 16.4. Inherited permissions

Một file restricted được đặt trong folder public có thể hưởng share policy; kiểm tra effective readers theo provider. Đổi tên folder hoặc ẩn file trong UI không tự thay ACL.

### 16.5. Versions và cache

Xóa current share không chắc xóa previous versions, preview, indexed metadata hoặc sync copies. Access review phải liên kết copy inventory/disposal khi phát hiện exposure cần xử lý dữ liệu.

## 17. SaaS OAuth grants và third-party integrations

OAuth app có thể có delegated scopes (thay mặt user) hoặc application/service permissions. Consent ban đầu không đảm bảo còn đúng mục đích hiện tại.

### 17.1. Cần ghi

- App/clientRef, publisher/verified identity và app owner.
- Delegated vs application scopes.
- Resource/API audience, tenant scope.
- User/admin consent, grantedAt, expiry khi có.
- Refresh tokens/secret/certificate lifecycle.
- Data read/export/write/delete capabilities.
- Actual API access logs trong phạm vi quan sát.
- Provider/subprocessor/region nếu chuyển dữ liệu.
- Last review, business justification và contract.
- Revoke/rotate/disable path.

### 17.2. Scope rộng gây rủi ro

Một app đọc tất cả documents, mailbox hoặc CRM records có phạm vi lớn hơn một workflow chỉ cần ticket status. Review app permissions ở cấp dữ liệu thực, không phê duyệt “cần sync” mà bỏ qua chi tiết scopes.

### 17.3. Consent rút lại không thu hồi dữ liệu đã copy

Revoke OAuth/token chặn một số future API calls; nếu provider đã nhận raw data thì cần recipient/vendor deletion/retention workflow và bằng chứng scoped.

### 17.4. Thận trọng với scope naming

Tên quyền như Files.Read có thể khác semantics giữa providers; dùng docs/API của nhà cung cấp, không diễn giải chung thành “chỉ xem dữ liệu không nhạy cảm”.

### 17.5. Shadow IT

Một user có thể tự cài plugin/automation và cấp quyền vượt review. Review app marketplace policies, user consent, OAuth grant inventory và anomaly detection.

## 18. SCIM, SSO và joiner–mover–leaver

**SSO** và **SCIM provisioning** giúp quản trị identity lifecycle nhưng không tự bao phủ mọi entitlement trong ứng dụng.

### 18.1. Joiner

Tạo account, gán role theo job function/least privilege, xác minh đúng tenant và expiry cho contractors. Không gán Global Admin chỉ để tránh onboarding friction.

### 18.2. Mover

Khi nhân viên chuyển nhiệm vụ, phải **remove old entitlements** và xử lý direct shares, local roles, assigned cases, privileged sessions. Chỉ thêm nhóm mới tạo privilege accumulation.

### 18.3. Leaver

Disable IdP, kiểm tra deprovisioning SaaS, revoke active tokens/sessions theo semantics, thu hồi app-local grants, rotate shared secrets, transfer ownership của documents/workflows và rà dữ liệu đã export.

### 18.4. SCIM propagation delay

Một deprovision event có thể pending hoặc fail; cần status, retries, provider readback và overdue alerts. Không coi “SCIM request accepted” thành actual revoke.

### 18.5. SaaS-local fallback login

Ứng dụng có thể hỗ trợ local password hoặc non-SSO admin. Review accounts này, MFA/security settings và policy, tránh lỗ hổng khi IdP bị vô hiệu hóa.

## 19. Privileged Identity Management, JIT và emergency access

Mục tiêu là giảm **standing privileges** có thể dẫn đến data exposure.

### 19.1. Just-in-time elevation

Dùng activation có thời hạn, business justification, approval/MFA và logging phù hợp. Quyền hết hạn tự động là tốt nhưng vẫn cần kiểm chứng sessions/tokens/side effects.

### 19.2. Privileged roles cần review kỹ

- IAM policy admin và role-assignment admin.
- KMS key policy/secret administrator.
- Database superuser/warehouse owner.
- Backup/restore/export administrator.
- Organization owner/root-equivalent.
- SaaS global admin, audit logging config admin.
- CI/CD administrator có thể deploy dưới high-privilege role.

### 19.3. Break-glass

Cần independent protection, limited users, monitoring và periodic recovery test. Không xóa mọi emergency path rồi làm mất khả năng phục hồi; dùng policy chuyên biệt.

### 19.4. Privilege escalation qua deploy

Một user không được phép xem DB nhưng có quyền sửa pipeline code và deploy bằng service role đọc DB có thể tạo exfiltration. Review effective/potential access, code approval, workloads trust và egress controls.

### 19.5. Không giữ standing admin vì tiện

Nếu JIT viable, hạn quyền theo resource/time/justification. Khi standing cần cho recovery, ghi owner, compensating controls và next review.

## 20. Service accounts, workload identities và federation

Machine identity có thể có quyền dữ liệu rộng và sống lâu hơn nhân sự.

### 20.1. Mô hình an toàn hơn

- Một workload identity cho một application/service purpose, không dùng shared key nhiều hệ thống.
- Short-lived credentials/federated workload identity khi provider hỗ trợ.
- Bound audience/subject, tenant, environment và resource scope.
- No static credentials trong repo, CI artifacts, logs hoặc local notebook.
- Rotation/revocation và owner rõ ràng.
- Inventory các workloads thực dùng role/SA, không chỉ principal name.
- Separate dev/test/prod, kể cả backup/warehouse identities.

### 20.2. Service account permissions

Một ETL chỉ cần SELECT approved fields theo partition không cần storage admin toàn bucket. Dùng least privilege + field/record scope ở data plane, đồng thời kiểm tra job không SELECT *.

### 20.3. CI/CD role assumption

Một pipeline từ pull request không đáng tin không nên có quyền assume production data role. Review trust policy theo branch/repository/environment, approvals và artifacts. Đừng xem “build runner là máy” thì mặc định an toàn.

### 20.4. Keyless không thay review

Managed/workload identity giảm static keys nhưng vẫn có assignments/trust và token issuance. Review cả who-can-impersonate và effective resource access.

### 20.5. Dormant service identities

Một bot không còn chạy nhưng giữ quyền data export cần owner review; không auto delete nếu còn recovery use case không ghi trong inventory, cũng không phê duyệt vô hạn vì thiếu last-used.

## 21. Secrets, tokens, sessions và revocation semantics

Quyền có thể tồn tại **dưới dạng credential đã được cấp**, không chỉ IAM binding hiện tại.

### 21.1. Những loại cần phân biệt

| Credential | Review focus |
|---|---|
| Static API key | Owner, environment, scope, rotation, storage |
| OAuth refresh token | App scope, consent, revoke behavior |
| Access token/session | Expiry, audience, cache, invalidation semantics |
| Service account key | User-managed keys, allowed use, rotation |
| SSH/private key | Target resources, bastion and auditing |
| Signed URL | Resource/verb/TTL, bearer sharing |
| Database password | Account/role scope, rotation and logging |
| KMS grant | Key use, decrypt semantics and exceptions |

### 21.2. Policy revoke có thể không ngắt phiên đang mở

Tùy provider, JWT đã phát hành hoặc active session có thể còn hiệu lực đến expiration hoặc được kiểm tra lại. Khi sự cố cần đánh giá session revoke và token invalidation phù hợp; không hứa instant revoke nếu chưa test.

### 21.3. Rotation và access review là hai controls

Đổi secret làm giảm khả năng dùng key cũ nhưng không thay role permissions nếu workload mới vẫn overprivileged. Ngược lại gỡ grant nhưng static credential cũ còn ở các ứng dụng khác phải được kiểm tra.

### 21.4. Không thu thập raw token làm bằng chứng

Review record chỉ cần credentialRef, issuer/type, issuedAt/expiry/rotation evidence, scope và operation status. Không gửi key/token nguyên dạng vào ticket.

## 22. Field-level, row-level và purpose-aware access

Cloud role ở mức table/bucket có thể quá thô đối với dữ liệu của module.

### 22.1. Field scope

Một bảng đơn hàng chứa status, route, phone, address và credentialRef. Support có thể xem phone masked; analytics cần status/latency; finance cần reconciliation fields. Tách views/row/column security và export profiles theo mục đích.

### 22.2. Row scope

Một agent xử lý case được assign nên chỉ đọc đơn của case đó, không toàn tenant. IAM có thể cho phép gọi API, nhưng application/domain authorization phải kiểm tra case assignment và ownership.

### 22.3. Purpose checks

Một entitlement hợp lệ cho hỗ trợ giao hàng không tự cho phép dùng dữ liệu để quảng cáo/AI training. Purpose, recipient và business process được kiểm tra tại action time, không chỉ review campaign.

### 22.4. Masking không thay access review

Một UI mask phone nhưng API export trả raw hoặc BI underlying table grant còn rộng thì reviewer cần xem data-plane bypass. Test mọi đường read/export, không chỉ screenshot.

### 22.5. Approved dataset vs copies

BI extract, warehouse materialization hoặc cached data mart có thể chứa raw fields dù source đã đổi ACL. Review quyền trên từng copy và follow lineage, không chỉ primary DB.

## 23. Backups, snapshots, log data và test clones

Một người không có quyền production DB vẫn có thể đọc nội dung qua backup, logs, export hoặc nonprod.

### 23.1. Backup/restore powers

Đánh giá read vault, restore snapshot, export archive, copy snapshot cross-account/region, decrypt keys và khả năng thay retention/hold. Restore vào test có thể tạo bản raw với ACL khác.

### 23.2. Log/telemetry access

HTTP request bodies, SQL bind values, exception traces và support notes có thể lọt vào logs. Một viewer dashboard observability không tự nên có quyền xem raw data; sửa source minimization và review log backend permissions.

### 23.3. Test environments

Dev/test replica hoặc production dump phải có approval/sanitization, TTL, owner, group scope và deletion. Đừng mặc định nonprod ít nhạy cảm nếu dữ liệu có thật.

### 23.4. Backup retention không phải access permission

Một backup có thể phải được giữ cho recovery theo schedule dù user dữ liệu đã bị xóa khỏi serving systems. Review ngăn unauthorized restore/rehydration và yêu cầu current deletion tombstones khi phục hồi; không xóa tùy tiện backup đang hold.

### 23.5. Incident evidence

Nếu cần giữ raw evidence trong case được phê duyệt, quyền truy cập và thời hạn phải scoped. Audit archive không là kho raw data miễn trừ controls.

## 24. External vendor, cross-account access và offboarding

External access khó hơn vì identity và bản dữ liệu có thể ngoài quyền quản trị trực tiếp.

### 24.1. Trước cấp quyền

- Recipient pháp nhân/tenant/workload và người sponsor.
- Hợp đồng hoặc approved processing purpose.
- Exact data/field scope, environment, region.
- Authentication/federation/trust conditions.
- Có được export/download/reshare không?
- Expiry, review cadence, last approved use.
- Logging/evidence và cách revoke.
- Retention/hold/deletion obligations của recipient.
- Thỏa thuận xử lý subrecipient/subprocessor khi áp dụng.

### 24.2. Cross-account trust

Một external principal có thể assume role được cho phép nếu trust rộng, resource conditions yếu hoặc principal scope sai. Review **trust side và permission side**, không chỉ danh sách người dùng trong account của mình.

### 24.3. Offboarding partner

Không chỉ gỡ một role. Rà guest accounts, SaaS shares, API tokens, federation, vendor apps, backup exports và prior copies. Đối với copies ngoài quản trị, cần scoped deletion request/attestation và nêu giới hạn.

### 24.4. Recipient báo đã xóa khác verified

Provider có thể gửi xác nhận hợp đồng; không tự xem đó là physical proof của mọi thiết bị/subprocessor. Ghi mức evidence phù hợp.

## 25. AI/RAG/SaaS tích hợp và quyền đọc dữ liệu

AI integrations có thể được gắn quyền rất rộng vì “cần tìm kiếm tài liệu”.

### 25.1. RAG retrieval

Một service principal đọc vector index không tự được phép retrieval mọi document. Index phải gắn sourceDocumentRef, ACL/tenant/compartment, version và current deletion state; enforce trước khi đưa chunks vào prompt.

### 25.2. Connector scopes

Một SaaS AI app có OAuth grant đọc toàn bộ drive hoặc mailbox có thể lấy nhiều dữ liệu hơn chatbot cần. Đánh giá scopes, consent, provider recipients, regions, history/logs và retention.

### 25.3. Training/evaluation datasets

Quyền đọc dataset phục vụ analytics không tự cho quyền gửi sang external model provider để training. Tách purpose, approved projection, provider/copy inventory và approval.

### 25.4. Prompt logs và telemetry

Một admin không có quyền xem source HR file có thể vẫn xem prompt trace có trích nội dung file. Review log/observability/AI dashboard ACL và giảm payload trước capture.

### 25.5. Xóa nguồn không tự xóa derivatives

Embeddings, uploaded files, model evaluation snapshots và AI provider copies có lifecycle riêng. Review quyền truy cập hỗ trợ phát hiện exposure, nhưng deletion verification cần kiểm tra actual provider outcomes.

## 26. Ưu tiên review theo rủi ro và data classification

Không phải mọi quyền có mức rủi ro như nhau. Review nên bắt đầu với **blast radius, dữ liệu được truy cập và khả năng escalation/copy**, thay vì chỉ phân loại theo tên vai trò.

### 26.1. Các tín hiệu

| Tín hiệu | Vì sao quan trọng |
|---|---|
| Data label Restricted/Confidential | Tác động confidentiality khi lộ |
| Public/anonymous/external grant | Khó biết người nhận và kiểm soát |
| Privileged role hoặc policy writer | Có thể tạo thêm access |
| Export/download/restore | Tạo bản sao mới ngoài primary system |
| Long-lived service credential | Exposure tồn lâu/khó attribution |
| Dormant or orphan principal | Thiếu purpose/owner hiện hành |
| Cross-tenant/cross-account trust | Vượt ranh giới dữ liệu |
| Không có MFA/device condition | Tăng rủi ro chiếm quyền tùy context |
| Last-used bất thường | Cần điều tra, không tự kết luận |
| Unknown label/owner/coverage | Thiếu khả năng đánh giá |
| Retention/hold change permission | Rủi ro xóa/mất chứng cứ |
| AI/provider scope rộng | Dữ liệu có thể được gửi ngoài |

### 26.2. Rủi ro không phải phép cộng điểm tùy tiện

Có thể dùng score hỗ trợ triage, nhưng một public Restricted dataset nên ưu tiên cao bất kể tổng điểm thấp vì thiếu các tín hiệu khác. Policy có thể có **hard gates** độc lập với numeric ranking.

### 26.3. Confidence là chiều khác

Một grant thiếu quan sát API không mặc định an toàn. Report kèm completeness/connector health để người duyệt biết chưa xác minh được phạm vi nào.

### 26.4. Tần suất review theo risk

Standing admin và high-risk external shares có thể cần review thường xuyên hoặc event-driven hơn quyền aggregate metrics thấp. Tần suất do approved risk schedule quyết định, không dùng một chu kỳ chung không đánh giá.

## 27. Decision states và state machine của quyền

Không nên lưu một boolean approved rồi bỏ hết quá trình.

~~~mermaid
stateDiagram-v2
    [*] --> Discovered
    Discovered --> Scoped: identity and data mapped
    Scoped --> EvidencePending: effective access incomplete
    Scoped --> ReviewerPending: evidence sufficient
    EvidencePending --> ReviewerPending: evidence recovered
    EvidencePending --> Escalated: timeout or high risk
    ReviewerPending --> Approved: justified + time bounded
    ReviewerPending --> RevokePlanned: excess or expired
    ReviewerPending --> ExceptionRequested: time-limited need
    ReviewerPending --> Escalated: conflicting owners
    RevokePlanned --> ChangeExecuting: authorized operator
    ChangeExecuting --> VerificationPending: provider action result
    VerificationPending --> RevokedVerified: all managed paths denied
    VerificationPending --> RemediationFailed: still effective or unknown
    RemediationFailed --> ChangeExecuting: retry/reconcile
    ExceptionRequested --> Approved: independent approval
    ExceptionRequested --> RevokePlanned: denied
    Approved --> Scoped: role, data or policy change
    RevokedVerified --> Scoped: new grant discovered
~~~

### 27.1. Approval là quyết định của con người hoặc policy có thẩm quyền

Một reviewer cần thấy role/resource/action, data label, purpose, owner, expiry và consequences. Không dùng “approve all” khi missing evidence cho high-risk items.

### 27.2. Pending change khác revoked

Lệnh revoke đã gửi nhưng provider chưa apply, token/session vẫn hiệu lực hoặc direct share khác còn. Chỉ dùng RevokedVerified khi re-evaluate đúng scope và evidence đủ.

### 27.3. Exception có vòng đời

Một quyền cần tạm trong incident có owner, rationale, approval, expiration, compensating controls và re-review. Exception không tự trở thành standing right vĩnh viễn.

### 27.4. No access path seen không tự là no access

Nếu một connector không phân giải được nested group hoặc SaaS local permission, ghi Unknown/Partial, không báo Verified Denied.

## 28. Exceptions, legal hold và ràng buộc retention

Một yêu cầu xóa entitlement có thể va với nghĩa vụ recovery hoặc trách nhiệm vận hành.

### 28.1. Temporary exception

Ví dụ một on-call engineer cần đọc log Restricted để điều tra sự cố trong cửa sổ được duyệt. Cấp đúng project/fields, JIT time window, approval và audit, không mở toàn bộ warehouse.

### 28.2. Legal hold không cấp quyền đọc

Một backup đang hold có thể cần giữ nguyên, nhưng người có quyền thay hold không tự được phép query raw data. Review **hold scope**, quyền access và quyền xóa/change retention tách biệt.

### 28.3. Hạn chế read không tự giải quyết deletion rights

Có thể giảm READ nhưng một actor vẫn có DELETE hoặc role-admin trên backup. Review riêng hành động có tác động Integrity/Availability.

### 28.4. Exception review theo thời gian

Khi incident kết thúc hoặc contract hết hạn, revoke và xác minh. Không tự gia hạn vì quyền đã dùng gần đây.

## 29. YAML policy-as-code minh họa

Đây là **schema thiết kế minh họa**, không phải một file cấu hình có thể áp trực tiếp cho AWS/Azure/Google Cloud hoặc một SaaS cụ thể. Cần map sang IAM/evaluator/provider APIs và approved access matrix thực.

~~~yaml
policy_id: CLOUD-SaaS-ACCESS-REVIEW-EXAMPLE
version: 3
status: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
lesson: Cloud access review

governance:
  accountable_roles:
    data_owner: dataset_need_to_know
    resource_owner: infrastructure_scope
    iam_operator: implement_authorized_changes
    security_reviewer: high_risk_exception
    external_sponsor: guest_and_partner_scope
  separation_of_duties:
    prohibit_self_approval_for_privileged_grants: true
    independent_verifier_for_high_risk_revoke: true
  missing_owner: ESCALATE_AND_RESTRICT_BY_APPROVED_POLICY

inventory:
  principal_types:
    - human_user
    - external_guest
    - privileged_admin
    - break_glass
    - workload_identity
    - service_account
    - oauth_application
    - long_lived_credential
    - partner_federation
  resource_types:
    - cloud_account_project
    - storage_object_and_versions
    - database_and_warehouse
    - saas_document_record_report
    - backup_snapshot_archive
    - observability_and_logs
    - secret_and_kms_key
    - ci_cd_runtime
    - ai_rag_provider_corpus
  require_classification_and_purpose: true
  unknown_label: OWNER_REVIEW_REQUIRED

effective_access:
  enumerate_direct_and_inherited: true
  evaluate_resource_policies: true
  inspect_role_trust_and_impersonation: true
  inspect_external_links_and_oauth_grants: true
  distinguish_control_and_data_plane: true
  include_contextual_conditions: true
  evaluate_access_to_managed_copies: true
  partial_observation: UNKNOWN_NOT_DENIED
  simulate_with_provider_when_supported: true

risk:
  high_priority_findings:
    - restricted_data_public_share
    - privileged_role_without_valid_owner
    - cross_tenant_data_access
    - external_oauth_scope_too_broad
    - unmanaged_long_lived_credential
    - unapproved_export_or_backup_restore
  actual_usage_without_causation: never_auto_approve

review:
  scope: approved_campaign_scope
  reviewer_source: trusted_business_owner_registry
  require_purpose_and_data_need: true
  require_field_and_record_scope_when_applicable: true
  review_all_grant_paths: true
  record_decision_and_expiration: true
  permit_exception_only_with_approval: true

remediation:
  action_types:
    - remove_direct_grant
    - remove_group_membership
    - narrow_resource_scope
    - revoke_external_share
    - revoke_oauth_consent_or_token
    - rotate_compromised_credential
    - disable_or_deprovision_account
    - require_jit_for_privilege
    - restrict_sensitive_data_plane
  current_state_recheck: true
  preserve_approved_recovery_paths: true
  destructive_actions_require_separate_review: true
  provider_acceptance_is_not_verified_completion: true
  verify_all_known_effective_paths_after_change: true
  unresolved_copy_access: report_limitation

data_protection:
  raw_contact_exports: separately_authorized
  masked_view_read_does_not_imply_raw_export: true
  prevent_unreviewed_saas_oauth_egress: true
  retention_and_hold_policy_are_independent: true
  data_already_downloaded_requires_copy_workflow: true
  no_raw_credentials_in_review_evidence: true

evidence:
  fields:
    - campaign_ref
    - principal_ref
    - entitlement_ref
    - resource_ref
    - action_scope
    - policy_version
    - reviewer_decision
    - actual_change_result
    - verified_at
    - controlled_evidence_ref
    - remaining_unknowns
  storage_access: approved_reviewers_only
  retention_ref: APPROVED_ACCESS_REVIEW_EVIDENCE_SCHEDULE
  no_raw_business_payload: true

change_triggers:
  - joiner_mover_leaver
  - new_high_risk_dataset_or_label
  - new_public_link_or_external_guest
  - new_oauth_consent_or_service_key
  - role_trust_or_resource_policy_change
  - new_backup_or_export_copy
  - incident_or_anomalous_download
  - contract_or_purpose_expiry
  - retention_or_hold_change
~~~

### 29.1. Policy file không là quyền thực tế

Một flag revoke_external_share=true không làm provider link hết hiệu lực. Phải triển khai connector, làm change đúng scope, readback và các trường hợp timeout/failure.

### 29.2. Không tự suy retention rule

Lịch audit evidence, backup và dữ liệu nguồn cần tham chiếu schedule được duyệt; không đặt số ngày tùy tiện vì example.

### 29.3. Không auto-revoke phá recovery

Một role backup chưa dùng gần đây có thể cần cho DR. Risk review cân đối Availability; không xóa final emergency/recovery path nếu chưa có approved alternative.

## 30. JSON: bản ghi access review chuẩn hóa

Ví dụ mô tả một entitlement có nguồn gốc nhóm và một quyết định thu hẹp, dùng IDs giả/opaque.

~~~json
{
  "campaignRef": "CLOUD-REVIEW-DEMO-2048",
  "reviewItemRef": "ITEM-OPAQUE-991",
  "principal": {
    "principalRef": "PRINCIPAL-OPAQUE-12",
    "principalType": "HUMAN_USER",
    "identityStatus": "ACTIVE",
    "sponsorRef": "MANAGER-OPAQUE"
  },
  "access": {
    "resourceRef": "BUCKET-CONTACT-EXPORTS",
    "datasetRef": "APPROVED-CONTACT-EXPORT-DATASET",
    "actionRefs": ["READ_OBJECT", "EXPORT_OBJECT"],
    "grantPaths": ["NESTED_GROUP-OPAQUE", "DIRECT_SHARE-OPAQUE"],
    "effectiveContextRef": "EVALUATED-CONTEXT-V3",
    "verifiedAt": "2026-11-30T08:00:00Z",
    "coverageState": "PARTIAL_DIRECT_AND_GROUP_PATHS"
  },
  "governance": {
    "classification": "CONFIDENTIAL",
    "purposeRef": "ACTIVE_SUPPORT_CASES_ONLY",
    "fieldProfileRef": "MASKED_CONTACT_VIEW",
    "ownerRef": "DATA-OWNER-OPAQUE",
    "policyVersion": "ACCESS-POLICY-V4"
  },
  "review": {
    "decision": "REVOKE_RAW_EXPORT",
    "reviewerRef": "INDEPENDENT-REVIEWER-OPAQUE",
    "decisionRef": "DECISION-OPAQUE-202",
    "justificationCategory": "NOT_REQUIRED_FOR_CURRENT_ROLE",
    "validUntil": null
  },
  "remediation": {
    "changeRef": "CHANGE-OPAQUE-301",
    "state": "PENDING_VERIFICATION",
    "actualProviderStatus": "PARTIAL",
    "remainingPaths": ["DIRECT_SHARE-OPAQUE"],
    "evidenceRef": "CONTROLLED-EVIDENCE-OPAQUE"
  }
}
~~~

### 30.1. Không ghi token hay raw filename

Bản ghi chỉ cần references/nhãn và quyết định. Nếu một resource key chứa phone thật, dùng controlled mapping thay vì in toàn key vào reviewer report.

### 30.2. PARTIAL không là DENIED

Một số group paths đã gỡ nhưng direct share còn. Không map accessState sang RevokedVerified; cần re-evaluate hết known paths và ghi Unknown nếu thiếu coverage.

### 30.3. Reviewer identity cần đáng tin

Không tin reviewerRef được gửi trong payload client; lấy từ identity của hệ thống approval. Ghi policy/decision time theo nguồn có thẩm quyền.

## 31. SQL: schema minh họa inventory và entitlements

DDL kiểu PostgreSQL, chỉ minh họa mô hình. Production cần indexes, composite tenant keys, RLS, unique constraints, transactions, retention/audit và resource-level permission checks.

~~~sql
CREATE TABLE review_principals (
    principal_ref        TEXT PRIMARY KEY,
    tenant_ref           TEXT NOT NULL,
    principal_type       TEXT NOT NULL,
    sponsor_ref          TEXT,
    owner_ref            TEXT,
    lifecycle_state      TEXT NOT NULL,
    last_verified_at     TIMESTAMPTZ NOT NULL
);

CREATE TABLE review_resources (
    resource_ref         TEXT PRIMARY KEY,
    tenant_ref           TEXT NOT NULL,
    dataset_ref          TEXT,
    resource_type        TEXT NOT NULL,
    classification_ref   TEXT NOT NULL,
    owner_ref            TEXT NOT NULL,
    approved_purpose_ref TEXT NOT NULL,
    access_policy_ref    TEXT NOT NULL,
    retention_rule_ref   TEXT,
    review_risk_tier     TEXT NOT NULL
);

CREATE TABLE principal_group_membership (
    tenant_ref           TEXT NOT NULL,
    member_ref           TEXT NOT NULL,
    group_ref            TEXT NOT NULL,
    observed_at          TIMESTAMPTZ NOT NULL,
    coverage_ref         TEXT NOT NULL,
    PRIMARY KEY (tenant_ref, member_ref, group_ref)
);

CREATE TABLE review_grants (
    grant_ref            TEXT PRIMARY KEY,
    tenant_ref           TEXT NOT NULL,
    grantee_ref          TEXT NOT NULL,
    resource_ref         TEXT NOT NULL,
    permission_ref       TEXT NOT NULL,
    grant_source         TEXT NOT NULL,
    grant_state          TEXT NOT NULL,
    observed_at          TIMESTAMPTZ NOT NULL,
    evidence_ref         TEXT
);

CREATE TABLE review_decisions (
    decision_ref         TEXT PRIMARY KEY,
    campaign_ref         TEXT NOT NULL,
    tenant_ref           TEXT NOT NULL,
    grant_ref            TEXT NOT NULL,
    reviewer_ref         TEXT NOT NULL,
    decision_type        TEXT NOT NULL,
    justification_ref    TEXT,
    decided_at           TIMESTAMPTZ NOT NULL,
    valid_until          TIMESTAMPTZ
);

CREATE TABLE review_remediations (
    remediation_ref      TEXT PRIMARY KEY,
    decision_ref         TEXT NOT NULL,
    tenant_ref           TEXT NOT NULL,
    requested_action     TEXT NOT NULL,
    provider_operation_ref TEXT,
    actual_state         TEXT NOT NULL,
    verified_at          TIMESTAMPTZ,
    evidence_ref         TEXT
);
~~~

### 31.1. Đây là grant inventory, chưa phải evaluator đầy đủ

Một quyền có điều kiện, session, explicit deny, trust hoặc permission boundary cần tables/logic bổ sung. Không dùng bảng review_grants đơn lẻ để kết luận effective access cloud trên tất cả providers.

### 31.2. Cross-tenant consistency

Một grant_ref có tenant A nhưng resource_ref thuộc tenant B cần bị phát hiện/không được tạo ngoài approved trust. Production dùng tenant-aware foreign keys, constraints/validators, RLS và authorization.

### 31.3. Tránh lưu raw identities/PII

Store opaque refs thay email/phone trong evidence; mapping identity chi tiết ở IdP/vault có quyền. Ngay cả principalRef có thể linkable, vẫn cần retention/access.

## 32. SQL: truy vết đường quyền nhóm lồng nhau

Ví dụ PostgreSQL recursive CTE tìm các nhóm mà một principal thuộc trực tiếp/gián tiếp. **Nó chỉ biểu diễn membership graph, không tự tính effective IAM**.

~~~sql
WITH RECURSIVE membership_paths AS (
    SELECT
        m.tenant_ref,
        m.member_ref,
        m.group_ref,
        ARRAY[m.member_ref, m.group_ref]::TEXT[] AS path,
        1 AS depth
    FROM principal_group_membership m
    WHERE m.tenant_ref = :verified_tenant_ref
      AND m.member_ref = :approved_principal_ref

    UNION ALL

    SELECT
        m.tenant_ref,
        mp.member_ref,
        m.group_ref,
        mp.path || m.group_ref,
        mp.depth + 1
    FROM membership_paths mp
    JOIN principal_group_membership m
      ON m.tenant_ref = mp.tenant_ref
     AND m.member_ref = mp.group_ref
    WHERE mp.depth < :approved_max_depth
      AND NOT m.group_ref = ANY(mp.path)
)
SELECT DISTINCT
    mp.group_ref,
    g.resource_ref,
    g.permission_ref,
    g.grant_ref
FROM membership_paths mp
JOIN review_grants g
  ON g.tenant_ref = mp.tenant_ref
 AND g.grantee_ref = mp.group_ref
WHERE g.grant_state = 'OBSERVED_ACTIVE';
~~~

### 32.1. Bỏ sót direct grants nếu chỉ dùng query này

Phải union/đối soát riêng các grants gắn trực tiếp principal, share links, OAuth, role trusts và provider resource policies. Tham số permission_ref không tự giải quyết deny/conditions.

### 32.2. Nếu membership graph chưa đầy đủ

API pagination thiếu, dynamic group chưa cập nhật hoặc foreign group không accessible phải báo partial coverage. Query trả rỗng không chứng minh actor không thuộc nhóm.

### 32.3. Group cycle và depth

Cycle guard tránh đệ quy vô hạn; maxDepth là safety budget, không có nghĩa ngoài depth không còn quyền. Nếu đạt giới hạn, report Unknown/DepthLimit thay vì clean.

### 32.4. Query không thay authorization

Chỉ identity/service được phép mới có thể chạy review trong tenant scope; không cho caller gửi verified_tenant_ref tùy ý. Principal/role metadata bản thân nhạy cảm.

## 33. SQL: phân biệt expected entitlement và observed grant

Giả sử expected_entitlements là bảng policy-resolved, không phải do reviewer tự điền tay trực tiếp mà không phê duyệt.

~~~sql
SELECT
    g.grant_ref,
    g.grantee_ref,
    g.resource_ref,
    g.permission_ref,
    r.classification_ref,
    r.owner_ref,
    CASE
      WHEN x.approval_ref IS NULL THEN 'UNAPPROVED_GRANT_CANDIDATE'
      WHEN x.valid_until IS NOT NULL
           AND x.valid_until <= :trusted_now THEN 'EXPIRED_APPROVAL'
      ELSE 'NEEDS_EFFECTIVE_POLICY_EVALUATION'
    END AS initial_finding
FROM review_grants g
JOIN review_resources r
  ON r.resource_ref = g.resource_ref
 AND r.tenant_ref = g.tenant_ref
LEFT JOIN expected_entitlements x
  ON x.tenant_ref = g.tenant_ref
 AND x.grantee_ref = g.grantee_ref
 AND x.resource_ref = g.resource_ref
 AND x.permission_ref = g.permission_ref
WHERE g.tenant_ref = :verified_tenant_ref
  AND g.grant_state = 'OBSERVED_ACTIVE';
~~~

### 33.1. Sai lệch là candidate, không tự revoke

Một observed grant có thể đến từ delegated trust có justification ở nguồn khác, hoặc expected table chưa sync. Cần owner review, effective evaluator và current policy trước khi destructive security change.

### 33.2. Missing expected không tự là lỗi

Một quyền đã được phê duyệt nhưng chưa cấp có thể là provisioning delay hoặc dự án ngừng. Review xem business need và expiry; không tự mở quyền chỉ vì expected table có entry cũ.

### 33.3. ObservedAt/coverage rất quan trọng

SQL này cần dữ liệu snapshot có nguồn, completeness và time. Không dùng stale grants từ tháng trước để khẳng định hiện tại vẫn active mà không kiểm tra.

### 33.4. Expected entitlement không bao gồm field purpose mặc định

Trong hệ thống thật, x.approvalRef phải gắn purpose/field/row/tenant/action scope. Một quyền “Reader” không đủ để xem raw contact theo mọi mục đích.

## 34. Java/Spring Boot: data contracts cho review service

Đoạn mã là mô hình giáo dục, không phải thư viện chính thức hoặc triển khai hoàn chỉnh. Verified actor phải đến từ authentication layer có thẩm quyền.

~~~java
import java.time.Instant;
import java.util.List;

public record VerifiedReviewer(
    String principalRef,
    String tenantRef,
    String reviewerRoleRef
) {}

public record AccessReviewItem(
    String itemRef,
    String campaignRef,
    String principalRef,
    String entitlementRef,
    String resourceRef,
    String actionRef,
    String dataClassificationRef,
    String purposeRef,
    String evidenceRef,
    String coverageState
) {}

public enum AccessReviewDecisionType {
    KEEP_SCOPED,
    REDUCE,
    REVOKE,
    EXCEPTION_REQUESTED,
    NEEDS_OWNER_REVIEW
}

public record AccessReviewDecision(
    String itemRef,
    AccessReviewDecisionType type,
    String justificationRef,
    Instant validUntil
) {}

public enum RemediationState {
    REQUESTED,
    PROVIDER_ACCEPTED,
    VERIFICATION_PENDING,
    REVOKED_VERIFIED,
    PARTIAL,
    BLOCKED_BY_POLICY,
    FAILED,
    UNKNOWN_COVERAGE
}

public record RemediationOutcome(
    String itemRef,
    RemediationState state,
    List<String> outstandingPathRefs,
    String evidenceRef,
    Instant evaluatedAt
) {}
~~~

### 34.1. Không ghi raw tokens/SQL/phone vào item

Mọi trường Ref phải là opaque/sanitized metadata với ACL. DataClassificationRef và purposeRef lấy từ trusted catalogs, không tin caller chọn label thấp.

### 34.2. Reviewer decision khác provider outcome

Một quyết định REVOKE là ý định được phê duyệt. Post-change outcome có thể PARTIAL vì direct share còn hoặc API lỗi, nên không gộp hai trạng thái.

### 34.3. ValidUntil nên có hợp đồng rõ

Không tự coi null là vô hạn; kiểm tra review cadence/default schedule được phê duyệt. Exceptions nhạy cảm nên time-bound.

## 35. Java/Spring Boot: service điều phối quyết định an toàn

Đây là ví dụ **domain orchestration**, không phải implementation sản xuất. Các interfaces cần được nối với IAM/SaaS API thực, xử lý persistence/outbox/retries và provider semantics.

~~~java
import java.time.Instant;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public final class CloudAccessReviewService {
    private final ReviewAuthorizer authorizer;
    private final AccessReviewRepository repository;
    private final AccessPolicyResolver policy;
    private final GrantRemediationGateway remediation;
    private final EffectiveAccessVerifier verifier;
    private final SafeReviewAudit audit;

    public CloudAccessReviewService(
        ReviewAuthorizer authorizer,
        AccessReviewRepository repository,
        AccessPolicyResolver policy,
        GrantRemediationGateway remediation,
        EffectiveAccessVerifier verifier,
        SafeReviewAudit audit
    ) {
        this.authorizer = authorizer;
        this.repository = repository;
        this.policy = policy;
        this.remediation = remediation;
        this.verifier = verifier;
        this.audit = audit;
    }

    public RemediationOutcome decide(
        VerifiedReviewer reviewer,
        AccessReviewDecision decision
    ) {
        AccessReviewItem item = repository.findItemWithinTenant(
            reviewer.tenantRef(), decision.itemRef()
        );
        if (item == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        authorizer.requireIndependentReviewAuthority(
            reviewer, item, decision
        );

        // Revalidate data label, source grants, owner and purpose.
        policy.requireCurrentDecisionAllowed(
            reviewer, item, decision
        );

        repository.recordDecisionIdempotently(
            reviewer, item, decision
        );

        if (decision.type() == AccessReviewDecisionType.KEEP_SCOPED) {
            return new RemediationOutcome(
                item.itemRef(),
                RemediationState.VERIFICATION_PENDING,
                List.of(),
                item.evidenceRef(),
                Instant.now()
            );
        }

        if (decision.type() == AccessReviewDecisionType.NEEDS_OWNER_REVIEW
            || decision.type()
                == AccessReviewDecisionType.EXCEPTION_REQUESTED) {
            return new RemediationOutcome(
                item.itemRef(),
                RemediationState.UNKNOWN_COVERAGE,
                List.of(),
                item.evidenceRef(),
                Instant.now()
            );
        }

        // Gateway must handle approved REVOKE/REDUCE scope,
        // not arbitrary resource deletion.
        remediation.applyApprovedScopeChange(item, decision);

        // A provider response alone does not prove effective denial.
        RemediationOutcome result =
            verifier.recheckAllKnownAccessPaths(item, decision);

        repository.recordActualOutcome(item, result);
        audit.recordMetadataOnly(
            item.itemRef(), decision.type().name(), result.state().name()
        );
        return result;
    }
}

interface ReviewAuthorizer {
    void requireIndependentReviewAuthority(
        VerifiedReviewer reviewer,
        AccessReviewItem item,
        AccessReviewDecision decision
    );
}

interface AccessReviewRepository {
    AccessReviewItem findItemWithinTenant(String tenant, String itemRef);
    void recordDecisionIdempotently(
        VerifiedReviewer reviewer,
        AccessReviewItem item,
        AccessReviewDecision decision
    );
    void recordActualOutcome(
        AccessReviewItem item, RemediationOutcome result
    );
}

interface AccessPolicyResolver {
    void requireCurrentDecisionAllowed(
        VerifiedReviewer reviewer,
        AccessReviewItem item,
        AccessReviewDecision decision
    );
}

interface GrantRemediationGateway {
    void applyApprovedScopeChange(
        AccessReviewItem item, AccessReviewDecision decision
    );
}

interface EffectiveAccessVerifier {
    RemediationOutcome recheckAllKnownAccessPaths(
        AccessReviewItem item, AccessReviewDecision decision
    );
}

interface SafeReviewAudit {
    void recordMetadataOnly(
        String itemRef, String decisionType, String actualState
    );
}
~~~

### 35.1. Những giới hạn cố ý của ví dụ

- Service chưa có transaction/outbox/saga cho external provider APIs.
- KEEP_SCOPED được trả VERIFICATION_PENDING vì chưa kiểm tra current policy simulation và expiry thực.
- EXCEPTION_REQUESTED không tự được approve.
- Provider gateway chưa model nhiều grants/providers, sessions hoặc residual OAuth scopes.
- Không chứng minh effective denial khi verifier chỉ nhìn một path.
- Không minh họa locking/optimistic concurrency khi grant đổi trong lúc review.

### 35.2. Không dùng decide() để xóa dữ liệu

Đây là access workflow; revoke/reduce không đồng nghĩa delete object hay purge backups. Destructive data operations cần authorization và legal hold kiểm tra riêng.

### 35.3. Không log đối tượng quyết định nguyên vẹn

Một resourceRef đôi khi chứa nhạy cảm hoặc token trong path; audit metadata-only phải thật sự sanitize và phân quyền.

## 36. Pseudocode: rà soát và khắc phục quyền hiệu lực

~~~text
function reviewCloudAccess(campaign, reviewerIdentity):
    reviewer = identity.verify(reviewerIdentity)
    scope = campaignRegistry.getApprovedScope(campaign)

    if not auth.canReview(reviewer, scope):
        return DENY

    snapshots = inventory.collect({
        identities: scope.principalTypes,
        resources: scope.resourceTypes,
        dataLabels: catalog.currentLabels(),
        providerContext: scope.providerContexts,
        includeDirectAndInherited: true,
        includeOAuthAndExternalShares: true
    })

    if snapshots.hasCoverageGaps():
        findings.recordUnknowns(snapshots.coverage)
        escalateOwners(snapshots.unresolvedConnectors)

    items = policyEngine.buildReviewItems({
        approvedPurpose: businessRegistry.currentPurpose(),
        expectedEntitlements: ownerRegistry.currentApprovedNeeds(),
        actualGrants: snapshots.grants,
        effectiveRights: providerEvaluator.evaluate(snapshots),
        potentialEscalation: privilegeGraph.expand(snapshots),
        dataLabels: catalog.currentLabels(),
        retentionAndHold: governance.currentRules()
    })

    for item in items:
        decision = workflow.obtainAuthorizedDecision(item, reviewer)

        if decision == "KEEP":
            workflow.recordTimeBoundAttestation(item)
            continue

        if decision == "REVOKE" or decision == "REDUCE":
            current = providerEvaluator.refresh(item)

            if current.changedOrUnverified():
                workflow.requireReevaluation(item)
                continue

            change = remediation.planExactGrantPaths(item, decision)
            if not policyEngine.authorizesChange(change):
                workflow.escalate(item)
                continue

            outcome = providerGateway.executeIdempotently(change)
            verification = providerEvaluator.recheckAllKnownPaths(
                item, outcome
            )
            workflow.recordActualOutcome(item, verification)
            continue

        workflow.recordPendingOrException(item, decision)

    report = evidence.aggregateWithScopeAndLimitations(campaign)
    return report
~~~

### 36.1. Tránh stale read / TOCTOU

Một principal được cấp vai trò mới sau snapshot. Trước revoke hoặc scope reduction phải revalidate grant version và current business role; không xóa bằng danh sách cũ mà không kiểm tra.

### 36.2. Coverage không thể suy từ danh sách hiện có

Nếu source connector không thấy app-local admin hoặc nested groups, kết quả phải có unknown limitations và risk, không trả “no remaining paths” một cách tuyệt đối.

### 36.3. Không tự approve thay reviewer

Policy engine có thể tự cấp/thu hồi quyền theo quy tắc đã được phê duyệt trước, nhưng high-risk exception, cross-tenant access hoặc self-approval cần người có authority và audit theo SoD.

## 37. Bằng chứng truy cập: change accepted khác effective denial

Review phải phân biệt **đã yêu cầu sửa quyền** và **đã xác minh actor không còn quyền trong phạm vi được kiểm tra**.

| Mức bằng chứng | Ý nghĩa | Chưa chứng minh |
|---|---|---|
| DECLARED | Role matrix cho biết quyền mong muốn | Quyền thực tế |
| GRANT_OBSERVED | Provider liệt kê một grant | Mọi conditions/path đều được xét |
| SIMULATED | Evaluator dự đoán allow/deny theo context | Mọi context/runtime đều trùng |
| CHANGE_ACCEPTED | API nhận remove/revoke | Session/grant khác đã hết |
| PATHS_RECHECKED | Inventory/evaluator quét lại known paths | Không có shadow integration |
| NEGATIVE_TEST_VERIFIED | Action bị deny trong tested context | Không còn bất kỳ alternate path |
| SESSION_REVOKE_CONFIRMED | Provider xác nhận revoke theo semantics | File đã tải biến mất |
| RECIPIENT_REPORTED | Partner tự xác nhận xử lý | Xóa vật lý mọi subcopy |
| UNKNOWN/PARTIAL | Không đủ quyền/API/coverage | Không có quyền truy cập |

### 37.1. Phạm vi negative test

Một user U bị 403 khi đọc object O từ IP A không chứng minh U không thể đọc object O qua alternate credential, app token hay link khác. Ghi principal, action, resource, conditions, timestamp và unknown.

### 37.2. NotFound có nhiều nghĩa

Một API trả 404 khi người gọi thiếu quyền có thể là cơ chế ẩn resource. Kiểm tra access denial khác với **deletion verification**; không suy 404 từ viewer là object đã xóa.

### 37.3. Token còn hiệu lực

Role removal có thể chưa chặn access token/session cũ tùy nhà cung cấp. Thực hiện kiểm tra đúng token lifecycle, expiry, revocation API và cache; không hứa thu hồi tức thì khi chưa có bằng chứng.

### 37.4. Evidence tối thiểu

Lưu operationRef, principalRef, entitlementRef, action, resourceRef, policyVersion, actual provider state, verifiedAt, evidenceRef và limitations, không raw API keys hoặc customer values.

## 38. Concurrency, idempotency, retry và regrant

### 38.1. TOCTOU

Snapshot IAM từ đầu campaign có thể cũ khi job revoke chạy. Re-read current grant/owner/retention/hold và expected version, dùng optimistic concurrency nếu provider hỗ trợ. Không thay quyền trên dữ liệu stale mà không đối soát.

### 38.2. API timeout và retries

Một remove-role call có thể thực thi nhưng response timeout. Retry phải idempotent hoặc kiểm tra actual grant state trước khi gửi lại; không mở rộng scope xóa vì thiếu operation result.

### 38.3. SCIM/provider propagation delay

Nhóm, session hoặc SaaS app-local roles có thể chưa đồng bộ. Ghi Pending, theo dõi SLA và verify, không lấy event Accepted làm Closed.

### 38.4. Regrant từ IaC hoặc automation

Một role gỡ thủ công có thể được Terraform/provisioning job cấp lại. Sửa **desired state/source-of-truth** và monitor policy drift, không chỉ xóa trong console.

### 38.5. Concurrent share

Khi một đường direct share bị xóa, người khác có thể tạo link mới. Re-enumerate known access paths sau action, phát event alert và xử lý security policy tại source.

### 38.6. Không rollback bằng mở quyền rộng

Nếu revoke nhầm gây outage, rollback cần approved emergency scope/JIT, change ticket và audit; không cấp tạm global admin vô thời hạn để khôi phục.

## 39. Continuous access review và change triggers

Periodic campaigns không thay phát hiện theo sự kiện. Rủi ro thay đổi ngay khi một grant được cấp.

| Trigger | Cần kiểm tra |
|---|---|
| New privileged assignment | Role scope, approval, JIT/expiry |
| Public file/link created | Classification, exposure, containment |
| New OAuth integration | Scopes, consent, recipient |
| New API/service credential | Owner, audience, lifetime |
| Employee mover/leaver | Old grants, sessions, direct shares |
| SaaS-local account created | SSO bypass và role |
| Data label raised | Access/field/export policy |
| New backup/export copy | Historical data and recipient access |
| Role definition or trust changed | Potential privilege escalation |
| New AI/RAG connection | Corpus/retrieval/third-party scope |
| External contract expired | Guest/federation/offboarding |
| Retention/hold change | Delete/override rights |
| Unusual download/exfiltration | Incident and evidence |
| Connector outage | Coverage unknown |

### 39.1. Phòng ngừa và phát hiện khác nhau

Event alert có thể phát hiện public grant **sau khi được tạo**. Với high-risk assets cần guardrail khi provisioning, least-privilege defaults và approval gates.

### 39.2. Freshness cần đo

Provider inventory từ tuần trước không chứng minh quyền hôm nay. Lưu scanAt, lastHealthyAt, policyVersion, incomplete sources và nextReviewAt.

## 40. Metrics và cách báo cáo kết quả

| KPI | Phản ánh |
|---|---|
| % resources có owner/data label | Data inventory coverage |
| % human identities được review | Human scope |
| % service identities có owner/purpose | Machine governance |
| % privileged rights có attestation | High-risk certification |
| % entitlement paths có observation đầy đủ | Evidence coverage |
| Số public/external Restricted shares | Exposure |
| Số orphan/dormant principal grants | JML hygiene |
| Số API keys/tokens quá hạn | Credential risk |
| Số decisions quá hạn | Review backlog |
| Số REVOKE nhưng chưa verified | Remediation gap |
| Số direct grants còn sau group revoke | Effective-access residual |
| Số exceptions hết hạn còn active | Privilege creep |
| Số grants bị IaC cấp lại | Drift |
| Số unknown SaaS connectors | Blind spots |
| Số cross-tenant access failures | Isolation tests |
| Thời gian từ finding đến verified outcome | End-to-end effectiveness |
| Audit completeness và denied test coverage | Verification reliability |
| Số evidence chứa raw PII/token | Review data minimization |

### 40.1. Đừng lấy tỷ lệ Approve làm compliance

100% decisions mà 25% remediations pending không đồng nghĩa quyền đã compliant. Tách DecisionCompletion, VerifiedRemediation và UnknownCoverage.

### 40.2. Không loại Unknown khỏi mẫu số

Nếu SaaS không expose file shares hoặc API bị 403, phải báo số lượng resources chưa bao phủ. “Trong các grant quan sát được không có sai” khác “không có grant sai”.

### 40.3. Dashboard cũng cần bảo vệ

Tên resource, service account, đối tác, key metadata có thể nhạy cảm. Dùng risk buckets và drill-down có quyền; không hiện raw identifiers công khai.

## 41. Incident runbook: public Restricted storage object

### 41.1. Tình huống

Scanner phát hiện một object chứa contact export có anonymous read grant. Bucket owner nghĩ signed URL đã hết hạn nên file an toàn, nhưng resource policy vẫn có đường public.

### 41.2. Quy trình

1. Xác minh đúng object/version/resourceRef và source connector.
2. Kiểm tra effective public read theo provider semantics.
3. Xem asset owner/classification, purpose và scope với dữ liệu tối thiểu.
4. Contain exposure nhanh theo approved incident authority.
5. Ghi incident evidence dưới dạng metadata, không forward raw CSV.
6. Xem other grants, versions, CDN/cache và signed links.
7. Kiểm tra access logs có coverage, không suy log trống nghĩa không download.
8. Review retention/hold trước destructive data deletion.
9. Revoke/narrow grants, kiểm tra actual provider outcome.
10. Chạy negative access test đúng principal/action/context nếu được phép.
11. Nếu đã có download/partner copies, kích hoạt copy/deletion workflow.
12. Sửa IaC/default sharing, quét các resources tương tự và báo limitations.

### 41.3. Kết luận trung thực

Có thể xác nhận “public path đã bị chặn trong các resource/context được kiểm tra”. Không khẳng định “chưa ai từng tải” hoặc “file đã xóa khỏi mọi máy” nếu không có chứng cứ.

## 42. Case study: review access hệ thống giao hàng

### 42.1. Hệ thống giả lập

Order API (Spring Boot), PostgreSQL, object storage chứa labels/exports, data warehouse, Support SaaS/CRM, cloud drive, backup vault, observability backend, partner vận chuyển và RAG support bot.

| Asset | Label minh họa | Need-to-know |
|---|---|---|
| Order status | Internal/Confidential tùy context | Operations |
| Recipient phone/address | Confidential | Giao hàng/support case |
| Payment credential | Restricted | Luồng thanh toán được duyệt |
| Support notes | Unknown đến khi classified | Case-specific support |
| BI delivery aggregate | Output-specific | Analyst dashboard |
| Backup snapshot | Dẫn xuất từ source labels | Recovery only |
| RAG chunks/index | Source label + ACL | Approved retrieval |

### 42.2. Findings

- Agent đã chuyển sang BI vẫn có direct grant export raw contact.
- Nhóm Support Viewer xem masked UI nhưng export endpoint trả raw.
- OAuth app ngoài tổ chức có scope đọc toàn bộ drive.
- CI runner có role restore backup và read secrets production.
- Partner guest cũ còn share link.
- RAG service principal có thể retrieve chunk thuộc tenant khác.
- Log dashboard Viewer xem request body có contact details.
- SaaS bot còn local API key dù user sponsor đã nghỉ.

### 42.3. Quyết định và khắc phục

| Finding | Decision | Verify |
|---|---|---|
| Agent direct export | Revoke | Raw export denied, alternate paths checked |
| Support role | Reduce | Masked view works, raw API denied |
| OAuth broad consent | Revoke/narrow | Scopes/tokens rechecked, vendor copy follow-up |
| CI role | Narrow | Assume-role and backup access tests |
| Partner guest | Revoke | Shares, tokens and recipient copies recorded |
| RAG cross-tenant | Block/fix | Retrieval ACL negative tests |
| Raw telemetry | Sanitize/restrict | Synthetic canary and access tests |
| SaaS bot credential | Deactivate/rotate | App-local and API access readback |

### 42.4. Điều không được kết luận

Nếu provider đã nhận file từ OAuth connector, revoke không tự thu hồi dữ liệu đã copy. Nếu một user đã tải CSV, access review không phải bằng chứng xóa tệp trên máy đó.

### 42.5. Báo cáo mẫu

"Managed cloud/SaaS grants trong scope đã được review, các revoke đã verified ở paths nêu trong evidence, một vendor deletion confirmation còn pending và một connector chưa quan sát app-local roles." Đây là kết luận đúng hơn “tất cả dữ liệu đã an toàn”.

## 43. Chiến lược kiểm thử

### 43.1. Unit

- Role/action mapping, permission hierarchy.
- Nested group traversal/cycle/depth.
- Classification/purpose/field/tenant checks.
- Access decision precedence, unknown labels.
- Exception expiry và SoD self-approval.
- Effective vs declared distinction.
- Review state transitions và idempotency.

### 43.2. Integration

- SCIM provisioning/offboarding, group sync.
- Provider role/resource policy enumeration.
- Session/token revoke/readback.
- OAuth consent and app-local SaaS roles.
- Storage public links và object versions.
- Key decrypt + resource read access.
- CI role trust/impersonation.
- Audit/source-of-truth IaC drift.
- API timeout, pagination, 403 và partial scan.

### 43.3. End-to-end

Tạo identities và **synthetic sensitive dataset** trong môi trường được phép; grant qua group/direct share/OAuth, chạy campaign → owner decision → approved revoke → provider readback → negative/positive tests. Không đưa raw production phone hay credentials vào CI artifacts.

### 43.4. Positive tests

Reviewer không được chặn các quyền phục hồi hợp lệ hoặc dữ liệu không nhạy cảm đúng purpose. Một “deny all” làm hết exposure nhưng gây outage không phải least privilege tốt.

## 44. Ma trận kiểm thử Cloud access review

| Trường hợp | Kỳ vọng |
|---|---|
| Direct user grant | Need-to-know review |
| Nested group grant | Phát hiện inherited path |
| Group graph cycle | Không loop, depth/coverage rõ |
| Role definition mở quyền | Trigger recertification |
| Dynamic membership đổi | Review current scope |
| User rời group, direct share còn | Không mark revoked |
| User offboard, refresh token còn | Revoke theo provider |
| SaaS-local login tồn tại | Inventory không dựa SSO đơn lẻ |
| Service principal orphan | Owner review |
| Break-glass hiếm dùng | Recovery policy review |
| JIT elevation đã hết | Test actual session/permission |
| Actor deploy được dưới privileged role | Escalation finding |
| Public Restricted object | Incident/containment |
| Signed link vẫn còn TTL | Bearer capability risk |
| Current object ẩn nhưng version cũ còn | Version-aware review |
| KMS grant không có read object | Không suy access chắc chắn |
| Resource READ nhưng không decrypt | Context evaluation |
| Support VIEW nhưng EXPORT raw | Field-level violation |
| Masked UI, raw API output | Test fail |
| Database RLS không enforce tenant | Isolation fail |
| Backup restore role chưa review | Historical data access finding |
| AI bot RAG cross-tenant | Retrieval denied |
| OAuth app quá rộng | Scope/recipient review |
| SaaS guest hết hợp đồng | Offboard plus copy follow-up |
| CI runner untrusted PR assume prod | Trust fail |
| User tự approve admin | SoD fail |
| Hold active, user có PURGE | Policy conflict review |
| SCIM API Accepted nhưng account active | Pending/partial |
| Grant removal, session vẫn đọc được | Not verified |
| Role tự tái tạo bởi IaC | Drift detected |
| Connector trả 403 | Unknown coverage |
| Provider pagination thiếu trang | Incomplete inventory |
| Last-used trống | Không auto-revoke không xem owner |
| Reviewer tenant A xem tenant B | Denied |
| Data owner Unknown | Owner escalation |
| Revoke link, file đã download | Separate copy workflow |
| Partner reported deleted | Không coi universal proof |
| API response 404 trên viewer | Không suy object erased |
| Evidence chứa raw token | Privacy test fail |
| Exception expiry, access còn | Overdue remediation |
| All decisions complete, revoke pending | Campaign chưa compliant |
| Negative test chỉ một context | Báo giới hạn phạm vi |
| KMS shared key bị xóa để chặn read | Availability risk fail |
| New cloud region/provider | Change trigger review |

### 44.1. Negative test và allow test

Không chỉ đảm bảo người sai quyền bị deny; người đúng quyền vẫn cần truy cập đúng data profile. Cả Confidentiality và Availability đều quan trọng.

### 44.2. Review actual state

HTTP 200 từ revoke API không phải Verify; một group removal có thể bỏ sót direct share, token/session hoặc alternate workload identity. Test các đường thực.

### 44.3. Chỉ dùng dữ liệu giả

Dùng synthetic contacts và safe test tokens, không dùng production secrets hay hồ sơ khách thật để thử cross-tenant access.

## 45. Sự cố OAuth integration có scope quá rộng

Một SaaS sync job chỉ cần ticket status nhưng ứng dụng được cấp quyền đọc toàn bộ drive/mailbox.

1. Xác minh client/appRef, scopes, consent, publisher, approved purpose.
2. Xem data classification và resources thực trong phạm vi cấp.
3. Kiểm tra logs có coverage và phạm vi dữ liệu đã nhận.
4. Contain/revoke/narrow consent theo thẩm quyền.
5. Revoke tokens và app-local credentials liên quan khi cần.
6. Review vendor/provider recipients và retention/copy obligations.
7. Lập scoped deletion request nếu dữ liệu đã được gửi ngoài.
8. Recheck OAuth scopes, alternate grants và access denial.
9. Sửa default user-consent/marketplace approval và reviewer workflows.
10. Ghi điều chưa biết, không tuyên bố chưa từng có access vì audit rỗng.

## 46. Runbook review định kỳ và event-driven

### 46.1. Chuẩn bị

Xác định scope/accounts/SaaS providers, risk tier, trusted data owners, employee/partner rosters, machine identities, policy versions và connector limitations.

### 46.2. Thu thập

Enumerate direct/inherited grants, role trust, SaaS-local roles, OAuth scopes, file links, API key metadata, control/data plane và copies. Ghi observedAt và API coverage.

### 46.3. Quyết định

Data owner xác minh need-to-know, manager/sponsor xác minh role/contract, Security/Privacy xem ngoại lệ và bên ngoài. SoD với privileged users.

### 46.4. Khắc phục

Apply scoped reduce/revoke qua provider, idempotently retry khi cần, kiểm tra sessions/tokens và tất cả known paths. Đưa copied data sang deletion/recipient workflow.

### 46.5. Hậu kiểm

Report decisions vs verified outcomes, pending/unknown, regrants/drift và remediation latency; lên lịch trigger kế tiếp. Không đóng sạch chỉ vì campaign đạt deadline.

## 47. Anti-patterns

| Anti-pattern | Sai sót | Điều chỉnh |
|---|---|---|
| Chỉ review IdP users | Thiếu OAuth, service, guests | Full principal inventory |
| Chỉ liệt kê direct roles | Bỏ nested/share | Effective path review |
| Reader luôn an toàn | Raw logs/exports có thể đọc | Action/data classification |
| Self-approval | Không SoD | Independent approver |
| Keep không có purpose/expiry | Privilege creep | Justification và re-review |
| UI masking đủ | API/BI bypass | Data-plane negative tests |
| Disable SSO là logout tất cả | Tokens/local account | Provider lifecycle |
| Không review backup | Raw historical data | Restore/decrypt scope |
| No last-used = no need | Recovery rights bị xóa | Owner/risk evaluation |
| Last-used = approved | Có thể sai mục đích | Data owner sign-off |
| OAuth scopes mặc định rộng | Unwanted recipient | Least scopes, app governance |
| Revoke Accepted = Done | Partial paths còn | Actual recheck |
| Một negative test là proof chung | Context thiếu | Scoped evidence |
| Scanner 403 = no grant | Blind spot | Unknown coverage |
| Link expired = data erased | Copies còn | Deletion workflow |
| Hủy KMS shared key để revoke | Mất data hợp lệ | Key/access review |
| Chỉ review mỗi quý | Public link giữa kỳ | Event triggers |
| IaC regrant liên tục | Remediation không bền | Desired source fix |
| Break-glass không test | DR unavailable | Controlled recovery test |
| Token nguyên dạng trong evidence | Leak mới | Opaque refs |
| Raw contact trong dashboard review | Overcollection | Metadata minimization |
| Không xét partner downloads | False closure | Recipient/copy inventory |
| AI connector đọc toàn drive | Data over-sharing | Scoped app/RAG permissions |
| Exception vô hạn | Standing privilege | Timebox and independent review |
| 100% Approval = compliance | Revoke pending | Verified remediation metric |

## 48. Bài tập tình huống

### A. Mover còn quyền raw

Agent chuyển sang analytics nhưng mở được raw CSV qua direct share. **Gợi ý:** Review group/direct/links/tokens, giảm quyền theo current purpose.

### B. Backup role không dùng lâu

Một service principal DR không thấy last-use. **Gợi ý:** Xác minh owner/recovery use case và hạn quyền đúng scope; không auto xóa gây mất khôi phục.

### C. OAuth sync có scope toàn mailbox

Workflow chỉ cần ticket status. **Gợi ý:** Đánh giá data recipient, minimum scopes, approved app và copies đã nhận.

### D. Reader + KMS

Actor có role đọc blob nhưng không có decrypt. **Gợi ý:** Dùng provider effective context; đừng khẳng định full read khi thiếu thông tin.

### E. Signed URL expired

File còn trong Downloads và bucket. **Gợi ý:** Link revocation khác data disposal, đưa vào copy lifecycle.

### F. SCIM trả 200

User vẫn đăng nhập bằng SaaS-local account. **Gợi ý:** Remediation Partial, app-local account/session readback.

### G. Masked UI nhưng export raw

**Gợi ý:** Tách EXPORT action, field projection, API authorization và negative tests.

### H. Deploy dưới privileged service role

**Gợi ý:** Potential escalation dù actor không có direct READ; review trust/deploy rights.

### I. Self-approval admin

**Gợi ý:** SoD và independent review.

### J. IaC tái tạo grant

**Gợi ý:** Sửa provisioning source-of-truth, drift monitor.

### K. Connector thiếu quyền

**Gợi ý:** UNKNOWN_COVERAGE, không Clean.

### L. Guest partner offboard

**Gợi ý:** Revoke guest/federation/tokens/shares, xử lý prior copies theo obligations.

### M. Public Restricted object

**Gợi ý:** Containment theo incident policy, evidence, version/share/access logs, không tự nói chưa ai tải.

### N. RAG tenant leak

**Gợi ý:** ACL trước retrieval, source label và bot scope.

### O. Hold và quyền PURGE

**Gợi ý:** Current hold, independent approval, separate read/delete/access.

### P. Campaign xong nhưng remediation pending

**Gợi ý:** Report decision completion riêng verified completion và outstanding risks.

## 49. Checklist Cloud access review

### 49.1. Inventory

- [ ] Có human, guest, admin, machine, OAuth, CI/CD, partner và break-glass identities.
- [ ] Có cloud/SaaS resource, data inventory, labels/C-I-A, owners và purpose.
- [ ] Có object versions, backup, warehouse, logs, test, AI và external copies trong scope.
- [ ] Có direct/inherited/role-trust/resource policy/SaaS-local paths.
- [ ] Có trường Unknown/Incomplete khi connector hoặc label chưa rõ.

### 49.2. Review

- [ ] Phân biệt assigned, effective, potential và actual-used rights.
- [ ] Rà READ, EXPORT, SHARE, DECRYPT, RESTORE, DELETE và ALTER_POLICY.
- [ ] Dùng field/row/tenant/purpose scope thay cho role name đơn giản.
- [ ] Data owner/manager/sponsor và reviewer có authority rõ.
- [ ] Áp SoD, time-limited approval/exception và next review.
- [ ] Không tự approve vì thiếu evidence.

### 49.3. Remediation

- [ ] Revalidate current grants/owner trước thay đổi.
- [ ] Gỡ mọi known grant paths trong scope, không chỉ một group.
- [ ] Xử lý sessions/OAuth/token theo provider semantics.
- [ ] Recheck effective permissions và negative/positive tests.
- [ ] Theo dõi retries, API partial, drift và IaC regrants.
- [ ] Giữ recovery/break-glass hợp lệ, không xóa dữ liệu để thay revoke.
- [ ] Với bản đã tải/partner copies, gọi lifecycle/deletion workflow.

### 49.4. Evidence và vận hành

- [ ] Evidence metadata-only, không raw token/phone/data body.
- [ ] Review reports có RBAC/ABAC và retention riêng.
- [ ] Unknown, Pending, Held, Exceptions có owner/expiry.
- [ ] Đo verified remediation khác decision completion.
- [ ] Có triggers public sharing, privileged grants, offboarding, vendor và label changes.
- [ ] Có synthetic end-to-end tests, không dùng production credentials.
- [ ] Báo phạm vi có thể chứng minh và residual limitations rõ.

---

**Điểm cần ghi nhớ:** **Cloud access review** là đánh giá những **quyền trực tiếp, kế thừa, ủy quyền, qua trust, OAuth, SaaS shares và workload identities** tác động tới dữ liệu, bản sao, export, restore và khả năng đổi permissions. Review phải dựa trên **classification, mục đích, tenant/field/record scope và owner**, có **separation of duties, thời hạn phê duyệt, khắc phục đúng grant và xác minh quyền hiệu lực sau thay đổi**. Thu hồi quyền **không đồng nghĩa xóa** các bản đã tải hoặc bên thứ ba giữ. Chỉ công bố kết quả trong phạm vi bằng chứng, thể hiện **Unknown/Partial/Pending** trung thực và không tạo thêm bản dữ liệu thô trong chính evidence.



