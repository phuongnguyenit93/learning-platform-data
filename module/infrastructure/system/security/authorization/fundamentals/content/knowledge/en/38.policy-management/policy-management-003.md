# Policy version: quản lý phiên bản chính sách phân quyền

## 1. Tại sao chính sách phân quyền phải có phiên bản?

Trong một hệ thống nhiều người dùng và tenant, chính sách có thể thay đổi liên tục: một vai trò mất quyền xuất báo cáo, tài liệu mật bắt đầu yêu cầu MFA, chủ sở hữu không còn được tự phê duyệt hóa đơn, hoặc tenant được áp dụng quy định chặt hơn. Khi một request bị từ chối, đội vận hành cần biết **chính sách chính xác nào đã đưa ra quyết định đó**, thay vì chỉ xem bản chính sách mới nhất.

**Policy version** là định danh cho một **phiên bản bất biến của logic/quy tắc phân quyền**. Kết hợp `policy_id` và `policy_version` giúp xác định rule set được dùng khi đánh giá **subject (chủ thể), action (hành động), resource (tài nguyên), context (ngữ cảnh)**. Việc gắn phiên bản vào quyết định là nền tảng cho kiểm toán, so sánh thay đổi, triển khai an toàn, rollback và quản lý cache.

Ví dụ: lúc 10:00, policy `documents.read@v7` cho phép `viewer` xem tài liệu nội bộ trong cùng tenant. Lúc 10:30, bản `v8` bổ sung điều kiện chỉ tài khoản có MFA gần đây mới được xem tài liệu phân loại `RESTRICTED`. Đến 10:45, một yêu cầu truy cập bị `DENY`. Nếu log chỉ chứa `policy_id = documents.read`, người điều tra không biết `v7` hay `v8` đã tác động. Nếu lưu `policy_version = v8`, có thể lấy lại định nghĩa bất biến của bản `v8` để kiểm tra lý do quyết định.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, việc quản lý policy version phục vụ RBAC, ABAC, quyền cấp đối tượng (object-level authorization), giới hạn tenant và thực thi trên server. **Xác thực token hoặc session hợp lệ không tự chứng minh người dùng có quyền**: PEP/PDP vẫn cần đánh giá chính sách đúng phiên bản cùng dữ liệu hiện hành.

## 2. Phân biệt các loại phiên bản

Trong triển khai thực tế, nhiều khái niệm đều được gọi là “version”, nhưng không nên gộp vào một trường:

| Trường / khái niệm | Đại diện cho điều gì? | Ví dụ |
|---|---|---|
| `policy_id` | Chính sách logic dùng cho một loại quyết định | `documents.read` |
| `policy_version` | Bản định nghĩa **bất biến** của chính sách | `v8` |
| `bundle_version` / `bundle_hash` | Tập nhiều policy, rule, schema hoặc dependency được đóng gói và phát hành cùng nhau | `authorization-bundle@2026.11.4`, `sha256:...` |
| `deployment_revision` | Bản build/cấu hình của service hoặc PDP đang chạy | `pdp-2026.11.28.2` |
| `activation_revision` / `rollout_id` | Lần thay đổi **phiên bản đang có hiệu lực** trong một phạm vi | `rollout-184` |
| `subject_entitlement_version` | Phiên bản quyền/role/group membership của chủ thể | `user-17-roles@23` |
| `resource_authz_version` | Phiên bản thuộc tính tài nguyên ảnh hưởng quyền (owner, ACL, tenant, status) | `doc-42@12` |

Ví dụ một người rời nhóm `finance-reviewer`: **policy có thể vẫn ở `v8`**, nhưng dữ liệu quyền của subject đã đổi. Ngược lại, đổi rule trong policy từ `v8` sang `v9` làm quyết định khác đi dù user và resource không đổi. Các dependency này cần được xử lý riêng trong việc đánh giá quyền, cache và audit.

**Version không phải timestamp tùy tiện:** ghi một `updated_at` vẫn chưa đủ nếu định nghĩa cũ bị ghi đè. Cần có khả năng tra cứu lại chính xác nội dung của `policy_id@policy_version` sau nhiều lần phát hành và rollback.

## 3. Những thành phần cần được phiên bản hóa

