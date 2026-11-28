# Invalidate khi role đổi: vô hiệu hóa cache phân quyền an toàn

## 1. Bài toán: quyền đã đổi nhưng cache vẫn cho phép

Trong hệ thống phân quyền, mỗi request thường cần kiểm tra **chủ thể (subject)**, **hành động (action)**, **tài nguyên (resource)** và **ngữ cảnh (context)**. Để giảm thời gian truy vấn membership, role, permission, ACL hoặc Policy Decision Point (PDP), ứng dụng có thể lưu tạm quyết định `ALLOW/DENY` và dữ liệu liên quan trong cache. Hiệu năng được cải thiện, nhưng cache cũng trở thành một phần của ranh giới bảo mật.

Giả sử nhân viên An thuộc tenant Acme và có role `REPORT_ADMIN`, được phép gọi `report.export`. Lúc 09:00, kết quả `ALLOW` được lưu vào Redis trong 15 phút. Lúc 09:02, quản trị viên thu hồi role. Nếu 09:03 ứng dụng vẫn lấy `ALLOW` cũ từ cache, An có thể xuất dữ liệu sau khi quyền đã bị thu hồi. Việc cơ sở dữ liệu đã lưu role mới không bảo đảm mọi điểm truy cập thực thi quyền mới.

**Invalidate khi role đổi** là quá trình làm cho các dữ liệu cache phụ thuộc vào role, permission hoặc membership trở nên **không còn được dùng để cấp quyền** khi những dữ kiện đó thay đổi. Đây là bài học trong chương **Caching** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, gắn trực tiếp với RBAC, ABAC, quyền cấp theo đối tượng/tenant, thực thi ở server, chính sách, kiểm toán và kiểm thử truy cập trái phép.

Sau bài học, người học có thể:

- Nhận diện những cache chứa quyết định quyền hoặc dữ liệu đã được lọc quyền.
- Phân biệt thay đổi role của một người, chỉnh sửa định nghĩa role và thay đổi membership/ACL.
- Thiết kế cache key và cơ chế invalidation không trộn dữ liệu giữa user, tenant, resource hoặc policy version.
- Lựa chọn giữa TTL, event-driven eviction, versioned keys và kiểm tra quyền từ nguồn có thẩm quyền.
- Xác định giới hạn về độ trễ thu hồi quyền và xử lý sự cố cache/PDP theo `fail closed` khi cần.
- Kiểm thử các tình huống thu hồi quyền, cấp quyền, thay role đồng thời với request, lỗi message bus và phiên JWT cũ.

## 2. Phân biệt authentication với authorization

**Authentication** chứng minh danh tính của một chủ thể, ví dụ thông qua session cookie hoặc access token hợp lệ. **Authorization** quyết định chủ thể đó có được thao tác trên một tài nguyên cụ thể trong ngữ cảnh hiện tại không.

Một session còn hiệu lực không đồng nghĩa membership hoặc role còn hiệu lực. Sau khi role bị thu hồi, người dùng có thể vẫn đăng nhập bình thường nhưng không còn quyền `report.export`. Do đó:

~~~text
authenticated(subject) = true

authorize(
  subject = user-An,
  action = report.export,
  resource = report/2026,
  context = tenant-Acme + current-membership + policy
) = DENY
~~~

Không thể chỉ xóa dữ liệu trong trình duyệt hoặc ẩn nút Export để bảo vệ API. Điểm thực thi quyền (**Policy Enforcement Point – PEP**) ở server phải lấy được dữ kiện hiện hành hoặc một bản cache đáp ứng yêu cầu về thời gian thu hồi. **Policy Decision Point (PDP)** tính quyết định, còn **Policy Information Point (PIP)** cung cấp vai trò, nhóm, trạng thái tenant, ACL và thuộc tính tài nguyên.

## 3. Những loại cache nào chịu ảnh hưởng khi role thay đổi?

Role thay đổi có thể ảnh hưởng nhiều lớp cache hơn một key `user_permissions`:

| Lớp cache | Nội dung thường lưu | Rủi ro khi role đổi |
| --- | --- | --- |
| Permission cache | Tập quyền của user trong tenant | Tiếp tục thấy permission đã thu hồi |
| Authorization decision cache | `ALLOW`/`DENY` cho user–action–resource | Dùng quyết định cũ |
| Role definition cache | Mapping role → permissions | Toàn bộ user mang role có thể dùng mapping cũ |
| Membership/group cache | User thuộc tenant, nhóm nào và trạng thái | User đã bị loại khỏi tenant vẫn được chấp nhận |
| Resource/ACL cache | Owner, share grants, classification, tenant của object | Quyền cấp object đã đổi nhưng không có hiệu lực |
| Response/data cache | JSON của GET, search results, facet, export manifest | Trả lại dữ liệu đã từng xem được nhưng hiện không có quyền |
| Session/token claims | `roles` hoặc `permissions` nhúng trong JWT/session | Token chưa hết hạn vẫn mang quyền cũ |
| Local L1 cache | Bản sao trong RAM của từng API instance | Xóa Redis nhưng node vẫn giữ `ALLOW` |
| CDN/proxy/browser cache | Response HTTP đã cá nhân hóa | Người khác hoặc user cũ nhận dữ liệu từ cache ngoài server |

