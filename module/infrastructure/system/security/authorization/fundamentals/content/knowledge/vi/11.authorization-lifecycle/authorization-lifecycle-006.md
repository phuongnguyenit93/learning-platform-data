# Review permission: rà soát và tái xác nhận quyền truy cập

Một nhân viên chuyển từ nhóm tài chính sang nhóm sản phẩm. Tài khoản của họ vẫn hoạt động và họ có thể đăng nhập bình thường, nhưng các quyền xem báo cáo lương, xuất dữ liệu hóa đơn hoặc quản trị một workspace cũ có thể không còn cần thiết. Nếu không có quy trình kiểm tra lại, quyền được tích lũy theo thời gian và tạo ra rủi ro **quyền vượt nhu cầu thực tế** (*privilege creep*).

**Review permission** là hoạt động rà soát các quyền truy cập đã được cấp để xác định quyền nào vẫn cần thiết, quyền nào cần điều chỉnh và quyền nào phải thu hồi. Đây là một phần của **authorization lifecycle**: yêu cầu quyền → phê duyệt → cấp quyền → sử dụng → **rà soát/tái xác nhận** → thay đổi hoặc thu hồi. Review không chỉ là gửi email hỏi quản lý “có đồng ý không”; nó phải dựa trên danh sách quyền thực tế, ngữ cảnh nghiệp vụ, người chịu trách nhiệm, quyết định có căn cứ và bằng chứng thực thi sau review.

Bài thuộc chương **Authorization lifecycle** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Người học sẽ dùng mô hình **subject – action – resource – context**, RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi tại server, quản lý policy, kiểm toán và kiểm thử lỗ hổng truy cập để xây dựng quy trình review an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **permission review**, kiểm tra authorization cho một request và việc phê duyệt một yêu cầu cấp quyền mới.
- Lập danh mục quyền **được gán** và quyền **thực sự có hiệu lực**, gồm role, group, object grant, tenant membership, service principal và quyền kế thừa.
- Xác định ai được phép rà soát quyền của ai, trong phạm vi tài nguyên/tenant nào, đồng thời áp dụng **separation of duties (SoD)**.
- Xây dựng vòng đời campaign và review item từ tạo phạm vi, chụp dữ liệu, quyết định đến thực thi/kiểm chứng thu hồi.
- Thiết kế API và dữ liệu kiểm toán cho các kết quả **KEEP**, **REVOKE**, **ADJUST** và **ESCALATE** mà không nhầm quyết định review với enforcement.
- Xử lý quyền thay đổi trong lúc review, sai lệch giữa các hệ thống, phiên còn hiệu lực và ngoại lệ khẩn cấp.
- Kiểm thử chéo tenant, IDOR/BOLA, privilege escalation, review tự phê duyệt, race condition và tác vụ thu hồi thất bại.

## 2. Review permission là gì và không phải là gì?

Trong thực hành quản trị quyền, những hoạt động sau có liên quan nhưng không tương đương:

| Hoạt động | Câu hỏi chính | Thời điểm |
| --- | --- | --- |
| **Authentication** | Chủ thể là ai; phiên/token có đáng tin không? | Khi đăng nhập và xử lý request |
| **Authorization evaluation** | Subject có được làm action trên resource trong context hiện tại không? | Khi một request cần bảo vệ được thực thi |
| **Permission request** | Có nên **cấp thêm** quyền mới cho subject không? | Trước khi cấp |
| **Permission review / access recertification** | Quyền **đang tồn tại** có còn cần, đúng và an toàn không? | Theo chu kỳ, theo sự kiện hoặc khi rủi ro thay đổi |
| **Revocation / remediation** | Quyền đã quyết định thu hồi có thực sự bị gỡ bỏ không? | Sau quyết định review hoặc sự kiện thu hồi |
| **Audit** | Ai đã cấp, rà soát, thay đổi, sử dụng quyền và kết quả ra sao? | Xuyên suốt vòng đời |

Ví dụ một người có role `admin` ở tenant A và `viewer` ở tenant B:

- **Evaluation:** Họ có được gọi `member:invite` tại tenant B hay không? Hệ thống trả `DENY` nếu role ở B không cho phép.
- **Review:** Vì sao họ còn role `admin` ở tenant A? Ai chịu trách nhiệm xác nhận? Có cần giảm xuống `editor` hoặc thu hồi hoàn toàn?
- **Remediation:** Sau khi reviewer chọn `REVOKE`, hệ thống có thực sự loại role admin khỏi nguồn cấp quyền và vô hiệu hóa các đường truy cập liên quan hay chưa?

**Quyết định review không phải là quyết định cấp quyền cho từng request.** Một reviewer bấm “giữ quyền” không khiến API bỏ qua PEP/PDP; tương tự, một reviewer bấm “thu hồi” chưa chứng minh quyền đã bị gỡ khỏi database, IAM, cache và phiên hoạt động.

### “Review permission” cũng có thể là một action cần phân quyền

Bản thân chức năng rà soát quyền có thể dùng action như `permission:review` hoặc `access_review:decide`. Người có quyền **xem danh sách review** chưa chắc được **chấp thuận**, **thực thi thu hồi** hoặc **sửa policy**. Cần phân biệt:

- `access_review:read`: xem review item thuộc phạm vi được phân công.
- `access_review:decide`: xác nhận giữ/thu hồi/điều chỉnh theo policy của campaign.
- `access_review:reassign`: chuyển item đến reviewer hợp lệ khác.
- `permission:revoke` hoặc `access_review:remediate`: thực sự thay đổi grant ở hệ thống nguồn.
- `policy:publish`: thay đổi policy có hiệu lực cho nhiều chủ thể, thường là quyền quản trị cao hơn.

Những tên action là **ví dụ**, không phải một bộ chuẩn bắt buộc. Nguyên tắc là quyền **review** không tự động cho phép chỉnh sửa toàn bộ quyền hoặc đổi policy của tenant.

## 3. Xác định chính xác quyền nào cần rà soát

Nếu chỉ xem một cột `role`, reviewer có thể bỏ sót nhiều đường truy cập có hiệu lực. Mô hình đầy đủ nên xét:

