# Batch authorization: đánh giá phân quyền theo lô an toàn và hiệu quả

Trong ứng dụng nhiều tài nguyên, một request có thể cần kiểm tra quyền trên hàng chục hoặc hàng trăm đối tượng: danh sách tài liệu, kết quả tìm kiếm, một trang dashboard, bảng hóa đơn hoặc thao tác cập nhật hàng loạt. Nếu mỗi tài nguyên lại yêu cầu một lần gọi policy engine và nhiều truy vấn lấy membership, hệ thống dễ gặp vấn đề **N+1 authorization checks**: độ trễ tăng, dịch vụ phân quyền chịu nhiều kết nối và chi phí hạ tầng khó kiểm soát.

**Batch authorization** là kỹ thuật gom nhiều yêu cầu đánh giá quyền có liên quan thành một hoặc một số lời gọi có kiểm soát để giảm chi phí vận chuyển và tái sử dụng dữ liệu chung, trong khi **vẫn đưa ra quyết định trên từng subject – action – resource – context phù hợp**. Gom lời gọi không được biến một quyết định cho phép thành quyền bao trùm những tài nguyên chưa được đánh giá.

Bài thuộc chương **Performance** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Người học vận dụng nền tảng phân biệt xác thực với phân quyền, RBAC/ABAC, quyền cấp đối tượng và tenant, kiểm tra ở server, quản lý chính sách, audit và kiểm thử lỗ hổng truy cập. Trọng tâm của tối ưu hóa là **giảm độ trễ mà không thay đổi ngữ nghĩa cấp quyền**.

## 1. Phân biệt batch authorization với bulk operation

Hai khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Mục đích | Ví dụ | Lưu ý bảo mật |
| --- | --- | --- | --- |
| **Batch authorization** | Đánh giá nhiều quyết định quyền trong một lời gọi | `canRead([doc1, doc2, doc3])` | Mỗi tài nguyên vẫn có quyết định riêng |
| **Bulk operation** | Thực hiện nhiều thao tác nghiệp vụ | `bulkUpdate([doc1, doc2, doc3])` | Quy định atomic hoặc partial success và kiểm quyền từng đối tượng |
| **Batch data loading** | Lấy thuộc tính nhiều tài nguyên bằng một truy vấn | `SELECT ... WHERE id IN (...)` | Ràng buộc tenant và quyền truy cập trước khi trả dữ liệu |
| **Authorization-aware query** | Đưa điều kiện quyền vào truy vấn danh sách | Lọc tài liệu được xem trước phân trang | Điều kiện query phải tương đương chính sách, không bỏ sót ABAC |
| **Decision cache** | Tái sử dụng kết quả quyền hợp lệ trong phạm vi cho phép | Cache theo subject/action/resource/tenant/version | Có rủi ro stale permission và chọn nhầm key |

Ví dụ, yêu cầu hiển thị 30 tài liệu có thể dùng batch authorization để quyết định tài liệu nào được xem. Nhưng yêu cầu **xóa 30 tài liệu** đòi hỏi thêm quy tắc giao dịch và hành vi khi chỉ 29 tài liệu được phép xóa. Việc gửi một batch đến PDP không trả lời câu hỏi “nên xóa cả lô hay một phần”; đó là **hợp đồng nghiệp vụ** cần thiết kế riêng.

Đối với mọi kiến trúc, một access token hợp lệ chỉ xác nhận bằng chứng danh tính. Nó **không** thay cho quyết định `document:read` hoặc `document:delete` trên từng resource.

## 2. Vì sao N+1 authorization gây chậm?

Giả sử service trả 50 tài liệu. Sau khi tải danh sách, service lặp:

```ts
// Minh họa anti-pattern, không phải đề xuất.
for (const document of documents) {
  const decision = await policyClient.decide({
    subject, action: "document:read", resource: document
  });
  if (decision.effect === "Permit") {
    visibleDocuments.push(document);
  }
}
```

Nếu chạy tuần tự, 50 lần gọi network có thể chịu 50 vòng truyền/nhận, chưa kể truy vấn membership và thuộc tính lặp lại. Nếu gọi `Promise.all` không giới hạn, độ trễ có thể giảm nhưng tạo đột biến số kết nối, áp lực CPU, giới hạn tốc độ và nguy cơ cạn tài nguyên khi page lớn.

Một cách nhìn gần đúng về thời gian:

```text
Sequential:
  T ≈ số quyết định × (round-trip + thời gian đánh giá mỗi quyết định)

Batch:
  T ≈ một/vài round-trip + chuẩn bị dữ liệu chung
      + chi phí đánh giá từng tài nguyên + chi phí đóng gói kết quả
```

Đây là **mô hình khái niệm**, không phải cam kết benchmark. Batch thường giảm chi phí network và việc tải context lặp lại, nhưng không nhất thiết giảm số phép kiểm tra logic bên trong PDP. Nếu policy rất phức tạp, batch quá lớn hoặc PDP phải gọi PIP riêng cho từng đối tượng, hiệu quả có thể kém hoặc gây timeout.

Mục tiêu không đơn giản là ít request nhất, mà là **tối ưu độ trễ end-to-end trong giới hạn đúng đắn và khả năng phục hồi**.

## 3. Kiến trúc batch PDP/PEP