Một quyết định phân quyền có thể chịu ảnh hưởng của nhiều lớp:

- **RBAC:** mapping `role -> permission`, các vai trò hệ thống, quyền đặc biệt và quy tắc xung đột; thay mapping nên tạo phiên bản policy mới.
- **ABAC:** biểu thức theo classification, trạng thái, thời điểm, MFA, thuộc tính chủ thể hoặc tài nguyên; thay điều kiện hoặc cách hiểu thuộc tính cần một phiên bản mới.
- **Object-level / ACL:** logic diễn giải owner, shared users, quyền kế thừa hoặc object relation có thể được phiên bản hóa bằng policy; **dữ liệu ACL cụ thể** còn có phiên bản/thời điểm thay đổi riêng.
- **Tenant:** rule xác nhận tenant, cơ chế cho phép ủy quyền xuyên tenant, thứ tự áp dụng policy toàn cục và tenant override; nếu chính sách tenant khác nhau, cần biết bản nào áp dụng cho tenant nào.
- **Default/deny precedence:** thay đổi từ “mặc định cho phép” sang “mặc định từ chối”, thứ tự ưu tiên rule hoặc cách xử lý lỗi là thay đổi hành vi có tác động bảo mật cao.
- **Dependency kỹ thuật:** schema input, phiên bản policy engine và các hàm custom được dùng khi đánh giá. Nếu một thay đổi runtime làm cùng bundle có hành vi khác, phải quản lý tính tương thích và dấu vết phiên bản triển khai.

Một `policy_version` chỉ có ý nghĩa nếu người vận hành xác định được **artifact logic đi kèm**. Đối với một PDP kết hợp nhiều policy, sự kiện quyết định nên ghi `bundle_hash`/`bundle_version` và, khi cần, tập policy/rule ID đã tham gia.

## 4. Thiết kế vòng đời: Draft → Review → Published → Active → Retired

Không nên sửa trực tiếp policy production mỗi khi muốn thử một điều kiện. Một quy trình có kiểm soát giúp thay đổi có thể được xét duyệt và truy vết.

```mermaid
flowchart LR
    A[Draft v9] --> B[Validate / Test]
    B --> C[Peer review / Approval]
    C --> D[Published immutable v9]
    D --> E[Staging / Shadow evaluation]
    E --> F[Canary / Phased activation]
    F --> G[Active v9]
    G --> H[Retired khi đổi bản khác]
    G --> I{Cần rollback?}
    I -->|Có| J[Đổi active pointer sang bản đã duyệt]
    J --> K[Audit rollback + revalidate]
```

| Trạng thái | Điều được phép / cần bảo đảm |
|---|---|
| `DRAFT` | Có thể sửa, chạy lint/schema validation và unit test. Không dùng làm policy mặc định cho traffic production. |
| `REVIEWED` / `APPROVED` | Nội dung và tác động thay đổi đã được xét duyệt; lưu người duyệt và bằng chứng kiểm thử. |
| `PUBLISHED` | Artifact trở thành **bất biến**, có version duy nhất và content hash; không chỉnh sửa âm thầm sau khi phát hành. |
| `ACTIVE` | Registry ánh xạ phạm vi (environment/tenant/service) tới version được dùng cho quyết định. |
| `RETIRED` | Ngừng lựa chọn cho request mới nhưng lưu artifact đủ thời gian để điều tra và tái dựng quyết định lịch sử. |

Đây là **mô hình minh họa**: nhiều phiên bản có thể đồng thời `ACTIVE` trong các phạm vi/canary khác nhau. Không nên coi `ACTIVE` là thuộc tính duy nhất của artifact nếu môi trường staging và production dùng khác nhau; nên quản lý bằng **activation record** tách biệt.

Quyền *soạn*, *duyệt*, *phát hành* và *kích hoạt/rollback* policy cũng phải được phân quyền tại server và ghi audit. Với thay đổi mở rộng quyền nhạy cảm, có thể yêu cầu hai người phê duyệt, tách nhiệm vụ và kiểm tra điều kiện trước khi thao tác.

## 5. Định danh version và lưu artifact bất biến

