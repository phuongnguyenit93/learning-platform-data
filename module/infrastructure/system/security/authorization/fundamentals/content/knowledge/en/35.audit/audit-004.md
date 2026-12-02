# Audit policy change: Kiểm toán thay đổi chính sách phân quyền

## 1. Vì sao thay đổi policy phải được kiểm toán?

Một chính sách phân quyền quyết định **ai được làm gì, trên tài nguyên nào, trong ngữ cảnh nào**. Chỉ một dòng cấu hình sai có thể mở quyền đọc dữ liệu của toàn tenant, tăng hạn mức phê duyệt hoặc cho phép người dùng cấp quyền quản trị cho chính mình. Vì vậy, hệ thống cần có khả năng trả lời không chỉ câu hỏi “Ai đã truy cập tài liệu?” mà còn câu hỏi **“Ai đã thay đổi quy tắc khiến lượt truy cập đó được cho phép?”**.

Ví dụ, ngày thứ Hai chỉ role `FINANCE_MANAGER` được phép duyệt giao dịch trên 100 triệu đồng. Ngày thứ Ba, một thay đổi policy mở hành động `payment.approve` cho role `FINANCE_VIEWER`. Từ ngày thứ Ba, các quyết định cấp quyền có thể hợp lệ theo **policy đang chạy**, nhưng thay đổi policy lại có thể trái với quy trình phê duyệt của tổ chức. Nếu chỉ ghi log các request bị từ chối hoặc được cho phép, người điều tra rất khó tái hiện nguyên nhân thay đổi quyền.

**Audit policy change** là việc thu thập và bảo vệ bằng chứng về **vòng đời sửa đổi chính sách**: ai yêu cầu, sửa những gì, tại sao, ai kiểm tra và phê duyệt, phiên bản nào được triển khai, khi nào bắt đầu có hiệu lực, có rollback hay không và kết quả thực tế ra sao. Phạm vi bao gồm cả lần thử thay đổi thất bại, nếu cần cho phát hiện lạm dụng.

Bài học thuộc chương **Audit** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nó gắn kết mô hình chủ thể – hành động – tài nguyên – ngữ cảnh, RBAC, ABAC, ACL cấp đối tượng, tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

Sau bài này, người học có thể:

- Phân biệt thay đổi chính sách với quyết định cấp quyền tại runtime và thay đổi quyền cấp cho chủ thể/tài nguyên.
- Thiết kế luồng đề xuất – kiểm tra – phê duyệt – xuất bản – kích hoạt – rollback có bằng chứng kiểm toán.
- Xây audit event theo cấu trúc, gắn với actor, policy ID, version, diff, lý do và phạm vi ảnh hưởng.
- Bảo vệ toàn vẹn, độ bền, khả năng truy vết và quyền đọc audit trail.
- Phát hiện thay đổi nguy hiểm như mở quyền trên tenant khác, thay đổi `default deny` hoặc nâng quyền người phê duyệt.
- Kiểm thử cả quyền sửa policy, phê duyệt độc lập, tính nhất quán khi triển khai và tái hiện lịch sử.

## 2. Phân biệt các loại thay đổi liên quan quyền truy cập

Không phải mọi thay đổi quyền truy cập đều là một **policy definition change**. Tuy nhiên, tất cả các thay đổi có thể ảnh hưởng quyền đều cần mức kiểm toán phù hợp.

| Loại sự kiện | Ví dụ | Điều cần audit |
| --- | --- | --- |
| **Policy definition change** | Thêm rule cho role `EDITOR` được `document.export` | Trước/sau, policy ID, version, người yêu cầu, phê duyệt |
| **Policy configuration change** | Đổi hạn mức duyệt từ 100 lên 500 triệu | Giá trị cũ/mới, đơn vị, phạm vi, thời điểm có hiệu lực |
| **Role/permission mapping change** | Gắn permission `user.delete` cho role `SUPPORT` | Vai trò, permission, người sửa, tenant/scope |
| **Role/membership assignment change** | Cấp role `ADMIN` cho An ở tenant Acme | Chủ thể được cấp, role, scope, người cấp, hạn sử dụng |
| **Object ACL change** | Chia sẻ tài liệu `D41` cho Bình | Resource, grantee, permission, người thực hiện |
| **Policy engine/deployment change** | Đưa policy bundle v12 lên PDP | Bundle hash, môi trường, người/công cụ triển khai, kết quả |
| **Emergency override** | Cấp quyền break-glass tạm thời | Lý do, người chịu trách nhiệm, TTL, quyền cấp, thời điểm thu hồi |

Ví dụ, thay đổi nội dung rule `document.read` là thay đổi **định nghĩa policy**; cấp `document.read` cho một user thông qua ACL là thay đổi **grant**. Cả hai đều có thể dẫn đến quyền mới nhưng có cách phục hồi, phê duyệt và kiểm toán khác nhau. Nếu sử dụng chung kênh audit, event phải ghi rõ `change_type`.

Ngoài ra cần phân biệt **policy change** với **authorization decision**:

~~~text
Policy change:
  actor=security-admin action=policy.publish resource=policy/document-access
  version=v12 outcome=ACTIVATED

Authorization decision:
  subject=user-17 action=document.read resource=document/41
  policy_version=v12 decision=ALLOW
~~~

Dấu vết thứ nhất cho biết chính sách v12 đã trở thành chính sách có hiệu lực. Dấu vết thứ hai cho biết một quyết định cụ thể được tính theo v12. Nối hai loại sự kiện bằng `policy_id` và `policy_version` là chìa khóa để điều tra thay đổi quyền.

## 3. Threat model: vì sao audit policy change khó?

Những mối đe dọa thường gặp bao gồm:

1. **Nâng quyền trái phép:** user có quyền chỉnh một rule nhỏ nhưng lợi dụng API để mở quyền `role.grant`, `payment.approve` hoặc `document.export`.
2. **Tự phê duyệt:** người đề xuất dùng tài khoản/role khác trong cùng danh tính để vượt quy tắc hai người.
3. **Bỏ qua quy trình:** thay file policy trực tiếp lên production, sửa database hoặc gọi API publish ẩn mà không qua review.
4. **Thay đổi không được nhìn thấy:** audit chỉ ghi `policy.updated`, không ghi before/after hoặc policy version; không thể tái hiện đã thay gì.
5. **Mạo danh actor:** log ghi service account deploy mà bỏ mất người thật đã ra yêu cầu.
6. **Xóa hoặc sửa dấu vết:** người có quyền thay policy đồng thời có quyền xóa audit event.
7. **Khác biệt giữa ý định và hiệu lực:** policy đã được approve nhưng không đến mọi PDP; một số region vẫn chạy version cũ.
8. **Rollback khó truy vết:** trả lại nội dung cũ nhưng ghi đè lịch sử v12, làm mất bằng chứng policy đã từng có hiệu lực.
9. **Rò rỉ thông tin qua log:** diff chứa mật khẩu, đường dẫn bí mật, điều kiện bảo mật nội bộ hoặc dữ liệu cá nhân.
10. **Phụ thuộc quá mức vào CI:** Git có commit hợp lệ nhưng endpoint runtime vẫn cho phép policy change không qua CI.

Một mục tiêu thiết kế là: **mọi đường thay đổi policy có hiệu lực phải tạo được chuỗi bằng chứng đáng tin cậy từ yêu cầu đến kích hoạt thực tế**. Cần kiểm soát cả giao diện quản trị, API, CLI, CI/CD, migration, tác vụ nền và emergency path.

## 4. Mô hình vòng đời thay đổi policy

Một luồng điển hình có thể biểu diễn:

~~~mermaid
flowchart TD
  A[Đề xuất thay đổi] --> B[Kiểm tra quyền người đề xuất]
  B --> C[Thẩm định cú pháp và impact]
  C --> D{Có cần phê duyệt độc lập?}
  D -- Có --> E[Review và approval]
  D -- Không --> F[Tạo phiên bản bất biến]
  E --> G{Được phê duyệt?}
  G -- Không --> R[REJECTED + audit]
  G -- Có --> F
  F --> H[Publish policy bundle]
  H --> I[Triển khai đến PDP/PEP]
  I --> J{Xác nhận đã kích hoạt?}
  J -- Có --> K[ACTIVE + audit]
  J -- Một phần/lỗi --> L[FAILED hoặc PARTIAL + alert]
  K --> M{Cần rollback?}
  M -- Có --> N[Tạo phiên bản mới và triển khai rollback]
  N --> I
~~~

Không phải mọi tổ chức cần cùng số cấp duyệt. Một chỉnh sửa mô tả không ảnh hưởng quyền có thể theo quy trình nhẹ hơn; thay đổi cấp quyền quản trị, tắt deny rule hoặc nới hạn mức giao dịch nhạy cảm thường cần review độc lập.

Một trạng thái gợi ý:

| Trạng thái | Ý nghĩa | Audit nên ghi |
| --- | --- | --- |
| `DRAFT` | Bản đề xuất chưa có hiệu lực | Người tạo, phiên bản base, lý do |
| `VALIDATED` | Đã qua kiểm tra cú pháp/chính sách tự động | Kết quả validator, test, impact |
| `PENDING_APPROVAL` | Đang chờ người đủ thẩm quyền | Phạm vi yêu cầu, approver hợp lệ |
| `APPROVED` | Đã được chấp thuận, chưa chắc triển khai | Người duyệt, digest bản đã duyệt |
| `PUBLISHED` | Bundle sẵn sàng được tải | Bundle ID/digest, môi trường |
| `ACTIVATED` | PDP/PEP xác nhận version có hiệu lực | Thời gian và phạm vi activation |
| `REJECTED` | Đề xuất bị từ chối | Mã lý do, người từ chối |
| `FAILED/PARTIAL` | Publish hoặc rollout gặp sự cố | Phạm vi bị ảnh hưởng, hành động khắc phục |
| `ROLLED_BACK` | Một phiên bản mới phục hồi hành vi cũ | Version nguồn, version rollback |

**Approval không đồng nghĩa activation.** Khi điều tra một quyết định cấp quyền tại thời điểm T, phải dùng version thực sự có hiệu lực ở điểm thực thi tại T, không chỉ version mới nhất đã được phê duyệt.

## 5. Kiểm soát quyền thay đổi chính policy

API quản lý policy cũng là một tài nguyên cần phân quyền theo mô hình **subject – action – resource – context**.

~~~text
authorize(
  subject = admin_user_or_ci_service,
  action = policy.create | policy.edit | policy.approve | policy.publish,
  resource = policy_id + tenant_id + environment + scope,
  context = change_type + risk + approval_state + session_assurance
)
~~~

Ví dụ một người có quyền chỉnh rule của tenant Acme không tự động có quyền thay global policy hoặc policy của Beta. Một người có thể được phép tạo nháp nhưng không được tự approve hoặc publish.

| Action | Điều kiện ví dụ |
| --- | --- |
| `policy.view` | Thành viên phù hợp và quyền đọc metadata policy |
| `policy.edit` | Được giao quản trị policy trong tenant/scope cụ thể |
| `policy.approve` | Vai trò approver, không phải người đề xuất, đủ cấp phê duyệt |
| `policy.publish` | Bundle đã được duyệt, digest khớp, môi trường/scope cho phép |
| `policy.rollback` | Có quyền vận hành và rollback target hợp lệ |
| `audit.policy.read` | Được phép xem lịch sử thay đổi theo phạm vi và mục đích |
| `audit.policy.export` | Quyền riêng để xuất dữ liệu kiểm toán nhạy cảm |

RBAC xác định nhóm role có thể thực hiện action. ABAC xét môi trường, tenant, giờ, rủi ro, mức độ thay đổi, trạng thái nhân sự và yêu cầu xác thực tăng cường. Quyền cấp theo object/tenant giới hạn chính sách cụ thể. **Separation of duties** (SoD) ngăn một người tự đề xuất – tự duyệt – tự xóa dấu vết.