```mermaid
flowchart TD
    U[Client request] --> A[API / Service PEP]
    A --> I[Xác thực session/token]
    I --> M[Resolve verified subject + tenant membership]
    M --> R[Load candidate resources with tenant filter]
    R --> G[Group checks by policy scope / action / context]
    G --> P[Batch PDP call]
    P --> D[Per-resource decisions]
    D --> V{Validate complete response}
    V -->|Missing / error / mismatch| F[Fail closed]
    V -->|Valid| E[Enforce per-resource results]
    E --> X[Read projection / guarded write]
    X --> L[Audit + metrics]
```

Các trách nhiệm cần tách rõ:

- **PEP** (*Policy Enforcement Point*) ở API hoặc service sở hữu dữ liệu tập hợp đầu vào, kiểm tra và áp dụng từng quyết định. PEP không giao việc thực thi quyền cho client.
- **PDP** (*Policy Decision Point*) đánh giá chính sách RBAC, ABAC, quyền cấp đối tượng, tenant và ngữ cảnh; trả kết quả gắn với **đúng tài nguyên và hành động**.
- **PIP** (*Policy Information Point*) cung cấp thuộc tính của chủ thể, membership, tài nguyên, thời gian, trạng thái hoặc policy context từ nguồn tin cậy.
- **Policy repository/distributor** cung cấp phiên bản chính sách đang hiệu lực; batch phải sử dụng snapshot/phiên bản rõ ràng để dễ giải thích và kiểm toán.
- **Data store** tải resource theo tenant và hỗ trợ điều kiện giao dịch để không cập nhật dữ liệu ngoài quyền sau khi quyết định được đưa ra.

Đặc điểm tối ưu quan trọng là **dùng lại phần chung** (subject, membership, tenant, policy version, môi trường request) nhưng **không hợp nhất phần riêng** (resource, owner, classification, action hoặc điều kiện theo resource).

## 4. Chọn khóa nhóm và phạm vi batch

Không phải mọi request con đều có thể đưa vào cùng một batch mà không phân biệt:

| Thuộc tính | Có thể chia sẻ trong batch? | Điều kiện |
| --- | --- | --- |
| Subject ID | Có | Cùng principal đã được xác thực |
| Active tenant | Có | Membership tenant đã được xác minh; không trộn tenant |
| Action | Thường nên nhóm riêng | Nếu PDP hỗ trợ nhiều action, mỗi kết quả phải gắn action chính xác |
| Policy revision | Nên cố định snapshot | Tránh một batch dùng các revision không nhất quán |
| Resource ID | Không thể thay bằng một ID chung | Mỗi tài nguyên cần được ánh xạ và kiểm quyền |
| Resource attributes | Có thể tải theo lô nhưng giá trị khác nhau | Owner, lock, classification, status phải đến từ nguồn tin cậy |
| Session assurance | Có, nếu cùng request | MFA/re-authentication phải được xác minh |
| Context động | Tùy chính sách | Thời gian, quan hệ dự án, delegations có thể khác giữa item |

Ví dụ, một tài khoản là `viewer` ở tenant A và `editor` ở tenant B. Không được gom các tài liệu A/B vào một batch rồi lấy role `editor` của B để cho phép sửa tài liệu A. Nếu một thao tác quản trị hợp lệ trải nhiều tenant, cần tách nhóm theo tenant và kiểm chứng **ủy quyền liên tenant** bằng chính sách riêng.

Hệ thống nên dùng **context bất biến trong phạm vi một request**, trong đó tenant đã được lựa chọn và xác minh. Batch khác request, session hoặc principal không được chia sẻ kết quả quyết định nếu thiếu cơ chế cách ly/khóa cache đúng.

## 5. Hợp đồng dữ liệu của batch authorization

Một API batch nên nhận đầu vào chuẩn hóa từ server. Ví dụ mô tả khái niệm:

```json
{
  "requestId": "req-348",
  "subject": { "id": "user-42", "tenantId": "tenant-A" },
  "action": "document:update",
  "policyRevision": "policy-v12",
  "resources": [
    { "id": "doc-1", "tenantId": "tenant-A", "ownerId": "user-42", "locked": false },
    { "id": "doc-2", "tenantId": "tenant-A", "ownerId": "user-88", "locked": false },
    { "id": "doc-3", "tenantId": "tenant-A", "ownerId": "user-42", "locked": true }
  ]
}
```

Response cần ánh xạ chắc chắn từng item:

```json
{
  "policyRevision": "policy-v12",
  "decisions": [
    { "resourceId": "doc-1", "effect": "Permit" },
    { "resourceId": "doc-2", "effect": "Deny", "reasonCode": "NOT_OWNER" },
    { "resourceId": "doc-3", "effect": "Deny", "reasonCode": "LOCKED" }
  ]
}
```

Các bất biến của hợp đồng:

1. Mỗi resource được yêu cầu có **đúng một** decision, với `resourceId` (hoặc ID mục yêu cầu có tính duy nhất) rõ ràng.
2. Decision không được chứa ID lạ, ID lặp, thay đổi action/tenant hoặc phiên bản chính sách không được chấp nhận.
3. Kết quả `Permit` chỉ áp dụng cho **action + resource + subject + context đã kiểm chứng**; không áp dụng sang đối tượng khác.
4. `Deny`, `NotApplicable` và `Indeterminate` đều **không được mở đường thực thi**. Nếu cần phân biệt lỗi hạ tầng thì có thể trả lỗi riêng, nhưng phải fail closed.
5. Thiếu item trong response, lỗi parse hoặc timeout không được hiểu là `Permit`. Với thao tác atomic, lỗi của một item cần dừng toàn bộ.
6. Quyết định có thể chứa metadata như `policyRevision` và `matchedRuleIds` cho audit nội bộ; không đưa chi tiết policy hoặc dữ liệu nhạy cảm vào response public nếu không cần thiết.

