# Default deny: Mặc định từ chối trong Authorization

## 1. Default deny là gì?

**Default deny** (mặc định từ chối) là nguyên tắc thiết kế phân quyền: **một yêu cầu chỉ được thực hiện khi hệ thống xác định được căn cứ cấp quyền hợp lệ; nếu không có căn cứ đó, yêu cầu bị từ chối**.

Trong ứng dụng quản lý tài liệu, người dùng An đã đăng nhập và gọi:

```http
GET /api/documents/D42
```

Việc An đã được xác thực **không** chứng minh An được đọc tài liệu `D42`. Nếu hệ thống không tìm thấy quy tắc cho phép An đọc tài liệu này, kết quả thực thi phải là **không trả nội dung tài liệu**. Không có quyền nào được tự sinh ra chỉ vì developer quên viết rule hoặc vì đối tượng tồn tại trong cơ sở dữ liệu.

Một cách diễn đạt thực dụng:

```text
ALLOW khi và chỉ khi:
  danh tính và phạm vi truy cập được xác minh
  AND có chính sách áp dụng cho action và resource
  AND tất cả điều kiện cấp quyền bắt buộc đều thỏa
  AND không có điều kiện từ chối ưu tiên nào áp dụng

Ngược lại: không thực hiện hành động được bảo vệ.
```

Ở đây **quy tắc mặc định từ chối** là cơ sở của chiến lược *allowlist*: chỉ những trường hợp đã được cấp phép rõ ràng mới được truy cập. Nó phù hợp với nguyên tắc **ít đặc quyền nhất (least privilege)**, nhưng không tự động bảo đảm hệ thống an toàn nếu một rule `ALLOW` được viết quá rộng hoặc một đường API bỏ qua kiểm tra.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, default deny giúp người học thực thi phân quyền theo **subject – action – resource – context**, kết hợp RBAC, ABAC, quyền cấp đối tượng, tenant, quản trị policy, kiểm toán và kiểm thử những lỗ hổng như BOLA/IDOR.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **default deny**, **explicit deny**, **deny-overrides** và **fail-closed**.
2. Giải thích kết quả `PERMIT`, `DENY`, `NOT_APPLICABLE` và `INDETERMINATE` trong đánh giá policy.
3. Viết policy chỉ cho phép các tổ hợp chủ thể, hành động, tài nguyên và ngữ cảnh đã xác định.
4. Thực thi quyết định an toàn ở server, kể cả khi gặp action mới, resource không hợp lệ hoặc dependency bị lỗi.
5. Xây bộ kiểm thử chứng minh mọi yêu cầu không có `PERMIT` hợp lệ đều không gây truy cập hoặc thay đổi dữ liệu.

## 2. Mặc định từ chối khác những khái niệm nào?

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Default deny** | Nếu không có căn cứ `PERMIT` hợp lệ sau khi áp dụng chính sách, không cho thực thi | Action `document:archive` mới chưa có rule cho phép |
| **Explicit deny** | Một rule chủ động tuyên bố phải từ chối khi điều kiện xác định đúng | `resource.tenantId != activeTenantId` |
| **Deny-overrides** | Thuật toán phối hợp: một rule `DENY` áp dụng có thể ưu tiên hơn các rule `PERMIT` | `admin` được đọc chung nhưng bị chặn với resource khác tenant |
| **Fail-closed** | Khi quá trình kiểm tra quyền lỗi hoặc thiếu dữ liệu quan trọng, không thực hiện action | Dịch vụ membership timeout khiến không thể xác định quyền |
| **Least privilege** | Chỉ cấp các quyền tối thiểu cần cho nhiệm vụ | `viewer` được đọc nhưng không được xuất hay xóa |

Những thuật ngữ này hỗ trợ nhau nhưng **không đồng nhất**.

**Default deny** trả lời câu hỏi “không có rule cho phép thì sao?”. **Explicit deny** thể hiện một điều kiện từ chối cụ thể. **Deny-overrides** quyết định cách nhiều rule kết hợp. **Fail-closed** nói về hành vi an toàn của điểm thực thi khi không thể kiểm tra quyền đáng tin cậy.

Một hệ thống có thể dùng default deny mà không có nhiều rule `DENY` tường minh: các rule `PERMIT` được mô tả chặt chẽ và tất cả trường hợp còn lại đều bị chặn. Ngược lại, có nhiều rule `DENY` nhưng vẫn nguy hiểm nếu hệ thống mặc định cho phép các trường hợp không khớp bất kỳ rule nào.

### Ví dụ so sánh ba quyết định từ chối

Giả sử có policy: “Editor được sửa tài liệu nháp do mình sở hữu trong tenant của mình”.

