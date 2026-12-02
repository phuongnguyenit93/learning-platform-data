# Review privilege creep — Rà soát quyền tích lũy vượt nhu cầu

## Mục tiêu học tập

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, nguyên tắc **least privilege** yêu cầu mỗi chủ thể chỉ có những quyền cần thiết để thực hiện nhiệm vụ, trên đúng tài nguyên, trong đúng phạm vi và thời gian cần dùng. Bài **Review privilege creep**, thuộc chương **Least privilege**, tập trung vào việc phát hiện và xử lý **quyền tích lũy qua thời gian**, ngay cả khi từng lần cấp quyền ban đầu đều hợp lệ.

Sau bài này, người học có thể:

1. Giải thích privilege creep và phân biệt với leo thang quyền (*privilege escalation*) hoặc cấp quyền quá rộng ngay từ đầu.
2. Rà soát quyền hiệu lực từ **RBAC**, nhóm lồng nhau, ACL trực tiếp, ABAC, quyền theo đối tượng, tenant, service principal và ủy quyền.
3. Xây dựng danh sách rà soát có nguồn cấp, chủ sở hữu nghiệp vụ, mục đích, phạm vi, thời hạn, dấu vết sử dụng và mức độ rủi ro.
4. Lựa chọn giữ, thu hẹp, chuyển sang quyền tạm thời hoặc thu hồi, rồi kiểm tra hiệu lực thực tế qua server.
5. Thiết kế quy trình chứng thực quyền, kiểm toán và kiểm thử phát hiện BOLA/IDOR, truy cập chéo tenant, quyền cũ qua token/cache và các trường hợp cấp quyền gián tiếp.

## 1. Privilege creep là gì?

**Privilege creep** là tình trạng tập quyền của một principal tăng dần hoặc không được thu hẹp khi nhu cầu công việc thay đổi. Kết quả là chủ thể còn có khả năng thực hiện các hành động không cần thiết cho nhiệm vụ hiện tại.

Ví dụ: Lan ban đầu chỉ cần đọc báo cáo tại tenant A. Khi tham gia dự án mới, Lan được thêm quyền xuất dữ liệu và chỉnh sửa tài liệu. Sau khi chuyển bộ phận, các quyền cũ không được thu hồi. Sáu tháng sau Lan lại được thêm vào nhóm quản trị dự án khác. Mỗi lần cấp quyền có thể từng được phê duyệt, nhưng **tập quyền hiện tại** đã rộng hơn nhu cầu.

| Hiện tượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Quyền được cấp hợp lệ** | Có nhu cầu cụ thể tại thời điểm cấp | Xuất báo cáo của dự án đã được phê duyệt |
| **Privilege creep** | Quyền tiếp tục tồn tại sau khi nhiệm vụ thay đổi hoặc tăng dần thiếu rà soát | Dự án kết thúc nhưng vẫn còn quyền xuất dữ liệu |
| **Privilege escalation** | Có được quyền cao hơn ngoài quy trình được phép | Giả mạo role hoặc khai thác lỗi phân quyền để thành admin |
| **Excessive permission** | Quyền rộng hơn nhiệm vụ, có thể ngay từ khi cấp | Worker chỉ đọc dữ liệu nhưng được cấp quyền xóa mọi bản ghi |
| **Standing privilege** | Quyền có hiệu lực thường trực, dù chỉ cần trong thời gian ngắn | Quyền triển khai production hoạt động 24/7 |

Privilege creep có thể phát sinh mà không có kẻ tấn công. Tuy nhiên, nó mở rộng hậu quả nếu một user, service principal, token hoặc workload bị xâm nhập.

## 2. Vì sao quyền tích lũy khó nhận ra?

Quyền không chỉ nằm ở một cột role. Principal có thể nhận quyền trực tiếp và qua nhiều lớp quan hệ.

~~~mermaid
flowchart TD
    U["User: usr-42"] --> G["Group: engineering"]
    U --> R["Role trực tiếp: project-editor"]
    U --> A["ACL đối tượng: doc-84"]
    U --> T["Membership tenant-a"]
    G --> N["Group lồng: platform-admin"]
    N --> P1["Permission: deployment.write"]
    R --> P2["Permission: document.update"]
    A --> P3["Permission: document.read"]
    T --> P4["Role tenant-viewer"]
~~~

