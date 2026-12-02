# Policy repository: kho lưu trữ và quản lý chính sách phân quyền

Trong một hệ thống có RBAC, ABAC, quyền trên từng đối tượng và nhiều tenant, chính sách phân quyền không thể chỉ tồn tại dưới dạng một vài điều kiện `if (role === "admin")` nằm rải rác trong mã nguồn. Khi số lượng dịch vụ, vai trò và quy tắc tăng, nhóm vận hành phải biết **quy tắc nào đang có hiệu lực, ai thay đổi nó, thay đổi được phê duyệt ra sao và có thể khôi phục phiên bản an toàn nào nếu xảy ra sự cố**.

**Policy repository** là thành phần quản lý nguồn chính sách, phiên bản, trạng thái phê duyệt và bản phát hành dùng để đánh giá quyền. Bài học thuộc chương **Policy management** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`: nắm nền tảng phân quyền theo **subject – action – resource – context**, phân biệt xác thực với quyết định cấp quyền, thực hành RBAC/ABAC, quyền cấp đối tượng và tenant, kiểm soát phía server, kiểm toán và kiểm thử lỗ hổng truy cập.

Ví dụ xuyên suốt: tổ chức cung cấp ứng dụng quản lý tài liệu cho nhiều công ty. Tenant A cho phép nhân viên có vai trò `editor` chỉnh sửa tài liệu nội bộ; tenant B yêu cầu thêm điều kiện chủ sở hữu và tài liệu chưa bị khóa. Các quy tắc có thể cùng được lưu trong kho chính sách nhưng phải được phát hành, chọn và đánh giá **đúng phạm vi tenant**.

## 1. Policy repository giải quyết vấn đề gì?

Một repository chính sách tốt hỗ trợ những nhu cầu sau:

- **Nguồn chính sách có kiểm soát:** lưu điều kiện cho phép/từ chối theo hành động, tài nguyên, tenant và ngữ cảnh; có thể giải thích nguồn gốc của một quyết định.
- **Phiên bản hóa:** biết chính xác nội dung `revision 12` khác `revision 11` ở điểm nào, lưu được lịch sử và đối chiếu quyết định với phiên bản đã dùng.
- **Quản lý vòng đời:** phân biệt bản nháp, bản được duyệt, bản phát hành và bản ngừng dùng; tránh sửa trực tiếp chính sách đang chạy.
- **Phân tách môi trường và phạm vi:** chính sách được thử ở staging trước khi áp dụng production; một tenant không thể vô ý sử dụng chính sách của tenant khác.
- **Kiểm thử, mô phỏng và rà soát:** nhận diện thay đổi khiến chủ thể bất ngờ được cấp thêm quyền hoặc bị từ chối.
- **Khôi phục và kiểm toán:** quay về phiên bản đã biết an toàn khi cần, giữ dấu vết người phê duyệt, người phát hành và thời điểm đổi chính sách.

Repository là một **nguồn dữ liệu quản trị**. Nó không tự động thay thế việc gọi kiểm quyền tại server. Nếu endpoint bỏ qua điểm thực thi chính sách thì kho chính sách có được quản lý tốt đến đâu cũng không ngăn truy cập trái phép.

## 2. Phân biệt repository, PDP, PEP và dữ liệu phân quyền

```mermaid
flowchart LR
    A[Policy author] --> B[Policy repository]
    R[Reviewer] --> B
    B -->|Approved immutable bundle| P[Policy distributor/cache]
    P --> D[PDP: đánh giá chính sách]
    C[API / Service PEP] -->|Subject + Action + Resource + Context| D
    D -->|Allow / Deny / Error| C
    C -->|Decision + revision| L[Audit]
    B -->|Change / publish events| L
    U[Identity, membership, resource DB] --> C