| Tình huống | Vì sao không được sửa? | Loại tình huống |
| --- | --- | --- |
| `viewer` thử cập nhật tài liệu nháp | Không có rule `PERMIT` cho hành động của viewer | Default deny |
| `editor` sửa tài liệu thuộc tenant khác | Rule chặn truy cập chéo tenant áp dụng | Explicit deny |
| `editor` hợp lệ nhưng hệ thống không tải được membership | Chưa thể xác định quyền vì dependency lỗi | Fail-closed tại PEP; evaluator có thể báo `INDETERMINATE` |

Ở cả ba trường hợp, **tài liệu không bị sửa**. Tuy nhiên, hệ thống cần giữ nguyên thông tin về lý do để vận hành và kiểm toán.

## 3. Default deny trong policy decision

Một bộ máy policy đầy đủ có thể trả bốn loại decision, thường thấy trong các mô hình như XACML:

| Decision của rule/policy | Diễn giải | Hành vi ở điểm thực thi |
| --- | --- | --- |
| `PERMIT` | Đã xác định được căn cứ cho phép | Có thể thực thi nếu đây là quyết định cuối cùng hợp lệ và mọi nghĩa vụ/điều kiện thực thi đã đáp ứng |
| `DENY` | Có căn cứ từ chối | Không thực thi |
| `NOT_APPLICABLE` | Rule hoặc policy đang xét không áp dụng cho yêu cầu | Phối hợp các policy khác; nếu cuối cùng không có `PERMIT`, không thực thi |
| `INDETERMINATE` | Lỗi đánh giá hoặc thiếu dữ kiện bắt buộc khiến chưa thể kết luận | Không thực thi; ghi nhận và xử lý lỗi đánh giá |

**`NOT_APPLICABLE` không đồng nghĩa `DENY` ở từng rule.** Ví dụ, policy `invoice:read` nhận một yêu cầu `document:update`: policy đó không liên quan. Engine còn có thể đánh giá policy khác dành cho `document:update`. Default deny được áp dụng sau khi kết hợp các chính sách để quyết định rằng **không có quyền cho phép cuối cùng**.

**`INDETERMINATE` không đồng nghĩa `DENY` trong hồ sơ đánh giá.** Ví dụ, PIP mất kết nối khi lấy trạng thái MFA: không thể biết MFA đã đạt chưa. PEP vẫn phải chặn thực thi, nhưng log cần phân biệt lỗi hệ thống với người dùng thật sự thiếu quyền.

Kết quả cuối cùng còn phụ thuộc thuật toán phối hợp như `deny-overrides`, `permit-overrides`, `first-applicable` và xử lý lỗi của engine. Không được dùng khẩu hiệu “mặc định từ chối” để giả định mọi rule `DENY` thắng trong mọi engine. Cần định nghĩa rõ **ngữ nghĩa phối hợp**, mặc định cho tập policy và hành vi của PEP.

### Bảng quyết định rút gọn

```text
Kết quả của một policy:
  PERMIT          -> ứng viên được phép, còn phải xét policy phối hợp
  DENY            -> có từ chối theo policy
  NOT_APPLICABLE  -> xem policy khác, không coi là PERMIT
  INDETERMINATE   -> báo lỗi đánh giá, không coi là PERMIT

Sau bước phối hợp:
  CHỈ quyết định cuối PERMIT hợp lệ -> PEP có thể thực thi
  MỌI trường hợp còn lại            -> PEP không thực thi
```

## 4. Đặt default deny vào mô hình subject – action – resource – context

Một câu hỏi authorization đầy đủ có dạng:

```text
can(subject, action, resource, context) ?
```

| Thành phần | Câu hỏi cần xác minh | Dữ kiện minh họa |
| --- | --- | --- |
| **Subject** | Ai đang yêu cầu? Quyền còn hiệu lực không? | `userId=u17`, membership active, role `editor` trong `T1` |
| **Action** | Muốn làm gì? | `document:read`, `document:update`, `document:export` |
| **Resource** | Trên đối tượng nào? | `D42`, thuộc `T1`, trạng thái `draft`, classification `internal` |
| **Context** | Điều kiện hiện tại là gì? | Active tenant do server xác minh, phiên MFA, thời điểm |
| **Policy** | Tổ hợp nào được cho phép? | Editor chỉ được sửa bản nháp của mình trong tenant |

Default deny yêu cầu không được bỏ qua những thành phần quan trọng:

- **Có quyền trên loại tài nguyên** không có nghĩa có quyền trên mọi **đối tượng cụ thể**. Permission `document:read` vẫn cần kiểm tra ID, owner/ACL, phân loại và tenant.
- **Có role** ở tenant A không làm phát sinh role tương tự ở tenant B.
- **Đã đăng nhập** chỉ chứng minh bước authentication thành công; chưa có authorization cho hành động cụ thể.
- **Có quyền đọc** không ngụ ý được cập nhật, xuất hay xóa; action mới cần rule tường minh.
- **Giá trị do client gửi** như `isAdmin`, `role`, `tenantId`, `mfaVerified` không mặc nhiên đáng tin cậy.