| Đối tượng rà soát | Ví dụ | Điều cần xác minh |
| --- | --- | --- |
| **Identity và principal** | `(issuer, sub)`, `user-17`, service account | Danh tính còn hợp lệ, không bị nhầm issuer, còn nhu cầu |
| **Tenant membership** | Member ở tenant A/B | Còn thuộc tenant không; trạng thái active/suspended |
| **Role assignment (RBAC)** | `billing_admin` trong tenant A | Role còn cần không; bao gồm những action nào |
| **Group membership** | `finance-operators` | Quyền gián tiếp qua group có còn hợp lệ không |
| **Direct object grant/ACL** | `document-42:read` | Đúng object, đúng chủ sở hữu, có hết hạn không |
| **Policy/ABAC attributes** | `department=finance`, `clearance=restricted` | Thuộc tính có đúng thực tế, còn đủ điều kiện không |
| **Service principal/workload** | `export-worker` được cấp quyền tenant A | Workload còn tồn tại, scope/credential có tối thiểu không |
| **Delegation/temporary access** | Truy cập thay mặt user, break-glass | Ai ủy quyền; lý do, thời hạn, điều kiện thu hồi |
| **Artifact/access token** | Signed URL, API key, session | Quyền cũ có tiếp tục được dùng qua credential hoặc artifact đã phát hành không |

Một grant có thể được ghi như:

```text
grant = {
  principal: "tp-A-17",
  tenant: "tenant-A",
  action: "document:export",
  resourceScope: "project-7",
  source: "role:analyst",
  status: "ACTIVE",
  expiresAt: null
}
```

Thông tin quan trọng là **nguồn cấp quyền**. Nếu user có `document:export` qua role `analyst`, việc xóa một dòng grant trực tiếp vốn không tồn tại sẽ không thu hồi được quyền. Nếu user đồng thời có quyền qua group và ACL, gỡ role mà bỏ sót group có thể khiến quyền **vẫn có hiệu lực**.

### Assigned permissions khác effective permissions

- **Assigned permission:** quyền được gán trực tiếp hoặc gián tiếp qua membership/role/group/policy.
- **Effective permission:** hành động thực sự có thể được PDP/PEP cho phép sau khi áp dụng mọi điều kiện tenant, đối tượng, ABAC, deny rule và ngữ cảnh.

Ví dụ role `editor` có `document:update` nhưng tài liệu đã `PUBLISHED`: role vẫn được gán, còn policy có thể từ chối cập nhật trên tài liệu ấy. Khi rà soát, cần thể hiện **nguồn grant** và những **điều kiện hạn chế** liên quan; không giả định một role cho phép tuyệt đối trên mọi object.

Một kết quả `DENY` cho một lần evaluation không chứng minh grant là thừa; có thể do trạng thái resource hoặc context khác. Ngược lại, một dòng role tưởng như vô hại có thể tạo nhiều quyền hiệu lực trong các ngữ cảnh khác.

## 4. Khi nào cần review?

Các tổ chức thường kết hợp **review định kỳ** và **review theo sự kiện**:

| Kiểu kích hoạt | Ví dụ | Lý do |
| --- | --- | --- |
| Theo chu kỳ/rủi ro | Rà soát quyền admin, tài chính, export, dữ liệu nhạy cảm theo cadence đã duyệt | Phát hiện privilege creep |
| Chuyển vị trí | Nhân viên đổi nhóm hoặc dự án | Quyền cũ có thể không còn cần |
| Offboarding | Nhân viên rời tổ chức | Thu hồi quyền và credential phù hợp |
| Thay đổi tenant | Chuyển workspace, chấm dứt hợp đồng khách hàng | Ngăn truy cập chéo tenant |
| Thay đổi owner | Tài liệu hoặc project chuyển đơn vị quản lý | Xác nhận ACL và ownership |
| Thay đổi phân loại dữ liệu | Project được nâng lên `CONFIDENTIAL` | Quyền trước đây có thể quá rộng |
| Thay đổi role/policy | Role `analyst` được thêm `data:export` | Quyền hiệu lực của tất cả member có thể thay đổi |
| Phát hiện bất thường | Tài khoản không dùng lâu, credential lộ, xuất dữ liệu bất thường | Review theo mức độ rủi ro và xử lý khẩn cấp |
| Quyền tạm thời sắp hết hạn | `expiresAt` sắp đến hạn | Thu hồi hoặc xin cấp lại có căn cứ |

Không có một chu kỳ cố định phù hợp cho mọi hệ thống. Cadence phải dựa trên độ nhạy cảm dữ liệu, mức độ đặc quyền, yêu cầu tổ chức, thời hạn grant và khả năng phát hiện thay đổi. **Review theo chu kỳ không thay thế thu hồi ngay khi có sự kiện an ninh hoặc offboarding.**

## 5. Các vai trò trong một chiến dịch rà soát

| Vai trò | Trách nhiệm | Ranh giới cần bảo vệ |
| --- | --- | --- |
| **Campaign owner** | Xác định phạm vi, deadline, phương pháp và bằng chứng | Không tự động có quyền sửa mọi grant |
| **Reviewer** | Xác nhận quyền còn cần, đưa ra quyết định và lý do | Chỉ review item được giao; tránh tự phê duyệt |
| **Resource/data owner** | Hiểu nghiệp vụ và mức độ nhạy cảm của tài nguyên | Có thể review quyền trên tài nguyên mình quản lý, không vượt tenant |
| **Manager** | Xác minh người được cấp quyền còn đảm nhiệm vai trò công việc phù hợp | Có thể không hiểu chi tiết policy trên một resource |
| **Security/compliance** | Xác định nguy cơ, SoD, theo dõi ngoại lệ và bằng chứng | Không nên là đường bỏ qua review mặc định |
| **Remediation executor** | Thay đổi role, grant, group hoặc credential ở hệ thống nguồn | Phải có action và quyền thực thi riêng |
| **PAP / policy owner** | Quản trị và phát hành chính sách dùng cho evaluation | Policy-wide changes cần review/approval độc lập |
| **PDP/PEP** | Đánh giá và thực thi quyền tại thời điểm request | Không cấp quyền chỉ vì item mang nhãn “KEEP” |

### Separation of duties (SoD)

Các quy tắc mẫu:

1. Người được rà soát **không tự phê duyệt** quyền đặc quyền của chính họ.
2. Người có khả năng sửa grant trực tiếp không được tự tạo bằng chứng “đã review” không có kiểm chứng.
3. Reviewer chỉ được quyết định item thuộc đúng tenant và đúng phạm vi được ủy quyền.
4. Nếu manager của target không đủ hiểu biết về quyền nhạy cảm, cần thêm resource owner hoặc security reviewer.
5. Quyền quản trị chiến dịch không mặc nhiên được thay thế quyết định của reviewer.