Một API dựa vào **vị trí trong mảng** cũng có thể hoạt động nếu contract nghiêm ngặt, nhưng phải xác minh tính đầy đủ và thứ tự; ánh xạ bằng ID mục duy nhất thường giúp tránh lệch khi PDP trả kết quả không theo thứ tự input. Nếu resource ID bị lặp trong input, nên chuẩn hóa/deduplicate có chủ đích hoặc **từ chối** nếu semantics không được định nghĩa.

## 6. Kết quả theo lô không tự cấp quyền cho cả lô

Giả sử ba quyết định trên là `Permit, Deny, Deny`. Cách áp dụng phụ thuộc loại thao tác:

| Loại hành động | Cách xử lý phù hợp | Điểm cần lưu ý |
| --- | --- | --- |
| Đọc từng phần tử trong danh sách | Chỉ hiển thị resource có Permit | Không rò nội dung/field của Deny |
| Truy cập từng ID theo API chi tiết | Trả kết quả độc lập từng ID | Có thể che giấu ID ngoài tenant bằng 404 |
| Bulk update **atomic** | Một Deny hoặc lỗi → không cập nhật item nào | Phải bảo đảm rollback toàn bộ |
| Bulk update **partial** | Chỉ cập nhật item được phép; báo trạng thái theo item theo hợp đồng | Không lộ metadata item ngoài quyền |
| Export dữ liệu | Chỉ xuất tập dữ liệu được cấp quyền và đáp ứng action `export` | `read` không tự tương đương `export` |
| Bulk delete | Có thể bắt buộc toàn bộ item đều được phép | Quy định rõ atomicity và kiểm toán |

Đặc biệt không được viết:

```ts
// SAI: chỉ cần một item Permit thì cho cập nhật cả lô.
const canUpdate = decisions.some(d => d.effect === "Permit");
if (canUpdate) await repository.updateAll(requestedIds);
```

Với thao tác atomic, logic cần bảo đảm **mọi** item được Permit (và mọi nghĩa vụ bắt buộc được thỏa mãn), sau đó thực thi qua transaction có ràng buộc quyền và trạng thái. Với partial mode, chỉ tập `allowedIds` được phép chuyển xuống tầng ghi, và DB vẫn phải bảo vệ tenant/owner/state.

**Batch authorization chỉ tối ưu quyết định. Nó không giải quyết thay cho transaction, tính nguyên tử, race condition hoặc tính nhất quán trong workflow bất đồng bộ.**

## 7. Ví dụ TypeScript: atomic bulk update với batch PDP

Ví dụ sau kiểm tra `document:update` cho nhiều tài liệu trong **một tenant**. Nó không dùng role từ body do client khai mà nhận principal đã được xác thực. `getMembership` và `findDocumentsWithinTenant` lấy dữ liệu từ server; `decideBatch` trả kết quả cho từng tài nguyên. Hàm `commitAllGuarded` được định nghĩa bằng **hợp đồng cần hiện thực** ở database/service để bảo vệ ranh giới commit.