Default deny chỉ có ý nghĩa khi hệ thống xác định được **điểm thực thi**: một rule đúng trong tài liệu thiết kế không chặn được request nếu API, GraphQL resolver, background job hay đường tải file bỏ qua bước authorization.

## 5. Ví dụ quy tắc default deny cho ứng dụng tài liệu

Giả sử ứng dụng có tenant `T1` và `T2`, các vai trò `viewer`, `editor`, `admin`, và resource `document` gồm `tenantId`, `ownerId`, `status`, `classification`.

Chính sách nghiệp vụ minh họa:

1. Chỉ xem xét chủ thể có **membership còn hiệu lực ở tenant đã xác minh**.
2. Tài liệu phải thuộc tenant đó, chưa bị xóa.
3. Với tài liệu `internal`, mọi thành viên có một trong ba role trên được `document:read`.
4. Với tài liệu `restricted`, chỉ `admin` có phiên MFA hợp lệ được `document:read`.
5. `editor` được `document:update` khi tài liệu là `draft` và chính mình là owner; `admin` trong tenant được cập nhật tài liệu `draft`.
6. `document:export` chỉ dành cho `admin` có phiên MFA hợp lệ.
7. Các action còn lại, bao gồm `document:delete`, **chưa được cấp quyền** trong chính sách minh họa này.

### Kết quả với các yêu cầu khác nhau

| Yêu cầu | Kết quả | Nguyên nhân |
| --- | --- | --- |
| Viewer ở `T1` đọc tài liệu `internal` của `T1` | `PERMIT` | Khớp rule đọc |
| Viewer ở `T1` đọc tài liệu `restricted` | Không cho phép | Không có rule `PERMIT` phù hợp |
| Admin ở `T1` đọc tài liệu `restricted` của `T1`, MFA hợp lệ | `PERMIT` | Đạt đủ điều kiện |
| Admin ở `T1` đọc tài liệu `restricted` của `T2` | Không cho phép | Ranh giới tenant chặn |
| Editor ở `T1` sửa bản nháp do mình sở hữu | `PERMIT` | Đúng role, owner, trạng thái và tenant |
| Editor sửa tài liệu đã phát hành | Không cho phép | Không có rule cho trạng thái này |
| Admin ở `T1` yêu cầu `document:delete` | Không cho phép | Action chưa có rule cho phép |
| Admin đúng quyền nhưng PIP không tải được trạng thái membership | Không cho phép thực thi | Lỗi đánh giá: xử lý an toàn, có thể báo `INDETERMINATE` |

Nếu product yêu cầu admin được xóa tài liệu, cần thiết kế **action, điều kiện và bộ kiểm thử riêng** cho `document:delete`. Không nên gộp quyền xóa vào `document:update` hay tự suy ra từ tên role `admin`.

### Ví dụ YAML minh họa

```yaml
# Pseudocode của chính sách, không phải cú pháp chạy trực tiếp của một engine.
id: document-access
version: 1
scope: tenant
defaultEffect: DENY
combiningAlgorithm: deny-overrides

rules:
  - id: deny-cross-tenant
    effect: DENY
    when: >-
      resource.tenantId != context.activeTenantId
      or subject.membership.tenantId != context.activeTenantId
  - id: deny-inactive-member
    effect: DENY
    when: subject.membership.active != true
  - id: allow-internal-read
    effect: PERMIT
    action: document:read
    when: >-
      resource.status != deleted
      and resource.classification == internal
      and subject.membership.role in [viewer, editor, admin]
  - id: allow-restricted-read
    effect: PERMIT
    action: document:read
    when: >-
      resource.status != deleted
      and resource.classification == restricted
      and subject.membership.role == admin
      and context.mfaVerified == true
  - id: allow-draft-update
    effect: PERMIT
    action: document:update
    when: >-
      resource.status == draft
      and (
        subject.membership.role == admin
        or (
          subject.membership.role == editor
          and resource.ownerId == subject.id
        )
      )
  - id: allow-export
    effect: PERMIT
    action: document:export
    when: >-
      resource.status != deleted
      and subject.membership.role == admin
      and context.mfaVerified == true
```

Trong một engine cụ thể, **phạm vi rule `DENY`, kết hợp policy và xử lý giá trị thiếu phải được định nghĩa chính xác**. Nếu không tải được `resource.tenantId`, không được mặc nhiên coi điều kiện “khác tenant” là `false` rồi đi tiếp tới `PERMIT`. Ví dụ YAML chỉ diễn tả ý tưởng; bước triển khai cần ánh xạ sang engine đã chọn và kiểm tra thực tế.

## 6. Luồng thực thi default deny ở server