```

| Thành phần | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| **Policy repository** | Lưu nội dung, metadata, phiên bản, approval, lịch sử phát hành | Tự cho phép request chỉ vì có policy phù hợp |
| **Policy decision point (PDP)** | Đánh giá chính sách áp dụng với `subject + action + resource + context` | Mặc định `allow` khi policy không đọc được |
| **Policy enforcement point (PEP)** | Chặn/cho thực hiện thao tác tại API, service hoặc lớp truy cập dữ liệu | Tin quyết định từ frontend mà không kiểm tra lại |
| **Identity / membership** | Cung cấp danh tính, trạng thái, role/grant hiện hành | Gộp role ở mọi tenant thành quyền toàn cục |
| **Resource store** | Cung cấp tenant, owner, classification, trạng thái đối tượng | Trả dữ liệu ngoài tenant trước khi kiểm quyền |
| **Audit** | Ghi quyết định và lịch sử thay đổi chính sách | Dùng message lỗi công khai thay cho dữ liệu điều tra nội bộ |

Ví dụ: người dùng `user-42` gửi `PATCH /documents/doc-7`. PEP xác thực subject, tìm tài liệu trong tenant đã xác minh, xác định action `document:update` và đưa dữ liệu cần thiết cho PDP. PDP đánh giá **bản chính sách đang có hiệu lực** được lấy từ repository/distributor, trả `allow` hoặc `deny`. PEP mới thực thi hoặc từ chối thao tác. Audit ghi lại quyết định cùng revision.

**Policy repository lưu quy tắc; permission assignment lưu quan hệ được cấp quyền.** Chẳng hạn chính sách quy định `editor` có thể cập nhật tài liệu `internal`, còn bảng membership xác định user nào đang có role `editor` tại tenant nào. Hai nguồn có thể độc lập nhưng đều phải được xem xét khi đánh giá quyền.

## 3. Những đối tượng dữ liệu nên quản lý

Một cách tổ chức dễ kiểm soát là coi mỗi bản phát hành là một **policy bundle bất biến**, chứa đủ các quy tắc cần thiết để PDP đánh giá trong một phạm vi. Repository lưu bản bundle và con trỏ tới bản đang chạy.

| Đối tượng | Trường gợi ý | Mục đích |
| --- | --- | --- |
| `PolicyBundle` | `scopeKey`, `revision`, `schemaVersion`, `document`, `sha256`, `createdAt`, `createdBy` | Nội dung chính sách bất biến |
| `Review` / `Approval` | `scopeKey`, `revision`, `reviewerId`, `result`, `approvedAt`, `checksDigest` | Xác nhận bản được duyệt và bằng chứng kiểm tra |
| `ReleaseChannel` | `environment`, `scopeKey`, `activeRevision`, `generation`, `activatedAt` | Chỉ đến revision đang áp dụng |
| `PolicyChangeEvent` | `actorId`, `action`, `fromRevision`, `toRevision`, `reason`, `requestId` | Truy vết tạo/sửa/duyệt/phát hành/rollback |
| `PolicyTestCase` | `subject`, `action`, `resource`, `context`, `expectedDecision` | Kiểm tra thay đổi chính sách trước và sau phát hành |

**Phân biệt ba khái niệm phiên bản:**

1. `schemaVersion` nói định dạng của policy document. Thay schema cần tương thích bộ đọc hoặc bước chuyển đổi có kiểm soát.
2. `revision` xác định **nội dung** một bản chính sách cụ thể; sau khi tạo và cố định nội dung thì không sửa trực tiếp.
3. `generation` của release channel tăng mỗi lần chuyển con trỏ tới revision, kể cả khi rollback về revision cũ. Nhờ đó có thể nhận ra một sự kiện phát hành mới mà không cần tạo lại bundle.

Ví dụ `production/tenant:A` có `activeRevision=18`, `generation=34`. Nếu sự cố buộc quay về bản 17, con trỏ đổi thành `activeRevision=17` và `generation=35`. Bản 18 vẫn tồn tại trong lịch sử để phục vụ điều tra.

`scopeKey` chỉ được tạo từ định danh tenant đã xác minh hoặc cơ chế phạm vi chính sách nội bộ. Không lấy chuỗi tùy ý từ client rồi dùng nó làm căn cứ chọn bản chính sách. Nên đặt quy ước rõ, ví dụ `tenant:A`, `tenant:B`, `global`; mọi giao diện truy vấn phải kiểm soát quyền theo scope.

## 4. Cấu trúc của một policy document

Một policy document nên có định dạng khai báo ổn định để nhóm quản trị hiểu, kiểm thử và so sánh phiên bản. Ví dụ dưới đây là **minh họa DSL**, không đại diện cho cú pháp chuẩn của một policy engine cụ thể:

```json
{
  "schemaVersion": 1,
  "scope": {
    "type": "tenant",
    "tenantId": "tenant-A"
  },
  "policyId": "documents-access",
  "revision": 18,
  "defaultEffect": "deny",
  "combiningAlgorithm": "deny-overrides",
  "rules": [
    {
      "id": "deny-locked-document-update",
      "effect": "deny",
      "actions": ["document:update"],
      "resourceType": "document",
      "when": {
        "resource.locked": true
      }
    },
    {
      "id": "allow-editor-update-internal",
      "effect": "allow",
      "actions": ["document:update"],
      "resourceType": "document",
      "when": {
        "subject.rolesInActiveTenant": { "contains": "editor" },
        "subject.tenantId": { "equalsField": "resource.tenantId" },
        "resource.classification": { "in": ["public", "internal"] }
      }
    }
  ]
}
```

Trong ví dụ, quyết định phải có các quy ước **được định nghĩa rõ trong evaluator**:

- Mặc định **`deny`** nếu không có rule `allow` phù hợp.
- Với `deny-overrides`, một rule `deny` phù hợp thắng rule `allow` phù hợp.
- Khi thiếu thuộc tính bắt buộc hoặc không đọc được rule, evaluator phải đưa ra quyết định an toàn (`deny` hoặc trạng thái lỗi khiến PEP từ chối thực thi); tuyệt đối không tự suy ra `allow`.
- Điều kiện `subject.tenantId = resource.tenantId` phải dựa trên thuộc tính đã xác minh tại server. Các ví dụ `contains`, `equalsField` và `in` chỉ có nghĩa khi DSL định nghĩa cụ thể cú pháp, kiểu dữ liệu và ngữ nghĩa khớp.
- Khi nhiều bundle (global và tenant) cùng áp dụng, **thứ tự kết hợp và độ ưu tiên phải được công bố và kiểm thử**. Không dựa vào thứ tự nhận từ database hoặc “rule đầu tiên” ngẫu nhiên.

Đối với production, nên biên dịch/kiểm tra policy document qua một trình phân tích cú pháp có schema chặt, kiểm tra tên action/resource/attribute và chỉ cho phép toán tử đã hỗ trợ. Không sử dụng `eval()` hay thực thi tùy ý biểu thức do người dùng cung cấp để áp dụng chính sách.

## 5. Các giai đoạn của vòng đời chính sách

```mermaid
flowchart TD
    A[Draft: tạo revision mới] --> B[Validate schema + lint]
    B --> C[Test + simulate + diff]
    C --> D[Review / approval]
    D --> E[Staging activation]
    E --> F[Đánh giá canary / monitoring]
    F --> G[Production activation]
    G --> H[Monitor + audit]
    H -->|Phát hiện sự cố| I[Rollback pointer]
    I --> H
    H -->|Cần thay đổi| A