```ts
type Principal = Readonly<{
  userId: string;
  tenantId: string;       // Tenant đã xác minh cho request.
}>;

type Membership = Readonly<{
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly string[];
  grantsVersion: string;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
  version: number;
}>;

type ItemChange = Readonly<{ id: string; newTitle: string }>;

type BatchDecision = Readonly<{
  resourceId: string;
  effect: "Permit" | "Deny" | "NotApplicable" | "Indeterminate";
  policyRevision: string;
}>;

type Ports = {
  getMembership(userId: string, tenantId: string): Promise<Membership | null>;

  // Bắt buộc truy vấn WHERE tenant_id = ? AND id IN (...).
  findDocumentsWithinTenant(
    ids: readonly string[],
    tenantId: string
  ): Promise<readonly Document[]>;

  decideBatch(input: {
    subject: { userId: string; tenantId: string; roles: readonly string[] };
    action: "document:update";
    resources: readonly Document[];
    context: { requestId: string; grantsVersion: string };
  }): Promise<readonly BatchDecision[]>;

  // Contract của implementation:
  // - Bắt đầu transaction; khóa/kiểm tra lại từng document + tenant.
  // - Đảm bảo version, owner, locked và grantsVersion còn hợp lệ;
  // - Xác nhận yêu cầu về độ tươi của policy revision.
  // - Nếu một item vi phạm thì rollback TOÀN BỘ;
  // - Ghi audit/outbox hoàn tất cùng commit nếu được yêu cầu.
  commitAllGuarded(input: {
    actorId: string;
    tenantId: string;
    grantsVersion: string;
    policyRevision: string;
    expectedVersions: readonly { id: string; version: number }[];
    changes: readonly ItemChange[];
    requestId: string;
  }): Promise<void>;
};

class BadRequest extends Error {}
class NotFound extends Error {}
class Forbidden extends Error {}
class PolicyUnavailable extends Error {}

export async function updateDocumentsAtomically(
  principal: Principal,
  requestId: string,
  changes: readonly ItemChange[],
  ports: Ports
): Promise<void> {
  // Giới hạn kích thước và cấm ID trùng để bảo toàn mapping.
  if (changes.length === 0 || changes.length > 50) throw new BadRequest();
  const ids = changes.map(c => c.id);
  if (
    ids.some(id => !id || id.length > 128) ||
    new Set(ids).size !== ids.length ||
    changes.some(c => !c.newTitle.trim() || c.newTitle.length > 200)
  ) {
    throw new BadRequest();
  }

  const membership = await ports.getMembership(
    principal.userId,
    principal.tenantId
  );
  if (
    !membership ||
    membership.userId !== principal.userId ||
    membership.tenantId !== principal.tenantId ||
    membership.status !== "active"
  ) {
    throw new Forbidden();
  }

  const documents = await ports.findDocumentsWithinTenant(
    ids, principal.tenantId
  );
  // Không phân biệt ID không tồn tại và ID ngoài tenant.
  const byId = new Map(documents.map(doc => [doc.id, doc]));
  if (
    documents.length !== ids.length ||
    byId.size !== ids.length ||
    documents.some(doc =>
      doc.tenantId !== principal.tenantId || !ids.includes(doc.id)
    )
  ) {
    throw new NotFound();
  }

  // Giữ thứ tự chuẩn theo input, không tin vào thứ tự DB trả về.
  const orderedDocs = ids.map(id => byId.get(id)!);
  const decisions = await ports.decideBatch({
    subject: {
      userId: principal.userId,
      tenantId: principal.tenantId,
      roles: membership.roles
    },
    action: "document:update",
    resources: orderedDocs,
    context: { requestId, grantsVersion: membership.grantsVersion }
  });

  // Fail closed nếu PDP thiếu item, trả ID lạ/lặp hoặc trộn revision.
  const decisionIds = new Set(decisions.map(d => d.resourceId));
  const revisions = new Set(decisions.map(d => d.policyRevision));
  if (
    decisions.length !== ids.length ||
    decisionIds.size !== ids.length ||
    decisions.some(d => !byId.has(d.resourceId)) ||
    revisions.size !== 1 ||
    [...revisions].some(rev => !rev.trim())
  ) {
    throw new PolicyUnavailable();
  }

  // Atomic: chỉ tiếp tục nếu MỌI đối tượng đều Permit.
  if (decisions.some(d => d.effect === "Indeterminate")) {
    throw new PolicyUnavailable();
  }
  if (decisions.some(d => d.effect !== "Permit")) {
    throw new Forbidden();
  }

  await ports.commitAllGuarded({
    actorId: principal.userId,
    tenantId: principal.tenantId,
    grantsVersion: membership.grantsVersion,
    policyRevision: [...revisions][0],
    expectedVersions: orderedDocs.map(doc => ({
      id: doc.id, version: doc.version
    })),
    changes,
    requestId
  });
}
```

**Lưu ý về tính đúng đắn của ví dụ:**

- Code giả định `principal` đã được tạo từ bằng chứng xác thực có kiểm tra session/token, và `tenantId` đã được đối chiếu membership. Nếu chỉ lấy `tenantId` từ header client mà không xác minh, ví dụ mất bảo đảm an toàn.
- `findDocumentsWithinTenant` phải truy vấn theo tenant; kiểm tra kết quả ở service là lớp phòng thủ bổ sung. Không cho đối tượng ngoài tenant lọt vào response hoặc event debug.
- `decideBatch` phải thực sự đánh giá RBAC/ABAC, object grants, owner, locked và các điều kiện chính sách. Một lời gọi batch **không có nghĩa** dùng một Boolean chung cho tất cả resource.
- Hàm `commitAllGuarded` không được chỉ kiểm `version` rồi cập nhật. Phải xác nhận các thuộc tính ABAC, membership/grant và độ tươi policy theo yêu cầu nhất quán tại thời điểm ghi; nếu bất kỳ kiểm tra nào không đạt, rollback cả lô. Với dịch vụ PDP nằm ngoài transaction, cần một chiến lược phù hợp (chẳng hạn kiểm soát revision/epoch và chấp nhận hoặc ngăn thay đổi trong cửa sổ commit).
- Code ví dụ chưa mô hình hóa obligation như MFA/audit bắt buộc. Nếu policy trả obligation, service phải kiểm tra chúng trước khi ghi.
- Với `Indeterminate` hoặc lỗi PDP, không tiếp tục; với `Deny` hoặc `NotApplicable`, từ chối. API có thể chuẩn hóa lỗi công khai theo ngữ cảnh mà không rò ID/tài nguyên bị từ chối.
- Nếu `decideBatch` ném timeout, request phải dừng. Không có nhánh fallback “Permit vì PDP chậm”.

Hàm trên là **mô hình học tập về orchestration**, chưa phải một API triển khai hoàn chỉnh. Chất lượng bảo mật phụ thuộc các port thực hiện đúng hợp đồng và kiểm thử tích hợp ở database/PEP.

## 8. Các lựa chọn khi kết quả một phần được phép

Với API partial bulk, mỗi item có thể có kết quả độc lập. Tuy nhiên, không phải lúc nào cũng nên trả chi tiết “đối tượng X thuộc tenant B nhưng bạn không có quyền”, vì nó có thể tiết lộ sự tồn tại của tài nguyên ngoài phạm vi.

Một response API public có thể dùng mã tối giản:

```json
{
  "operationId": "op-77",
  "results": [
    { "requestItemId": "item-1", "status": "updated" },
    { "requestItemId": "item-2", "status": "forbidden" },
    { "requestItemId": "item-3", "status": "not_found" }
  ]
}
```

Các giá trị `requestItemId` là khóa do request đặt ra đã được validate, không phải chi tiết nội bộ của resource. Có thể trả `not_found` cho cả tài nguyên không tồn tại và ngoài tenant theo chính sách anti-enumeration.