**PEP (Policy Enforcement Point)** là nơi buộc kết quả phân quyền có hiệu lực, thường ở API, service method hoặc data gateway. **PDP (Policy Decision Point)** đánh giá policy và trả decision. **PIP (Policy Information Point)** cung cấp dữ kiện như membership và thuộc tính tài liệu. **PAP (Policy Administration Point)** quản trị và phát hành policy.

```mermaid
flowchart TD
    A["Client yêu cầu một action trên resource"] --> B["PEP xác thực subject và tenant"]
    B --> C["Tải membership, resource, context từ nguồn tin cậy"]
    C --> D{"Dữ liệu bắt buộc có hợp lệ?"}
    D -->|Không| E["Lỗi đánh giá / không thực thi"]
    D -->|Có| F["PDP xét rule và kết hợp policy"]
    F --> G{"Decision cuối = PERMIT hợp lệ?"}
    G -->|Có| H["PEP thực thi action với ràng buộc phù hợp"]
    G -->|Không| I["PEP chặn action"]
    E --> J["Ghi nhận lỗi / kiểm toán"]
    I --> J
    H --> J
```

Thứ tự tối ưu có thể thay đổi theo kiến trúc. Một hệ thống có thể chặn sớm nếu không xác thực được người dùng hoặc tenant, trước khi tải resource. Tuy nhiên, **không có nhánh lỗi nào được phép tự thực thi action**.

### Ví dụ TypeScript: chỉ cho phép các trường hợp đã định nghĩa

Các kiểu dữ liệu sau là mô hình minh họa. Dữ liệu đầu vào phải được kiểm tra ở runtime khi lấy từ phiên, cơ sở dữ liệu và dịch vụ khác.

```ts
type Role = "viewer" | "editor" | "admin";
type Decision =
  | { effect: "PERMIT"; reason: string }
  | { effect: "DENY"; reason: string };

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published" | "deleted";
  classification: "internal" | "restricted";
};

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type AuthzInput = {
  subjectId: string;
  action: string;
  activeTenantId: string;
  membership: Membership | null;
  resource: Document | null;
  mfaVerified: boolean;
};

function authorizeDocument(input: AuthzInput): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const permit = (reason: string): Decision => ({ effect: "PERMIT", reason });
  const { subjectId, action, activeTenantId, membership, resource, mfaVerified } = input;

  // Những điều kiện cơ sở áp dụng cho mọi action được bảo vệ.
  if (membership?.active !== true) return deny("no-active-membership");
  if (!resource || resource.status === "deleted") return deny("missing-resource");
  if (membership.role !== "viewer" && membership.role !== "editor" &&
      membership.role !== "admin") return deny("invalid-role");
  if (resource.status !== "draft" && resource.status !== "published") {
    return deny("invalid-resource-status");
  }
  if (resource.classification !== "internal" &&
      resource.classification !== "restricted") {
    return deny("invalid-classification");
  }
  if (membership.tenantId !== activeTenantId ||
      resource.tenantId !== activeTenantId) {
    return deny("tenant-mismatch");
  }

  // Không có nhánh mặc định PERMIT khi gặp action mới.
  switch (action) {
    case "document:read":
      if (resource.classification === "internal") {
        return permit("internal-read");
      }
      if (resource.classification === "restricted" &&
          membership.role === "admin" && mfaVerified === true) {
        return permit("restricted-read");
      }
      break;

    case "document:update":
      if (resource.status !== "draft") break;
      if (membership.role === "admin" ||
          (membership.role === "editor" && resource.ownerId === subjectId)) {
        return permit("draft-update");
      }
      break;

    case "document:export":
      if (membership.role === "admin" && mfaVerified === true) {
        return permit("admin-export-with-mfa");
      }
      break;
  }

  // Action lạ, vai trò không đủ hoặc điều kiện không thỏa đều không cấp quyền.
  return deny("no-permit-rule-matched");
}
```

Đây là một **evaluator có hai kết quả nghiệp vụ** sau khi dữ liệu đã được kiểm chứng. Một engine policy có thể hỗ trợ thêm `NOT_APPLICABLE` và `INDETERMINATE`; ở tầng này, chúng không được phép biến thành `PERMIT`.

**Lưu ý triển khai:** TypeScript không tự bảo vệ chương trình khỏi dữ liệu sai kiểu ở runtime. Adapter tải membership/resource cần xác thực role, trạng thái, classification và tenant; giá trị thiếu, không hợp lệ hoặc lỗi PIP phải làm dừng quá trình cho phép. Nếu dùng bộ đánh giá bốn kết quả, lỗi nguồn thuộc tính cần được báo là lỗi đánh giá thay vì đánh đồng với việc membership thật sự không tồn tại.

### Ví dụ API: PEP bắt buộc kiểm tra trước khi trả dữ liệu