```

### 5.1. Draft — soạn thay đổi

Người quản trị đề xuất một revision mới, ghi lý do, ticket liên quan và phạm vi áp dụng. Bản nháp có thể còn sửa trong khu vực làm việc của công cụ authoring, nhưng khi đóng gói thành **revision chính thức**, nội dung phải bất biến. Việc sửa policy đang active tại chỗ khiến không thể tái hiện quyết định cũ.

### 5.2. Validate — kiểm tra cấu trúc và an toàn

Trước khi nhận vào kho chính thức, kiểm tra: JSON/schema hợp lệ, operator được hỗ trợ, action và resource type tồn tại, kiểu dữ liệu nhất quán, policy ID duy nhất trong bundle, không có trường không xác định, không đưa secret vào nội dung và không có nhánh `allow` vô điều kiện ngoài chủ đích.

Cần xác định rõ *deny by default*, sự kết hợp giữa các rule và cách xử lý thuộc tính thiếu hoặc lỗi. Lưu hash nội dung chuẩn hóa để phát hiện lệch nội dung. Hash bảo đảm phát hiện khác biệt khi được kiểm chứng bằng nguồn tin cậy, nhưng **hash đơn lẻ không chứng minh tác giả hay quyền phát hành**; cần thêm kiểm soát truy cập, chữ ký hoặc kênh phân phối tin cậy khi phù hợp.

### 5.3. Test và simulate — dự đoán tác động

Với từng thay đổi, chạy các ca điển hình: role hợp lệ, role không đủ, khác tenant, resource bị khóa, object owner thay đổi, policy bị thiếu trường. Nếu có dữ liệu mô phỏng từ quyết định thực tế, chỉ dùng dữ liệu đã giảm thiểu/ràng buộc quyền truy cập.

Một bản diff có ý nghĩa không chỉ là “đổi 5 dòng JSON” mà còn cần ước lượng tập quyết định thay đổi: **`deny → allow`** là cấp thêm quyền, **`allow → deny`** là thu hẹp quyền. Những thay đổi quyền rộng cần review đặc biệt; tập test không thể chứng minh không có mọi lỗ hổng nên vẫn cần kiểm soát ở runtime.

### 5.4. Review và phê duyệt

Áp dụng nguyên tắc phân tách trách nhiệm cho thay đổi nhạy cảm: người soạn không tự duyệt bản do mình soạn nếu quy trình không cho phép. Ghi danh tính người duyệt, thời điểm, revision và hash nội dung được duyệt. Nếu nội dung thay đổi sau duyệt thì approval cũ không còn giá trị cho nội dung mới.

### 5.5. Publish và activate

Phát hành tạo hoặc chuyển con trỏ `activeRevision` của môi trường và scope. Nên có điều kiện so khớp phiên bản đang chạy (optimistic concurrency) để tránh hai lần publish ghi đè quyết định của nhau. Một môi trường production không được mặc nhiên lấy revision thử nghiệm của staging.

### 5.6. Observe và rollback

Sau activate, theo dõi tỷ lệ từ chối, lỗi policy resolution, độ trễ evaluator, bất thường số lượng hành động nhạy cảm và kiểm thử canary theo phạm vi. Rollback chuyển con trỏ về **revision cũ đã kiểm chứng**, tạo sự kiện phát hành mới và phát tín hiệu invalidation cache. Việc quay lại bản cũ phải qua quyền và audit tương tự publish; không xoá revision gây sự cố khỏi lịch sử.

## 6. Thiết kế lưu trữ: immutable revision và active pointer

Một cách triển khai với PostgreSQL là lưu revision và con trỏ active riêng nhau. Sơ đồ sau tập trung vào bất biến và tính nhất quán; hệ thống thật phải bổ sung quyền, quy trình approval, bản ghi audit/outbox và kiểm soát phạm vi.

```sql
CREATE TABLE policy_revisions (
  scope_key     text        NOT NULL,
  revision      bigint      NOT NULL CHECK (revision > 0),
  schema_version integer    NOT NULL CHECK (schema_version > 0),
  content       jsonb       NOT NULL,
  sha256        char(64)    NOT NULL,
  author_id     text        NOT NULL,
  created_at    timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (scope_key, revision),
  UNIQUE (scope_key, sha256)
);