Không tin `actorId`, `role`, `tenantId`, `approvedBy` hoặc `policyVersion` do client tự khai trong body. Server đối chiếu danh tính đã xác thực, membership, quyền hiện hành và phiên bản tồn tại thật.

## 6. Những thông tin audit event phải trả lời được

Một audit record tốt giúp người điều tra trả lời các câu hỏi:

- **Who:** ai thực hiện, ai đề xuất, ai phê duyệt, service account nào triển khai?
- **What:** chính sách nào, loại thay đổi gì, rule nào, trước/sau như thế nào?
- **Where:** tenant, namespace, môi trường, cluster, region, PDP/PEP nào?
- **When:** khi nào yêu cầu, phê duyệt, publish và thực sự có hiệu lực?
- **Why:** change ticket, lý do, risk assessment hay incident reference nào?
- **How:** nguồn thay đổi từ UI, API, CLI, Git/CI, migration hoặc emergency?
- **Outcome:** thay đổi được chấp thuận, bị từ chối, áp dụng thành công, áp dụng một phần, đã rollback?
- **Evidence:** policy digest/version, approval reference, commit ID, kết quả validation và trace/correlation ID.

Schema đề xuất:

| Field | Ý nghĩa |
| --- | --- |
| `schema_version` | Phiên bản hợp đồng event |
| `event_id` | ID duy nhất, hỗ trợ deduplicate |
| `event_type` | `policy.change_requested`, `policy.change_approved`, `policy.activated`... |
| `occurred_at` | Thời điểm phát sinh tại nguồn, ISO 8601 UTC |
| `actor.id`, `actor.type` | User, service, automation; từ định danh đã xác thực |
| `on_behalf_of` | Người hoặc yêu cầu nghiệp vụ khởi tạo thay đổi qua service |
| `policy.id`, `policy.scope` | Chính sách đích và phạm vi tenant/global |
| `environment`, `region` | Nơi thay đổi có hiệu lực |
| `change_id`, `request_id`, `trace_id` | Liên kết các bước cùng thay đổi |
| `base_version`, `candidate_version` | Phiên bản gốc và ứng viên |
| `before_digest`, `after_digest` | Dấu vân tay bản chính sách trước/sau |
| `change_summary` / `diff_ref` | Tóm tắt an toàn hoặc tham chiếu bản diff được bảo vệ |
| `approval_ref` / `approver_ids` | Bằng chứng người duyệt độc lập |
| `reason_code` / `ticket_ref` | Lý do và yêu cầu thay đổi |
| `decision`, `outcome` | ALLOW/DENY/ERROR và kết quả nghiệp vụ |
| `policy_engine_version` | Phiên bản engine/evaluator nếu ảnh hưởng ngữ nghĩa |
| `effective_at` | Thời gian hiệu lực thực tế khi đã xác nhận |

Không phải mọi event có đầy đủ các trường: event đề xuất có `candidate_version` nhưng chưa có `effective_at`; event từ chối không được giả định có `after_digest` đã triển khai. Trường absent/null nên có nghĩa rõ ràng trong schema.

## 7. Ví dụ event đề xuất và kích hoạt

Giả sử policy `document-access` của Acme có một rule:

~~~yaml
policy_id: document-access
tenant: acme
rules:
  - id: EXPORT_01
    effect: allow
    action: document.export
    roles: [FINANCE_MANAGER]
    conditions:
      max_rows: 100
~~~

Người đề xuất muốn thêm role `FINANCE_ANALYST` và nâng `max_rows` lên 1000. Đây là thay đổi có thể tăng phạm vi dữ liệu rời hệ thống, cần kiểm tra tác động và phê duyệt.

Event lúc đề xuất:

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-1001",
  "event_type": "policy.change_requested",
  "occurred_at": "2026-11-28T08:00:00Z",
  "change_id": "chg-2026-731",
  "request_id": "req-001",
  "actor": { "id": "user-admin-17", "type": "user" },
  "policy": {
    "id": "document-access",
    "scope": "tenant",
    "tenant_ref": "tenant-acme"
  },
  "environment": "production",
  "base_version": "v11",
  "candidate_version": "v12",
  "before_digest": "sha256:example-old-digest",
  "after_digest": "sha256:example-new-digest",
  "change_summary": [
    {
      "rule": "EXPORT_01",
      "field": "roles",
      "change": "role_added",
      "added": "FINANCE_ANALYST"
    },
    {
      "rule": "EXPORT_01",
      "field": "conditions.max_rows",
      "change": "limit_increased",
      "old": 100,
      "new": 1000
    }
  ],
  "ticket_ref": "SEC-731",
  "outcome": "PENDING_APPROVAL"
}
~~~

Đây là ví dụ minh họa; các chuỗi `sha256:example-*` không phải giá trị hash thật. `change_summary` chỉ chứa các trường được phép đưa vào kênh audit này. Với diff nhạy cảm, event có thể giữ `diff_ref` trỏ đến kho giới hạn truy cập.

Khi PDP ở production xác nhận bundle mới, tạo một **event khác**:

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-1005",
  "event_type": "policy.activated",
  "occurred_at": "2026-11-28T08:25:10Z",
  "change_id": "chg-2026-731",
  "actor": { "id": "ci-policy-deployer", "type": "service" },
  "on_behalf_of": "user-admin-17",
  "policy": {
    "id": "document-access",
    "scope": "tenant",
    "tenant_ref": "tenant-acme"
  },
  "environment": "production",
  "candidate_version": "v12",
  "bundle_ref": "bundle-12",
  "bundle_digest": "sha256:example-new-digest",
  "approval_ref": "approval-009",
  "target": "pdp-cluster-a",
  "effective_at": "2026-11-28T08:25:10Z",
  "outcome": "ACTIVATED"
}
~~~

Trong hệ thống nhiều cluster, một event `ACTIVATED` của cluster A **không chứng minh** toàn bộ cluster B/C đã chạy v12. Cần ghi phạm vi đích và trạng thái từng phần, đồng thời có event hoặc báo cáo tổng hợp khi toàn bộ mục tiêu đạt yêu cầu.