Partial mode cần thiết kế rõ:

1. Mỗi item được kiểm quyền và ghi trong ranh giới trạng thái/transaction phù hợp.
2. Không item bị từ chối nào được cập nhật.
3. Một lỗi hệ thống cần phân biệt với một Deny hợp lệ ở phía audit/metrics; không mặc định là success.
4. Retry phải có idempotency/operation ID để tránh thực thi trùng những item đã thành công.
5. Kết quả không đưa thông tin chi tiết ngoài quyền, đặc biệt trong tenant khác.
6. Nếu workflow tác động liên tài nguyên với các bất biến chung, **partial mode có thể không phù hợp**; nên dùng atomic hoặc saga có kiểm soát và cơ chế bù trừ rõ.

## 9. Batch authorization cho list/search và phân trang

Đọc một trang danh sách khác đáng kể với update một tập ID đã biết.

### 9.1. Lọc kết quả sau khi lấy một trang có thể sai

Giả sử query lấy 20 bản ghi rồi gọi PDP để lọc; chỉ 5 bản ghi được xem. Hệ thống có thể trả 5 phần tử, nhưng `totalCount` và phân trang vẫn được tính trên **toàn bộ bảng**, gây rò số lượng tài nguyên không được phép hoặc làm người dùng bỏ lỡ tài liệu hợp lệ ở các trang khác.

```text
Sai nếu count/pagination dựa trên dữ liệu chưa lọc:
  SELECT 20 items -> authorize 20 -> show 5, totalCount = all items

Đúng hơn với chính sách có thể đưa xuống query:
  apply authorization-equivalent filter -> count/sort/page -> return visible
```

Nếu chính sách dựa trên thuộc tính phức tạp không thể biểu diễn an toàn bằng SQL/query DSL, cần chọn chiến lược có bảo đảm tương đương: truy vấn theo scope rộng hợp lệ, kiểm tra batch theo các trang nội bộ và chỉ tính count/pagination theo tập được phép. Việc này có thể đắt, nhưng **không được hy sinh tính đúng đắn của kết quả** để đạt tốc độ.

### 9.2. Cân nhắc đẩy điều kiện xuống database

Một số điều kiện có thể đưa xuống truy vấn, chẳng hạn `tenant_id = authorizedTenant` hoặc `owner_id = subject.id`. Với điều kiện thuộc tính và quyền phức tạp, cần bảo đảm query **tương đương** quyết định của PDP, không đơn giản hóa thành chỉ lọc tenant khi chính sách còn ABAC hay object grants.

Nếu sử dụng Row-Level Security (RLS) hoặc view có lọc quyền, phải cấu hình trust boundary, principal/tenant context của kết nối và kiểm thử mọi cách truy vấn, kể cả raw SQL hoặc worker. RLS bổ sung một lớp kiểm soát mạnh khi được dùng đúng, nhưng không tự giải quyết mọi action hay quyền trên field/export.

### 9.3. Batch đọc chỉ trả projection được phép

Một user có thể được `document:read` nhưng không được đọc `internalNotes` hoặc export toàn bộ nội dung. Mỗi item được Permit vẫn phải đi qua lớp field-level projection/serializer phù hợp. Không dùng batch decision `read` để cấp luôn `export`.

## 10. Tối ưu tài nguyên cho batch PDP

Một số tối ưu hữu ích mà không thay đổi ngữ nghĩa quyền:

- **Tải thuộc tính chung một lần:** membership, grant version, policy snapshot cho chủ thể/tenant.
- **Batch resource query:** dùng truy vấn lọc tenant và danh sách ID, giới hạn số phần tử để tránh truy vấn quá lớn.
- **Nhóm theo action/scope:** tránh gửi lẫn `read` và `delete` hoặc các tenant khác nhau rồi ghép sai kết quả.
- **Giới hạn kích thước batch:** ví dụ đặt ngưỡng 50 ở API mẫu; giá trị thật phải chọn qua benchmark và giới hạn payload/memory.
- **Bounded concurrency:** khi cần xử lý nhiều batch, dùng số request song song có kiểm soát để tránh thác tải trên PDP/PIP.
- **Tái sử dụng policy snapshot:** parse/compile policy một lần theo revision rồi đánh giá từng resource; không bỏ qua điều kiện riêng của resource.
- **Cache có phạm vi đúng:** cache bundle bất biến theo scope/environment/revision; với decision cache cần key đầy đủ và mục tiêu freshness rõ.
- **Timeout và backpressure:** giới hạn thời gian của PDP, có circuit breaker/bulkhead phù hợp, và luôn fail closed nếu không có quyết định hợp lệ.

### Cache decision dễ sai hơn cache policy bundle

Key cho cached authorization decision có thể cần `subjectId`, `tenantId`, `action`, `resourceId`, `resourceVersion`, `grantsVersion`, `policyRevision` và thuộc tính ngữ cảnh liên quan (ví dụ MFA assurance). Thiếu một thành phần quan trọng có thể khiến `Permit` cũ áp dụng sang request khác.

Không phải mọi môi trường đều nên cache quyết định quyền. Với thao tác có tác động lớn hoặc quyền thu hồi tức thì, đọc quyền hiện hành hoặc kiểm tra revision/epoch có thể quan trọng hơn tiết kiệm vài mili giây.

## 11. Lỗi và tình huống suy giảm dịch vụ