CREATE TABLE policy_channels (
  scope_key       text        NOT NULL,
  environment     text        NOT NULL
    CHECK (environment IN ('staging', 'production')),
  active_revision bigint      NOT NULL,
  generation      bigint      NOT NULL DEFAULT 1 CHECK (generation > 0),
  activated_at    timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (scope_key, environment),
  FOREIGN KEY (scope_key, active_revision)
    REFERENCES policy_revisions(scope_key, revision)
);
```

**Các bất biến quan trọng:**

1. `(scope_key, revision)` định danh một nội dung chính sách. Không có thao tác `UPDATE content` hoặc `DELETE revision` trong luồng publish; hạn chế quyền sửa trực tiếp bằng phân quyền database và quy trình vận hành.
2. `policy_channels` chỉ ra revision đang active cho đúng scope và môi trường. Foreign key ngăn con trỏ chỉ đến revision không tồn tại trong cùng scope.
3. `generation` tăng mỗi lần con trỏ thay đổi để nhận diện lần phát hành và làm mới cache.
4. `scope_key` phải được server xác định từ scope hợp lệ; không dùng giá trị do client khai báo để bỏ qua giới hạn tenant.
5. Lưu approval, yêu cầu thử nghiệm và sự kiện phát hành ở bảng hoặc dịch vụ phù hợp. **Bảng trên chưa đủ để bảo đảm rằng một revision đã được duyệt**; đây là trách nhiệm của luồng publish.

Nếu dùng nhiều policy rời rạc, cần xác định thế nào là một **snapshot nhất quán**. Ví dụ global rule revision 8 và tenant rule revision 16 có thể phụ thuộc lẫn nhau; nếu mỗi service tự tải một phiên bản khác nhau, cùng request có thể nhận quyết định không ổn định. Một lựa chọn là build **effective bundle** hoàn chỉnh cho từng tenant rồi phát hành một revision bất biến, ghi rõ phiên bản các thành phần nguồn.

## 7. Publish an toàn với kiểm tra đồng thời

Giả sử hai quản trị viên đồng thời duyệt và phát hành revision 19 và 20 trong production. Nếu cả hai chỉ gọi `UPDATE policy_channels SET active_revision = ...` thì lần cập nhật cuối có thể ghi đè kết quả trước mà không ai biết.

Với transaction và điều kiện `expectedRevision`, service có thể từ chối lần publish dựa trên trạng thái cũ. Mẫu logic sau là **giả mã SQL trong một transaction**, không phải một script có thể chạy độc lập vì các bước xác thực và kiểm tra approval cần được cài đặt tại service:

```sql
BEGIN;

-- Trước bước này, service đã xác thực người phát hành và scope.
-- Trong transaction, khóa con trỏ hiện tại để tránh race.
SELECT active_revision, generation
FROM policy_channels
WHERE scope_key = :scope_key
  AND environment = :environment
FOR UPDATE;

-- Bắt buộc kiểm tra:
-- 1) exactly one channel đang được khóa và current revision khớp expected;
-- 2) target revision tồn tại đúng scope;
-- 3) approval/test gate hợp lệ cho đúng hash/revision và environment;
-- 4) actor được quyền publish tại đúng scope.
-- Nếu bất kỳ điều kiện nào sai: ROLLBACK và báo lỗi xung đột/từ chối.

UPDATE policy_channels
SET active_revision = :target_revision,
    generation = generation + 1,
    activated_at = now()
WHERE scope_key = :scope_key
  AND environment = :environment
  AND active_revision = :expected_revision;