SoD phụ thuộc rủi ro: quyền đọc dữ liệu ít nhạy cảm có thể có quy trình khác quyền thay role admin hay quyền duyệt thanh toán. Nếu cần reviewer thay thế hoặc xử lý ngoại lệ, phải ghi **lý do, người cấp ủy quyền và thời hạn**.

## 6. Luồng review end-to-end

```mermaid
flowchart TD
    A["Kích hoạt campaign theo lịch/sự kiện"] --> B["Xác định tenant, scope, loại quyền, mức rủi ro"]
    B --> C["Thu thập grant + membership + role + ACL + policy version"]
    C --> D["Chuẩn hóa inventory và chụp snapshot"]
    D --> E["Chỉ định reviewer hợp lệ theo tenant/resource"]
    E --> F{"Reviewer có quyền xem và quyết định item?"}
    F -- "Không" --> X["Chặn thao tác; audit"]
    F -- "Có" --> G["Xem bằng chứng, tính cần thiết và rủi ro"]
    G --> H{"Decision"}
    H -- "KEEP" --> K["Ghi bằng chứng, thời hạn review tiếp"]
    H -- "REVOKE / ADJUST" --> I["Tạo remediation task có kiểm soát"]
    H -- "ESCALATE" --> J["Chuyển reviewer/phê duyệt có thẩm quyền"]
    J --> F
    I --> L["Executor xác minh trạng thái hiện hành, áp dụng thay đổi"]
    L --> M{"Quyền đã thay đổi và không còn hiệu lực ngoài dự kiến?"}
    M -- "Không" --> N["FAILED/PENDING; retry, điều tra, không đóng item"]
    M -- "Có" --> O["Đối chiếu effective permissions; lưu evidence"]
    O --> P["Đóng item và campaign khi đủ điều kiện"]
    K --> P
```

### Bước 1 — Chọn phạm vi review

Phạm vi có thể là toàn tenant, một project, nhóm quyền nhạy cảm, tài khoản dormant hoặc service principal có quyền export. Tránh campaign quá rộng mà reviewer không đủ ngữ cảnh đánh giá. Mỗi item nên xác định rõ:

- **Ai** đang có quyền: danh tính có issuer, tenant principal hoặc workload identity.
- **Quyền gì:** role, action, nhóm action hoặc grant cụ thể.
- **Trên đâu:** tenant, project, object hoặc loại tài nguyên.
- **Từ đâu có:** cấp trực tiếp, group, role, policy, delegation hay hệ thống ngoài.
- **Hiệu lực và rủi ro:** thời hạn, trạng thái, classification và dữ liệu sử dụng theo giới hạn riêng tư.

### Bước 2 — Chụp snapshot có thể truy vết

Snapshot giúp reviewer thấy quyền và bằng chứng **tại thời điểm campaign tạo item**. Nên lưu thời điểm thu thập, phiên bản role/policy, ID nguồn và trạng thái grant. Snapshot không phải dữ liệu bất biến về quyền **hiện tại**: giữa lúc review và lúc remediation, grant có thể đã thay đổi hoặc bị thu hồi.

### Bước 3 — Chỉ định reviewer

Người review phải có **quyền trên item**, không chỉ vai trò chung `manager`. Với đối tượng private hoặc tenant khác, họ có thể chỉ được xem **phần thông tin tối thiểu** để đánh giá, không tự có quyền đọc toàn bộ nội dung resource.

### Bước 4 — Đưa ra quyết định có căn cứ

| Kết quả review | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| **KEEP** | Quyền còn cần và vẫn phù hợp phạm vi | Ghi người quyết định, lý do, bằng chứng, ngày review tiếp |
| **REVOKE** | Quyền không còn cần hoặc rủi ro không chấp nhận | Tạo tác vụ thu hồi đúng **nguồn cấp**, xác minh hiệu lực |
| **ADJUST** | Cần thu hẹp role/scope hoặc thời hạn | Đề xuất grant thay thế tối thiểu, thay đổi theo policy và xác minh |
| **ESCALATE** | Reviewer không đủ thẩm quyền hoặc thiếu thông tin | Chuyển cho reviewer có quyền phù hợp, lưu lịch sử |
| **EXCEPTION** (nếu hệ thống hỗ trợ) | Tạm giữ quyền theo ngoại lệ được phê duyệt | Yêu cầu người phê duyệt riêng, thời hạn, bù trừ kiểm soát, audit |

Không nên coi **không phản hồi** là `KEEP` mặc định. Khi hết hạn review, chính sách tổ chức phải định nghĩa rõ là escalation, tạm đình chỉ, thu hồi có kiểm soát hay xử lý khác. Với quyền nguy hiểm, sự im lặng không phải bằng chứng quyền còn cần; tuy nhiên tự động thu hồi quyền vận hành trọng yếu cũng cần đánh giá rủi ro và phương án khôi phục.

### Bước 5 — Remediate và verify

Một quyết định `REVOKE` mới là **ý định thay đổi**. Remediation phải xóa hoặc thu hẹp grant ở hệ thống nguồn; sau đó xác minh không còn đường cấp quyền tương đương. Chỉ đánh dấu `COMPLETED` khi thao tác đã được xác nhận theo hợp đồng, không chỉ khi đã gửi message vào queue.

## 7. Review permission dưới góc nhìn PEP – PDP – PAP – PIP

- **PIP** cung cấp inventory và thuộc tính thực tế: role assignment, group, object ACL, trạng thái member, nguồn grant, tài liệu liên quan. Thuộc tính cần đủ mới và có tenant scope.
- **PDP** quyết định reviewer có được xem/quyết định item và executor có được đổi grant hay không. Nó vẫn đánh giá quyền ứng dụng khi user gọi API sau review.
- **PEP** ở review API chặn truy cập item trái phép và chỉ chuyển các quyết định hợp lệ tới workflow. PEP ở admin/permission service chặn thao tác sửa grant không được phép.
- **PAP** quản trị policy nói chung, gồm quy tắc review hoặc chính sách phân quyền; một thay đổi policy ảnh hưởng rộng hơn việc thu hồi một grant cá nhân.