```ts
async function readDocument(request: Request, documentId: string) {
  const session = await requireAuthenticatedSession(request);
  const activeTenantId = await resolveVerifiedTenant(session);

  let membership: Membership | null;
  let document: Document | null;
  try {
    // Hàm truy vấn ném lỗi khi nguồn dữ liệu không khả dụng.
    membership = await loadCurrentMembership(session.userId, activeTenantId);
    document = await findDocumentInTenant(documentId, activeTenantId);
  } catch (error) {
    await auditEvaluationError({
      subjectId: session.userId,
      action: "document:read",
      resourceId: documentId,
      reason: "attribute-source-unavailable",
    });
    // Không coi lỗi dependency là quyền cho phép hay không có membership.
    throw new ServiceUnavailableError();
  }

  const decision = authorizeDocument({
    subjectId: session.userId,
    action: "document:read",
    activeTenantId,
    membership,
    resource: document,
    mfaVerified: session.mfaVerified,
  });
  await auditAuthorizationDecision({
    subjectId: session.userId,
    action: "document:read",
    resourceId: documentId,
    tenantId: activeTenantId,
    ...decision,
  });

  if (decision.effect !== "PERMIT" || !document) {
    throw new NotFoundError(); // Ví dụ lựa chọn che giấu đối tượng.
  }
  return toAuthorizedDocumentView(document);
}
```

Hàm `loadCurrentMembership` chỉ trả `null` khi đã xác minh thành công là không có membership; lỗi kết nối phải **ném lỗi**. Tương tự, `findDocumentInTenant` phải truy vấn có ràng buộc tenant; không cho client tự quyết định `activeTenantId` hoặc `mfaVerified`. `toAuthorizedDocumentView` chỉ trả những trường được phép đọc.

Nếu dùng evaluator có thể ném exception, PEP phải bắt lỗi đánh giá ở lớp thích hợp và **không trả dữ liệu**. Tài liệu đọc ra cũng cần nhất quán với dữ liệu đã kiểm tra; với thao tác ghi hoặc tài nguyên chuyển tenant, cân nhắc transaction, kiểm tra lại hoặc điều kiện cập nhật ngay tại thời điểm thực thi.

## 7. Default deny áp dụng tới RBAC, ABAC và quyền đối tượng thế nào?

| Cách tổ chức quyền | Điều kiện cho phép | Nếu thiếu hoặc không khớp |
| --- | --- | --- |
| **RBAC** | Subject có role và permission đúng action, đúng scope | Không suy ra quyền từ role gần giống hoặc vai trò của tenant khác |
| **ABAC** | Thuộc tính subject/resource/context thỏa policy | Thuộc tính bắt buộc không đáng tin cậy thì không cấp quyền |
| **ACL** | Có quan hệ/chia sẻ hiệu lực trên resource cụ thể | Không suy ra quyền từ đối tượng khác cùng loại |
| **ReBAC** | Quan hệ owner/collaborator hợp lệ với resource đích | Không giả định quan hệ cha/con luôn tạo kế thừa |
| **Multi-tenant** | Membership và resource đều thuộc tenant được xác minh | Chặn truy cập chéo tenant dù role là `admin` |
| **Field-level** | Subject có quyền sửa/đọc trường cụ thể | Không trả hoặc sửa trường nhạy cảm chỉ vì được truy cập object |

Một ví dụ về **default deny ở mức trường**: người dùng được `employee:read` để xem hồ sơ đồng nghiệp nhưng chưa được cấp quyền đọc `salary`. API phải dùng projection/serializer có chính sách, không trả cả bản ghi rồi trông cậy frontend ẩn cột lương.

Với **update**, việc client gửi `{ "ownerId": "u17" }` hoặc `{ "isAdmin": true }` không làm phát sinh quyền thay chủ hoặc nâng cấp đặc quyền. Trường không được cập nhật qua action đó phải bị từ chối bằng allowlist và policy chuyên biệt. Default deny chỉ bảo vệ được field khi **điểm thực thi thực sự kiểm tra field/action**.

## 8. Default deny cho danh sách, tìm kiếm, tải tệp và tác vụ nền

Một lỗ hổng phổ biến là bảo vệ endpoint xem một object nhưng quên những đường khác tới cùng dữ liệu.

### Danh sách và phân trang

Giả sử user được xem các tài liệu `internal` của tenant `T1`; nếu là admin với MFA thì được xem thêm `restricted`. Một truy vấn minh họa:

```sql
-- Chỉ chạy sau khi server đã xác minh membership còn hiệu lực ở tenant.
SELECT id, tenant_id, owner_id, status, classification
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND status <> 'deleted'
  AND (
    classification = 'internal'
    OR (
      classification = 'restricted'
      AND :is_tenant_admin = TRUE
      AND :mfa_verified = TRUE
    )
  )
ORDER BY id
LIMIT :page_size;
```