| Nguồn phát sinh | Ví dụ | Dấu hiệu cần review |
| --- | --- | --- |
| Đổi vị trí công việc | Nhân viên chuyển bộ phận nhưng vẫn giữ role cũ | Role không còn phù hợp nhiệm vụ hiện tại |
| Nhiều tenant | User chuyển từ tenant A sang B nhưng vẫn là admin tại A | Quyền quản trị ở tổ chức cũ |
| Nhóm lồng nhau | Group kỹ thuật được thêm vào nhóm platform-admin | Quyền hiệu lực mở rộng mà membership trực tiếp không đổi |
| ACL cấp đối tượng | Tài liệu được chia sẻ cho một user rồi không thu hồi | Grant cũ không có thời hạn hoặc owner |
| Thay đổi role/policy | Role editor mới được thêm quyền xóa | Tất cả thành viên role nhận quyền mới |
| Quyền khẩn cấp | Cấp quyền production để xử lý sự cố rồi để mãi | Grant tạm thời trở thành thường trực |
| Service principal dùng chung | Worker mới tái sử dụng service account toàn quyền | Không tách nhu cầu theo workload |
| Token/delegation | Ứng dụng tiếp tục giữ scope sau khi tích hợp kết thúc | Ủy quyền cũ còn hiệu lực |
| Resource hierarchy | Thư mục được chuyển sang cha có quyền kế thừa rộng | Quyền hiệu lực tăng mà không thêm ACL trực tiếp |

Vì thế, chỉ liệt kê những tài khoản có role **admin** sẽ bỏ sót quyền trực tiếp, kế thừa, quyền cấp đối tượng và quyền máy.

## 3. Quyền được gán, quyền hiệu lực và quyền đã sử dụng

Ba khái niệm cần được phân biệt:

- **Assigned grants:** những role, group, ACL, scope và quan hệ đã được cấu hình.
- **Effective permissions:** hành động thực sự có thể được cho phép sau khi xét tenant, role/group inheritance, resource, ABAC và các điều kiện chính sách.
- **Observed usage:** những hành động có dấu vết đã sử dụng trong một khoảng thời gian.

~~~text
Assigned grants + role/group inheritance + object relations
       + policy + tenant + context
            -> Effective permissions
                 -> Observed usage (nếu có request và telemetry)
~~~

**Quyền được gán không luôn bằng quyền hiệu lực.** Một grant đọc tài liệu có thể bị policy ABAC từ chối khi dữ liệu được phân loại nhạy cảm. Role ở tenant A không áp dụng cho tenant B. Chính sách **deny overrides**, nếu được định nghĩa, có thể khiến một ALLOW trực tiếp không còn hiệu lực.

**Quyền không dùng gần đây không luôn là quyền thừa.** Quyền xử lý sự cố có thể cần nhưng ít được sử dụng. Ngược lại, quyền rộng có dấu vết sử dụng thường xuyên vẫn có thể cần giảm scope hoặc chuyển sang cấp quyền đúng thời điểm.

Khi đánh giá một quyền, cần làm rõ: **principal** là ai, **action** nào được phép, **resource** và tenant nào bị ảnh hưởng, **context** nào áp dụng, ai chịu trách nhiệm và nhu cầu đó có còn tồn tại hay không.

~~~text
authorize(principal, action, resource, context) -> ALLOW | DENY

Không có bằng chứng ALLOW hợp lệ -> DENY
Không đủ thuộc tính đáng tin để đánh giá -> fail closed
~~~

Không được tính effective permissions bằng cách hợp tất cả permission rồi mặc nhiên coi là ALLOW; còn phải xét từ chối tường minh, quy tắc kết hợp, điều kiện ABAC và ranh giới tenant.

## 4. Chuẩn bị dữ liệu cho một đợt rà soát

Chọn phạm vi review: một hệ thống, tenant, loại principal, action nhạy cảm hoặc tập tài nguyên. Ví dụ: tất cả quyền **invoice.export** tại tenant **north**, tất cả service principal production hoặc các grant admin được cấp trong một chiến dịch khẩn cấp.