Có thể đặt `policy_version = v9`, revision tăng đơn điệu hoặc dùng release ID. SemVer (`MAJOR.MINOR.PATCH`) hữu ích cho trao đổi tương thích, nhưng **không tự xác định mức rủi ro bảo mật**: một thay đổi nhỏ về điều kiện `OR`/`AND` cũng có thể vô tình cấp quyền rộng. Không suy luận thứ tự ưu tiên chính sách bằng cách so sánh chuỗi version theo thứ tự từ điển.

Ví dụ một policy release record có cấu trúc:

```json
{
  "policy_id": "documents.read",
  "policy_version": "v9",
  "content_hash": "sha256:example-hash-of-canonical-policy-artifact",
  "input_schema_version": "document-authz-v2",
  "created_at": "2026-11-28T09:00:00Z",
  "created_by": "policy-author-21",
  "approved_by": ["security-reviewer-4"],
  "change_reason": "Yêu cầu MFA khi đọc tài liệu RESTRICTED",
  "status": "PUBLISHED",
  "rules": [
    "subject và resource phải cùng tenant",
    "subject có role viewer hoặc là owner",
    "resource RESTRICTED yêu cầu mfa_level >= 2",
    "mặc định từ chối"
  ]
}
```

`content_hash` bên trên là **giá trị minh họa**, không phải SHA-256 thật. Trong hệ thống chạy thực tế, tính hash từ một biểu diễn **canonical, có quy tắc chuẩn hóa** của artifact. Có thể ký artifact hoặc dùng kho artifact kiểm soát quyền và tính toàn vẹn. Một `policy_id + policy_version` không được trỏ tới nội dung khác sau khi đã `PUBLISHED`; nếu sửa rule, xuất bản **phiên bản mới**.

Phân biệt rõ **artifact** và **activation**:

```json
{
  "scope": { "environment": "production", "service": "document-api", "tenant": "tenant-A" },
  "policy_id": "documents.read",
  "active_version": "v9",
  "activation_revision": 184,
  "rollout_id": "rollout-184",
  "activated_at": "2026-11-28T10:00:00Z",
  "activated_by": "policy-operator-7"
}
```

Version được yêu cầu trong HTTP header như `X-Policy-Version: v8` từ client **không phải nguồn tin cậy** để quyết định bản nào được áp dụng. PEP/PDP phải tự lấy active version từ registry đã bảo vệ hoặc từ ngữ cảnh phục vụ canary **do server điều khiển**.

## 6. Phiên bản ảnh hưởng thế nào tới quyết định RBAC/ABAC?

Giả sử `documents.read@v8` áp dụng các quy tắc:

1. User và document phải thuộc cùng tenant.
2. User phải là owner **hoặc** có vai trò `viewer`.
3. Nếu tài liệu là `RESTRICTED`, không có điều kiện MFA bổ sung.
4. Mọi trường hợp không thỏa điều kiện đều `DENY`.

Bản `v9` giữ các quy tắc trên nhưng thêm điều kiện **`mfa_level >= 2` đối với tài liệu `RESTRICTED`**. Cùng một request có thể đổi từ `ALLOW` thành `DENY`:

| Chủ thể / tài nguyên / ngữ cảnh | Quyết định `v8` | Quyết định `v9` |
|---|---|---|
| Viewer, cùng tenant, `INTERNAL`, không MFA | `ALLOW` | `ALLOW` |
| Owner, cùng tenant, `RESTRICTED`, MFA mức 1 | `ALLOW` | `DENY` |
| Owner, cùng tenant, `RESTRICTED`, MFA mức 2 | `ALLOW` | `ALLOW` |
| Viewer tenant A đọc tài liệu tenant B | `DENY` | `DENY` |
| User không phải owner và không có role viewer | `DENY` | `DENY` |

Một thay đổi policy phải được mô tả **bằng hành vi quan sát được** với các test case như trên. Nếu chỉ nhìn diff dòng cấu hình, reviewer có thể bỏ sót trường hợp tác động tới admin, owner, object được chia sẻ hoặc các tenant có override.

Lưu ý: `policy_version` ở đây phiên bản hóa **logic**. Muốn tái dựng một quyết định cũ còn cần biết giá trị **vai trò, owner, classification và MFA tại thời điểm đánh giá**; đọc dữ liệu hiện tại rồi chạy lại `v8` chưa chắc tạo ra kết quả lịch sử.