**Không phải mọi cache đều cần cùng cách xóa.** Một cache nội dung tài liệu có thể dùng chung nếu response luôn được kiểm tra quyền tại thời điểm trả. Một cache response đã cá nhân hóa lại phải được cô lập theo identity, tenant, quyền và chính sách, hoặc không được lưu ở tầng chia sẻ.

## 4. “Role đổi” bao gồm các tình huống khác nhau

Xóa một role khỏi user chỉ là một trường hợp. Cần xây ma trận phụ thuộc:

| Thay đổi | Phạm vi ảnh hưởng | Dữ liệu cần làm mới |
| --- | --- | --- |
| Thu hồi role `REPORT_ADMIN` của An trong Acme | User An × tenant Acme | Membership/permission/decision cache của An trong Acme |
| Cấp thêm role `EDITOR` cho Bình | Bình × tenant | Các quyết định `DENY` cũ có thể hết hạn |
| Đổi định nghĩa `REPORT_ADMIN`: bỏ `report.export` | Mọi user mang role đó trong phạm vi policy | Role mapping và mọi quyết định phụ thuộc |
| Thay policy ABAC về `clearance` | Tập chủ thể/tài nguyên khớp policy | Policy cache và quyết định liên quan |
| Loại user khỏi tenant hoặc khóa account | User × tenant hoặc toàn tài khoản | Mọi quyền trong phạm vi bị thu hồi |
| Thu hồi document grant/ACL | Tài liệu × người/nhóm được cấp | Quyết định trên document và dữ liệu dẫn xuất |
| Đổi owner/classification của document | Một tài nguyên, có thể nhiều chủ thể | ACL/resource attributes và quyết định liên quan |
| Đổi nhóm/project membership | Các user hoặc resource phụ thuộc nhóm | Membership/group và quyết định theo quan hệ |

Phạm vi invalidation phải bao gồm những điều kiện thực sự ảnh hưởng quyết định. Nếu hệ thống dùng RBAC phối hợp ABAC, ACL và tenant, chỉ tăng phiên bản role chưa bao phủ thay đổi clearance, membership, owner hoặc policy condition.

Cách an toàn là xác định các **nguồn trạng thái có thẩm quyền**, loại thay đổi và revision tương ứng thay vì cố đoán dựa vào URL cuối cùng mà người dùng gọi.

## 5. Khung thời gian thu hồi quyền cần được xác định trước

Không có một chiến lược cache đúng cho mọi hành động. Hệ thống phải xác định **revocation consistency**: sau khi thay đổi quyền đã commit, trong bao lâu các request mới phải phản ánh quyền mới?

| Mức yêu cầu | Ví dụ | Chiến lược có thể chọn |
| --- | --- | --- |
| Cần bảo đảm tại thời điểm commit hành động | Chuyển tiền, cấp admin, xóa dữ liệu nhạy cảm | Kiểm tra quyền theo nguồn có thẩm quyền trong ranh giới transaction/commit phù hợp |
| Gần tức thời, theo giới hạn kỹ thuật được định nghĩa | API đọc dữ liệu mật, export | Bản revision có thẩm quyền + invalidation chủ động + kiểm soát phiên |
| Chấp nhận độ trễ ngắn, có ngưỡng rõ | Một số UI hoặc tính năng ít nhạy cảm | TTL ngắn + event-driven invalidation + giám sát |
| Dữ liệu công khai, không phụ thuộc user | Bản mô tả sản phẩm công khai | Cache thông thường, không cần key theo role |

**TTL không đồng nghĩa thu hồi ngay.** Nếu decision `ALLOW` được lưu 15 phút, người dùng có thể tiếp tục được cấp quyền gần 15 phút sau khi role bị thu hồi nếu không có cơ chế khác. Event-driven invalidation cũng không tự bảo đảm thời gian thu hồi bằng 0 vì event có thể trễ, bị mất hoặc chưa đến mọi node.

Cần định nghĩa mốc thời gian: “quyền đã bị thu hồi” tính từ lúc thay đổi được commit ở nguồn quyền, lúc message được phát, hay lúc toàn bộ PEP xác nhận version mới? Với chức năng nhạy cảm, mốc an toàn thường gắn với **commit ở nguồn có thẩm quyền** và bước kiểm tra ngay trước side effect.

## 6. Một quyết định quyền có các phụ thuộc nào?

Giả sử chính sách sau:

~~~text
canReadDocument(subject, document, context) =
    authenticated(subject)
    AND activeMember(subject, document.tenant_id)
    AND roleAllows(subject.roles, "document.read")
    AND subject.clearance >= document.classification
    AND (
      document.owner_id == subject.id
      OR document.visibility == "TENANT"
      OR hasGrant(subject, document, "read")
    )
    AND policyAllows(context)
~~~

Một `ALLOW` phụ thuộc vào:

1. Danh tính và phiên hiện hành.
2. Membership, role, group của user trong đúng tenant.
3. Mapping role → permission.
4. Thuộc tính ABAC: clearance, classification, trạng thái account, thời điểm.
5. ACL cấp object và quan hệ owner.
6. Phiên bản/chính sách và điều kiện ngữ cảnh.
7. Có thể cả quyền trên parent resource hoặc tổ chức.

Cache key chỉ chứa `user_id` và `document_id` không thể biểu diễn đầy đủ các phụ thuộc đó. Ngược lại, nhét toàn bộ thuộc tính nhạy cảm vào key có thể phát tán metadata qua Redis logs và metrics. Nên dùng **version/revision** hoặc fingerprint có kiểm soát thay cho raw thuộc tính không cần thiết.

## 7. Ba chiến lược invalidation và cách kết hợp

### 7.1 TTL: giới hạn thời gian sống

Mỗi entry tồn tại tối đa một khoảng thời gian ngắn.

~~~text
key: authz:tenant-Acme:user-An:document.read:doc-41
value: ALLOW
ttl: 30s
~~~

Ưu điểm: đơn giản, giới hạn staleness trong các điều kiện hệ thống thông thường. Nhược điểm: một entry `ALLOW` vẫn có thể được dùng sau khi thu hồi role cho tới khi hết hạn; thời gian thực tế còn phụ thuộc local cache, CDN và cache khác.

TTL là **lớp dự phòng**, không đủ cho thao tác cần chặn ngay sau thu hồi.

### 7.2 Evict chủ động theo event

Khi role thay đổi, dịch vụ quản lý quyền phát event sau khi commit. Consumer tìm các key phụ thuộc, xóa chúng khỏi Redis/L1 và kiểm tra metric.

~~~mermaid
flowchart LR
    A[Admin thu hồi role] --> B[DB commit cập nhật quyền]
    B --> C[Outbox event]
    C --> D[Message broker]
    D --> E[Invalidation consumer]
    E --> F[Xóa hoặc đánh dấu stale trong cache]
    F --> G[Request sau phải đánh giá lại]
~~~

Ưu điểm: giảm thời gian cache tồn tại sai so với TTL đơn thuần. Nhược điểm: phải xử lý retry, duplicate, event mất, consumer offline, race và nhiều cache node. Eviction tốt để tiết kiệm bộ nhớ và phản ứng nhanh, nhưng một message trên broker chưa phải bằng chứng mọi request sẽ nhìn thấy quyền mới.

### 7.3 Versioned keys và revision có thẩm quyền

Thay vì cố xóa mọi key cũ, mỗi quyết định chứa revision của dữ kiện quyền. Sau thay đổi role, revision tăng, nên request mới truy cập key mới.

~~~text
Trước:
authz:tenant-Acme:user-An:mem-v7:policy-v12:document.read:doc-41
-> ALLOW

Sau khi role bị thu hồi:
authz:tenant-Acme:user-An:mem-v8:policy-v12:document.read:doc-41
-> cache miss -> DENY
~~~

Key `mem-v7` có thể còn trong Redis đến hết TTL nhưng không được đọc lại nếu request sử dụng **revision v8 lấy từ nguồn có thẩm quyền**. Đây là ưu điểm quan trọng của versioned keys. Tuy nhiên, nếu request lấy revision từ **JWT cũ hoặc cache revision cũng đã stale**, nó vẫn có thể truy cập `mem-v7`. Vì vậy, versioning chỉ đạt yêu cầu khi cơ chế đọc revision có mức nhất quán phù hợp.

Thực tế thường phối hợp **revision + event eviction + TTL**: revision bảo vệ tính đúng đắn trong giới hạn nguồn tin cậy; eviction dọn dữ liệu cũ; TTL hỗ trợ dọn bộ nhớ và phục hồi khi pipeline gặp sự cố.

## 8. Thiết kế các revision theo đúng phạm vi

Một hệ thống có thể dùng các nguồn version:

| Revision | Khi nào tăng? | Phạm vi |
| --- | --- | --- |
| `membership_revision` | User nhận/mất role, bị khóa hoặc đổi membership | User × tenant |
| `role_definition_revision` | Mapping permission của role thay đổi | Role hoặc tenant/global policy scope |
| `policy_revision` | Thay ABAC rule, precedence, default deny, scope | Tenant hoặc global |
| `resource_authz_revision` | ACL, owner, classification, visibility thay đổi | Resource |
| `group_revision` | Quan hệ thành viên nhóm thay đổi | Group/tenant |
| `session_revision` | Session/credential bị thu hồi theo mô hình ứng dụng | Subject/session |

Không cần nhất thiết có một cột cho từng loại; có thể dùng **authz epoch** tổng hợp theo tenant hoặc từng user khi mô hình đơn giản. Trade-off:

- Revision **quá rộng**: mỗi thay đổi ACL của một tài liệu làm mất hiệu lực cache toàn tenant, gây miss lớn.
- Revision **quá hẹp**: thay đổi định nghĩa role tác động nhiều user nhưng chỉ cập nhật một người, để sót quyền cũ.
- Revision **không có nguồn nhất quán**: cache key thay đổi trên service này nhưng vẫn giữ version cũ trên service khác.