Review tạo thêm các **resource** mới như `campaign`, `reviewItem` và `remediationTask`. Chúng cũng cần authorization:

```text
subject = reviewer-28 (tenant-A, assignedReviewerOf=item-73)
action  = access_review:decide
resource = item-73 (tenant-A, targetPrincipal=tp-A-17)
context = {campaignStatus: OPEN, deadline, reviewMethod}

ALLOW chỉ khi:
  reviewer được xác thực, membership active trong tenant-A;
  reviewer được phân công item-73 hoặc có quyền delegation hợp lệ;
  item và campaign cùng tenant, đang ở trạng thái cho phép review;
  reviewer không phải target khi policy cấm self-review;
  không có xung đột SoD/ngoại lệ chưa được phê duyệt.
Ngược lại DENY.
```

Việc người review có quyền `access_review:decide` **không tự cấp `permission:revoke`**. Thao tác thu hồi phải được thực thi bởi một principal/service khác có quyền rõ ràng, theo workflow đã duyệt.

## 8. Mô hình dữ liệu cho campaign và review item

Một thiết kế tham khảo:

```text
access_review_campaigns
  id, tenant_id, scope, status, opened_at, due_at, snapshot_at,
  policy_version, created_by

access_review_items
  id, tenant_id, campaign_id, target_principal_id,
  source_grant_id, source_system, resource_scope, permission,
  assigned_reviewer_id, status, snapshot_version, item_version

access_review_decisions
  id, tenant_id, item_id, reviewer_id, decision, reason,
  decided_at, observed_snapshot_version

access_review_remediations
  id, tenant_id, item_id, requested_action, status,
  source_system, execution_attempts, verified_at

access_review_events
  id, tenant_id, campaign_id, item_id, actor_id,
  event_type, timestamp, correlation_id
```

Các bảng trên thể hiện **nghiệp vụ**, không phải một schema bắt buộc. Hệ thống thật có thể tách grant, role assignment, ACL, service credential và approval vào kho riêng; trong một campaign đa hệ thống, review item phải tham chiếu đúng **nguồn cấp** thay vì chỉ lưu chuỗi `permission`.

### Ràng buộc theo tenant ở database

Ví dụ PostgreSQL rút gọn:

```sql
CREATE TABLE access_review_campaigns (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('DRAFT', 'OPEN', 'CLOSED', 'CANCELLED')),
    opened_at TIMESTAMPTZ,
    due_at TIMESTAMPTZ,
    snapshot_at TIMESTAMPTZ NOT NULL,
    policy_version TEXT NOT NULL,
    UNIQUE (tenant_id, id)
);

CREATE TABLE access_review_items (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    campaign_id UUID NOT NULL,
    target_principal_id UUID NOT NULL,
    source_grant_id TEXT NOT NULL,
    assigned_reviewer_id UUID NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('PENDING', 'DECIDED', 'REMEDIATING',
                        'VERIFIED', 'ESCALATED', 'FAILED')),
    item_version BIGINT NOT NULL DEFAULT 1,
    snapshot_version TEXT NOT NULL,
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, campaign_id)
      REFERENCES access_review_campaigns (tenant_id, id)
);

CREATE TABLE access_review_decisions (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    item_id UUID NOT NULL,
    reviewer_id UUID NOT NULL,
    decision TEXT NOT NULL
      CHECK (decision IN ('KEEP', 'REVOKE', 'ADJUST', 'ESCALATE')),
    reason TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (tenant_id, item_id)
      REFERENCES access_review_items (tenant_id, id)
);
```

**Composite foreign key** buộc item và campaign cùng tenant, decision và item cũng cùng tenant. Với production, cần thêm khóa tới principal và reviewer theo tenant, index, trạng thái version, uniqueness của quyết định cuối, kiểm soát retention và cách quản lý nhiều vòng review. Chỉ có foreign key chưa đủ thay kiểm tra quyền ứng dụng.

## 9. Tạo inventory có thể giải thích quyền hiệu lực

Một truy vấn chỉ liệt kê grant trực tiếp chưa phản ánh mọi quyền qua role/group. Bắt đầu bằng một truy vấn có giới hạn tenant:

```sql
SELECT
    g.tenant_id,
    g.principal_id,
    g.grant_id,
    g.action,
    g.resource_scope,
    g.source_type,
    g.source_id,
    g.expires_at
FROM permission_grants AS g
JOIN tenant_principals AS p
  ON p.tenant_id = g.tenant_id
 AND p.principal_id = g.principal_id
WHERE g.tenant_id = :tenant_id
  AND g.status = 'ACTIVE'
  AND p.status = 'ACTIVE';
```

Truy vấn này **chỉ minh họa inventory grant** của một schema giả định. Nó không tính đầy đủ role expansion, group nesting, deny rules, owner-based access, ABAC hoặc quyền được ủy quyền động. Muốn biết quyền hiệu lực, cần:

1. Thu thập nguồn gán trực tiếp và quan hệ group/role.
2. Mở rộng quyền kế thừa theo đúng ngữ nghĩa policy engine, có chặn vòng lặp nếu group lồng nhau.
3. Kết hợp các rule hạn chế, điều kiện ABAC và phạm vi tenant/resource.
4. Hiển thị **explanation/provenance**: quyền này có vì membership/role/grant nào.
5. Nếu dùng PDP để đo quyền hiệu lực, diễn giải kết quả theo **đúng context được hỏi**, không suy rộng từ một lần `PERMIT`.

### Ví dụ nhiều nguồn cấp trùng nhau

Lan có `document:read` thông qua cả role `analyst` và group `project-readers`. Nếu reviewer quyết định thu hồi role `analyst` vì không còn công việc phân tích nhưng quên group, Lan vẫn có `document:read`. Trong hệ thống quyền đa nguồn, review phải xác định **thu hồi nguồn nào** và kiểm tra kết quả cuối cùng, tránh báo cáo sai là “đã xóa quyền”.

Một item nên có trường `sourceGrantId` hoặc identifier tương đương; đối với quyền hiệu lực do nhiều nguồn, workflow có thể tạo nhiều remediation task hoặc yêu cầu reviewer đánh giá toàn bộ nhóm quyền liên quan.

## 10. Ví dụ API: reviewer đưa ra quyết định

Giả sử endpoint:

```http
POST /api/tenants/tenant-A/access-reviews/campaign-5/items/item-73/decide
Authorization: Bearer <valid-token>
Content-Type: application/json
If-Match: "3"

{
  "decision": "REVOKE",
  "reason": "Đã chuyển dự án; không còn cần quyền xuất dữ liệu"
}
```

Server không thể chỉ kiểm `user.role === "manager"` hoặc tin `assignedReviewerId` do client gửi. Nó cần kiểm tenant, campaign, item, reviewer assignment, SoD, trạng thái và version.

### Mã TypeScript minh họa

```ts
type ReviewChoice = "KEEP" | "REVOKE" | "ADJUST" | "ESCALATE";

type ReviewItem = {
  id: string;
  tenantId: string;
  campaignId: string;
  assignedReviewerId: string;
  targetPrincipalId: string;
  sourceGrantId: string;
  snapshotVersion: string;
  itemVersion: number;
  status: "PENDING" | "DECIDED" | "REMEDIATING" |
          "VERIFIED" | "ESCALATED" | "FAILED";
};

type ReviewInput = {
  decision: ReviewChoice;
  reason: string;
  // ADJUST cần một yêu cầu thay đổi đã được validate riêng.
  replacementGrant?: {
    action: string;
    resourceScope: string;
    expiresAt: string | null;
  };
};

async function decideReviewItem(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const campaignId = parseCampaignId(req.params.campaignId);
  const itemId = parseItemId(req.params.itemId);
  const input: ReviewInput = validateReviewInput(req.body);
  const expectedVersion = parseRequiredIfMatch(req.headers["if-match"]);

  const result = await db.transaction(async tx => {
    const reviewer = await tx.principals.findActiveInTenant({
      actorId: actor.id,
      tenantId
    });
    if (!reviewer) throw new ForbiddenError();

    const campaign = await tx.reviewCampaigns.findOneForUpdate({
      id: campaignId, tenantId
    });
    const item: ReviewItem | null = await tx.reviewItems.findOneForUpdate({
      id: itemId, tenantId, campaignId
    });
    if (!campaign || !item) throw new NotFoundError();

    // Không lấy quyền quyết định từ body.
    const canDecide = policy.can(reviewer, "access_review:decide", {
      tenantId, campaign, item
    });
    const isAssigned =
      item.assignedReviewerId === reviewer.id;
    const isSelfReview =
      item.targetPrincipalId === reviewer.id;

    if (!canDecide || !isAssigned || isSelfReview) {
      throw new ForbiddenError();
    }
    if (campaign.status !== "OPEN" || item.status !== "PENDING") {
      throw new ConflictError();
    }
    if (item.itemVersion !== expectedVersion) {
      throw new PreconditionFailedError();
    }

    // Kiểm tra yêu cầu ADJUST không vượt phạm vi reviewer được quyết định.
    validateReplacementGrantForScope(input, reviewer, item);

    // Review decision không trực tiếp sửa quyền trong cùng handler.
    const decision = await tx.reviewDecisions.insert({
      tenantId,
      itemId: item.id,
      reviewerId: reviewer.id,
      choice: input.decision,
      reason: input.reason,
      observedSnapshotVersion: item.snapshotVersion
    });

    const nextStatus = input.decision === "ESCALATE"
      ? "ESCALATED"
      : input.decision === "KEEP" ? "DECIDED" : "REMEDIATING";

    await tx.reviewItems.updateIfVersion({
      id: item.id,
      tenantId,
      expectedVersion,
      status: nextStatus
    });

    // Outbox trong cùng transaction để dispatch remediation bền vững.
    if (input.decision === "REVOKE" || input.decision === "ADJUST") {
      await tx.outbox.insert({
        eventType: "access_review_remediation_requested",
        tenantId,
        campaignId,
        itemId,
        decisionId: decision.id
      });
    }
    return { itemId, decisionId: decision.id, status: nextStatus };
  });

  return res.status(200).json(result);
}
```

Đây là **mã minh họa**; `Request`, `Response`, repository, `policy.can`, validation, transaction và lỗi phụ thuộc framework. Hệ thống thực tế cần xử lý deadline, quyền delegation hợp lệ, SoD đa cấp và re-review của item bị escalation. Đoạn mã quy định **self-review luôn bị cấm** trong ví dụ; nghiệp vụ khác có thể có ngoại lệ nhưng phải được cấp quyền và ghi bằng chứng rõ ràng.

### Vì sao tách quyết định review khỏi thu hồi quyền?

Reviewer có thể được phép **ra quyết định** nhưng không có quyền thao tác trực tiếp trên IAM/ACL. Tách hai bước giúp:

- Bảo đảm quyết định được review có kiểm soát và không vô tình cấp thêm quyền.
- Ghi chính xác ai đã quyết định và service nào thực hiện.
- Retry/remediate an toàn khi connector tới hệ thống nguồn không sẵn sàng.
- Xác minh kết quả thay vì tin rằng gửi một lệnh xóa grant đồng nghĩa hoàn tất.

Với policy có yêu cầu **thu hồi khẩn cấp**, không nhất thiết chờ campaign định kỳ; có thể có một workflow trực tiếp với xác thực/phê duyệt phù hợp. Việc tách responsibility vẫn quan trọng.

## 11. Remediation: thu hồi hoặc điều chỉnh quyền thực sự

Một tác vụ remediation nên thực thi theo trạng thái **hiện hành**, không mù quáng làm theo snapshot. Ví dụ item `item-73` được tạo lúc Lan có role `admin`, nhưng giữa lúc review và xử lý, role đã bị security thu hồi. Worker phải:

1. Đọc task, item và nguồn grant trong **đúng tenant**.
2. Xác minh task/decision đã được tạo hợp lệ, chưa bị hủy hoặc thay thế.
3. Đối chiếu `sourceGrantId`, version/current state; nếu grant đã biến mất thì đánh dấu **already satisfied** sau khi xác minh, không tạo lại.
4. Nếu grant được thay đổi thành quyền khác sau snapshot, xử lý **conflict/re-review** thay vì xóa nhầm một grant mới.
5. Gửi thao tác thu hồi hoặc thu hẹp đến hệ thống có thẩm quyền bằng service principal có quyền tối thiểu.
6. Đọc lại quyền tại nguồn và, khi cần, kiểm tra **effective access** để biết đường truy cập cần thu hồi đã hết.
7. Ghi trạng thái `VERIFIED` chỉ khi bằng chứng xác minh đáp ứng hợp đồng.