## 7. Ví dụ TypeScript: chọn bản đang hiệu lực và ghi version vào quyết định

Đoạn mã sau minh họa việc **PDP dùng policy snapshot bất biến được server chọn**. Logic rút gọn cho bài học; adapter registry, repository, audit và lớp lỗi cần triển khai ở hệ thống thực.

```ts
type Effect = "ALLOW" | "DENY" | "ERROR";

type Subject = {
  id: string;
  tenantId: string; // từ danh tính + tenant membership đã xác minh
  roles: string[];
  mfaLevel: number;
};

type DocumentAuthzSnapshot = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "INTERNAL" | "RESTRICTED";
  authzVersion: number;
};

type PublishedPolicy = {
  id: "documents.read";
  version: string;
  contentHash: string;
  requiresMfaForRestricted: boolean;
};

type AuthzDecision = {
  effect: Effect;
  reasonCode: string;
  policyId: string;
  policyVersion: string;
  policyHash: string;
  resourceAuthzVersion: number;
};

function evaluateDocumentRead(
  subject: Subject,
  doc: DocumentAuthzSnapshot,
  policy: PublishedPolicy
): AuthzDecision {
  let effect: Effect = "ALLOW";
  let reasonCode = "PERMITTED";

  if (subject.tenantId !== doc.tenantId) {
    effect = "DENY";
    reasonCode = "TENANT_MISMATCH";
  } else if (
    subject.id !== doc.ownerId && !subject.roles.includes("viewer")
  ) {
    effect = "DENY";
    reasonCode = "PERMISSION_MISSING";
  } else if (
    policy.requiresMfaForRestricted &&
    doc.classification === "RESTRICTED" &&
    subject.mfaLevel < 2
  ) {
    effect = "DENY";
    reasonCode = "MFA_REQUIRED";
  }

  return {
    effect,
    reasonCode,
    policyId: policy.id,
    policyVersion: policy.version,
    policyHash: policy.contentHash,
    resourceAuthzVersion: doc.authzVersion
  };
}

async function readDocument(subject: Subject, documentId: string) {
  // Chọn phiên bản theo registry/rollout đáng tin cậy, không dùng version client.
  // Registry và artifact store phải đáp ứng độ nhất quán đã cam kết.
  const active = await policyRegistry.resolveActive({
    policyId: "documents.read",
    service: "document-api",
    tenantId: subject.tenantId
  });

  const policy: PublishedPolicy | null =
    await immutablePolicyStore.loadAndVerify(active.version, active.hash);
  if (!policy || policy.id !== "documents.read") {
    throw new ServiceUnavailableError("Authorization policy unavailable");
  }

  const doc = await documentRepository.loadAuthorizationSnapshot(documentId);
  if (!doc) throw new NotFoundError();

  const decision = evaluateDocumentRead(subject, doc, policy);
  await authorizationAudit.record({
    requestId: requestContext.requestId,
    subjectId: subject.id,
    action: "document:read",
    resourceId: doc.id,
    policyId: decision.policyId,
    policyVersion: decision.policyVersion,
    policyHash: decision.policyHash,
    resourceAuthzVersion: decision.resourceAuthzVersion,
    effect: decision.effect,
    reasonCode: decision.reasonCode
  });

  if (decision.effect !== "ALLOW") throw new ForbiddenError();

  // Phải bảo vệ lúc dùng dữ liệu, tránh TOCTOU giữa policy check và truy vấn.
  return documentRepository.readWithAuthorizedPredicates({
    documentId,
    tenantId: subject.tenantId,
    resourceAuthzVersion: doc.authzVersion,
    subjectId: subject.id,
    roles: subject.roles,
    policyVersion: policy.version
  });
}
```

Hàm `readWithAuthorizedPredicates` chỉ là **giao diện minh họa**: triển khai thật phải enforce đúng tất cả nhánh chính sách (owner/role, classification/MFA, tenant và phiên bản dữ liệu) hoặc dùng cơ chế transaction phù hợp. Không được coi việc truyền `policyVersion` vào repository tự động mang lại bảo mật. Nếu policy engine/registry không sẵn sàng, hệ thống phải xử lý theo nguyên tắc **fail closed** cho hành động được bảo vệ, có log/metric lỗi riêng, thay vì dùng một bản policy cũ có thể cấp quyền rộng hơn.