## 8. Before/after và thay đổi thực sự về quyền

“Policy changed” không đủ. Cần biết *đã thay đổi theo hướng nào* để điều tra hậu quả.

Các mức độ biểu diễn:

1. **Metadata:** policy ID, version, loại thay đổi, author, timestamps.
2. **Diff có cấu trúc:** rule ID, field được sửa, giá trị cũ/mới hoặc danh mục thay đổi.
3. **Digest và tham chiếu:** `before_digest`, `after_digest`, `diff_ref`, `bundle_ref`.
4. **Snapshot bất biến:** bản policy hoàn chỉnh đã biên dịch hoặc phiên bản nguồn dùng để tái hiện khi được phép truy cập.

Nếu policy lớn, ghi nguyên cả hai bản vào từng event có thể gây trùng lặp, tăng chi phí và rủi ro lộ bí mật. Một lựa chọn là lưu snapshot/version bất biến trong policy registry có bảo vệ; audit event ghi hash và tham chiếu chính xác.

**Khác biệt cú pháp chưa chắc là khác biệt quyền:** đổi format YAML hoặc sắp xếp rule có thể tạo diff lớn nhưng không đổi hành vi. Ngược lại, thay một biểu thức `deny` thành `allow` có thể mở quyền hàng triệu tài nguyên. Vì vậy, ngoài source diff, cần đánh giá **semantic impact**:

- Hành động nào được mở rộng/thu hẹp?
- Chủ thể, role, group, tenant và loại tài nguyên nào bị ảnh hưởng?
- Điều kiện ABAC, thời hạn, hạn mức hoặc ngưỡng nào thay đổi?
- Quy tắc `deny-overrides`, default deny, inheritance và thứ tự ưu tiên có bị thay?
- Có cấp mới quyền `policy.edit`, `policy.publish` hoặc `audit.delete` không?

Không khẳng định toàn bộ tác động có thể được chứng minh chỉ bằng parser. Khi điều kiện phụ thuộc dữ liệu runtime, impact analyzer có thể cần chạy trên tập tình huống đại diện hoặc mô hình bất biến đã định nghĩa.

## 9. Ràng buộc approval với chính xác bản policy được duyệt

Một lỗ hổng nghiêm trọng xuất hiện khi approver duyệt phiên bản A nhưng publisher lại phát hành phiên bản B. Ví dụ, người duyệt thấy `max_rows=100` nhưng trước khi publish, một user sửa thành `max_rows=10000`. Nếu hệ thống chỉ lưu `approved=true` trên một policy ID, sự phê duyệt có thể bị tái sử dụng sai.

Giải pháp: approval phải gắn với **nội dung chính xác, version và phạm vi**.

~~~text
candidate_digest = HASH(
  canonical_encode(
    policy_id,
    tenant_or_global_scope,
    environment,
    rules,
    precedence,
    policy_version
  )
)

approval = {
  approver_id,
  change_id,
  candidate_digest,
  approved_at,
  expires_at
}
~~~

Một số điểm cần kiểm soát:

- Chuẩn hóa biểu diễn policy trước khi hash: thứ tự field, kiểu dữ liệu, encoding, giá trị mặc định và dependency.
- Khi sửa rule quan trọng sau khi duyệt, tạo ứng viên/version mới và yêu cầu duyệt lại.
- Người publish phải kiểm tra digest khớp bản được approve.
- Không để client tự gửi `approvedBy` hoặc `approvedDigest` rồi xem đó là bằng chứng hợp lệ.
- Step-up authentication có thể được yêu cầu khi approve/publish policy rủi ro cao; MFA không thay thế quyền `policy.approve`.
- Kiểm tra giới hạn quyền theo tenant, phạm vi và môi trường tại thời điểm thực hiện.

Nếu policy được biên dịch thành bundle, audit nên liên kết cả **source revision** và **bundle digest**. Khi build không xác định (nondeterministic), việc cùng source tạo nhiều bundle khác nhau cần được kiểm soát và ghi nhận.

## 10. Maker-checker và quản lý đặc quyền

Thay đổi policy có thể tạo ra quyền để che giấu chính hành vi của người sửa, do đó cần phân tách nhiệm vụ rõ.

Ví dụ:

| Vai trò | Có thể | Giới hạn |
| --- | --- | --- |
| `POLICY_EDITOR` | Tạo/sửa đề xuất trong phạm vi được giao | Không tự approve thay đổi của mình |
| `POLICY_REVIEWER` | Xem diff, risk và kết quả test | Không mặc nhiên có quyền publish |
| `POLICY_APPROVER` | Phê duyệt ứng viên hợp lệ | Không được là cùng chủ thể với người đề xuất nếu policy yêu cầu |
| `POLICY_DEPLOYER` | Publish bundle đã duyệt | Không sửa bundle trước khi publish |
| `AUDITOR` | Xem lịch sử và kết quả | Không có quyền sửa/xóa sự kiện |
| `BREAK_GLASS_OPERATOR` | Thao tác khẩn cấp trong phạm vi chặt | Có TTL, lý do, cảnh báo và rà soát hậu kiểm |

**Một người có nhiều role vẫn là một người.** Việc user vừa có `POLICY_EDITOR` vừa có `POLICY_APPROVER` không tự thỏa nguyên tắc hai người. So sánh danh tính ổn định, không chỉ hai phiên hoặc hai token. Với yêu cầu tách độc lập cao, có thể cần cấm người cùng nhóm lợi ích tự phê duyệt, hoặc có thêm người phê duyệt thuộc bộ phận khác.

Quyền khẩn cấp nên có giới hạn thời gian, tài nguyên và hành động rõ. Audit phải ghi người thực hiện, lý do, phạm vi, lúc kích hoạt, lúc thu hồi và kết quả kiểm tra sau sự kiện. **Break-glass là đường quản trị cần kiểm toán đặc biệt**, không phải tài khoản admin thường trực được phép xóa log.

## 11. Audit thao tác bị từ chối và thao tác thất bại