### Mã worker minh họa

```ts
async function remediateReviewItem(taskId: string, tenantId: string) {
  // Lease/fencing nhằm tránh hai worker xử lý đồng thời cùng task.
  const task = await remediationTasks.claim({ id: taskId, tenantId });
  if (!task) return;

  const item = await reviewItems.findOne({
    id: task.itemId, tenantId
  });
  if (!item || item.status !== "REMEDIATING") {
    await remediationTasks.markConflict(taskId);
    return;
  }

  const current = await grantSources.getGrant({
    tenantId,
    grantId: item.sourceGrantId,
    sourceSystem: task.sourceSystem
  });

  if (!current) {
    // Grant biến mất: vẫn cần kiểm chứng quyền hiệu lực theo policy.
    await verifyAndCloseIfSatisfied(task, item);
    return;
  }

  if (current.version !== task.expectedGrantVersion) {
    await remediationTasks.markConflict(taskId);
    return; // Không xóa nhầm grant vừa được điều chỉnh.
  }

  if (task.action === "REVOKE") {
    await grantSources.revokeIfVersion({
      tenantId,
      grantId: item.sourceGrantId,
      expectedVersion: current.version,
      idempotencyKey: task.id
    });
  } else {
    await grantSources.replaceWithNarrowGrant(task);
  }

  await verifyAndCloseIfSatisfied(task, item);
}
```

Giả định `task` xuất phát từ quyết định review đã được phê duyệt và service có quyền `permission:revoke`/`permission:adjust` trong tenant. Bản triển khai phải xác minh **tính hợp lệ của task** ở biên đáng tin và xử lý lỗi connector, retries, bảo mật credential, race condition, phiên đã phát hành cũng như audit/outbox. Hàm `replaceWithNarrowGrant` cần hành vi transaction/compensation phù hợp để tránh vừa cấp quyền mới vừa không thu hồi được quyền cũ.

### Thu hồi grant chưa chắc thu hồi mọi cách truy cập

| Nguồn quyền | Cần kiểm tra sau remediation |
| --- | --- |
| Gán role trực tiếp | Role assignment đã bị xóa/thu hẹp |
| Membership group | Group membership có còn cấp lại action không |
| Object ACL | Grant trực tiếp hoặc link chia sẻ đã bị thu hồi |
| Policy ABAC | Thuộc tính `department`/`clearance` còn cấp quyền trong ngữ cảnh khác không |
| Service principal | Credential, token, quyền tenant và scope workload còn hiệu lực không |
| Session/token | Token cũ, cache entitlement và session có được invalidation đúng cam kết không |
| Artifact đã phát | Signed URL/file export đã được phát có còn truy cập được theo TTL không |

Không thể “lấy lại” dữ liệu người dùng đã tải xuống trước khi thu hồi. Do đó, review quyền nhạy cảm phải phối hợp giới hạn dữ liệu xuất, thời gian sống của link và kênh chia sẻ ngay từ trước.

## 12. Snapshot, concurrency và policy thay đổi

Review thường kéo dài nhiều ngày, còn quyền có thể đổi theo từng phút. Một item phải phân biệt:

```text
snapshot:
  role = billing_admin
  grantVersion = 12
  policyVersion = finance-v7

current:
  role = billing_viewer
  grantVersion = 14
  policyVersion = finance-v8
```

Nếu reviewer quyết định `REVOKE billing_admin` từ snapshot, worker không được vô điều kiện xóa toàn bộ `billing_viewer` hiện hành. Phải kiểm tra **nguồn grant**, version, quy tắc mapping và hiệu lực mới.

Các phương pháp:

- **Optimistic concurrency:** `If-Match`/`item_version` để ngăn hai reviewer ghi đè quyết định của nhau.
- **Conditional update / compare-and-swap:** chỉ đổi đúng grant nếu version/ID còn khớp.
- **Event-driven reconciliation:** khi grant thay đổi, item được gắn trạng thái `STALE`/`NEEDS_REVIEW` hoặc tạo snapshot mới.
- **Policy/version awareness:** đánh giá lại tác động nếu role definition hoặc policy gốc thay đổi.
- **Idempotency:** replay event hoặc retry không được thu hồi hai lần thành lỗi hoặc vô tình cấp lại quyền.

Một campaign có thể đóng khi tất cả item đã được quyết định, nhưng để tuyên bố **remediation hoàn tất**, phải tách số item đã quyết định khỏi số item có quyền đã được xác minh thay đổi. Không gộp hai loại tiến độ thành một chỉ số “100% complete”.

## 13. Review quyền ở hệ thống nhiều tenant

Trong SaaS multi-tenant, Lan có thể vừa là `admin` tại tenant A, vừa là `viewer` tại tenant B. Reviewer của A không được tự xem, quyết định hoặc thu hồi quyền của Lan tại B.

Ví dụ request:

```http
POST /api/tenants/tenant-A/access-reviews/campaign-5/items/item-B-9/decide
```

PEP phải tải item với **tenantId AND campaignId AND itemId**. Nếu item thật thuộc B, không được trả owner/resource metadata B; response có thể dùng `404` theo chính sách ẩn sự tồn tại.

```sql
SELECT i.id, i.target_principal_id, i.assigned_reviewer_id,
       i.status, i.item_version
FROM access_review_items AS i
JOIN access_review_campaigns AS c
  ON c.tenant_id = i.tenant_id
 AND c.id = i.campaign_id
WHERE i.id = :item_id
  AND i.tenant_id = :tenant_id
  AND i.campaign_id = :campaign_id
  AND c.status = 'OPEN';
```

Các quy tắc cần giữ:

1. Reviewer có membership active hoặc được ủy quyền rõ ràng trong tenant.
2. Reviewer được giao item hoặc được cấp quyền thay thế đúng phạm vi.
3. Item, campaign, target principal, grant và resource scope liên kết **cùng tenant**, trừ trường hợp quyền xuyên tenant được thiết kế/kiểm soát riêng.
4. Cache, audit, event, object storage và batch API đều phải gắn tenant.
5. Service executor có quyền tối thiểu; một service nội bộ không mặc định là super admin của mọi tenant.

**Tenant isolation là điều kiện bắt buộc của review**, không chỉ của API đọc dữ liệu nghiệp vụ.

## 14. Kiểm toán và bằng chứng review