| Sự cố | Hành vi không an toàn | Cách xử lý an toàn |
| --- | --- | --- |
| PDP trả thiếu một decision | Mặc định Permit cho ID không có kết quả | Từ chối item hoặc cả atomic batch |
| PDP trả ID lạ / trùng | Ghép nhầm Permit sang tài nguyên khác | Validate mapping và fail closed |
| Batch gồm resource ngoài tenant | Trả thông tin resource của tenant khác | Scoped lookup, che giấu sự tồn tại |
| Policy revision không nhất quán | Ghép quyết định từ hai phiên bản không cùng snapshot | Chặn/đánh giá lại theo contract |
| PDP timeout hoặc lỗi parse | Tiếp tục bulk để “không chậm” | Không thực thi, trả lỗi vận hành phù hợp |
| Membership bị thu hồi | Dùng role cache cũ cho thao tác nhạy cảm | Phiên bản grant/độ tươi và revalidation |
| Tài nguyên bị khóa giữa check và commit | Ghi khi policy không còn cho phép | Version/conditional update/transaction |
| Batch quá lớn | OOM, timeout, gây tắc nghẽn | Cap batch size, chunk và concurrency bound |
| Retry sau timeout | Ghi trùng một số item | Idempotency key và theo dõi operation outcome |
| Audit thiếu trong partial mode | Không điều tra được item được phép/bị từ chối | Log decision/item outcome với giới hạn dữ liệu |
| Circuit breaker mở | Fallback thành quyền rộng hơn | Fail closed hoặc defer retry, không tự Permit |

**Không đồng nhất kết quả quyền với HTTP status:** API có thể trả `202 Accepted` khi xếp lịch bulk job, nhưng việc này chưa chứng minh từng item đã được thực hiện thành công. Worker cần kiểm soát ủy quyền theo hợp đồng, và trạng thái kết quả phải phản ánh kết quả sau khi commit.

## 12. Đo hiệu năng mà không đánh đổi an toàn

Trước khi thay đổi hệ thống, thiết lập baseline trên tập tình huống có dữ liệu thật về phân bố kích thước (hoặc dữ liệu giả có tính đại diện). Đo ít nhất:

| Chỉ số | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| End-to-end latency `p50/p95/p99` | Người dùng nhìn thấy tốc độ phản hồi | So sánh trước/sau tối ưu |
| PDP latency theo batch size | Độ trễ riêng của quyết định quyền | Tìm điểm batch quá lớn |
| Số PDP/PIP calls mỗi request | Có giảm N+1 hay không | Phân tích chi phí network |
| Số document/decision mỗi batch | Kích thước batch và phân bố đuôi | Tối ưu limit/chunk |
| Cache hit/miss và staleness | Hiệu quả cache và nguy cơ quyền cũ | Kiểm tra mục tiêu thu hồi |
| Rate `Deny/Indeterminate/missing` | Chất lượng quyết định và lỗi backend | Phân biệt từ chối hợp lệ với hệ thống lỗi |
| CPU, memory, queue depth, timeout | Áp lực của PDP và service | Phát hiện bottleneck mới |
| Time-to-revoke | Độ trễ từ thu hồi quyền đến việc request bị chặn | Bảo đảm yêu cầu an ninh |
| Authorization correctness tests | Có cùng kết quả quyền như baseline đã xác minh | Guardrail bắt buộc trước rollout |

Không suy từ giảm số lượng network calls rằng hiệu năng toàn hệ thống chắc chắn tốt hơn: chi phí serialize payload, tải dữ liệu, bộ nhớ của PDP và hàng đợi có thể tăng. Cần chạy thử với batch size nhỏ/vừa/lớn, tần suất đồng thời thực tế, cả tình huống nhiều Deny, timeout và resource có điều kiện ABAC phức tạp.

Ví dụ **mục tiêu thử nghiệm**, không phải kết quả đo: “Giảm số PDP round-trips cho một trang 40 tài liệu từ 40 xuống 1–4, trong khi giữ nguyên mọi quyết định Permit/Deny, không vượt giới hạn memory và không tăng p99 ngoài SLO.” Chỉ kết luận đạt mục tiêu sau khi đo trên hệ thống cụ thể.

**Metric có cardinality cao:** không đưa `userId`, `resourceId`, `requestId`, token hoặc chuỗi query vào nhãn metric. Giữ các định danh cần điều tra trong log/audit được bảo vệ; metrics nên tổng hợp theo action, service, policy revision và nhóm batch size có giới hạn.

## 13. Audit batch authorization

Một batch có thể chứa nhiều quyết định. Cần chọn mức audit theo rủi ro:

- **Summary event:** request ID, tenant, action, revision, số Permit/Deny/Indeterminate, thời gian đánh giá.
- **Item-level decision audit:** cho thao tác nhạy cảm hoặc yêu cầu pháp lý, ghi từng resource ID và kết quả với phạm vi truy cập audit được kiểm soát.
- **Action outcome:** ghi thực tế item nào được update/export/delete **sau commit**, tách khỏi quyết định quyền.
- **Error event:** ghi trạng thái khi PDP timeout, thiếu decision, revision mismatch, lỗi cache hoặc audit pipeline.

Ví dụ event tổng hợp (không chứa token hoặc dữ liệu tài liệu):

```json
{
  "eventType": "authorization.batch_evaluated",
  "requestId": "req-348",
  "tenantId": "tenant-A",
  "action": "document:update",
  "policyRevision": "policy-v12",
  "batchSize": 3,
  "permitCount": 1,
  "denyCount": 2,
  "indeterminateCount": 0,
  "outcome": "evaluated"
}
```