-- Kiểm tra row count = 1; ngược lại ROLLBACK.
-- Trong cùng transaction, ghi sự kiện vào audit/outbox để
-- publisher thông báo revision mới sau commit.

COMMIT;
```

Với channel chưa tồn tại, phải có quy trình khởi tạo được kiểm soát và xử lý cạnh tranh khi tạo mới (ví dụ khóa phù hợp/unique constraint). Không dùng các lệnh `UPDATE` phía trên để “vô tình” tạo chính sách mặc định cho tenant chưa cấu hình. Nếu policy bắt buộc mà chưa được phát hành, runtime cần xử lý như trạng thái **không có chính sách hợp lệ**, theo nguyên tắc fail closed.

Một bản ghi audit publish có thể chứa:

```json
{
  "eventType": "policy.activated",
  "eventId": "2d87b82c-581b-4ddd-a01d-0a307aeae773",
  "requestId": "req-9081",
  "actorId": "user-policy-admin",
  "scopeKey": "tenant:A",
  "environment": "production",
  "fromRevision": 18,
  "toRevision": 19,
  "generation": 35,
  "approvedBy": "user-security-reviewer",
  "reason": "ticket-SEC-284"
}
```

Sự kiện này phục vụ điều tra nội bộ; không đưa toàn bộ policy hoặc các định danh nhạy cảm vào response công khai. Nếu yêu cầu lưu audit bền vững, sử dụng transaction/outbox hoặc cơ chế có độ tin cậy tương đương để bảo đảm publish và dấu vết phát hành không tách rời nhau.

## 8. Đọc đúng phiên bản chính sách ở runtime

PEP thường không đọc trực tiếp mọi dòng trong repository cho mỗi request. Runtime có thể nhận bundle từ policy distribution service hoặc cache, nhưng phải đảm bảo **đúng scope, môi trường, phiên bản và tính toàn vẹn**.

```ts
type Subject = Readonly<{
  id: string;
  activeTenantId: string; // Đã kiểm tra membership phía server.
  rolesInTenant: readonly string[];
}>;

type Resource = Readonly<{
  id: string;
  type: "document";
  tenantId: string;
  ownerId: string;
  locked: boolean;
  classification: "public" | "internal" | "restricted";
}>;

type PolicySnapshot = Readonly<{
  scopeKey: string;
  environment: "production";
  revision: number;
  generation: number;
  verifiedDocument: unknown; // Đã được parse/validate từ nguồn tin cậy.
}>;

type PolicyDecision =
  | { effect: "allow"; matchedRuleIds: readonly string[] }
  | { effect: "deny"; reasonCode: string };

type Dependencies = {
  getActivePolicy(
    scopeKey: string,
    environment: "production"
  ): Promise<PolicySnapshot | null>;
  decide(input: {
    policy: PolicySnapshot;
    subject: Subject;
    action: "document:update";
    resource: Resource;
    context: { requestId: string };
  }): Promise<PolicyDecision>;
  updateDocumentIfStillAllowed(input: {
    document: Resource;
    subject: Subject;
    expectedPolicyRevision: number;
  }): Promise<void>;
  auditDenied(input: {
    requestId: string;
    subjectId: string;
    tenantId: string;
    resourceId: string;
    action: string;
    revision: number;
    reasonCode: string;
  }): Promise<void>;
};

class NotFound extends Error {}
class Forbidden extends Error {}
class PolicyUnavailable extends Error {}