Một cuộc review có ích khi sau này có thể trả lời: *Ai đã nhìn thấy tập quyền nào? Ai quyết định giữ/thu hồi? Dựa trên căn cứ gì? Lệnh thu hồi đã thực thi ở đâu và có được xác minh không?*

Sự kiện ví dụ:

```json
{
  "eventType": "access_review_decision_recorded",
  "tenantId": "tenant-A",
  "campaignId": "campaign-5",
  "itemId": "item-73",
  "targetPrincipalId": "tp-A-17",
  "sourceGrantId": "grant-A-98",
  "reviewerPrincipalId": "tp-A-28",
  "decision": "REVOKE",
  "reasonCode": "ROLE_NO_LONGER_REQUIRED",
  "snapshotVersion": "grants-snapshot-2026-11",
  "itemVersion": 3,
  "correlationId": "req-a351"
}
```

### Bằng chứng cần giữ

| Loại | Nội dung |
| --- | --- |
| **Scope evidence** | Tiêu chí chọn campaign, tenant, loại quyền, thời điểm |
| **Snapshot/provenance** | Nguồn dữ liệu, grant ID, role/group, policy version, thời điểm thu thập |
| **Reviewer evidence** | Người được giao, căn cứ phân công, ủy quyền thay thế nếu có |
| **Decision evidence** | Người quyết định, kết quả, lý do, thời điểm, version item |
| **Remediation evidence** | Executor, task ID, kết quả connector, version grant trước/sau |
| **Verification evidence** | Quyền hiệu lực sau thay đổi, kết quả đánh giá hoặc truy vấn nguồn |
| **Exception evidence** | Người phê duyệt, lý do, thời hạn, biện pháp kiểm soát bù trừ |

Audit và snapshot có thể chứa dữ liệu cá nhân/nhạy cảm. Phải có giới hạn truy cập, thời hạn lưu giữ, chống sửa trái phép và cơ chế giảm thiểu dữ liệu. Không log password, token, API key, secret, nội dung tài liệu riêng tư hoặc toàn bộ danh sách quyền nhạy cảm vào nơi không kiểm soát.

**Audit không thay thế enforcement.** Dù log ghi `REVOKE`, PEP phải thực sự chặn quyền theo grant/policy hiện hành.

## 15. Những rủi ro và lỗi thiết kế phổ biến

| Lỗi | Kịch bản | Phòng ngừa |
| --- | --- | --- |
| **Review chỉ dựa trên role name** | Reviewer xác nhận “viewer” nhưng bỏ sót quyền export qua group | Inventory effective access và nguồn grant |
| **Tự review quyền đặc quyền** | Admin giữ lại role admin của chính mình | SoD, reviewer độc lập, escalation |
| **BOLA trên review item** | Đổi `itemId` để duyệt quyền user khác | PEP lọc tenant, campaign, assigned reviewer |
| **Cross-tenant review** | Reviewer A truy cập item B | Tenant-bound lookup và authorization |
| **Đánh dấu hoàn tất trước khi revoke** | Queue lỗi nhưng item hiển thị “đã thu hồi” | Trạng thái remediation riêng, verify thực tế |
| **Quyền kế thừa bị bỏ sót** | Gỡ role nhưng group vẫn cấp lại quyền | Recompute effective access, provenance |
| **Snapshot stale** | Xóa nhầm grant đã được thay đổi hợp lệ | CAS/version, conflict và re-review |
| **KEEP do không phản hồi** | User giữ quyền vì reviewer bỏ sót deadline | Escalation/expiry theo policy, không tự chấp thuận |
| **Review không đủ ngữ cảnh** | Reviewer bấm giữ tất cả vì không biết resource | Resource owner, giải thích action/scope/risk |
| **Tạo grant mới qua ADJUST** | Reviewer tự mở rộng quyền với payload tự đặt | Validate replacement không vượt scope và approval riêng |
| **Review service có quyền toàn cục** | Workload sai tenant làm mất quyền hàng loạt | Least privilege, tenant scoping, audit |
| **Credential vẫn hoạt động** | Grant xóa nhưng token/session/API key cũ còn quyền | Revocation strategy và kiểm chứng sau thu hồi |
| **Lộ metadata qua báo cáo** | Reviewer xem quyền tài liệu bí mật không thuộc phạm vi | Field-level visibility và export authorization |
| **Policy drift** | PAP đổi rule sau review, lại cấp quyền hiệu lực | Review triggered by policy changes, phiên bản hóa |
| **Không đóng vòng điều tra** | Remediation FAILED tồn tại mãi không có owner | SLA, alerts, escalation và reconciliation |

### Không đồng nhất “không sử dụng” với “không cần”

Log truy cập có thể giúp ưu tiên quyền dormant, nhưng không đủ để kết luận thu hồi tự động trong mọi tình huống: một quyền chỉ dùng khi có sự cố hiếm gặp có thể vẫn cần. Ngược lại, “đã sử dụng tuần trước” không chứng minh quyền hợp lý. Review phải dựa trên nhiệm vụ hiện hành, phân tách trách nhiệm, mức độ nhạy cảm, nguồn cấp và chính sách tổ chức.

## 16. Ma trận kiểm thử Review permission

Chuẩn bị:

- Tenant A có Lan (`editor` và quyền export project A1), Minh (reviewer được giao item của Lan), Hòa (review manager).
- Tenant B có user và item độc lập; Minh không có quyền tại B.
- Lan được cấp `document:read` qua cả role `analyst` và group `project-readers`.
- Một service principal `exporter-A` có quyền tạm thời trong tenant A.
- Campaign `C-A` đang `OPEN`, item `I-A` có `itemVersion=3`.