Ví dụ này chỉ phiên bản hóa thuộc tính `requiresMfaForRestricted`; production thường lưu **định nghĩa policy hoàn chỉnh** (DSL, AST, rule data, bytecode hoặc bundle) và engine giải thích nó. Cần đảm bảo phép ánh xạ giữa nội dung artifact và hành vi runtime được kiểm soát; không tự ý cho phép một trường chính sách tùy ý thực thi mã không tin cậy.

## 8. Chính sách đang hiệu lực trong hệ thống nhiều service và tenant

Một bản `v9` đã published chưa đồng nghĩa mọi PDP đều dùng `v9`. Có thể có nhiều môi trường, tenant override, rollout theo nhóm hoặc nhiều policy được ghép lại. Cần định nghĩa **scope có hiệu lực** và **thứ tự áp dụng**.

Ví dụ:

```text
global/default: documents.read@v8
production/document-api/tenant-A: documents.read@v9
production/document-api/tenant-B: documents.read@v8
```

Nếu có policy tổng quát và policy tenant, phải ghi rõ tenant override được **siết thêm** hay có thể **mở rộng** quyền, xử lý `DENY`/`ALLOW`/`NOT_APPLICABLE` thế nào và policy nào có ưu tiên cao. Việc vô tình áp dụng quy tắc `ALLOW` của tenant A cho tenant B là lỗi ranh giới tenant nghiêm trọng. Những quy tắc chặn truy cập chéo tenant nên là invariant được thực thi từ nguồn tin cậy, không phụ thuộc một tenant override thiếu kiểm soát.

Một request qua `gateway -> document-service -> export-worker` có thể được kiểm tra nhiều lần. Cần thiết kế để các lần kiểm tra liên quan dùng một **policy snapshot nhất quán** khi cần, hoặc ghi đầy đủ phiên bản của từng quyết định để hiểu tình huống hỗn hợp. Nếu `document-service` dùng `v9` nhưng `export-worker` vẫn dùng `v8`, worker có thể vô tình thực hiện thao tác mà policy mới đã thu hồi.

Các cơ chế thường áp dụng gồm registry có revision, bundle bất biến, cập nhật active pointer nguyên tử, subscriber đồng bộ phiên bản và health check cho PDP. Khi cần chặn quyền ngay sau activation, **chỉ phát event bất đồng bộ là chưa đủ**: có thể phải kiểm tra active revision mới nhất tại đường thực thi hoặc tạm dừng thao tác nhạy cảm tới khi các thành phần xác nhận đã đồng bộ.

### Tránh ghi đè kích hoạt đồng thời

Hai quản trị viên có thể đồng thời phát hành `v9` và `v10`. Nếu API kích hoạt không kiểm tra phiên bản active hiện tại, bản cập nhật sau cùng có thể ghi đè bản trước mà không ai nhận ra. Dùng **optimistic concurrency**: mỗi thao tác kích hoạt kèm `expected_activation_revision`; registry chỉ đổi active pointer khi revision hiện tại khớp, rồi tăng revision. Nếu không khớp, trả lỗi conflict và yêu cầu người quản trị xem lại tình trạng mới.

## 9. Quy trình triển khai phiên bản mới an toàn

Quản lý policy giống một thay đổi bảo mật có tác động trực tiếp tới hành vi hệ thống:

1. **Đề xuất:** ghi policy ID, bản gốc, bản dự kiến, lý do nghiệp vụ, phạm vi action/resource/tenant và thay đổi quyền nào được mong đợi.
2. **Phân tích khác biệt:** so sánh cả định nghĩa rule và **decision matrix** cho các trường hợp điển hình, ranh giới tenant, vai trò đặc quyền, đối tượng do người khác sở hữu và dữ liệu nhạy cảm.
3. **Kiểm tra:** schema/lint, test đơn vị, integration với PEP, kiểm thử default deny, negative tests cho BOLA/IDOR và BFLA; kiểm tra compatibility giữa bundle và engine.
4. **Review/phê duyệt:** người đủ thẩm quyền xác nhận tác động và mức mở rộng/thu hồi quyền; lưu dấu vết reviewer, commit/release ID và kết quả kiểm thử.
5. **Publish artifact bất biến:** tạo version và hash; lưu bản gốc trong kho có kiểm soát quyền, không sửa lại cùng version.
6. **Shadow evaluation (nếu phù hợp):** chạy policy mới song song để so sánh kết quả **mà không dùng kết quả shadow để cấp quyền**; bảo vệ input và log của quá trình so sánh.
7. **Canary/rollout:** dùng selector đáng tin cậy và ổn định (ví dụ theo tenant hoặc service cohort), giám sát tỷ lệ `ALLOW`/`DENY`, `ERROR`, latency, khiếu nại quyền và sai khác dự kiến.
8. **Activation đầy đủ:** cập nhật registry, xác minh các PDP/PEP đồng bộ trong giới hạn đã cam kết; cảnh báo instance còn policy cũ.
9. **Hậu kiểm và rollback khi cần:** xem audit, test quyền nhạy cảm và thực thi quy trình rollback có phê duyệt.

**Canary theo tenant** thường dễ kiểm soát hơn canary ngẫu nhiên theo từng request nếu một quy trình nghiệp vụ đi qua nhiều dịch vụ. Nếu quyết định version khác nhau theo request mà không có chủ đích, có thể tạo ra kết quả khó giải thích và cache sai. Selector canary không được cho client tự lựa chọn để né policy mới.

### Rollback không đồng nghĩa quay lại trạng thái an toàn

Rollback thường là đổi active pointer từ `v9` về artifact bất biến `v8`, kèm `activation_revision` mới, sự kiện audit mới và làm mới cache. **Không xóa lịch sử `v9`**. Nếu `v9` vá một lỗ hổng cấp quyền và `v8` từng cho phép quá rộng, quay lại `v8` có thể tái tạo lỗ hổng; cần đánh giá rủi ro trước khi rollback hoặc phát hành bản hotfix `v10`. Rollback policy cũng không hoàn tác các thao tác nghiệp vụ đã xảy ra trong thời gian `v9` đang active.

## 10. Cache quyền và thay đổi policy version

Kết quả `ALLOW` được cache dưới `documents.read@v8` **không được dùng lại** sau khi request phải áp dụng `v9`. Một cache key phù hợp có thể chứa:

```text
authz:{service}:{tenant}:{policy_id}:{policy_version}:{bundle_hash}:
     {subject_id}:{subject_entitlement_version}:{action}:
     {resource_id}:{resource_authz_version}:{context_fingerprint}
```

Khi active pointer chuyển sang `v9`, hệ thống lấy key khác và đánh giá lại. Có thể xóa các entry thuộc `v8` để thu hồi tài nguyên, nhưng xóa cache không phải bằng chứng đủ rằng tất cả instance đã ngừng sử dụng policy cũ. TTL hạn chế thời gian tồn tại; **TTL không bảo đảm thu hồi quyền tức thì**.

Đừng lấy `policy_version` từ một cache stale rồi coi key mới an toàn. Version selector phải có mức nhất quán đáp ứng thời điểm policy có hiệu lực; nếu registry không khả dụng thì phải có chính sách fail closed hoặc quy trình dự phòng đã được kiểm chứng. Cache còn phải thay đổi khi role, membership, ACL, owner, tenant hoặc context đổi dù policy logic vẫn cùng phiên bản.

Đối với dữ liệu nhạy cảm, repository vẫn cần ràng buộc quyền tại thời điểm đọc/cập nhật để xử lý trường hợp **TOCTOU**: quyền hoặc resource thay đổi giữa lúc PDP đánh giá và lúc DB thực thi. Khi có nhiều policy phối hợp, cache cần phản ánh **toàn bộ phiên bản phụ thuộc**, không chỉ một `policy_version` tùy chọn.

## 11. Audit: tái dựng quyết định được tính từ phiên bản nào