Không chỉ các thay đổi thành công mới đáng lưu. Ví dụ, người dùng Acme gọi `PATCH /policies/global/root-admin` để cấp quyền toàn hệ thống. Server phải từ chối, nhưng nỗ lực này là tín hiệu quan trọng.

Phân biệt các trạng thái:

~~~text
REQUESTED -> DENIED_BY_AUTHORIZATION
REQUESTED -> INVALID_SYNTAX
REQUESTED -> VALIDATED -> REJECTED_BY_APPROVER
REQUESTED -> APPROVED -> FAILED_TO_PUBLISH
REQUESTED -> APPROVED -> PUBLISHED -> PARTIALLY_ACTIVATED
REQUESTED -> APPROVED -> PUBLISHED -> ACTIVATED
~~~

Từng nhánh có ý nghĩa điều tra khác nhau. Không log một event `policy.activated` nếu API chỉ chấp nhận request nhưng chưa triển khai xong. Không đánh dấu `DENY` do policy khi thực tế PDP timeout: đây là `ERROR/INDETERMINATE`, vẫn chặn thao tác nhưng cần giám sát sự cố.

Đối với thao tác bị từ chối, log tối thiểu có thể gồm action, subject đã xác thực, policy scope đã kiểm chứng, attempted reference an toàn, reason code và request ID. Nếu ID do client nhập không tồn tại hoặc thuộc tenant khác, không khẳng định đó là policy thật trong trường `resolved_policy_id`.

Response công khai cũng phải an toàn: không tiết lộ policy rule bí mật, danh sách người duyệt hoặc tenant mà người gọi không có quyền biết.

## 12. Lưu audit bền vững cùng thời điểm đổi chính sách

Một lỗi thường gặp là cập nhật policy trong database, sau đó gọi hệ thống log bất đồng bộ; nếu ứng dụng crash giữa hai bước, chính sách đã đổi nhưng không có audit.

Có thể dùng **transactional outbox** khi policy state và outbox cùng nằm trong một database:

~~~sql
BEGIN;

UPDATE policies
SET content_ref = :new_content_ref,
    version = :new_version,
    status = 'APPROVED',
    updated_at = CURRENT_TIMESTAMP
WHERE id = :policy_id
  AND version = :expected_version
  AND tenant_id = :verified_tenant_id;

-- Ứng dụng phải xác nhận đúng một row được cập nhật;
-- nếu không, ROLLBACK và xử lý version conflict.

INSERT INTO policy_audit_outbox (
  event_id, change_id, policy_id, event_type, payload, created_at
) VALUES (
  :event_id, :change_id, :policy_id,
  'policy.state_changed', :safe_event_payload, CURRENT_TIMESTAMP
);

COMMIT;
~~~

Ví dụ SQL minh họa ranh giới transaction; để đúng, code phải kiểm tra số row cập nhật và chỉ chèn outbox khi update thực sự thành công. Bản policy candidate, digest và approval cũng phải được xác minh trước transaction và đối chiếu lại version/authorization khi commit. Nếu dùng nhiều database, object storage hoặc dịch vụ PDP, cần thiết kế cơ chế nhất quán giữa các thành phần thay vì giả định một transaction phủ toàn hệ thống.

Outbox worker có thể gửi event nhiều lần khi retry. Mỗi event cần ID ổn định; consumer phải idempotent và không tạo “hai lần thay đổi” chỉ vì nhận event trùng. Hệ thống cần theo dõi event pending, lỗi publish và thời gian tồn đọng.

Với policy được lưu trong Git, có thể thu thập cả event từ hệ thống review/CI và event runtime. **Git history một mình không chứng minh một bản policy đã chạy trên production**; audit activation phải đến từ đường triển khai/điểm thực thi có thẩm quyền.

## 13. Chống sửa đổi dấu vết audit

Audit trail có giá trị khi người có quyền sửa policy không thể dễ dàng thay đổi hoặc xóa chứng cứ. Những biện pháp quan trọng:

- **Append-only:** tạo event mới cho thay đổi, rollback, correction; không ghi đè event lịch sử.
- **Tách quyền:** policy editor không có quyền xóa/ghi lại audit. Dịch vụ ghi event có credential riêng, quyền tối thiểu.
- **Immutable/WORM storage:** cân nhắc cơ chế lưu trữ chỉ ghi thêm hoặc retention lock tùy mức yêu cầu.
- **Tính toàn vẹn:** chữ ký số, HMAC, hash chain hoặc checkpoint có chữ ký để phát hiện sửa sự kiện.
- **Bản sao độc lập:** đưa chứng cứ sang miền tin cậy khác khi cần chống một admin chiếm toàn bộ ứng dụng.
- **Kiểm soát thời gian:** dùng UTC, ghi thời gian nguồn và thời gian ingestion; quản lý đồng bộ đồng hồ.
- **Giám sát thiếu sự kiện:** đối chiếu trạng thái policy hiện hành với audit/registry/deployment, cảnh báo chênh lệch.

Một chuỗi hash có thể có cấu trúc:

~~~text
event_hash[n] = HASH(
  canonical_event[n] || event_hash[n-1]
)
~~~

Hash chain giúp phát hiện sửa nội dung hoặc thay đổi thứ tự khi có checkpoint đáng tin cậy. **Nó không tự bảo đảm chống xóa cả chuỗi** nếu kẻ tấn công kiểm soát nơi lưu và có thể tính lại mọi hash; cần bảo vệ checkpoint/khóa, quyền truy cập và bản sao phù hợp.

Không khẳng định mọi event là “không thể sửa” chỉ vì lưu trong bảng tên `audit_log`. Sự tin cậy phụ thuộc cả quyền người vận hành, backup, replication, khóa và khả năng kiểm tra toàn vẹn.

## 14. Tái hiện quyết định lịch sử: policy version là then chốt

Giả sử một request ngày 01/11 được PDP ở region A quyết định `ALLOW`. Ngày 10/11, policy bị thu hẹp. Khi điều tra ngày 28/11, không thể chạy quyết định lịch sử chỉ bằng policy mới nhất vì kết quả có thể đã đổi.