| Trường dữ liệu | Ví dụ | Mục đích |
| --- | --- | --- |
| principalId, principalType | usr-42, human | Nhận diện user/service/workload |
| sourceType, sourceId | group, grp-finance | Biết quyền đến từ đâu để chỉnh đúng nguồn |
| tenantId, resourceScope | north, project-72/* | Xác định phạm vi |
| action | invoice.export | Xác định thao tác thực tế |
| effect, conditions | ALLOW, yêu cầu MFA | Hiểu điều kiện hiệu lực |
| grantedAt, expiresAt | Thời điểm cấp và hết hạn | Phân biệt quyền tạm hoặc đã quá hạn |
| grantedBy, approver | Người cấp và người duyệt | Truy vết trách nhiệm |
| businessOwner, justification | Chủ nghiệp vụ và lý do | Đánh giá nhu cầu hiện tại |
| lastUsedAt, usageCoverage | Lần dùng cuối, mức đầy đủ log | Tín hiệu sử dụng và độ tin cậy |
| policyVersion | policy-v18 | Biết phiên bản policy đã được rà soát |
| riskTier | high | Ưu tiên review quyền nhạy cảm |

Trường thiếu cần được ghi **cần xác minh**; không tự tạo lý do nghiệp vụ cho một grant chỉ để danh sách trông đầy đủ.

### 4.1. Thu thập mọi đường cấp quyền

Một bản kiểm kê cần xét:

1. Role trực tiếp, quyền phát sinh từ role và mọi thay đổi quyền của role.
2. Group lồng nhau, role cấp cho group và quan hệ kế thừa.
3. ACL trực tiếp, chia sẻ tài nguyên, quyền từ cây tài nguyên hoặc quan hệ sở hữu.
4. Membership của từng tenant và đặc quyền quản trị tại tenant cũ.
5. Service principal, API credential, OAuth scope, delegated grants và các quyền khẩn cấp có hạn.
6. Điều kiện ABAC, trạng thái tài khoản, phân loại resource và các rule DENY liên quan.
7. Dấu vết sử dụng và các sự kiện chuyển bộ phận, kết thúc dự án, đổi owner hoặc tắt workload.

Nếu một permission xuất phát từ đường **user → group → role → permission**, hồ sơ review nên giữ được **chuỗi nguồn** đó. Xóa ACL trực tiếp không giúp thu hồi nếu group vẫn cấp cùng permission.

### 4.2. Chất lượng telemetry

Không nhìn thấy một hành động trong log **không chứng minh hành động chưa từng xảy ra**. Sự kiện có thể đến từ GraphQL, batch API, object storage, signed URL, job queue hoặc dịch vụ đại diện user. Cần ghi mức độ đầy đủ telemetry như **complete**, **partial**, **unknown**.

Khoảng **90 ngày** thường tiện cho minh họa phát hiện quyền lâu không dùng, nhưng không phải một ngưỡng bắt buộc. Chọn thời gian review theo mức rủi ro, chu kỳ nghiệp vụ và mục đích quyền.

## 5. Ví dụ quyền tích lũy xuyên tenant

Minh (usr-42) từng phụ trách tài chính tại tenant **north**, sau đó chuyển sang quản lý nội dung ở **south**.

| Nguồn | Scope | Action | Đánh giá ban đầu |
| --- | --- | --- | --- |
| Role invoice_viewer | north | invoice.read | Có thể không còn nhu cầu |
| Group finance-export | north | invoice.export | Quyền nhạy cảm cần xác minh |
| ACL trực tiếp trên invoice-501 | north / invoice-501 | invoice.update | Dấu vết một sự cố cũ |
| Role content_editor | south | document.update | Có thể là nhu cầu hiện tại |
| Role tenant_admin của user khác | north | tenant.admin | Không thuộc phạm vi review của Minh |

Nếu chỉ xóa role invoice_viewer, Minh có thể vẫn được export qua group và update thông qua ACL trực tiếp. Nếu chỉ kiểm tra role ở south, toàn bộ các quyền tại north bị bỏ sót.

Báo cáo review phải hiển thị **tenant thực của mỗi resource** và membership có hiệu lực của Minh ở tenant đó. **Editor ở south không làm hợp lệ quyền admin tại north.**

## 6. Quy trình rà soát và thu hẹp quyền

~~~mermaid
flowchart TD
    A["Chọn phạm vi review"] --> B["Tổng hợp grant và nguồn gốc"]
    B --> C["Tính effective permissions và xếp mức rủi ro"]
    C --> D["Gửi cho business owner / reviewer"]
    D --> E{"Quyền còn cần thiết?"}
    E -->|"Đúng phạm vi"| F["Keep và xác nhận lại thời hạn"]
    E -->|"Quá rộng"| G["Reduce action / resource / tenant"]
    E -->|"Chỉ cần dùng tạm"| H["Time-bound / JIT"]
    E -->|"Không còn cần"| I["Revoke đúng nguồn cấp"]
    E -->|"Thiếu dữ liệu"| J["Investigate và xử lý theo mức rủi ro"]
    G --> K["Verify qua PDP/PEP"]
    H --> K
    I --> K
    F --> L["Ghi audit và lịch review tiếp"]
    J --> L
    K --> L
~~~

### Bước 1 — Lấy snapshot đáng tin

Ghi thời điểm trích xuất, version role/policy, ACL và membership. Quyền có thể đổi trong lúc review, nên trước khi thực thi kết luận cần so sánh phiên bản hoặc truy vấn lại quyền hiện hành. Không thu hồi theo một bảng cũ mà bỏ qua grant mới đã được phê duyệt.

### Bước 2 — Xếp ưu tiên rủi ro

Ưu tiên grant có hậu quả lớn: **tenant.admin**, **identity.manage**, **policy.update**, **invoice.export**, **secret.read**, **production.deploy**, **resource.delete** và các quyền đọc dữ liệu nhạy cảm.

Không giả định mọi quyền đọc đều rủi ro thấp. Đọc dữ liệu cá nhân, báo cáo tài chính hoặc bí mật có thể nhạy cảm hơn sửa một tài nguyên thử nghiệm.

### Bước 3 — Chọn reviewer đủ thẩm quyền

Người review có thể là business owner, quản lý hệ thống hoặc chủ tài nguyên, có phối hợp của security. Không nên để người đang có đặc quyền nhạy cảm là người **duy nhất tự xác nhận** rằng mình cần giữ đặc quyền đó.

Bản thân hệ thống review phải phân quyền ở server: quyền xem grant, quyền chứng thực, quyền sửa policy và quyền thu hồi là những action khác nhau. Không cấp quyền đọc nội dung tài liệu nhạy cảm chỉ để reviewer xem metadata phân quyền.

### Bước 4 — Đưa ra kết luận cụ thể

| Kết luận | Khi nào phù hợp | Hành động |
| --- | --- | --- |
| **Keep** | Nhu cầu hiện tại có bằng chứng và scope phù hợp | Lưu owner, justification, người duyệt, kỳ review tiếp |
| **Reduce** | Vẫn cần quyền nhưng phạm vi rộng | Giảm action, resource, tenant hoặc hạn mức |
| **Time-bound / JIT** | Chỉ cần cho một thời điểm hoặc sự kiện | Cấp tạm có hạn, phê duyệt và tự thu hồi |
| **Revoke** | Không còn nhiệm vụ hoặc không có cơ sở giữ | Thu hồi đúng nguồn grant, xác minh mất quyền |
| **Investigate** | Thiếu owner, bằng chứng hoặc không rõ ảnh hưởng | Chuyển xử lý; nếu rủi ro cao có thể hạn chế tạm theo chính sách |

Không biến “reviewer chưa phản hồi” thành **mặc định giữ vĩnh viễn**. Phải có quy tắc xử lý quá hạn dựa trên rủi ro và tác động nghiệp vụ. Quyền vận hành thiết yếu có thể cần phương án thay thế trước khi thu hồi.

### Bước 5 — Remediation có kiểm soát

Một principal có thể nhận cùng quyền từ nhiều đường. Cần kiểm tra **effective permissions sau thay đổi**, không chỉ sự tồn tại của một dòng grant.

Với role hoặc group dùng chung, tránh sửa permission toàn cục khi chưa biết có bao nhiêu principal bị ảnh hưởng. Có thể tạo role scope hẹp hơn và chuyển từng workload/user sang role mới. Bảo toàn các nhiệm vụ hợp lệ, đồng thời loại bỏ quyền dư.

### Bước 6 — Verify, audit và đóng đợt review

Sau revoke/reduce, gọi lại PDP hoặc API thực tế với cùng **principal, action, resource, tenant, context**. Xác nhận action không còn được ALLOW; đồng thời kiểm tra những action cần thiết vẫn hoạt động.

Đừng coi một grant được đánh dấu inactive trong DB là bằng chứng đã hoàn tất: token, cache, quyền qua group, session và job có thể vẫn còn hiệu lực. Review kết thúc khi **quyền hiệu lực** đã được kiểm chứng theo chính sách.

## 7. Ví dụ PostgreSQL: phát hiện grant cần review

Giả sử có bảng **authorization_grants** với id, principal_id, tenant_id, action, resource_scope, source_type, created_at, expires_at, active; bảng **grant_usage** có grant_id và last_used_at (được ghi bởi đường thực thi quyền).

Truy vấn PostgreSQL dưới đây lấy **ứng viên** đã quá hạn hoặc lâu không thấy dấu vết sử dụng:

~~~sql
-- Ngưỡng 90 ngày chỉ để minh họa, không tự động thu hồi.
WITH review_candidates AS (
    SELECT
        g.id AS grant_id,
        g.principal_id,
        g.tenant_id,
        g.action,
        g.resource_scope,
        g.source_type,
        g.created_at,
        g.expires_at,
        u.last_used_at,
        CASE
            WHEN g.expires_at IS NOT NULL
                 AND g.expires_at <= CURRENT_TIMESTAMP
                THEN 'expired_but_active'
            WHEN u.last_used_at IS NULL
                 AND g.created_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
                THEN 'no_observed_usage'
            WHEN u.last_used_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
                THEN 'stale_observed_usage'
            ELSE 'other'
        END AS review_reason
    FROM authorization_grants AS g
    LEFT JOIN grant_usage AS u ON u.grant_id = g.id
    WHERE g.active = TRUE
)
SELECT
    grant_id, principal_id, tenant_id,
    action, resource_scope, source_type,
    created_at, expires_at, last_used_at, review_reason
FROM review_candidates
WHERE review_reason <> 'other'
ORDER BY
    CASE WHEN review_reason = 'expired_but_active' THEN 0 ELSE 1 END,
    tenant_id, principal_id, grant_id;
~~~

**Giới hạn:** Truy vấn mới xét grant trực tiếp trong bảng minh họa. Nó chưa phát hiện quyền qua group lồng, role hierarchy, ACL kế thừa, tenant membership, policy ABAC hoặc scope OAuth lưu ở hệ thống khác. Cần hợp nhất các nguồn để có bức tranh quyền hiệu lực.

**last_used_at rỗng không đồng nghĩa chắc chắn chưa dùng.** Có thể telemetry thiếu. Một grant đã hết hạn nhưng vẫn active trong database cũng chưa chắc còn quyền hiệu lực: PDP có thể đã chặn theo expires_at; cần kiểm tra lại qua server.

## 8. Ví dụ TypeScript: sinh ứng viên mà chưa tự thu hồi

Giả sử baseline là tập action được business owner xác nhận là phù hợp với công việc hiện tại tại từng tenant. Hàm dưới đây chỉ tạo **review findings**, không tự thay đổi quyền.

~~~typescript
type Action =
  | "invoice.read"
  | "invoice.export"
  | "invoice.delete"
  | "document.update"
  | "tenant.admin";

type Grant = {
  id: string;
  principalId: string;
  tenantId: string;
  action: Action;
  source: "direct" | "role" | "group" | "object_acl" | "service";
  resourceScope: string;
  expiresAt: Date | null;
  lastUsedAt: Date | null;
  usageCoverage: "complete" | "partial" | "unknown";
  justification: string | null;
};

type ReviewedBaseline = {
  principalId: string;
  allowedActionsByTenant: ReadonlyMap<string, ReadonlySet<Action>>;
};

type ReviewFinding = {
  grantId: string;
  reasons: string[];
  recommendation: "review";
};

function findReviewCandidates(
  grants: readonly Grant[],
  baseline: ReviewedBaseline,
  now: Date,
  staleAfterDays: number
): ReviewFinding[] {
  const threshold = now.getTime() - staleAfterDays * 24 * 60 * 60 * 1000;
  const findings: ReviewFinding[] = [];

  for (const grant of grants) {
    if (grant.principalId !== baseline.principalId) continue;
    const reasons: string[] = [];

    const expected = baseline.allowedActionsByTenant.get(grant.tenantId);
    if (!expected || !expected.has(grant.action)) {
      reasons.push("outside_current_baseline");
    }

    if (grant.expiresAt && grant.expiresAt.getTime() <= now.getTime()) {
      reasons.push("expired_grant");
    }

    if (!grant.justification?.trim()) {
      reasons.push("missing_justification");
    }

    if (
      grant.usageCoverage === "complete" &&
      grant.lastUsedAt &&
      grant.lastUsedAt.getTime() < threshold
    ) {
      reasons.push("stale_observed_usage");
    }

    if (grant.usageCoverage !== "complete") {
      reasons.push("usage_evidence_incomplete");
    }

    if (reasons.length > 0) {
      findings.push({
        grantId: grant.id,
        reasons,
        recommendation: "review"
      });
    }
  }
  return findings;
}
~~~

Ví dụ dùng hàm:

~~~typescript
const baseline: ReviewedBaseline = {
  principalId: "usr-42",
  allowedActionsByTenant: new Map([
    ["south", new Set<Action>(["document.update"])]
  ])
};

const findings = findReviewCandidates(
  grants, baseline, new Date(), 90
);

// findings cần owner xác nhận trước khi remediation.
// KHÔNG tự động chuyển các grant thành inactive ở bước này.
~~~

Code minh họa không xác nhận toàn bộ quyền hiệu lực: chưa tính DENY, ABAC, role hierarchy, group lồng, grant theo từng object và các điều kiện context. Baseline ở mức action/tenant chưa mô tả được resource scope chi tiết. Trong production, cần đối chiếu findings với policy engine và entitlement graph có thẩm quyền.

## 9. Review service principal, JIT và quyền khẩn cấp

### 9.1. Quyền của dịch vụ

Service principal thường có quyền rộng nhưng ít người nhìn thấy. Rà soát cần hỏi:

- Workload nào sử dụng danh tính? Có owner và môi trường production/staging rõ ràng không?
- Service thực sự cần action gì, trên tenant và resource nào?
- Có dùng chung tài khoản quản trị cho nhiều job không?
- Có credential tồn tại lâu, API key không rõ owner hoặc OAuth scope không còn dùng không?
- Có tác vụ ủy quyền thay mặt user không? Quyền của actor service, effective principal và delegated scope còn đúng không?
- Khi thay role hoặc thu hồi grant, token/cache của workload còn hiệu lực bao lâu?

Ví dụ **report-exporter** chỉ cần report.read ở tenant A nhưng được cấp thêm report.delete và tenant.admin qua role dùng chung. Cần chuyển service sang role nhỏ nhất đáp ứng nhiệm vụ, sau đó xác minh job đọc báo cáo còn chạy được và xóa báo cáo bị DENY.

### 9.2. Just-in-time và time-bound

**JIT (just-in-time)** cho phép kích hoạt quyền khi có nhu cầu, sau phê duyệt và trong khoảng thời gian giới hạn. Ví dụ người vận hành chỉ được production.deploy trong cửa sổ phát hành. Hết hạn phải được thực thi bởi PDP/PEP và quy tắc token/cache phù hợp, không chỉ hiển thị trạng thái expired trên giao diện.

### 9.3. Break-glass

**Break-glass** là cơ chế cấp quyền đặc biệt khi xảy ra sự cố, có điều kiện kích hoạt rõ, phạm vi, thời hạn, MFA hoặc kiểm soát tương đương, nhật ký đầy đủ và review sau sự kiện.

Quyền break-glass ít dùng không mặc nhiên là privilege creep. Cần đánh giá **nhu cầu dự phòng, phạm vi quyền, chủ sở hữu, cơ chế kích hoạt và thu hồi**, tránh biến quyền khẩn cấp thành role admin thường trực.

## 10. Thu hồi quyền phải đi qua các lớp thực thi

~~~mermaid
flowchart LR
    A["Revoke được phê duyệt"] --> B["Gỡ đúng grant/group/role"]
    B --> C["Đồng bộ policy và membership"]
    C --> D["Invalidate cache quyết định"]
    D --> E["Xử lý token/session/job còn hạn"]
    E --> F["Verify qua PEP/PDP và audit"]
~~~

| Lớp | Nguy cơ nếu bỏ qua | Biện pháp |
| --- | --- | --- |
| Role/group/ACL | Có đường cấp quyền khác vẫn ALLOW | Tính lại mọi đường cấp và quyền hiệu lực |
| PDP/cache | Kết quả ALLOW cũ vẫn được tái sử dụng | Cache key đầy đủ principal/action/resource/tenant/policy, invalidation/TTL |
| JWT/session | Role hoặc scope cũ còn đến khi token hết hạn | TTL, refresh/revocation, kiểm tra grant hiện hành khi cần |
| Service credential | Workload cũ vẫn xác thực được | Thu hồi credential/grant theo owner, xoay vòng khi cần |
| Tác vụ bất đồng bộ | Job đã xếp lịch tiếp tục dùng quyền cũ | Quy tắc kiểm tra lại quyền hoặc delegation có hạn tại lúc thực thi |
| API phụ | Chặn route chính nhưng download, batch hoặc signed URL còn dùng | Kiểm thử mọi đường truy cập dữ liệu |

Khi thu hồi quyền đồng thời với request ghi, cần xác định thời điểm revoke có hiệu lực và xử lý **TOCTOU** bằng transaction/lock/versioning thích hợp. Khi PDP/PIP không thể xác định quyền, nguyên tắc **fail closed** phải được áp dụng đối với thao tác cần bảo vệ.

## 11. SoD: tổ hợp quyền cũng cần review

**Separation of Duties (SoD)** là nguyên tắc tách những nhiệm vụ có thể xung đột. Mỗi permission riêng lẻ có thể hợp lệ, nhưng kết hợp chúng lại có thể tạo rủi ro mới.

| Tổ hợp | Rủi ro |
| --- | --- |
| vendor.create + payment.approve | Một người có thể tự tạo đối tác và duyệt thanh toán |
| invoice.edit + invoice.approve | Một người có thể chỉnh và duyệt cùng chứng từ |
| policy.edit + policy.publish | Thiếu bước duyệt độc lập trước khi phát hành policy |
| user.grant_admin + self-approve | Người dùng có thể tự mở rộng đặc quyền |

Không có một quy tắc cấm chung cho mọi hệ thống. Một số chính sách cho phép cùng người có hai quyền nhưng **không được thực hiện cả hai action trên cùng resource**. Đây là điều kiện RBAC/ABAC và context cần được xét ở server.

Review privilege creep nên phát hiện **tổ hợp quyền mới** do thêm group, role, thay đổi policy hoặc điều chuyển nhiệm vụ, kể cả khi không có grant nào riêng lẻ trông bất thường.

## 12. Audit, chỉ số và chu kỳ rà soát

Một kết quả review phải trả lời được **ai có quyền, quyền nào, phạm vi gì, nguồn cấp nào, ai xét, quyết định ra sao và đã kiểm tra sau remediation chưa**.

~~~json
{
  "reviewId": "review-2026-q4-017",
  "grantId": "grant-884",
  "principalId": "usr-42",
  "tenantId": "north",
  "action": "invoice.export",
  "source": "group:finance-export",
  "decision": "revoke",
  "reason": "assignment_ended",
  "reviewerId": "usr-70",
  "policyVersion": "v18",
  "remediationStatus": "verified",
  "verifiedDecision": "DENY"
}
~~~

Đây là dữ liệu minh họa. Hồ sơ thật còn cần timestamp, owner, tham chiếu bằng chứng, cách thức remediation và danh tính actor nếu có worker thực thi. Không ghi token, private key, mật khẩu hay nội dung nhạy cảm vào log. Hệ thống review cũng cần phân quyền vì có thể tiết lộ cấu trúc đặc quyền.

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Review coverage | Tỷ lệ grant/principal trong phạm vi đã có kết luận | Chưa phản ánh chất lượng |
| Overdue reviews | Các mục trễ theo lịch kiểm soát | Phân theo risk tier |
| Excess grants confirmed | Số quyền xác nhận vượt nhu cầu | Phụ thuộc chất lượng kiểm kê |
| Remediation completion | Tỷ lệ giảm/thu hồi đã áp dụng và verify | Không tính chỉ thao tác phê duyệt |
| Time-to-revoke | Thời gian từ kết luận đến khi quyền hết hiệu lực | Token/cache có thể khác trạng thái DB |
| Temporary grant expiry success | Grant có hạn thực sự mất quyền sau hạn | Cần kiểm thử qua PEP |

Ngoài chu kỳ cố định dựa trên rủi ro, cần review theo sự kiện: chuyển bộ phận, kết thúc dự án, đổi owner, xóa workload, mở rộng role, phát hiện chia sẻ diện rộng hoặc cấp quyền khẩn cấp. **Chu kỳ review phải phù hợp với nghiệp vụ và rủi ro**, không có số ngày mặc định chung cho mọi tổ chức.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ xem role trực tiếp | Bỏ sót group, ACL, kế thừa | Dựng chuỗi nguồn và tính effective permissions |
| Chỉ hỏi user đang có quyền | Dễ tự xác nhận giữ quyền rộng | Reviewer độc lập là business owner/chủ tài nguyên phù hợp |
| Tự giữ các mục quá hạn | Privilege creep kéo dài | Quy định xử lý quá hạn theo rủi ro |
| Đồng nhất lastUsedAt rỗng với chưa dùng | Thu hồi sai vì thiếu logging | Đánh dấu chất lượng telemetry |
| Gỡ một grant nhưng còn đường cấp khác | Quyền vẫn ALLOW | Tính lại effective permission và kiểm thử |
| Không xét tenant/object | Quyền từ tenant cũ bị bỏ sót | Báo cáo riêng từng tenant và scope |
| Sửa role dùng chung thiếu kiểm tra impact | Nhiều user/service mất quyền hợp lệ | Đánh giá phụ thuộc và triển khai có kiểm soát |
| Chỉ thay trạng thái grant ở database | Token/cache/job còn đặc quyền | Kiểm tra quyền thực thi, xử lý thời hạn hiệu lực |
| Chỉ kiểm tra giao diện | API vẫn cho truy cập trực tiếp | Verify qua server cho mọi action |

## 14. Ma trận kiểm thử

Thiết lập ít nhất hai principal, hai tenant, các role/nhóm, một ACL trực tiếp và một service principal. Kết quả cần được kiểm tra ở backend/PDP/PEP theo chính sách thực tế.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| User đổi bộ phận nhưng role cũ còn active | Bị phát hiện là ứng viên review ngoài baseline |
| User có quyền tại cả tenant A và B | Báo cáo tách riêng phạm vi hai tenant |
| Xóa role trực tiếp nhưng quyền còn qua group | Không coi revoke hoàn tất, vẫn tìm được đường cấp |
| User còn ACL đọc một invoice | ACL cấp đối tượng xuất hiện trong review |
| Role editor được bổ sung quyền delete | Review phát hiện effective permission tăng cho thành viên |
| Service staging có grant production | Đánh dấu phạm vi bất thường và kiểm tra quyền thực |
| Grant ít dùng nhưng log không đầy đủ | Ghi unknown/investigate, không tự kết luận bỏ |
| Grant tạm hết hạn nhưng token còn cũ | Verify hành động theo chính sách thu hồi, không chỉ xem DB |
| Worker thay mặt user có delegated scope cũ | Kiểm tra cả service, user, scope và tenant |
| Sau revoke vẫn tải được file qua URL phụ | Phát hiện đường bypass, chưa đóng review |
| User thiếu quyền access.review gọi API approve | Server phải DENY |
| Role thay đổi trong lúc reviewer đang duyệt | Phát hiện version change và đánh giá lại |
| Đã giảm từ invoice.export xuống invoice.read | Quyền đọc hợp lệ vẫn ALLOW; export phải DENY |

## 15. Bài tập tình huống: dự án kết thúc nhưng quyền còn đó

**Bối cảnh:** Một SaaS có tenant **atlas** và **nova**.

- An (usr-11) hiện là viewer tại nova, trước đây là project_admin tại atlas.
- Group atlas-export cấp report.export; An vẫn nằm trong group dù dự án đã kết thúc.
- An còn ACL document.update trên doc-atlas-90.
- Service sync-worker-prod có tenant_admin tại atlas, nhưng chỉ cần đọc một số tài liệu đồng bộ.
- Role project_editor vừa được thêm document.delete; chưa review lại các thành viên.
- Một kỹ sư được cấp production.deploy để hỗ trợ sự cố, nhưng grant không có thời hạn.

**Câu hỏi:**

1. Những quyền nào cần review? Đã đủ bằng chứng để tự động thu hồi tất cả chưa?
2. Nếu chỉ xóa role project_admin của An tại atlas, các đường quyền nào vẫn có thể tồn tại?
3. Vì sao phải review lại thành viên project_editor dù không ai được gán role mới?
4. Có thể thu hẹp quyền của sync-worker-prod như thế nào?
5. Quyền production.deploy nên chuyển sang hình thức gì?
6. Sau khi thu hồi report.export của An, kiểm chứng kết quả ra sao?

**Gợi ý đáp án:**

1. Role cũ, group export, ACL trực tiếp, role rộng của worker, quyền delete mới và quyền deploy không hạn đều là ứng viên. Muốn kết luận thu hồi phải kiểm tra owner, nhiệm vụ hiện tại, tác động và chính sách, không chỉ dựa vào ngày sử dụng.
2. Membership group atlas-export, ACL doc-atlas-90 hoặc grant gián tiếp khác vẫn có thể tạo ALLOW. Phải tìm đủ nguồn.
3. Permission của role thay đổi làm effective permissions của mọi thành viên tăng mà role assignment không đổi.
4. Thay tenant_admin bằng quyền document.read theo đúng tenant và danh sách tài liệu cần đồng bộ; gắn owner và thời hạn phù hợp; kiểm tra job còn hoạt động.
5. Dùng JIT/time-bound grant có phê duyệt, audit và thu hồi sau cửa sổ tác vụ; break-glass có quy trình riêng.
6. Gỡ grant đúng nguồn, xử lý cache/token/session/job theo chính sách, gọi endpoint export qua PEP với đúng An/tenant/resource để xác nhận DENY; bảo đảm không có đường cấp quyền khác.

## Ghi nhớ

**Review privilege creep là đối chiếu quyền hiệu lực hiện tại với nhiệm vụ hiện tại, tìm đủ nguồn cấp và xác minh kết quả giảm hoặc thu hồi.** Rà soát phải xét **principal, action, resource, context**, RBAC/ABAC, quyền cấp đối tượng, tenant, service principal và phạm vi ủy quyền. Quyền ít dùng là **tín hiệu**; quyết định giữ hay thu hồi cần bằng chứng, owner và phạm vi rõ ràng. Sau thay đổi, phải kiểm thử ở server và tính đến token, cache, job đang chạy. Chỉ khi quyền hiệu lực được xác nhận đúng mục tiêu mới coi remediation hoàn tất.