Tham số `is_tenant_admin` phải suy ra từ membership đáng tin cậy; `verified_tenant_id` do server xác minh. Quy tắc lọc này phải **tương đương với policy đọc**. Chỉ phân trang *sau* khi lọc quyền; cũng phải kiểm soát `count`, search suggestions, thống kê và export để tránh lộ metadata của tài nguyên bị cấm.

### URL tải file và truy cập trực tiếp

Tệp đính kèm, bản PDF, CSV xuất dữ liệu, object-storage URL và endpoint `/download` đều là đường tới resource. Default deny yêu cầu quyền tải phải có rule rõ ràng và kiểm tra tại thời điểm thích hợp. Signed URL nếu dùng phải có scope/hạn dùng/khả năng thu hồi phù hợp; URL khó đoán không tự thay thế policy.

### Bulk operation và background job

Với `bulk-export`, `bulk-update` hoặc xử lý nền, mỗi resource có thể thuộc tenant, chủ sở hữu và trạng thái khác nhau. Phải kiểm tra **từng tài nguyên và action** hoặc dùng phép lọc tương đương được chứng minh đúng. Service account/worker có thể có policy riêng, nhưng không được mặc nhiên bỏ qua ranh giới dữ liệu của người dùng khởi tạo tác vụ.

## 9. Fail-closed khi thiếu dữ liệu hoặc thành phần kiểm tra gặp lỗi

Default deny có hiệu quả khi mọi lỗi kiểm tra đều không dẫn tới thực thi:

| Sự cố | Cách xử lý an toàn | Cần phân biệt trong log |
| --- | --- | --- |
| Không có rule cho action mới | Không thực thi | Không có rule cho phép |
| Membership được tra cứu thành công nhưng không tồn tại | Không thực thi | Quyền không được cấp |
| PIP timeout, không tải được membership | Không thực thi, trả lỗi thích hợp | Lỗi dependency, không phải người dùng chắc chắn thiếu quyền |
| Không tải được policy version | Không thực thi | Lỗi cấu hình/phân phối policy |
| Resource không tồn tại hoặc nằm ngoài tenant | Không trả dữ liệu | Kết quả tìm kiếm/phạm vi, tránh tiết lộ đối tượng |
| Policy engine trả `INDETERMINATE` | Không thực thi | Lỗi đánh giá và mã nguyên nhân |
| Cache giữ `PERMIT` sau khi thu hồi quyền | Tuân thủ thời gian sống và invalidation được thiết kế | Quyền đã cũ, cache/version mismatch |

Tránh đoạn mã sai sau:

```ts
// SAI: lỗi kiểm tra quyền bị biến thành cho phép.
async function unsafeCheck(request: unknown): Promise<boolean> {
  try {
    return await authorizationService.isAllowed(request);
  } catch {
    return true;
  }
}
```

Đoạn mã an toàn hơn phân biệt **không được phép** và **không thể đánh giá**:

```ts
async function enforceAuthorization(request: AuthzRequest): Promise<void> {
  let decision: "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
  try {
    decision = await authorizationService.evaluate(request);
  } catch (error) {
    await auditAuthorizationFailure(request, "evaluation-error");
    throw new ServiceUnavailableError();
  }

  if (decision === "INDETERMINATE") {
    await auditAuthorizationFailure(request, "indeterminate");
    throw new ServiceUnavailableError();
  }
  if (decision !== "PERMIT") {
    throw new ForbiddenError();
  }
}
```

Ở đây `AuthzRequest` và các dịch vụ được dùng là hợp đồng minh họa. Trong hệ thống thực tế, phải kiểm tra cả tính hợp lệ của cấu trúc decision, policy version, scope và mọi nghĩa vụ bắt buộc trước khi thực thi. Một `PERMIT` được cache không tự hợp lệ mãi mãi; cần thiết kế TTL, phân vùng khóa cache theo subject/action/resource/tenant/context và cơ chế thu hồi.

**Fail-closed không có nghĩa mọi lỗi đều phải trả HTTP `403`.** Khi chưa xác thực, API thường dùng `401`; khi đã đánh giá và bị từ chối, có thể dùng `403` hoặc `404` để tránh lộ đối tượng; lỗi không đánh giá được có thể dùng `500`/`503`. Việc mapping cần nhất quán, còn nguyên tắc bất biến là **không có hành động bảo vệ nào được thực thi khi thiếu `PERMIT` cuối cùng hợp lệ**.