**`outcome=evaluated` không có nghĩa các tài liệu đã được cập nhật.** Nếu một lô atomic bị chặn vì hai Deny, log hành động cuối phải phản ánh không có thay đổi. Nếu partial mode được chọn và một item commit, cần ghi đúng item/operation outcome mà không tiết lộ chi tiết tenant khác ra response client.

Với audit bắt buộc có độ bền cao, cân nhắc lưu event bằng cùng transaction/outbox với thay đổi nghiệp vụ. Log debug không đủ để đảm bảo bằng chứng cho thao tác cấp role, xóa dữ liệu hoặc xuất báo cáo nhạy cảm.

## 14. Kiểm thử tính đúng đắn và hiệu năng

Một bộ kiểm thử đủ tốt phải đối chiếu quyết định của batch với một **oracle chính sách độc lập**, và kiểm tra hậu điều kiện của mọi thao tác.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| 3 tài liệu trong tenant, cả 3 Permit | Atomic bulk commit đúng 3; không sửa item khác |
| Có 1 Deny trong lô atomic | Không item nào đổi |
| Có 1 Deny trong partial mode | Chỉ item Permit đổi, không tiết lộ Deny ngoài tenant |
| User editor A gửi ID tài liệu B | Scoped query/PEP từ chối; không rò thông tin B |
| User có role editor B, viewer A | Role B không nâng quyền khi xử lý batch A |
| PDP trả thứ tự đảo ngược | PEP ghép đúng kết quả theo ID |
| PDP trả thiếu một ID | Fail closed; không có update trái phép |
| PDP trả duplicate ID | Phát hiện response bất thường |
| PDP trả ID không có trong input | Không sử dụng decision đó |
| PDP trộn policy revision | Không ghép Permit sai snapshot |
| Hai item trùng ID trong input | Reject hoặc xử lý theo semantics dedup đã quy định |
| Batch size bằng 0 hoặc vượt limit | Reject request, không gọi PDP/ghi dữ liệu |
| PDP/PIP timeout | Không mặc định Permit |
| Membership bị thu hồi trước commit | Không tiếp tục thao tác vượt mục tiêu thu hồi |
| Resource đổi owner/locked sau decision | Transaction/condition chặn update không còn quyền |
| Search cần lọc theo object grants | Pagination/count không chứa item ngoài quyền |
| File export chứa nhiều tài liệu | Không xuất bất kỳ đối tượng không có quyền export |
| Retry sau network timeout | Không ghi trùng thao tác thành công |
| Benchmark batch nhỏ/lớn và tải đồng thời | Không mất correctness; theo dõi p95/p99, memory và error rate |

### Ví dụ unit test mapping kết quả

```ts
import { describe, expect, test } from "vitest";

function allDecisionsPermit(
  requestedIds: readonly string[],
  decisions: readonly BatchDecision[]
): boolean {
  if (new Set(requestedIds).size !== requestedIds.length) return false;
  if (decisions.length !== requestedIds.length) return false;

  const found = new Map<string, BatchDecision>();
  for (const d of decisions) {
    if (found.has(d.resourceId)) return false;
    found.set(d.resourceId, d);
  }

  const revisions = new Set(decisions.map(d => d.policyRevision));
  if (revisions.size !== 1) return false;

  return requestedIds.every(id =>
    found.get(id)?.effect === "Permit"
  );
}

describe("Batch authorization mapping", () => {
  test("không phụ thuộc thứ tự kết quả", () => {
    expect(allDecisionsPermit(["doc-1", "doc-2"], [
      { resourceId: "doc-2", effect: "Permit", policyRevision: "v1" },
      { resourceId: "doc-1", effect: "Permit", policyRevision: "v1" }
    ])).toBe(true);
  });

  test("không cho phép khi PDP trả thiếu một quyết định", () => {
    expect(allDecisionsPermit(["doc-1", "doc-2"], [
      { resourceId: "doc-1", effect: "Permit", policyRevision: "v1" }
    ])).toBe(false);
  });

  test("không cho phép khi có một item Deny", () => {
    expect(allDecisionsPermit(["doc-1", "doc-2"], [
      { resourceId: "doc-1", effect: "Permit", policyRevision: "v1" },
      { resourceId: "doc-2", effect: "Deny", policyRevision: "v1" }
    ])).toBe(false);
  });
});
```

Unit test mapping cần được bổ sung **integration test** qua service, membership, PDP và DB. Test chỉ chứng minh hàm xử lý response đúng; nó chưa bảo đảm repository không bỏ qua tenant, mọi endpoint đã gọi PEP hoặc transaction không có TOCTOU.

Khi tối ưu, chạy **equivalence tests** so kết quả batch với tập case chính sách đã duyệt ở cả chế độ từng quyết định và batch, gồm RBAC/ABAC, owner, tenant, lock, session, policy revision và lỗi phụ thuộc. Nếu kết quả khác, tối ưu phải được xem là regression bảo mật cho đến khi được giải thích và phê duyệt.

## 15. Những lỗi tối ưu thường gặp