Quan hệ dependency phải được ghi rõ. Ví dụ chỉnh rule `REPORT_ADMIN` cho toàn tenant cần tăng revision của mapping/policy áp dụng cho tất cả user có role đó; không thể chỉ tăng membership revision của người quản trị vừa sửa rule.

## 9. Cache key: tenant, subject, action, resource và phiên bản

Một mẫu key cho decision cache:

~~~text
authz:v2:
  tenant={verifiedTenant}:
  subject={verifiedSubject}:
  membershipRev={membershipRev}:
  policyRev={policyRev}:
  resource={type}:{safeRef}:{authzRev}:
  action={registeredAction}:
  context={safeFingerprint}
~~~

Trong implementation, có thể hash/HMAC canonical key để tránh quá dài hoặc lộ ID, nhưng thành phần logic vẫn phải đủ. Những yêu cầu:

- **Tenant** phải lấy từ membership và resource đã xác minh, không tin tham số client tự khai.
- **Subject** phải từ session/token đã được xác thực, không dùng query parameter `userId`.
- **Action** cần rõ ràng: `document.read` khác `document.export` hoặc `document.delete`.
- **Resource** phải có ID và loại; một ID `41` có thể xuất hiện ở cả document và payment.
- **Revision** phải bao phủ mọi dependency của quyền; nếu chưa bao phủ, không cache quyết định đó.
- **Context** cần thể hiện các điều kiện ảnh hưởng kết quả. Với IP, thời gian, risk score hoặc step-up rất động, thường nên bỏ cache hoặc đặt TTL theo hiệu lực ngắn nhất đã xác định.
- Không lưu OTP, raw token, tên tài liệu, email hoặc secret vào cache key, log hay metric.

Nếu key chỉ gồm `tenant + role + action`, nó không phù hợp khi quyền còn phụ thuộc owner, ACL hoặc classification ở từng resource. Nếu key chỉ gồm `user + action + resource`, nó có thể trộn quyền giữa tenant hoặc giữa các phiên bản policy.

## 10. Luồng ghi role và tăng revision nguyên tử

Một lỗi thiết kế phổ biến là cập nhật role trước, rồi tăng revision ở request khác. Nếu hệ thống crash ở giữa, role đã đổi nhưng version vẫn cũ, khiến request tiếp tục đọc entry `ALLOW`.

Khi source of truth là cơ sở dữ liệu, hãy cập nhật role và revision **trong cùng transaction**. Nếu phát event, dùng transactional outbox:

~~~sql
BEGIN;

-- Chỉ tài khoản đã được phép sửa role trong đúng tenant mới đi vào luồng này.
DELETE FROM tenant_user_roles
WHERE tenant_id = :verified_tenant_id
  AND user_id = :target_user_id
  AND role_id = :role_id;

-- Với phiên bản role dùng cho cache, tăng revision trong
-- cùng transaction với thay đổi membership.
UPDATE tenant_memberships
SET authz_revision = authz_revision + 1
WHERE tenant_id = :verified_tenant_id
  AND user_id = :target_user_id;