Muốn tái hiện cần lưu hoặc truy xuất được:

- Policy version/bundle digest thực sự được dùng.
- Phiên bản engine/evaluator nếu thay đổi ngữ nghĩa đánh giá.
- Các thuộc tính liên quan tại thời điểm đó: membership, role, ACL, trạng thái resource, tenant, context.
- Thời điểm đánh giá, action, resource reference an toàn và quyết định ghi nhận.
- Dữ liệu bên ngoài ảnh hưởng quyết định như risk score, network context hoặc thời hạn nếu có thể sử dụng hợp pháp.

**Không phải mọi sự kiện đều có thể tái chạy chính xác** nếu hệ thống chỉ lưu dữ liệu hiện tại. Vì vậy, cần quyết định mức độ bằng chứng cần thiết từ trước: snapshot của facts, version PIP hoặc bản ghi input đã tối thiểu hóa và bảo vệ. Giữ toàn bộ dữ liệu đầu vào có thể phát sinh rủi ro riêng tư, nên cân nhắc mục đích, quyền truy cập và retention.

Mẫu liên kết:

~~~json
{
  "event_type": "authorization.decision",
  "request_id": "req-901",
  "subject_ref": "subject-pseudo-17",
  "action": "payment.approve",
  "resource_ref": "payment-pseudo-13",
  "decision": "ALLOW",
  "policy_id": "payment-authorization",
  "policy_version": "v12",
  "policy_bundle_digest": "sha256:example-bundle-hash",
  "evaluator_version": "engine-3",
  "facts_snapshot_ref": "facts-archive-901"
}
~~~

`facts_snapshot_ref` chỉ nên có nếu tổ chức thực sự có kho snapshot đủ bảo vệ. Không tự thu thập mọi thông tin nhạy cảm vào log khi chưa có mục đích và quyền xử lý.

## 15. Rollout từng phần và propagation đến PDP/PEP

Một thay đổi policy có thể đi từ registry đến nhiều PDP, API gateway, sidecar hoặc cache. Trong thời gian triển khai, các điểm thực thi có thể dùng các phiên bản khác nhau.

Ví dụ:

| Thời điểm | Đích | Policy version | Trạng thái |
| --- | --- | --- | --- |
| 08:25 | PDP cluster A | v12 | ACTIVE |
| 08:27 | PDP cluster B | v12 | ACTIVE |
| 08:28 | PDP cluster C | v11 | PENDING |
| 08:31 | PDP cluster C | v12 | ACTIVE |

Nếu chỉ ghi `policy.published@08:25`, hệ thống có thể kết luận sai rằng tất cả request từ 08:25 trở đi dùng v12. Cần theo dõi:

1. `target_id`/environment/region, version đã tải và digest thực tế.
2. Kết quả xác thực bundle: chữ ký/digest, schema, engine compatibility.
3. Thời điểm tải, kích hoạt và thời điểm xác nhận health.
4. Danh sách target chưa cập nhật, timeout hoặc lỗi.
5. Runtime authorization event ghi đúng version mà điểm thực thi đã dùng.

Nếu thay đổi nhằm **thu hồi quyền khẩn cấp**, độ trễ propagation có thể khiến quyền cũ tiếp tục hiệu lực. Policy triển khai phải định nghĩa yêu cầu nhất quán, cách vô hiệu cache và hành vi khi PDP không lấy được version mới. Với thao tác nhạy cảm, có thể cần kiểm tra tại nguồn quyền có thẩm quyền theo chính sách fail closed.

## 16. Rollback là một thay đổi mới, không xóa lịch sử

Rollback khôi phục hành vi của một phiên bản trước, nhưng cũng là hành động cần cấp quyền, phê duyệt và audit. Ví dụ:

~~~text
v11 (cũ) -> v12 (mở quyền sai) -> v13 (rollback về nội dung tương đương v11)
~~~

Vẫn phải lưu rằng v12 đã có hiệu lực trong một khoảng thời gian và những request nào sử dụng v12. Không ghi đè v12 bằng nội dung v11 hoặc xóa `policy.activated(v12)` để “dọn lịch sử”.

Event rollback nên có `change_id` riêng, `rollback_of_change_id`, version trước/sau, actor, lý do, trạng thái từng target và thời điểm có hiệu lực. Rollback có thể khôi phục quyền cũ nhưng không hoàn tác được dữ liệu đã bị đọc, export hoặc thao tác nhạy cảm đã thực hiện dưới v12; do đó cần điều tra mức độ tác động.

Một chính sách rollback cũng cần kiểm tra khả năng tương thích với dữ liệu và engine hiện tại. Không giả định mọi bundle cũ đều chạy được trên runtime mới.

## 17. Phát hiện thay đổi nguy hiểm và policy drift

Audit trail không chỉ dùng khi xảy ra sự cố; nó còn là nguồn tín hiệu để phát hiện sai lệch:

| Tín hiệu | Ý nghĩa cần kiểm tra |
| --- | --- |
| Rule `deny` bị xóa hoặc chuyển thành `allow` | Có thể mở rộng quyền nghiêm trọng |
| `default deny` bị thay bằng default allow | Hầu hết thao tác không khớp rule có thể được phép |
| Cấp `policy.edit`/`policy.publish` cho role ít đặc quyền | Có thể tạo đường nâng quyền tiếp |
| Thêm wildcard action/resource/tenant | Có thể bỏ ranh giới tenant hoặc phạm vi object |
| Nâng hạn mức `payment.approve` bất thường | Có thể vượt phê duyệt giao dịch nhạy cảm |
| Bỏ MFA/step-up/approval requirement | Thay đổi lớp bảo vệ cho action rủi ro cao |
| Publish không có approval hợp lệ | Bỏ qua quy trình maker-checker |
| Runtime digest khác approved digest | Bundle có thể bị thay sau duyệt |
| PDP report version khác policy registry | Policy drift hoặc rollout chưa hoàn tất |
| Thay đổi ngoài cửa sổ triển khai | Cần xác minh change/incident ticket |