| Ca kiểm thử | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Đúng reviewer | Minh quyết định `KEEP` cho I-A trong A | Ghi decision/evidence, không tự thay đổi grant |
| Sai reviewer | User khác không được giao POST decide | `DENY`; không có decision mới |
| Self-review | Lan cố review item của chính mình khi policy cấm | `DENY`; không có side effect |
| Cross-tenant | Minh đổi URL sang item tenant B | Không thấy/sửa item hoặc metadata B |
| Sai campaign | `itemId` đúng nhưng `campaignId` sai | Không quyết định được |
| Campaign đóng | Reviewer quyết định khi `C-A=CLOSED` | Từ chối/xung đột; không tạo remediation |
| Concurrent review | Hai request cùng `If-Match: "3"` | Chỉ một quyết định thắng version, request còn lại conflict |
| REVOKE hợp lệ | Minh chọn thu hồi role `analyst` | Tạo remediation task, audit đầy đủ |
| Worker lỗi | Connector IAM timeout | Item chưa VERIFIED, retry/escalate theo policy |
| Grant biến mất trước khi worker chạy | Source grant không còn tồn tại | Không tạo lại; verify quyền hiệu lực rồi đóng phù hợp |
| Grant thay đổi giữa review/execute | Source grant version khác snapshot | Không xóa mù; conflict/re-review |
| Quyền qua group còn tồn tại | Xóa role nhưng group vẫn cho read | Verification phát hiện effective permission còn |
| ADJUST tăng quyền | Replacement grant rộng hơn quyền reviewer được quyết định | Từ chối hoặc yêu cầu luồng cấp quyền riêng |
| Quyền expired | Grant đã hết hạn trước lúc review | Phản ánh hiện trạng; không giữ như quyền active |
| Service principal | Review workload `exporter-A` | Kiểm tra owner, scope, tenant, credential |
| User bị offboard | Membership đã bị vô hiệu | Không dựa vào lịch review để trì hoãn thu hồi |
| Reviewer mất quyền | Minh bị rút role reviewer giữa lúc campaign chạy | Request mới không được quyết định |
| Metadata private | Reviewer xem item không thuộc phạm vi resource | Không lộ tên tài liệu, owner hoặc role nhạy cảm |
| Duplicate queue message | Worker nhận remediation event nhiều lần | Idempotent; không tạo grant/side effect sai |
| Audit | KEEP/REVOKE/ADJUST/FAILED | Log actor, item, tenant, version, quyết định và kết quả phù hợp |

### Kiểm thử theo bất biến

Một bộ test có thể xây dựng từ các bất biến:

```text
Invariant 1:
  Reviewer không có quyền trên item
  => không thể thay đổi decision của item.

Invariant 2:
  Item.tenantId != request.tenantId
  => không trả chi tiết hoặc thực hiện thay đổi.

Invariant 3:
  decision = REVOKE và remediation chưa được verify
  => KHÔNG được đánh dấu "quyền đã thu hồi".

Invariant 4:
  sourceGrant.version đổi sau snapshot
  => không mutate nguồn theo ý định snapshot cũ một cách mù quáng.

Invariant 5:
  effectivePermission vẫn được cấp bởi nguồn khác
  => không tuyên bố toàn bộ quyền đã bị thu hồi.
```

Ngoài HTTP status, hãy kiểm tra **decision record, grant tại hệ thống nguồn, effective access qua PDP/PEP, cache/session theo hợp đồng, queue/outbox và audit**. Một API trả `403` nhưng đã ghi decision trước khi kiểm tra quyền vẫn không an toàn.

## 17. Đo lường và vận hành

Chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số item được rà soát / tổng item | Tiến độ reviewer đưa ra quyết định |
| Tỷ lệ `KEEP / REVOKE / ADJUST / ESCALATE` | Mức thay đổi quyền và nhu cầu hỗ trợ |
| Số item quá hạn | Nguy cơ không có xác nhận đúng kỳ |
| Số remediation `PENDING/FAILED/VERIFIED` | Phân biệt quyết định với thực thi |
| Thời gian từ quyết định `REVOKE` đến xác minh | Độ trễ xử lý quyền |
| Số grant không có owner/reviewer hợp lệ | Lỗ hổng governance |
| Số permission còn hiệu lực sau remediation | Chỉ báo quyền kế thừa hoặc cache/credential chưa thu hồi |
| Tỷ lệ quyền đặc quyền có exception quá hạn | Rủi ro giữ quyền không có căn cứ |

Tránh tối ưu “review hoàn thành 100%” bằng cách cho reviewer bấm giữ hàng loạt mà không hiểu quyền. Một chương trình review hiệu quả phải theo dõi **chất lượng quyết định và mức giảm rủi ro**, không chỉ tốc độ đóng item.

## 18. Checklist triển khai

- Có phân biệt review quyền đã cấp, kiểm tra authorization tại request và phê duyệt quyền mới không?
- Inventory có bao gồm **tenant, direct grant, role, group, ACL, service principal, delegation** và nguồn quyền không?
- Có mô hình **assigned vs effective permissions** và tránh khẳng định thu hồi chỉ từ một nguồn không?
- Reviewer có được phân công đúng tenant/resource, không tự review quyền đặc quyền, có quyền quyết định phù hợp không?
- Campaign/item có snapshot/version, deadline, trạng thái và quy trình escalation rõ ràng không?
- Các quyết định KEEP/REVOKE/ADJUST có lý do, bằng chứng và phạm vi phù hợp không?
- Có tách quyền `access_review:decide` với quyền `permission:revoke` và `policy:publish` không?
- Remediation có dùng source grant ID, conditional update, idempotency, retries và verify sau thay đổi không?
- Có xử lý quyền đổi giữa snapshot và thời điểm remediation, kể cả role/policy version mới không?
- Có thu hồi token/cache/session và artifact tương ứng theo cam kết bảo mật không?
- API item/list/export/audit có bảo vệ **tenant, object, field, reviewer assignment** không?
- Có ghi audit người quyết định, nguồn grant, executor và **kết quả thực tế** không?
- Có test BOLA, cross-tenant, self-review, race condition, stale grant, inherited permission và remediation failure không?

## Tổng kết

**Review permission** là bước rà soát và tái xác nhận quyền **đang tồn tại** trong authorization lifecycle. Để review có giá trị, hệ thống phải biết **ai đang có quyền gì, trên tenant/resource nào, quyền đến từ nguồn nào và có còn hợp lệ trong ngữ cảnh hiện tại không**. Reviewer cần quyền riêng và nguyên tắc **separation of duties**; các quyết định **KEEP/REVOKE/ADJUST** phải có căn cứ, còn việc thu hồi phải được thực thi và **xác minh quyền hiệu lực sau thay đổi**. Khi kết hợp inventory đáng tin, chính sách RBAC/ABAC, object/tenant authorization, transaction chống race condition, audit và kiểm thử, quy trình review giúp duy trì **least privilege** theo thời gian mà không nhầm một thao tác “đánh dấu đã rà soát” với bảo vệ quyền truy cập thực tế.