export async function updateDocument(
  subject: Subject,
  resource: Resource | null, // Đã truy vấn với tenant filter.
  requestId: string,
  deps: Dependencies
): Promise<void> {
  if (!resource || resource.tenantId !== subject.activeTenantId) {
    throw new NotFound();
  }

  // Mỗi tenant dùng effective bundle được phát hành riêng.
  const scopeKey = `tenant:${subject.activeTenantId}`;
  const snapshot = await deps.getActivePolicy(scopeKey, "production");

  if (
    !snapshot ||
    snapshot.scopeKey !== scopeKey ||
    snapshot.environment !== "production"
  ) {
    throw new PolicyUnavailable();
  }

  // getActivePolicy phải kiểm tra nguồn, hash/chữ ký nếu áp dụng,
  // schema và độ tươi cache trước khi trả snapshot.
  const decision = await deps.decide({
    policy: snapshot,
    subject,
    action: "document:update",
    resource,
    context: { requestId }
  });

  if (decision.effect !== "allow") {
    await deps.auditDenied({
      requestId,
      subjectId: subject.id,
      tenantId: subject.activeTenantId,
      resourceId: resource.id,
      action: "document:update",
      revision: snapshot.revision,
      reasonCode: decision.reasonCode
    });
    throw new Forbidden();
  }

  // Hàm ghi phải ràng buộc tenant, trạng thái và quyền còn hiệu lực
  // theo chiến lược nhất quán của ứng dụng, trước khi tạo tác dụng phụ.
  await deps.updateDocumentIfStillAllowed({
    document: resource,
    subject,
    expectedPolicyRevision: snapshot.revision
  });
}
```

Ví dụ giả định rằng `getActivePolicy` chỉ trả về **snapshot đã được kiểm chứng**. Nếu dịch vụ phân phối trả bundle sai scope, chưa xác minh hash, không tương thích schema, bị thu hồi hoặc vượt giới hạn độ tươi, service phải dừng đánh giá và từ chối thực thi. `decide` có thể ném lỗi khi gặp rule không hợp lệ; lỗi này không được biến thành quyết định `allow`.

Hàm `updateDocumentIfStillAllowed` là một hợp đồng bảo mật, không chỉ là cập nhật SQL. Trong production, cần xác định cách xử lý tình huống tài nguyên hoặc quyền đã đổi sau khi PDP kiểm tra: ràng buộc tenant và các điều kiện quan trọng trong transaction, kiểm tra phiên bản, hoặc tái đánh giá đúng chỗ. Tham số `expectedPolicyRevision` giúp theo dõi sự nhất quán nhưng **chỉ truyền revision không tự bảo đảm quyền được kiểm tra lại**.

Nếu chính sách đổi ngay sau khi request đã lấy snapshot, một request đang chạy có thể vẫn sử dụng revision cũ. Cần định nghĩa rõ **mức độ nhất quán và mục tiêu thời gian thu hồi** cho từng hành động. Các thao tác nhạy cảm như đổi role, xóa dữ liệu hàng loạt hoặc xuất dữ liệu có thể yêu cầu kiểm tra phiên bản đang active hoặc tái đánh giá tại thời điểm commit.

## 9. Chính sách toàn cục, policy theo tenant và thứ tự ưu tiên

Một hệ thống thường có ba nguồn:

- **Global baseline:** những ràng buộc mọi tenant phải tuân thủ, ví dụ cấm truy cập chéo tenant hoặc bắt buộc re-authentication trước khi thay đổi cấu hình nhạy cảm.
- **Tenant policy:** những quy tắc riêng của doanh nghiệp A hoặc B, ví dụ role `editor` được phép sửa tài liệu nào.
- **Resource facts / grants:** owner, trạng thái đối tượng, membership, quyền cấp riêng cho user/nhóm, được cung cấp từ nguồn dữ liệu nghiệp vụ tại thời điểm đánh giá.

Ví dụ, nếu tenant A cấu hình “editor được cập nhật mọi tài liệu”, cấu hình đó không được làm mất một **global deny** bắt buộc như “không truy cập đối tượng thuộc tenant khác”. Cách phối hợp cần được định nghĩa rõ: build effective bundle kiểm tra các bất biến toàn cục, hoặc evaluator kết hợp rule theo thuật toán đã công bố.

Tránh triển khai kiểu “nếu tenant policy không tìm thấy thì `allow` theo global policy” trừ khi đó thực sự là chính sách được thiết kế và phê duyệt. Nếu thiếu dữ liệu cần thiết cho một quyết định, phải xử lý an toàn. Không chọn policy chỉ theo `tenantId` do client gửi; cần đối chiếu tenant trong authorization context từ session/token/membership đã kiểm chứng.

Khi dùng **role hierarchy**, deny overrides, policy inheritance hoặc exception, ghi rõ cách kết hợp các rule và có test cho xung đột giữa allow/deny. Một test quan trọng: người dùng giữ vai trò `admin` ở tenant B nhưng là `viewer` ở tenant A; policy repo không được đưa role B vào quyết định của tài liệu A.

## 10. Cache, đồng bộ và độ tươi của chính sách

Repository có thể cập nhật con trỏ active nhanh, nhưng nhiều PDP instance đang giữ policy ở cache. Phải lựa chọn một chiến lược rõ ràng để tránh áp dụng sai chính sách:

| Cách tiếp cận | Lợi ích | Rủi ro cần xử lý |
| --- | --- | --- |
| Fetch active pointer + bundle mỗi lần | Dễ thấy bản đang active | Độ trễ và phụ thuộc repository/distributor |
| Cache bundle theo `scopeKey + environment + revision` | Nội dung bất biến, dễ tái sử dụng | Phải kiểm tra revision đang active và giới hạn độ tươi |
| Push invalidation sau publish | PDP nhận thông báo nhanh | Mất sự kiện hoặc kết nối gián đoạn cần cơ chế đối chiếu định kỳ |
| Poll active generation | Phát hiện cập nhật bị bỏ lỡ | Có độ trễ giữa các lần poll |
| Snapshot theo request | Một request dùng một revision rõ ràng | Quyền thu hồi khẩn cấp có thể cần đánh giá lại |

**Khóa cache không được thiếu scope và environment.** `tenant:A/production/revision:18` và `tenant:B/production/revision:18` là hai bundle khác nhau. Tránh nhầm lẫn giữa “cache của policy document” với “cache của quyết định cấp quyền”: cache quyết định còn phụ thuộc subject, action, resource, grants và context nên nguy hiểm hơn.

Với nguồn chính sách bị gián đoạn, phải đặt giới hạn **max staleness** theo độ rủi ro. Có hệ thống chấp nhận đọc một revision đã biết tốt trong một khoảng ngắn cho thao tác ít nhạy cảm; nhưng một số yêu cầu phải fail closed khi không kiểm chứng được bản active. Đây là lựa chọn chính sách vận hành phải được quy định và kiểm thử, không được lập trình ngầm theo kiểu `catch { return true; }`.

Thực hiện rollback đồng nghĩa đổi active pointer và generation; publisher phải thông báo để các PDP vô hiệu hóa trạng thái active cũ. Có thể giữ cache bundle revision cũ do nó bất biến, nhưng phải chọn **con trỏ active mới** trước khi tiếp tục đánh giá.

## 11. Bảo mật kho chính sách và quy trình quản trị

Kho chính sách là một thành phần nhạy cảm: thay đổi một rule có thể cấp quyền cho hàng nghìn người. Các biện pháp quan trọng gồm:

1. **Quyền theo hành động quản trị:** phân biệt `policy:read`, `policy:draft`, `policy:approve`, `policy:publish`, `policy:rollback`, `policy:audit:read`; kiểm tra quyền ở server cho đúng scope và environment.
2. **Phân tách trách nhiệm:** sử dụng reviewer độc lập hoặc quy trình phê duyệt nhiều người khi tăng quyền hoặc sửa policy bảo vệ tài nguyên quan trọng.
3. **Kiểm soát truy cập vào nguồn và artifact:** giới hạn quyền sửa trực tiếp database, registry, Git repository hoặc kho bundle; bảo vệ branch, tag và pipeline phát hành nếu dùng GitOps.
4. **Tính toàn vẹn:** lưu digest, kiểm tra nội dung khi phân phối, xác định provenance và chữ ký trong môi trường cần chống giả mạo artifact.
5. **Audit bất biến theo yêu cầu:** ghi ai tạo, sửa, duyệt, từ chối, phát hành và rollback, thời điểm, scope, revision/hash, lý do và kết quả. Bảo vệ chính hệ thống lưu audit.
6. **Giới hạn dữ liệu:** policy có thể chứa tên nhóm, thuộc tính nhạy cảm hoặc thông tin cấu trúc nội bộ; không đưa rule đầy đủ vào thông báo `403` cho client.
7. **Giảm tác động sự cố:** có quy trình thu hồi khẩn cấp, kịch bản rollout từng tenant, giám sát bất thường và cách xử lý policy không tải được.
8. **Tách bí mật:** không lưu API key, mật khẩu hoặc token trong DSL policy. Nếu policy cần thông tin nhạy cảm, dùng tham chiếu và dịch vụ quản lý bí mật có phân quyền.

Git có thể là một lớp lưu phiên bản tiện cho việc review và diff, nhưng riêng lịch sử commit **không đủ** bảo đảm đúng phiên bản đang phục vụ ở runtime. Vẫn cần quản lý bản phát hành, quyền publish, kiểm tra artifact, phạm vi tenant và trạng thái phân phối.

## 12. Kiểm thử policy repository và việc áp dụng policy

Không chỉ test một rule trong isolation. Cần test cả quy trình thay đổi và đường đi thực tế từ repository đến PEP.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Revision có JSON sai schema hoặc toán tử lạ | Bị chặn ở validate; không được activate |
| Draft có rule `allow all` ngoài chủ đích | Lint/test phát hiện theo guardrail, reviewer có cơ sở từ chối |
| Reviewer duyệt hash A, author thay thành hash B | Approval A không hợp lệ cho B |
| User chỉ có quyền `policy:draft` gọi publish | Bị từ chối; active pointer không đổi |
| Admin tenant A phát hành cho tenant B | Bị chặn do sai scope; không sửa channel B |
| Hai publish đồng thời cùng expectedRevision | Chỉ một publish thành công; lần còn lại nhận conflict |
| Publisher audit/outbox lỗi trong transaction | Con trỏ active không commit nếu audit là bắt buộc |
| Rollback về revision đã biết tốt | `activeRevision` trở về bản cũ; `generation` tăng; audit có sự kiện rollback |
| PDP nhận bundle khác scope hoặc hash sai | Không sử dụng; từ chối thực thi và báo lỗi vận hành |
| Tenant A và B cùng revision number | Cache/PDP vẫn chọn đúng bundle theo scope |
| Global deny xung đột tenant allow | Kết quả tuân theo thuật toán kết hợp đã thiết kế |
| Không tìm thấy policy active cần thiết | Không tự cho phép request |
| PDP/distributor timeout | Fail closed theo chính sách; không phát sinh hành động trái phép |
| Invalidation bị mất | Poll/reconciliation phát hiện generation mới trong giới hạn được yêu cầu |
| Role/grant bị thu hồi, policy chưa thay | Request tiếp theo bị đánh giá với membership hiện hành theo mục tiêu thu hồi |
| Resource đổi trạng thái sau khi kiểm quyền | Không commit tác động trái phép khi điều kiện đã thay đổi |
| User thử BOLA/IDOR bằng cách sửa resource ID | Resource ngoài tenant không được trả hoặc sửa; phản hồi không lộ metadata |
| Production chưa phát hành policy staging | Không vô ý áp dụng revision staging ở production |

Đối với kiểm thử tích hợp, ghi lại **revision/generation được sử dụng trong quyết định**, cùng `requestId` và các trường audit đủ để tái dựng ca lỗi. Xác minh cả response và trạng thái dữ liệu: HTTP `403` nhưng database đã cập nhật vẫn là lỗ hổng phân quyền.

## 13. Tình huống thực hành: đổi chính sách xuất báo cáo

Ứng dụng có hai tenant:

- **Tenant A:** role `analyst` được xem dashboard nhưng không được xuất dữ liệu khách hàng.
- **Tenant B:** role `analyst` được xuất báo cáo tổng hợp khi `classification=internal` và người dùng vừa xác thực mạnh.
- **Global baseline:** không được xuất dữ liệu khách hàng thuộc tenant khác và không cho phép nếu không xác định được owner/tenant của tập dữ liệu.

Nhóm sản phẩm muốn cho `analyst` của tenant A quyền xuất báo cáo tổng hợp có điều kiện. Hãy thiết kế một thay đổi qua repository:

1. Tạo revision mới của effective bundle cho tenant A, không sửa nội dung revision đang active.
2. Mô tả rule `allow` cho `report:export` và cách giữ nguyên global deny.
3. Chuẩn bị ca test cho ba nhóm: `analyst` ở A, `analyst` ở B và người ngoài tenant. Thêm ca policy engine timeout, thiếu `classification` và export chứa dữ liệu chéo tenant.
4. Yêu cầu review và phê duyệt đúng revision/hash; thử ở staging rồi publish production bằng `expectedRevision`.
5. Ghi sự kiện activate, kiểm tra generation ở PDP và đo tỷ lệ `report:export` allow/deny sau phát hành.
6. Nếu phát hiện xuất dữ liệu sai phạm vi, quay con trỏ về revision trước, bảo đảm các PDP nhận revision mới đang active và xác minh lại các thao tác nhạy cảm.

Một đáp án đúng phải mô tả được **policy nào đang có hiệu lực cho tenant và môi trường nào**, kiểm quyền trên **subject – action – resource – context** bằng dữ liệu đáng tin cậy, có kiểm thử chống cấp quyền ngoài dự kiến và có đường rollback được kiểm soát.

## 14. Checklist áp dụng

Trước khi đưa policy repository vào môi trường thật, kiểm tra các câu hỏi sau:

- Chính sách có **schema, revision và nội dung bất biến** để xác định chính xác thứ đã được duyệt và phát hành không?
- Mỗi bản đang chạy có **scope/tenant/environment** cụ thể, với một con trỏ active và quy tắc kết hợp rõ ràng không?
- Quyền `draft / approve / publish / rollback` có được thực thi tại server và ghi audit độc lập không?
- Pipeline có kiểm tra schema, quyền tăng thêm, trường hợp từ chối và truy cập chéo tenant trước khi activate không?
- Publisher có xử lý cạnh tranh, đảm bảo audit và thông báo cache invalidation không?
- PDP/PEP có từ chối an toàn khi chính sách không có, bị hỏng, lỗi nguồn hoặc không đủ độ tươi không?
- Có giám sát revision/generation đang chạy, độ trễ phân phối, tỷ lệ từ chối và quy trình rollback đã kiểm thử không?
- Các endpoint và worker thực thi dữ liệu có kiểm quyền theo **resource thật và tenant hiện hành**, kể cả khi thay đổi chính sách trong lúc request đang chạy không?

Một policy repository được thiết kế tốt tạo ra **tính truy nguyên và khả năng kiểm soát thay đổi** cho hệ thống phân quyền. An toàn của toàn hệ thống phụ thuộc đồng thời vào nguồn dữ liệu quyền hiện hành, cách phân phối revision, đánh giá chính sách và điểm thực thi quyền tại server.