Cảnh báo nên gửi về nơi có người chịu trách nhiệm và có quy trình xử lý. Không kết luận mọi thay đổi tăng quyền đều là tấn công: chúng có thể thuộc một yêu cầu hợp lệ đã được duyệt. Tín hiệu từ audit cần được đối chiếu ticket, policy impact và trạng thái triển khai.

Một số **bất biến** đáng đưa vào kiểm tra tự động:

~~~text
assert activated_bundle_digest == approved_bundle_digest
assert approver_id != proposer_id when maker_checker_required
assert actor_can("policy.publish", policy_scope, environment)
assert policy_change_has_immutable_version
assert every_runtime_policy_version_is_traceable_to_approved_or_emergency_change
assert cross_tenant_change_is_rejected_without_explicit_authority
~~~

Với global policy, đừng suy ra quyền toàn hệ thống từ quyền tenant admin. Phải có scope và action riêng.

## 18. Bảo vệ dữ liệu nhạy cảm trong audit

Policy có thể chứa điều kiện liên quan đến địa chỉ mạng nội bộ, nhóm đặc biệt, ngưỡng cảnh báo hoặc định danh người dùng. Audit cần đủ chứng cứ nhưng không nên đẩy mọi chi tiết ra hệ thống log rộng.

Các biện pháp:

- Ghi mã rule và loại thay đổi thay vì copy nguyên policy vào access log.
- Lưu full diff hoặc snapshot trong policy registry/audit store có quyền đọc riêng.
- Redact secret, token, credential và dữ liệu cá nhân trong payload, error và ticket.
- Hạn chế người đọc các event liên quan global policy, tenant khác và break-glass.
- Không dùng `policy_id` nhạy cảm, user ID hoặc tenant ID làm metric label có cardinality cao.
- Phân quyền cả API tìm kiếm audit, dashboard, export, backup và snapshot.
- Chỉ lưu theo mục đích kiểm toán, thời hạn retention và nghĩa vụ pháp lý/nội bộ.
- Không cho client yêu cầu “debug=true” để nhận toàn bộ diff hoặc reason code của policy bí mật.

Cần phân biệt **ẩn nội dung với người dùng cuối** và **giữ bằng chứng đầy đủ trong vùng được phân quyền**. Nếu audit chỉ chứa `"changed": true`, khó điều tra; nếu mọi người vận hành đều xem được toàn bộ policy, hệ thống mất lợi ích từ phân quyền log.

## 19. Ví dụ TypeScript: service quản lý thay đổi policy

Đoạn pseudocode sau minh họa trách nhiệm ở server. Nó giả định các service `authz`, `policyRepo`, `auditOutbox` và `approvalRepo` đã có contract đáng tin cậy.

~~~ts
async function publishPolicy(
  ctx: VerifiedContext,
  changeId: string,
  expectedVersion: number
) {
  // Lấy thay đổi đã lưu từ server; không tin actor/approver do client gửi.
  const change = await policyRepo.getChange(changeId);
  if (!change) throw publicError(404, "CHANGE_NOT_FOUND");

  const decision = await authz.authorize({
    subject: ctx.subject,
    action: "policy.publish",
    resource: {
      policyId: change.policyId,
      tenantId: change.tenantId,
      environment: change.environment
    },
    context: { sessionAssurance: ctx.assurance }
  });

  if (decision.kind !== "ALLOW") {
    await auditOutbox.recordAttempt({
      requestId: ctx.requestId,
      changeId,
      actorId: ctx.subject.id,
      action: "policy.publish",
      decision: decision.kind,
      reasonCode: decision.reasonCode
    });
    throw decision.kind === "ERROR"
      ? publicError(503, "AUTHORIZATION_UNAVAILABLE")
      : publicError(403, "ACCESS_DENIED");
  }

  // Bằng chứng phê duyệt phải gắn với đúng nội dung/scope ứng viên.
  const candidate = await policyRepo.getCandidate(changeId);
  const digest = digestCanonicalPolicy(candidate);
  const approvals = await approvalRepo.getValidApprovals(changeId);

  if (!approvalsSatisfyPolicy({
    proposerId: change.proposerId,
    approvals,
    digest,
    policyScope: change.scope
  })) {
    throw publicError(409, "APPROVAL_REQUIRED");
  }

  // Transaction có optimistic lock và outbox.
  const result = await policyRepo.transaction(async (tx) => {
    const current = await tx.getPolicyForUpdate(change.policyId);
    if (current.version !== expectedVersion) {
      throw publicError(409, "POLICY_VERSION_CONFLICT");
    }

    const published = await tx.createPublishedVersion({
      policyId: change.policyId,
      sourceChangeId: changeId,
      candidateDigest: digest,
      contentRef: candidate.contentRef
    });
    await tx.appendOutboxEvent({
      eventId: newEventId(),
      eventType: "policy.published",
      changeId,
      actorId: ctx.subject.id,
      policyId: change.policyId,
      version: published.version,
      digest,
      requestId: ctx.requestId
    });
    return published;
  });

  // Triển khai và xác nhận ACTIVATED là bước riêng, được audit riêng.
  return { changeId, version: result.version, status: "PUBLISHED" };
}
~~~

Pseudocode tập trung vào nguyên tắc; triển khai thật cần xử lý concurrency, kiểm tra lại trạng thái approver và quyền hiện hành tại commit, các trường bắt buộc của event, đảm bảo không bỏ sót log của trường hợp approval fail, và liên kết chặt với outbox/deploy service. Nếu outbox lỗi trong transaction, không được commit một thay đổi bắt buộc phải có audit.

**Không ghi `ACTIVATED` ngay khi hàm trả `PUBLISHED`.** Chỉ tạo event kích hoạt sau khi điểm thực thi xác minh version/digest thực tế. Nếu deployment chạy ngoài transaction, cần trạng thái/timeout/retry rõ và theo dõi kết quả từng target.

## 20. Kiểm thử audit policy change