Mỗi authorization decision event nên chứa tối thiểu `subject`, `action`, `resource`, phạm vi tenant, `decision`, `reason_code`, `policy_id`, `policy_version`, thời điểm UTC và `request_id`/`trace_id`. Với PDP nhiều rule hoặc canary, nên lưu thêm `bundle_hash`, `activation_revision`, `rollout_id`, `enforcement_point`, phiên bản dữ liệu ảnh hưởng quyền và mã rule nếu hỗ trợ.

```json
{
  "event_id": "d99a8469-521e-459c-89a2-2b6f841cf4ae",
  "occurred_at": "2026-11-28T10:45:00Z",
  "request_id": "req-894",
  "service": "document-api",
  "subject_id": "user-104",
  "tenant_id": "tenant-A",
  "action": "document:read",
  "resource_id": "doc-42",
  "decision": "DENY",
  "reason_code": "MFA_REQUIRED",
  "policy_id": "documents.read",
  "policy_version": "v9",
  "bundle_version": "authorization-bundle@2026.11.4",
  "activation_revision": 184,
  "resource_authz_version": 12
}
```

Audit **policy management** cũng cần lưu riêng các hành động `DRAFT_CREATED`, `POLICY_APPROVED`, `VERSION_PUBLISHED`, `POLICY_ACTIVATED`, `POLICY_ROLLED_BACK`, `POLICY_RETIRED`: ai thực hiện, thời điểm, version trước/sau, phạm vi ảnh hưởng và lý do. Hệ thống truy cập/xuất log hoặc thay đổi policy phải tự áp dụng authorization tại server.

**Tái dựng lịch sử** không chỉ là chạy lại `v9` trên dữ liệu hiện tại. Role/entitlement, resource ownership, classification, context MFA và cấu hình liên quan có thể đã đổi. Để điều tra, cần snapshot tối thiểu hoặc tham chiếu bất biến tới dữ liệu quyền tại thời điểm đánh giá, với quyền truy cập và retention phù hợp. Không dump JWT, token, nội dung tài liệu hay dữ liệu cá nhân nhạy cảm vào audit log chỉ để có “đầy đủ context”.

## 12. Kiểm thử versioning và đường triển khai

| Trường hợp | Kết quả mong đợi |
|---|---|
| `v8` và `v9` cho quyết định khác nhau với resource `RESTRICTED` thiếu MFA | Test khẳng định `v8=ALLOW`, `v9=DENY` theo specification, có reason code đúng. |
| Subject tenant A truy cập object tenant B ở cả hai version | `DENY` ở mọi phiên bản, không bị tenant override bỏ qua ranh giới. |
| Hai user có role giống nhau nhưng ownership khác | Policy đánh giá đúng object-level, không chỉ theo role. |
| Client tự gửi `policyVersion=v8` sau activation `v9` | Bị bỏ qua/từ chối; server tự xác định active version. |
| Publish cùng `policy_id@v9` với nội dung khác | Bị từ chối; artifact đã published bất biến. |
| Hai admin cùng kích hoạt version khác | Một thao tác conflict theo activation revision; không ghi đè im lặng. |
| Một PDP còn dùng `v8` khi chính sách mới có hiệu lực | Bị phát hiện theo health/metric; hành vi tuân thủ cam kết consistency của hệ thống. |
| Cache `ALLOW` từ `v8` sau khi chuyển sang `v9` | Không được tái sử dụng cho request áp dụng `v9`. |
| Subject role/ACL/resource đổi nhưng policy version giữ nguyên | Decision được tính lại theo dữ liệu quyền hiện hành; không dùng cache stale. |
| Policy registry/artifact store lỗi hoặc hash không khớp | Fail closed cho thao tác nhạy cảm, có event/metric phân biệt `ERROR` với `DENY`. |
| Rollback `v9 -> v8` | Tạo activation revision/audit mới; xác minh rủi ro mở rộng quyền trước khi thực hiện. |
| Version mới dùng thuộc tính ABAC chưa có ở PDP cũ | Schema compatibility test thất bại hoặc policy đánh giá fail closed theo thiết kế. |
| Một luồng xử lý nhiều service | Có thể truy vết phiên bản tại mỗi PEP/PDP; không service nào thực thi quyền cũ trái cam kết. |
| Thử BOLA/IDOR và BFLA sau deployment | User không đọc object người khác/tenant khác hoặc gọi chức năng đặc quyền chỉ bằng cách đổi URL/body. |