| Anti-pattern | Tại sao nguy hiểm | Giải pháp |
| --- | --- | --- |
| `some(Permit)` cho cả bulk | Một item có quyền mở toàn bộ lô | Per-item decision; atomic dùng all-Permit |
| `canUpdateTenant` chung cho mọi document | Thiếu owner, lock, object grant | Đánh giá resource cụ thể |
| Dùng kết quả theo index không xác minh | PDP đổi thứ tự → ghép sai Permit | ID hoặc request-item key độc lập, validate đủ kết quả |
| Query `WHERE id IN (...)` không có tenant | Trộn dữ liệu cross-tenant | Tenant-scoped lookup và PEP |
| Không xử lý missing/Indeterminate | Lỗi PDP trở thành quyền mặc định | Fail closed |
| Batch không có size limit | Tải lớn làm PDP quá tải/timeout | Giới hạn và chunk có bounded concurrency |
| Cache chỉ theo role | Role của B dùng cho A; read dùng cho delete | Key theo principal/tenant/action/resource/context/version |
| Lọc sau count/pagination | Rò số lượng và bỏ sót tài liệu hợp lệ | Lọc tương đương policy trước phân trang |
| Đồng nhất `Permit` và commit | Audit sai khi DB rollback | Audit decision và outcome tách biệt |
| Kiểm quyền lúc tạo job, không rõ quyền lúc thực thi | Quyền stale hoặc scope sai ở worker | Contract ủy quyền cho job và revalidation phù hợp |
| Chỉ benchmark đường Permit | Bỏ qua chi phí/độ trễ của Deny và error | Đo tải hỗn hợp và failure mode |

## 16. Bài tập thực hành

Một hệ thống SaaS có 2 tenant A/B. Người dùng `u1` là `editor` trong A và `viewer` trong B. Trong tenant A có 3 tài liệu:

- `doc-A-1`: owner là u1, `locked=false`.
- `doc-A-2`: owner khác u1, `locked=false`.
- `doc-A-3`: owner là u1, `locked=true`.

Tenant B có `doc-B-1` do tài khoản khác sở hữu. API `POST /documents/bulk-update` nhận danh sách ID và tên mới. Policy: editor chỉ được sửa tài liệu mình sở hữu, cùng tenant và chưa khóa; mọi lỗi đánh giá phải fail closed.

Thực hiện:

1. Viết expected decision `Permit/Deny` cho 4 tài liệu theo `subject=u1`, `action=document:update` và tenant A đang hoạt động.
2. Mô tả query tải resource theo tenant và cách xử lý ID `doc-B-1` để không tiết lộ dữ liệu tenant B.
3. Thiết kế request và response batch PDP có ID mapping, revision và cách xử lý kết quả thiếu, trùng hoặc sai revision.
4. Nêu hậu điều kiện của **atomic mode** và **partial mode** khi một số item Deny.
5. Giải thích cách bảo vệ khi `doc-A-1` bị khóa hoặc role editor của u1 bị thu hồi **sau khi PDP đã Permit nhưng trước khi commit**.
6. Chọn batch size/concurrency để benchmark và đo số PDP calls, p95/p99, memory, timeout, deny rate và tính đúng đắn.
7. Viết một integration test chứng minh lô chứa `doc-A-1` và `doc-B-1` không làm thay đổi tài liệu B trong mọi trường hợp.

**Gợi ý:** Đối với một atomic batch chứa bất kỳ ID ngoài tenant hoặc Deny, không có tài liệu nào được cập nhật. Đối với partial mode, chỉ đối tượng được xác minh và Permit mới được phép thay đổi. Trong cả hai trường hợp, nội dung/metadata của `doc-B-1` không được tiết lộ và quyết định `Permit` phải được ràng buộc với tài nguyên thật.

## 17. Checklist triển khai batch authorization

Trước khi đưa batch authorization vào production, xác nhận:

1. Đầu vào được xác thực và xây dựng từ **subject, tenant, action, resource, context** đáng tin cậy tại server.
2. Có ranh giới nhóm rõ ràng, không gộp quyền qua tenant/action hoặc nhầm session/role.
3. Có **đúng một decision cho mỗi item**, mapping độc lập thứ tự và policy revision/snapshot nhất quán.
4. Mọi `Deny/NotApplicable/Indeterminate`, missing decision, timeout hoặc lỗi policy đều không dẫn tới thực thi trái quyền.
5. Có quy tắc **atomic hay partial** rõ ràng; tài nguyên bị từ chối không chịu tác dụng phụ.
6. DB query được scope tenant và thao tác ghi có transaction/conditional check chống TOCTOU.
7. List/search/count/pagination/export chỉ thể hiện tập tài nguyên/field được phép; không rò metadata ngoài quyền.
8. Cache đúng key và mục tiêu độ tươi; revoke role hoặc policy có hiệu lực trong giới hạn đã cam kết.
9. Có batch size limit, bounded concurrency, timeout và kiểm soát backpressure.
10. Đo p50/p95/p99, PDP/PIP calls, memory, lỗi, tỷ lệ Permit/Deny và hành vi khi hệ thống suy giảm.
11. Audit decision tách biệt với kết quả commit, có khả năng điều tra theo request/batch/item khi cần.
12. Có test đối chiếu ngữ nghĩa với baseline, test BOLA/IDOR, cross-tenant, role stale, incomplete response và rollback.

**Điểm cốt lõi:** Batch authorization là tối ưu hóa **cách thực hiện nhiều quyết định**, không phải rút gọn **số ranh giới phân quyền cần bảo vệ**. Hệ thống chỉ đạt hiệu năng bền vững khi giảm network/N+1 mà vẫn kiểm tra quyền của từng tài nguyên theo chính sách hiện hành, xử lý lỗi an toàn và chứng minh không có tác dụng phụ ngoài quyền.