Tạo fixture với hai tenant Acme/Beta; một policy reader, một editor, hai approver độc lập, một deployer, service account CI, tài khoản break-glass và policy phân quyền nội dung/giới hạn hành động. Có các version v11, v12 và runtime target.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| User không có `policy.edit` tạo thay đổi | Bị từ chối; audit ghi nỗ lực an toàn; policy không đổi |
| Tenant admin Acme sửa policy Beta hoặc global | Từ chối theo scope, không vượt tenant |
| Editor cố tự approve | Từ chối nếu yêu cầu SoD; không có approval hợp lệ |
| Approver duyệt candidate A, sau đó A bị sửa thành B | Approval không còn hợp lệ; publish B bị chặn |
| Có hai request publish đồng thời cùng expected version | Chỉ một chuyển trạng thái phù hợp; request còn lại conflict |
| PDP/PIP lỗi khi kiểm tra quyền publish | Không cho publish; phân biệt ERROR và DENY |
| Publish thiếu approval hoặc step-up bắt buộc | Không đổi policy active |
| Publish bundle hợp lệ nhưng chỉ 2/3 PDP được cập nhật | Audit là PARTIAL; không báo toàn hệ thống ACTIVE |
| Một request runtime dùng v11 trong lúc rollout v12 | Decision log ghi đúng v11 và evaluator tương ứng |
| Rollback v12 | Sinh version và event mới; lịch sử v12 giữ nguyên |
| CI triển khai thay đổi từ user đề xuất | Audit có service actor và on-behalf-of/truy vết người đề xuất |
| Cố sửa/xóa audit sau deploy | Bị ngăn hoặc phát hiện qua kiểm tra toàn vẹn/quyền |
| Policy diff chứa token/secret | Event/log công khai không chứa secret; snapshot được bảo vệ |
| Audit delivery retry | Event ID ngăn nhân đôi kết quả kiểm toán |
| User Acme tìm audit policy của Beta | Truy vấn bị phân quyền; không lộ rule/tenant bí mật |
| Thay đổi default deny hoặc wildcard privilege | Cảnh báo/impact check theo quy tắc đã định |
| Lỗi mất kết nối audit bắt buộc trong transaction | Không commit thay đổi policy nếu không đảm bảo bằng chứng bền vững |

Ngoài unit test cho authorization rules và schema validator, cần integration test luồng đề xuất – duyệt – publish – activate – rollback, thử nhiều tenant/role, cùng lúc, retry và lỗi từng phần. Có thể bổ sung property-based test để sinh thay đổi rule và kiểm tra các bất biến quan trọng.

Ví dụ assertion:

~~~text
for every activated_policy_version:
    assert exists(trusted_policy_change_record)
    assert exists(approved_candidate_or_authorized_emergency_override)
    assert activated_digest == approved_digest
    assert activation_event.target_and_time_are_recorded

for every authorization_decision:
    assert policy_version_is_traceable(decision.policy_version)

for every rejected_policy_change:
    assert no_unauthorized_mutation_to_active_policy
~~~

**Kiểm tra cả đường đọc audit.** Một hệ thống ghi đầy đủ nhưng để user thường xem toàn bộ diff policy hoặc xóa lịch sử vẫn không đạt yêu cầu bảo mật.

## 21. Bài tập thực hành: audit thay đổi quyền export

Giả sử tenant Acme có policy `document.export`: chỉ role `FINANCE_MANAGER` được export tối đa 100 bản ghi. User `Lan` đề xuất cho phép role `FINANCE_ANALYST` export tối đa 1000 bản ghi trong 30 ngày. Bộ phận an ninh phải phê duyệt; CI triển khai đến hai PDP; sau đó có thể rollback.

Hãy thiết kế:

1. Định nghĩa chính sách cấp quyền `policy.edit`, `policy.approve`, `policy.publish` và `audit.policy.read` theo role, tenant và ngữ cảnh.
2. Mô tả schema cho `policy.change_requested`, `policy.change_approved`, `policy.published`, `policy.activated` và `policy.rolled_back`.
3. Lưu bản candidate bất biến, tính digest, bảo đảm approval gắn với đúng bản và hết hiệu lực khi thay rule.
4. Viết impact check phát hiện việc thêm role `FINANCE_ANALYST`, tăng giới hạn và thời hạn 30 ngày.
5. Dùng event outbox để bảo đảm thay đổi policy bền vững luôn có chứng cứ audit.
6. Mô phỏng hai PDP cập nhật không đồng thời; decision log phải ghi policy version đang dùng.
7. Viết test chặn Lan tự duyệt, user thuộc Beta sửa policy Acme, sửa bundle sau approval và xóa audit event.
8. Thực hiện rollback bằng một version mới và tái hiện lịch sử những quyết định đã chạy bằng version cũ.

Các câu hỏi tự kiểm tra trước khi triển khai:

- Audit có liên kết được **người đề xuất, approver, deployer và người/nguồn yêu cầu thực tế** không?
- Version và digest có được gắn với **đúng policy, tenant, environment và phạm vi** không?
- Có phân biệt lúc approve, publish và lúc PDP thực sự kích hoạt không?
- Mọi đường sửa policy (UI, API, CLI, CI, migration, emergency) có được kiểm soát và ghi nhận không?
- Có thể chứng minh approval áp dụng cho chính xác nội dung được deploy không?
- Audit có độ bền, quyền đọc, cơ chế phát hiện sửa/xóa và retention thích hợp không?
- Khi rollback, có giữ nguyên lịch sử phiên bản gây sự cố và các quyết định runtime không?
- Các thay đổi nới quyền, cross-tenant hoặc phá SoD có được kiểm thử và cảnh báo không?

**Ghi nhớ:** Kiểm toán thay đổi policy giúp trả lời **vì sao một quyết định phân quyền đã thay đổi theo thời gian**. Một audit trail đáng tin cậy phải gắn đúng chủ thể, hành động, policy, phạm vi tenant, nội dung/version, sự phê duyệt, thời điểm có hiệu lực và kết quả thực thi; được lưu bền vững, kiểm soát quyền đọc và không thể dễ dàng bị xóa dấu vết bởi người có quyền sửa chính sách.