Khi thực hiện kiểm thử hồi quy, chạy cùng tập subject/resource/context trên cả policy hiện hành và policy dự kiến, rồi lập bảng **`ALLOW -> DENY`** và **`DENY -> ALLOW`**. Chênh lệch thứ nhất có thể gây mất quyền nghiệp vụ; chênh lệch thứ hai có thể là **mở rộng bề mặt truy cập**. Cả hai đều cần giải thích và phê duyệt, nhất là với hành động xuất dữ liệu, quản lý user hoặc thay đổi quyền.

## 13. Bài thực hành: chính sách đọc tài liệu có MFA

Hệ thống có hai bản của `documents.read`:

```text
v12:
  allow nếu cùng tenant VÀ (owner HOẶC role=viewer)

v13:
  allow nếu cùng tenant VÀ (owner HOẶC role=viewer)
       VÀ (classification != RESTRICTED HOẶC mfa_level >= 2)
```

Trước khi triển khai, đã cache `ALLOW` của `v12` cho `user-7`, `doc-90` thuộc cùng tenant. Tài liệu phân loại `RESTRICTED`; user là owner nhưng `mfa_level = 1`. Admin kích hoạt `v13` cho production lúc 14:00.

**Yêu cầu:** xác định quyết định đúng lúc 14:01, các trường cần có trong audit, cách tránh dùng cache cũ và các điều kiện phải xem trước khi rollback.

**Gợi ý lời giải:** Theo `v13`, request phải `DENY` với mã như `MFA_REQUIRED`. Audit lưu `documents.read@v13`, subject/action/resource/tenant, policy hoặc bundle hash, activation revision, dữ liệu ngữ cảnh tối thiểu `mfa_level` hoặc điều kiện MFA không đạt, thời điểm và correlation ID. Cache key phải gắn phiên bản `v13` cùng dependency liên quan; PEP lấy active version từ registry đủ mới, không dùng `ALLOW` của `v12`. Nếu đổi về `v12`, yêu cầu MFA lại biến mất, do đó rollback có thể **mở rộng quyền** và cần xét duyệt rủi ro/hotfix thay thế. Để bảo đảm phân quyền khi cập nhật resource đồng thời, vẫn phải kiểm soát ở bước truy xuất dữ liệu.

## 14. Checklist trước khi đưa policy version vào production

1. **Định danh rõ:** mỗi policy có `policy_id`, `policy_version` bất biến, nội dung lưu và hash/bundle có thể tra cứu lại.
2. **Tách publish và activate:** phiên bản phát hành không tự động có hiệu lực; activation gắn environment, service, tenant và rollout revision.
3. **Kiểm soát thay đổi:** giới hạn người tạo/duyệt/kích hoạt/rollback; lưu phê duyệt, diff và kiểm thử.
4. **Quản lý compatibility:** xác thực schema input, engine, precedence, default deny, role/ABAC/object/tenant trước khi rollout.
5. **Nhất quán tại runtime:** PEP/PDP sử dụng snapshot policy đáng tin cậy; xử lý version cũ, sự kiện trễ, registry lỗi và TOCTOU theo yêu cầu bảo mật.
6. **Version-aware cache:** không dùng `ALLOW` của policy cũ hoặc khi subject/resource/context thay đổi; TTL chỉ là lớp bảo vệ bổ sung.
7. **Audit và giám sát:** ghi version/hash/activation revision trong decision log, audit quá trình quản lý policy và theo dõi rollout, `DENY`, `ERROR`, độ trễ cập nhật.
8. **Rollback có kiểm soát:** đánh giá tác động quyền, xác nhận bản cũ còn an toàn, lưu activation history và kiểm thử sau khi chuyển.

**Policy version** cho phép hệ thống giải thích chính xác một quyết định phân quyền được tính theo quy tắc nào, đưa thay đổi vào production có kiểm soát và quay lại điều tra khi phát sinh sự cố. Giá trị bảo mật chỉ thực sự đạt được khi phiên bản bất biến, bản đang hoạt động do server quyết định, dữ liệu subject/resource/context được kiểm tra đúng thời điểm và tất cả PEP thực thi kết quả phân quyền.