INSERT INTO authz_outbox (
    event_id,
    event_type,
    tenant_id,
    subject_id,
    created_at
) VALUES (
    :event_id,
    'membership.authorization_changed',
    :verified_tenant_id,
    :target_user_id,
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

Ví dụ trên minh họa cấu trúc; code sản xuất phải kiểm tra có thực sự thay đổi role hay không, số hàng tác động, giới hạn quyền admin và xử lý concurrency. Nếu không có thay đổi, có thể không cần tăng revision; nếu có một loạt thay đổi thì revision phải phản ánh toàn bộ commit.

**Không phát sự kiện trước khi transaction commit.** Một consumer xóa cache sớm có thể lập lại cache `ALLOW` theo role cũ, rồi transaction mới commit khiến entry đó lại stale. Outbox phát sau commit giúp event phản ánh trạng thái đã lưu, còn revision nguyên tử đảm bảo key mới không thể truy cập dữ liệu quyền của version trước khi nguồn đọc revision là authoritative.

## 11. Đọc cache khi có quyền thay đổi

Quy trình tại server nên diễn ra như sau:

~~~mermaid
flowchart TD
    A[Request với session hợp lệ] --> B[Xác minh tenant và tài nguyên]
    B --> C[Lấy revision quyền đủ mới cho action]
    C --> D[Tạo cache key từ subject action resource context revisions]
    D --> E{Có entry hợp lệ?}
    E -- Có --> F[Dùng quyết định phù hợp policy]
    E -- Không --> G[PDP đánh giá dữ kiện quyền hiện hành]
    G --> H{ALLOW / DENY / ERROR}
    H -- ALLOW hoặc DENY --> I[Lưu cache nếu policy cho phép]
    I --> F
    H -- ERROR --> J[Không cấp quyền, báo lỗi an toàn]
    F --> K[Thực thi có kiểm tra thêm nếu action nhạy cảm]
~~~

Một ví dụ TypeScript mô tả ý tưởng:

~~~ts
type Decision = "ALLOW" | "DENY" | "ERROR";

async function authorizeDocument(
  ctx: VerifiedRequestContext,
  action: "document.read" | "document.export",
  documentId: string
): Promise<Decision> {
  const resource = await documentRepo.findWithinTenant(
    documentId,
    ctx.verifiedTenantId
  );

  if (!resource) return "DENY";

  // Thành phần này PHẢI trả membership và revisions theo mức
  // nhất quán đã định nghĩa cho action; không tin role từ JWT cũ.
  const snapshot = await authzSource.readAuthoritativeSnapshot({
    subjectId: ctx.subject.id,
    tenantId: ctx.verifiedTenantId,
    resourceId: resource.id,
    action
  });

  if (snapshot.kind === "UNAVAILABLE") return "ERROR";
  if (!snapshot.activeMembership) return "DENY";

  const key = makeAuthzCacheKey({
    tenantId: ctx.verifiedTenantId,
    subjectId: ctx.subject.id,
    action,
    resourceType: "document",
    resourceRef: resource.safeRef,
    membershipRevision: snapshot.membershipRevision,
    policyRevision: snapshot.policyRevision,
    resourceRevision: snapshot.resourceAuthzRevision,
    contextFingerprint: snapshot.contextFingerprint
  });

  const cached = await safeCache.get(key);
  if (cached === "ALLOW" || cached === "DENY") return cached;

  const result = await policy.evaluate({
    subject: ctx.subject,
    action,
    resource,
    verifiedFacts: snapshot
  });

  if (result.kind === "ALLOW" || result.kind === "DENY") {
    await safeCache.set(key, result.kind, { ttlSeconds: 20 });
  }
  return result.kind;
}
~~~

Đây là mã minh họa, không phải thư viện hoàn chỉnh. Trong triển khai thật, hãy mô hình hóa kiểu dữ liệu trả về thành các nhánh thành công/lỗi riêng và chỉ truy cập field của snapshot sau khi đã xử lý nhánh lỗi; đồng thời cần xác định cách xử lý khi `safeCache` lỗi (thường bỏ qua cache để kiểm tra bằng PDP, hoặc từ chối khi không thể đánh giá an toàn).

Lưu ý: nếu service đã phải đọc toàn bộ dữ kiện quyền từ DB mỗi lần, lợi ích cache decision có thể giảm. Có thể tối ưu nguồn revision, song yêu cầu nhất quán là yếu tố quyết định. Với tác vụ rủi ro cao, kiểm tra lại quyền và trạng thái trong transaction ngay trước khi ghi dữ liệu, vì một request có thể đã đọc version cũ trước commit thu hồi quyền (TOCTOU).

## 12. Event-driven invalidation ở hệ thống nhiều instance

Một luồng production thường có nhiều API instance, Redis L2 và cache cục bộ L1:

~~~text
Role service --commit--> DB/outbox
                             |
                             v
                         Event bus
                        /    |     \
                       v     v      v
                   API-1   API-2  Background worker
                     |       |          |
                    L1      L1         L1
                      \      |         /
                              Redis L2
~~~

Khi nhận `membership.authorization_changed`, consumer cần làm cache của đúng `subject + tenant` trở nên stale. Nếu dùng versioned keys, consumer có thể dọn key cũ hoặc xóa cache revision cục bộ; nếu dùng index key, có thể xóa nhóm decision liên quan. Đừng dùng `KEYS authz:*` để xóa bừa trên Redis lớn; ưu tiên namespace, set/index có kiểm soát, scan có giới hạn hoặc versioning.

Các đặc tính phải xử lý:

- **Duplicate:** consumer phải idempotent; xử lý lại event không làm cấp quyền sai.
- **Out-of-order:** sự kiện v7 có thể đến sau v8. Chỉ áp version lớn hơn hoặc dùng read-through từ source; không ghi đè v8 bằng v7.
- **Delay:** theo dõi độ trễ từ DB commit đến invalidation; không giả định gần như tức thời nếu chưa đo.
- **Message lost:** định kỳ đối soát revision/TTL; không dùng Pub/Sub best effort làm bảo đảm duy nhất cho thu hồi quyền nhạy cảm.
- **Consumer offline:** node chưa nhận event không được tiếp tục tin L1 vô hạn.
- **Event forgery:** xác thực producer và schema; không cho request client tự phát event “role updated” để xóa hoặc làm hỏng cache của người khác.
- **Multi-region:** đảm bảo chiến lược nhất quán phù hợp với độ trễ replication và cách user chuyển region.

Một sự kiện tốt có tối thiểu `event_id`, `tenant_id`, `subject_id`, `new_revision`, `change_type` và `committed_at`. Không cần gửi nguyên danh sách role, token hoặc ACL nhạy cảm qua bus nếu consumer chỉ cần invalidation.

## 13. Tránh race giữa cache fill và thay đổi role

Xét tình huống:

~~~text
T1: Request A đọc membership revision=7, role=REPORT_ADMIN.
T2: A bắt đầu tính quyết định ALLOW.
T3: Admin thu hồi role, DB commit revision=8.
T4: Consumer nhận event và xóa cache cũ.
T5: A mới ghi kết quả ALLOW của revision=7 vào cache.
~~~

Nếu cache key không có version, entry ALLOW được “hồi sinh” sau khi xóa. Các biện pháp:

1. Cache key gắn revision đã dùng để tính quyết định: kết quả v7 chỉ đi vào namespace v7.
2. Khi cần mức bảo đảm mạnh, xác nhận revision hiện tại trước khi commit/cache fill hoặc dùng cơ chế fencing/CAS có nguồn version tin cậy.
3. Với action có side effect nhạy cảm, kiểm tra lại quyền và lock/version ở thời điểm commit nghiệp vụ.
4. Không cho cache write với kết quả dựa trên revision cũ ghi đè một entry version mới.
5. Ghi event/metric phát hiện quá trình đánh giá quyền bị chậm so với thay đổi revision.

Versioned key giải quyết việc **request sau khi thấy v8** đọc nhầm ALLOW của v7. Nó không tự hủy request đã bắt đầu trước khi role bị thu hồi; yêu cầu này cần mô hình nhất quán ở ranh giới thực thi. Với response đọc đã gửi đi trước revocation, hệ thống cũng không thể “lấy lại” dữ liệu; vì vậy cần xác định rõ thời điểm chặn request mới và request đang chạy.

## 14. JWT và session giữ role cũ

Một access token tự chứa (JWT) thường mang claim `roles` hoặc `permissions` tại thời điểm phát hành. Khi role thay đổi, token đã cấp **không tự thay đổi**. Dù xóa Redis cache, nếu PDP tiếp tục tin quyền nằm trong JWT còn hạn, quyền có thể vẫn được cấp.

Các lựa chọn:

| Chiến lược | Cách hoạt động | Hạn chế |
| --- | --- | --- |
| Access token thời hạn ngắn | Claim cũ hết hiệu lực khi token hết hạn | Vẫn có cửa sổ stale trong thời gian token sống |
| Token introspection | Server tra trạng thái/hiệu lực với nguồn tin cậy | Thêm chi phí/độ trễ, cần xử lý lỗi an toàn |
| Session/authz revision | Token hoặc session gắn version; server kiểm tra version hiện hành | Version phải lấy từ nguồn đủ mới |
| Refresh/reissue | Yêu cầu cấp token mới khi quyền đổi | Token cũ vẫn cần cơ chế thu hồi/hết hạn |
| Opaque session lưu phía server | Quyền tra theo trạng thái phiên hiện hành | Cần bảo đảm cache phiên được invalidated đúng |

Không thể tuyên bố “role đổi là có hiệu lực tức thì” khi API vẫn tin claim role của một JWT còn hạn 60 phút mà không kiểm tra lại phiên bản hoặc membership. Với action rủi ro cao, hạn chế tin vào role claim lâu sống; dùng dữ kiện quyền có thẩm quyền ở thời điểm ra quyết định.

Nếu user bị khóa tài khoản hoặc bị loại khỏi tenant, ngoài quyết định cache, xem xét thu hồi session và token theo policy. Thay đổi role trong một tenant không nhất thiết thu hồi login toàn tài khoản, nhưng mọi hành động trong tenant đó phải bị đánh giá theo quyền mới.

## 15. Cache dữ liệu và HTTP response đã được phân quyền

Vô hiệu decision cache chưa đủ nếu tầng dữ liệu tiếp tục trả response cũ:

- **List/search:** cache `GET /reports` có thể chứa tài liệu mà user hiện không được đọc.
- **Facet/count:** `total=9` có thể tiết lộ sự tồn tại của 4 tài liệu mới bị cấm.
- **Signed download URL:** URL đã cấp trước revocation có thể tiếp tục sử dụng đến hết hạn nếu không có biện pháp thu hồi.
- **CDN/Reverse proxy:** cache chia sẻ theo URL mà quên cookie/Authorization có thể lộ dữ liệu giữa user.
- **Frontend offline cache:** dữ liệu đã có trên thiết bị không thể bảo đảm thu hồi hoàn toàn từ xa; cần chính sách lưu dữ liệu, expiry và bảo vệ client.

Một response phụ thuộc quyền cần cache key hoặc cache policy bao phủ **user/tenant/scope và phiên bản dữ kiện liên quan**. Nếu khó chứng minh an toàn, dùng `Cache-Control: private, no-store` theo nhu cầu bảo mật; `no-store` tránh lưu vào cache tuân thủ HTTP semantics, nhưng không thay thế kiểm soát tại API.

Với search và export, cần security trimming trước khi tính hits, total, facet, cursor hoặc tạo file. Role/membership đổi phải làm mất hiệu lực những kết quả phụ thuộc phạm vi đã đổi; không chỉ xóa một flag `canSearch`.

Tại endpoint tải tệp, kiểm tra quyền tại thời điểm request; link từ response cũ không đủ chứng minh người dùng còn được phép tải.

## 16. Quyền được cấp mới cũng yêu cầu invalidation

Ví dụ `DENY` được cache trong 10 phút vì Bình chưa có role `EDITOR`. Lúc 10:01 admin cấp role, nhưng cache `DENY` cũ khiến Bình vẫn không thể sửa tài liệu đến 10:10. Đây chủ yếu là lỗi tính nhất quán/chất lượng dịch vụ, nhưng cũng có thể gây lỗi quy trình nghiệp vụ.

Vì vậy, khi role đổi phải làm stale cả **cached ALLOW** và **cached DENY** trong đúng phạm vi. Không chỉ xóa các entry ALLOW. Đặc biệt, cache kết quả “không tồn tại” có thể trộn giữa resource thật sự không tồn tại và resource bị che giấu bởi policy 404; sau khi user có quyền, kết quả 404 cũ không nên tiếp tục phục vụ.

Tuy nhiên, cache `DENY` trên dữ liệu không đáng tin cậy hoặc quyết định phụ thuộc điều kiện biến động nhanh cũng phải được cân nhắc: TTL/phiên bản phù hợp để không khiến người dùng mất quyền lâu hơn policy.

## 17. Cache lỗi PDP: không xem ERROR là DENY vĩnh viễn

PDP có thể timeout hoặc mất kết nối. Cần phân biệt:

~~~text
ALLOW: quyết định hợp lệ, có thể phục vụ nếu policy cho cache
DENY: quyết định hợp lệ, có thể cache theo policy
ERROR/INDETERMINATE: chưa có quyết định đáng tin cậy
~~~

Nếu PDP lỗi, hành động có rủi ro cao phải bị chặn theo `fail closed`. Tuy nhiên, không nên cache kết quả `ERROR` như một `DENY` có TTL dài; sau khi dịch vụ hồi phục, request hợp lệ vẫn sẽ bị từ chối do lỗi cache.

Một luồng fallback hợp lý:

1. Nếu cache backend hỏng nhưng PDP còn hoạt động, đánh giá quyền trực tiếp.
2. Nếu snapshot quyền bắt buộc không đọc được và không có bản sao đáp ứng mức nhất quán yêu cầu, chặn thực thi; phản hồi lỗi dịch vụ phù hợp.
3. Không quay lại dùng ALLOW cũ chỉ vì Redis hoặc PDP không sẵn sàng.
4. Giới hạn retry và theo dõi lỗi để không gây quá tải PIP/PDP.

Với hệ thống cho phép degraded mode, phạm vi và độ trễ tối đa phải được định nghĩa minh bạch theo hành động và tài nguyên; không áp dụng cho action nhạy cảm khi không thể bảo đảm thu hồi quyền.

## 18. Kiểm toán thay đổi quyền và invalidation

Một thay đổi role nên để lại **dấu vết nghiệp vụ** và **dấu vết hiệu lực cache** đủ để điều tra. Audit event thường gồm:

- Người thực hiện thay đổi và người bị thay đổi quyền, role, tenant/scope.
- Hành động `role.assign` hoặc `role.revoke` và quyết định phân quyền cho người quản trị.
- Thời điểm commit, membership/policy revision trước–sau, change ID.
- Event ID để liên kết outbox và consumer.
- Tình trạng phát/nhận invalidation, số node đã xác nhận nếu hệ thống cần.
- Các request nhạy cảm được đánh giá theo phiên bản nào sau thay đổi.

Ví dụ:

~~~json
{
  "event_type": "authorization.membership_changed",
  "event_id": "evt-108",
  "change_id": "chg-71",
  "actor_id": "admin-7",
  "target_subject_id": "user-17",
  "tenant_id": "tenant-acme",
  "change": "ROLE_REVOKED",
  "role_id": "REPORT_ADMIN",
  "before_revision": 7,
  "after_revision": 8,
  "committed_at": "2026-11-28T10:02:00Z"
}
~~~

Đây là event nội bộ; không gửi toàn bộ event này cho user không có quyền biết thông tin của người khác. Không ghi access token, cookie hoặc secret. Theo dõi dashboard như `authz_invalidation_lag_seconds`, cache hit theo version, số request bị kiểm tra lại và sự khác biệt version giữa các node.

## 19. Kiểm thử: role đổi phải có hiệu lực đúng phạm vi

Tạo fixture: tenant Acme và Beta; An thuộc Acme có `REPORT_ADMIN`, Bình thuộc Acme có `VIEWER`; An cũng có role `VIEWER` trong Beta; một tài liệu riêng có ACL; hai API instance với L1 và Redis chung; một broker có khả năng giả lập delay.

| Tình huống | Kỳ vọng |
| --- | --- |
| An truy cập report rồi admin thu hồi `REPORT_ADMIN` trong Acme | Request mới theo chính sách thu hồi không dùng ALLOW cũ |
| An vẫn là VIEWER trong Beta | Không mất quyền hợp lệ của Beta do invalidation sai phạm vi |
| Admin cấp `EDITOR` cho Bình | Cached DENY được vô hiệu, request mới có thể ALLOW |
| Đổi định nghĩa `REPORT_ADMIN` bỏ `report.export` | Tất cả chủ thể mang role bị ảnh hưởng, không chỉ người cập nhật rule |
| Thay ACL của document mà role không đổi | Cache decision phụ thuộc ACL cũng stale |
| User bị loại khỏi tenant | Không thể dùng cache quyền cũ, session/token cũ không được cấp quyền tenant |
| L1 API-2 chưa nhận event nhưng Redis đã xóa | Không dùng L1 sai vượt mức nhất quán yêu cầu |
| Event v8 đến trước v7 | Revision không bị lùi về v7 |
| Message duplicate hoặc retry | Không cấp lại quyền; consumer idempotent |
| Redis mất kết nối | Fallback policy trực tiếp hoặc lỗi an toàn, không tự ALLOW |
| PDP timeout lúc cache miss | Fail closed; không cache ERROR như DENY lâu dài |
| Cache fill ALLOW v7 chạy đồng thời với revoke v8 | Request sau đọc version v8 không dùng ALLOW v7 |
| JWT mang role cũ còn hạn | PEP vẫn phản ánh membership/role đã thu hồi theo yêu cầu |
| Search/list/export response cache chứa dữ liệu nhạy cảm | Không trả dữ liệu hoặc total/facet theo quyền cũ |
| Role revoke trước commit một thao tác thanh toán | Transaction cuối không vượt quyền hiện hành |
| Client tự thay `tenantId`/`userId` hoặc gán `membershipRevision` | Không thể đổi scope/key authoritative |
| Hai lần thay role đồng thời | Revision tăng nhất quán; không mất update |
| User không có quyền đọc audit của tenant khác | Không xem được thông tin thay đổi role và invalidation bên kia |

Một số bất biến kiểm thử:

~~~text
for request in new_requests_after_revocation_commit:
  assert authorization_uses_revision_at_least(revoked_revision)
  # Chỉ áp dụng khi đã thiết kế bảo đảm đọc revision đủ mới.

for cached_decision in decisions:
  assert cache_key_includes_authoritative_scope_and_revisions

for sensitive_mutation in mutations:
  assert no_commit_if_current_authorization_is_denied

for user in tenant_A:
  assert changing_role_in_tenant_B_does_not_grant_access_to_tenant_A
~~~

Cần integration test với cache và message broker thật hoặc test double mô phỏng chính xác ordering/race, cùng chaos test cho delay/consumer outage. Unit test chỉ xác nhận hàm `invalidate(key)` được gọi sẽ không chứng minh mọi node hoặc session cũ đã ngừng dùng ALLOW cũ.

## 20. Bài tập thiết kế cache phân quyền

Hãy xây một API `GET /reports/:id` và `POST /reports/:id/export` theo RBAC, ABAC và tenant. Người dùng có role `REPORT_VIEWER` (đọc) hoặc `REPORT_ADMIN` (đọc + export). Mỗi tenant có policy version, mỗi membership có revision. Báo cáo có classification và ACL, có thể được cấp quyền cấp đối tượng.

Yêu cầu:

1. Vẽ luồng `authorize(subject, action, resource, context)` trên API, PDP và cache.
2. Định nghĩa cache key gồm tenant, user, action, resource, revision của membership/policy/ACL và ngữ cảnh cần thiết.
3. Thiết kế transaction thu hồi role, tăng revision và ghi outbox, không tách ba thao tác thành những commit độc lập.
4. Viết consumer idempotent để xử lý `membership.authorization_changed`; không bị lỗi khi event trễ hoặc đảo thứ tự.
5. Đặt yêu cầu thu hồi: API đọc có thể chấp nhận độ trễ định nghĩa; export nhạy cảm cần kiểm tra quyền hiện hành ở lúc thực thi.
6. Kiểm thử sự khác nhau giữa ALLOW/DENY cached, JWT claim cũ, Redis/L1, search cache, cross-tenant và race.
7. Ghi audit event chứa actor, tenant, role, revision, request ID và kết quả, tránh log secret.

### Checklist trước khi triển khai

- Khi role bị thu hồi, những cache nào còn khả năng trả dữ liệu hoặc quyết định ALLOW?
- Role được thay đổi là assignment của một user hay định nghĩa permission cho nhiều người?
- Có kiểm tra membership, tenant và resource thực tế ở server không?
- Cache key có bao phủ tất cả dependency cần thiết của RBAC, ABAC, ACL và context?
- Revision đang lấy từ nguồn đủ mới hay chỉ là claim/token cũ?
- Event invalidation có xử lý duplicate, delay, out-of-order và outage?
- Yêu cầu về thời gian thu hồi quyền có được kiểm chứng bằng test và metric?
- Khi PDP hoặc cache gặp lỗi, hành động nhạy cảm có chắc chắn không dùng ALLOW stale?
- Response, search, download và export có cache riêng cần được vô hiệu hóa không?
- Audit có đủ thông tin để lần từ thay đổi role đến quyết định quyền sau đó không?

**Ghi nhớ:** Cache phân quyền là bản sao của trạng thái bảo mật. Khi role, membership, ACL, policy hoặc thuộc tính liên quan đổi, quyết định cache trước đó có thể hết hiệu lực. Muốn invalidate an toàn, phải có **nguồn quyền đáng tin cậy, phạm vi cache key chính xác, revision nhất quán, cơ chế làm mới và kiểm tra lại ở thời điểm thực thi nhạy cảm**. TTL và message giúp hệ thống vận hành hiệu quả; tính đúng đắn của việc thu hồi quyền phụ thuộc vào chính sách nhất quán mà từng hành động yêu cầu.