## 10. Các sai lầm thường phá vỡ default deny

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Không match rule thì trả `true` | Action mới được phép trước khi có policy | Default `DENY`, chỉ trả `PERMIT` từ rule hợp lệ |
| Chỉ bảo vệ giao diện hoặc nút bấm | Gọi API trực tiếp vẫn truy cập được | Đặt PEP ở server và mọi điểm truy cập dữ liệu |
| Kiểm tra `isAuthenticated` thay vì quyền trên object | BOLA/IDOR: thay ID để xem/sửa dữ liệu người khác | Kiểm tra subject, action, resource và context |
| Role `admin` không có scope | Admin tenant T1 tác động tenant T2 | Gắn role/membership với tenant và đối chiếu resource |
| Thiếu thuộc tính mặc định thành giá trị cho phép | Thiếu `classification` được hiểu là `internal` | Validate schema, xử lý `INDETERMINATE`/fail-closed |
| Dùng `permit-overrides` vô tình át rule từ chối | Rule `ALLOW` chung làm lỏng rào chắn | Quy định kết hợp rule, viết test xung đột |
| Bỏ qua kiểm tra field/update | Người sửa nội dung tự đổi `ownerId`/`tenantId` | Allowlist và action riêng cho trường nhạy cảm |
| Lỗi dependency trả `ALLOW` | PIP/PDP lỗi trở thành bypass | Catch lỗi không cấp quyền, log và cảnh báo |
| Permission cache tồn tại quá lâu | Quyền đã thu hồi vẫn còn hiệu lực | Version/TTL/invalidation và kiểm tra lại với action nhạy cảm |
| Kiểm tra trước rồi ghi sau thiếu điều kiện | Resource đổi tenant/trạng thái giữa kiểm tra và ghi | Transaction, version check, điều kiện ghi phù hợp |
| Test chỉ các yêu cầu hợp lệ | Không thấy lỗi truy cập sai tenant hoặc action chưa định nghĩa | Test ma trận `DENY` và lỗi đánh giá |

Chính sách default deny **không tự giải quyết mọi lỗ hổng** như CSRF, injection, thiếu validation hay rò rỉ qua log. Các lớp bảo vệ đó vẫn phải có; default deny tập trung vào việc **không trao quyền nếu chưa có căn cứ chính sách**.

## 11. Kiểm toán, vận hành và thay đổi policy

Policy nên được quản lý với **ID, version, phạm vi, người sở hữu và quy trình phê duyệt**. Mỗi lần bổ sung role, action hoặc loại resource cần kiểm tra cả quyền mới được mở và các yêu cầu tiếp tục bị chặn.

Đối với từng lần ra quyết định, log nội bộ có thể ghi:

```json
{
  "subjectId": "u17",
  "action": "document:export",
  "resourceType": "document",
  "resourceId": "D42",
  "tenantId": "T1",
  "decision": "DENY",
  "reasonCode": "no-permit-rule-matched",
  "policyId": "document-access",
  "policyVersion": "v1"
}
```

Không ghi token, bí mật MFA hay nội dung tài liệu vào log. Mã lý do chi tiết nên dành cho audit nội bộ khi việc công khai có thể tiết lộ sự tồn tại của resource hoặc quy tắc nhạy cảm.

Một hệ thống có thể theo dõi các tín hiệu:

- **`DENY` tăng bất thường:** có thể do thay đổi policy, lỗi hành vi client hoặc hành vi truy cập không hợp lệ.
- **`NOT_APPLICABLE` tăng:** có thể xuất hiện action/resource mới chưa được gắn policy thích hợp.
- **`INDETERMINATE` tăng:** thường báo lỗi nguồn thuộc tính, phiên bản policy hoặc quá trình đánh giá.
- **Các lần `DENY → PERMIT` khi phát hành version mới:** cần được người review kiểm tra vì đó là phần mở rộng quyền.

Tại **PAP**, mỗi bản policy được phê duyệt nên có version bất biến; **PDP** phải biết bản đang đánh giá; **PEP** phải chặn nếu không có decision hợp lệ. Các thay đổi role/ACL ở PIP cần cơ chế đồng bộ và thu hồi được thiết kế để không duy trì quyền cũ quá lâu.

## 12. Bộ kiểm thử default deny

Từ policy tài liệu ở phần 5, các ca sau cần có cả unit test cho evaluator và integration test qua API:

| Ca kiểm thử | Input / tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Đọc `internal` hợp lệ | Viewer còn active, tài liệu cùng tenant, chưa xóa | `PERMIT` |
| Đọc `restricted` thiếu role | Viewer cùng tenant, MFA hợp lệ | Không cho phép |
| Đọc `restricted` thiếu MFA | Admin cùng tenant, MFA `false` | Không cho phép |
| Đọc `restricted` hợp lệ | Admin cùng tenant, MFA `true` | `PERMIT` |
| Sửa nháp chính chủ | Editor, tài liệu nháp cùng tenant, owner phù hợp | `PERMIT` |
| Sửa nháp người khác | Editor, `ownerId` khác subject | Không cho phép |
| Sửa tài liệu đã phát hành | Admin cùng tenant, tài liệu `published` | Không cho phép |
| Truy cập chéo tenant | Admin T1, tài liệu T2 | Không cho phép, không lộ dữ liệu |
| Membership hết hiệu lực | Role vẫn có tên nhưng `active=false` | Không cho phép |
| Action mới chưa khai báo | `document:archive` | Không cho phép |
| Action sai kiểu/tên không hợp lệ | Client gửi chuỗi action bất kỳ | Validation từ chối hoặc default deny |
| Resource không có | Tra cứu hợp lệ trả `null` | Không cho phép |
| Thiếu classification đáng tin cậy | PIP trả dữ liệu không hợp lệ | Không cấp quyền, ghi nhận lỗi dữ liệu |
| PIP/PDP timeout | Service đánh giá lỗi | Không thực thi; có log lỗi |
| Cập nhật hàng loạt | Một phần object có quyền, phần còn lại bị cấm | Không thay đổi object bị cấm |
| Quyền thu hồi | Membership đã mất quyền, cache còn quyết định cũ | Không cấp quyền vượt quá chiến lược thu hồi đã phê duyệt |
| API tải file trực tiếp | Không có quyền đọc resource cha | Không trả nội dung file |
| Quy tắc xung đột | Có `PERMIT` chung và `DENY` cùng tenant/scope phù hợp | Đúng theo combining rule đã định nghĩa; không vượt rào chắn |

### Bất biến bảo mật cần kiểm tra

```text
Với mọi request:
  nếu không có PERMIT cuối cùng hợp lệ,
  thì tài nguyên và dữ liệu được bảo vệ không bị truy cập/sửa đổi.

Với mọi subject chỉ có membership ở T1:
  không action nào được tác động lên resource chỉ thuộc T2,
  trừ khi có chính sách chia sẻ liên tenant tường minh, hợp lệ.

Với mọi action mới chưa được cấp rule:
  kết quả thực thi mặc định là không cho phép.
```

Có thể dùng **property-based testing** để sinh nhiều tổ hợp subject, action, resource và context, không chỉ một vài ID cố định. Với thao tác ghi, ngoài kiểm tra HTTP status cần **đọc lại database** để xác nhận những yêu cầu bị từ chối không làm đổi dữ liệu, trạng thái, version hoặc quan hệ sở hữu.

## 13. Bài tập vận dụng: phân quyền cập nhật ticket

Một hệ thống xử lý yêu cầu hỗ trợ có hai tenant `A`, `B`. Ticket có các thuộc tính `id`, `tenantId`, `assigneeId`, `status`, `classification`, `version`. Vai trò: `agent`, `lead`, `auditor`.

Yêu cầu nghiệp vụ:

1. `agent` được `ticket:update-description` khi ticket thuộc tenant của mình, được phân công cho mình và đang `open`.
2. `lead` được `ticket:assign` trên ticket cùng tenant, còn `open`; người nhận mới phải có membership hợp lệ ở tenant đó.
3. `auditor` chỉ được `ticket:read` trong tenant của mình; ticket `restricted` đòi phiên MFA đã xác minh.
4. Không ai được sửa ticket `closed` bằng các action update thông thường.
5. Action `ticket:delete` chưa được sản phẩm hỗ trợ, nên không được bất kỳ role nào thực thi.

**Yêu cầu thực hành:** viết bảng policy mô tả `PERMIT` tường minh cho từng action; nêu điều kiện chặn chéo tenant và membership đã thu hồi; xác định những thuộc tính nào cần đọc từ server; thiết kế xử lý khi không tải được ticket hoặc membership; viết ít nhất tám ca kiểm thử, bao gồm một action chưa biết, payload cố đổi `tenantId`, thiếu MFA và dịch vụ policy timeout.

**Gợi ý tự đối chiếu:** `lead` không tự được xóa ticket; `agent` không được đổi `assigneeId` qua API cập nhật mô tả; `auditor` có quyền đọc không có quyền sửa; thuộc tính `tenantId` phải được xác minh từ resource thật. Trường hợp engine không đánh giá được cần **chặn thực thi và báo lỗi phù hợp**, còn trường hợp có dữ kiện chắc chắn không đủ quyền là từ chối theo policy.

## 14. Ghi nhớ

**Default deny** có nghĩa **không có quyền được cấp một cách ngầm định**: khi không có quyết định cuối cùng `PERMIT` hợp lệ, PEP không được thực thi action trên resource. Nó phải được kết hợp với kiểm tra chủ thể, hành động, đối tượng, ngữ cảnh và ranh giới tenant tại server. **Explicit deny**, thuật toán phối hợp policy và **fail-closed** bổ sung những cơ chế khác nhau; cần phân biệt chúng để ghi log và xử lý lỗi chính xác. Khi thêm action, resource hoặc role mới, hãy bắt đầu từ trạng thái **chưa có quyền**, chỉ mở những trường hợp đã được mô tả và kiểm thử đầy đủ.
