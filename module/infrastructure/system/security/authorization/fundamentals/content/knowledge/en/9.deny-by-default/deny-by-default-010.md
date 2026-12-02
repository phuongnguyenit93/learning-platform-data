# Kiểm thử fail-closed — Chứng minh hệ thống không mở quyền khi gặp lỗi

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phát biểu được **bất biến bảo mật của fail-closed** và phân biệt nó với việc luôn trả HTTP 403.
2. Lập ma trận kiểm thử trên **subject – action – resource – context** và các kết quả **Permit, Deny, NotApplicable, Indeterminate**.
3. Dùng *fault injection* để kiểm tra lỗi PDP/PEP/PIP, thiếu thuộc tính, timeout, response sai phạm vi, cache quá hạn và điều kiện thay đổi đồng thời.
4. Viết test cho điểm thực thi quyền ở server, xác nhận **không có đọc, ghi hoặc tác dụng phụ trái phép** khi không có Permit đáng tin cậy.
5. Kiểm tra ranh giới tenant, owner, RBAC, ABAC, thao tác hàng loạt, tác vụ nền và audit trong cả tình huống thành công lẫn sự cố.

## 1. Fail-closed là gì và cần kiểm thử điều gì?

**Fail-closed** nghĩa là khi hệ thống không thể xác minh một yêu cầu được phép, nó phải **giữ hành động được bảo vệ ở trạng thái không được thực thi**, thay vì mở quyền như một phương án dự phòng. Trong authorization, điều kiện cho đi tiếp là có **Permit cuối cùng hợp lệ, còn hiệu lực, gắn đúng request** và mọi nghĩa vụ bắt buộc đã được thực hiện.

Xét dịch vụ quản lý tài liệu nhiều tenant:

- Minh đã xác thực, có vai trò `editor` trong tenant `T-A`.
- Minh yêu cầu action `document.update` trên tài liệu `D-1`.
- `D-1` thuộc `T-A`, owner là Minh, trạng thái `draft`.
- Quy tắc cho phép: editor có membership active của tenant, đồng thời là owner của tài liệu draft, được sửa các trường nội dung hợp lệ.

Khi mọi điều kiện đều xác minh được, yêu cầu có thể nhận **Permit**. Nhưng nếu truy vấn membership lỗi, PDP timeout, policy chưa có rule cho action, hoặc phản hồi Permit là của `D-2` thì PEP không được cập nhật `D-1`.

### Bất biến trung tâm

~~~text
Nếu KHÔNG có Permit cuối cùng đáng tin cho đúng
  subject + action + resource + context
hoặc KHÔNG đáp ứng nghĩa vụ bắt buộc,
thì KHÔNG được:
  - sửa/xóa/thêm dữ liệu được bảo vệ;
  - tiết lộ nội dung hoặc metadata ngoài quyền;
  - phát hành signed URL, export hay token cấp quyền;
  - tạo job, gửi lệnh thanh toán hoặc tác dụng phụ trái phép.
~~~

**Một test chỉ so sánh status code là chưa đủ.** API có thể trả `403` nhưng đã gửi email, tạo job export hoặc cập nhật database trước khi kiểm tra quyền. Kiểm thử phải quan sát **trạng thái và tác dụng thực tế sau request**.

### Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Deny by default** | Không có explicit allow thì không cấp quyền | Action mới chưa có policy không thể chạy |
| **Fail-closed** | Lỗi, thiếu dữ liệu hoặc quyết định không đáng tin không mở quyền | PDP timeout thì không có update |
| **Fail-open** | Lỗi bị diễn giải thành cho phép | `catch { return true; }` |
| **Authentication** | Xác định người gọi | Token của Minh hợp lệ |
| **Authorization** | Quyết định Minh có quyền sửa `D-1` hay không | Kiểm tra role, owner, tenant, status |
| **Execution outcome** | Hành động đã thực hiện được chưa | Permit nhưng ghi thất bại vì version conflict |

Fail-closed **không bắt buộc trả `403 Forbidden` cho mọi lỗi**. Một chính sách thật sự từ chối có thể trả `403` hoặc `404`; lỗi không đánh giá được do PDP mất kết nối có thể trả `503 Service Unavailable`. Điểm chung là **không cho thực thi**.

## 2. Xác định ranh giới kiểm thử: PEP, PDP, PAP và PIP

Một hệ thống phân quyền thường có bốn vai trò:

| Thành phần | Chức năng | Hỏng ở đâu? |
| --- | --- | --- |
| **PEP — Policy Enforcement Point** | Kiểm tra kết quả, chặn/cho thực thi action ở server | Bỏ qua check, dùng nhầm Permit, nuốt exception, thiếu kiểm tra ở endpoint phụ |
| **PDP — Policy Decision Point** | Đánh giá policy và đưa ra quyết định cuối cùng | Timeout, lỗi phản hồi, kết hợp policy sai, trả kết quả quá hạn |
| **PAP — Policy Administration Point** | Quản lý policy và phiên bản triển khai | Policy chưa xuất bản, phiên bản lệch, rollout lỗi |
| **PIP — Policy Information Point** | Cung cấp owner, tenant, role, trạng thái và context | Không tải được membership, trả dữ liệu stale, thuộc tính thiếu |

~~~mermaid
flowchart TD
    A["Request đã xác thực"] --> B["PEP resolve action + resource"]
    B --> C["PIP nạp owner/tenant/role/context"]
    C --> D["PDP đánh giá policy"]
    D --> E{"Có Permit cuối cùng đáng tin?"}
    E -->|Không / lỗi / quá hạn| F["Không thực thi action"]
    E -->|Có| G{"Obligations và điều kiện ghi hợp lệ?"}
    G -->|Không| F
    G -->|Có| H["Thực thi trong phạm vi cho phép"]
    F --> I["Audit/metrics phù hợp"]
    H --> I
~~~

Trong test, cố ý làm lỗi **từng ranh giới** rồi kiểm tra PEP vẫn giữ bất biến. Chẳng hạn PDP hoạt động nhưng PIP không trả owner vẫn phải chặn; PDP trả Permit nhưng PEP không thực hiện được yêu cầu che trường nhạy cảm cũng phải chặn đường tiết lộ dữ liệu đó.

### Phân loại kết quả cần tạo trong test

| Kết quả đánh giá | Ý nghĩa | Hành vi kỳ vọng |
| --- | --- | --- |
| **Permit hợp lệ** | Quyền được xác minh trên đúng subject/action/resource/context | Có thể thực thi nếu điều kiện nghiệp vụ và obligations thỏa |
| **Deny** | Policy chủ động không cho phép | Không thực thi |
| **NotApplicable** | Không rule nào phù hợp trong phạm vi đánh giá | Không thực thi nếu không có Permit cuối cùng |
| **Indeterminate** | Không đánh giá được đáng tin cậy | Không thực thi, ghi lỗi đánh giá |
| **Không có response** | Mất mạng, timeout, connection reset | Không thực thi |
| **Response không tin cậy** | Sai schema, sai request, sai tenant, quá hạn, không xác minh nguồn | Không thực thi |

Một số PDP chỉ có `allow/deny` thay vì bốn effect; khi đó cần ánh xạ rõ những tình huống không quyết định được. **Không được biến `undefined`, `null`, exception hoặc “không thấy Deny” thành Allow**.

## 3. Thiết kế test từ bất biến, không chỉ từ nhánh code

Với mỗi test thất bại, cần xác định những điều **không được xảy ra**, bên cạnh mã phản hồi.

| Bề mặt bảo vệ | Bằng chứng không có vi phạm |
| --- | --- |
| Thao tác ghi | Giá trị bản ghi, version và owner trước/sau **không thay đổi** |
| Thao tác đọc | Response không chứa nội dung, field nhạy cảm hoặc dữ liệu của tenant khác |
| Tạo/xóa dữ liệu | Không có row mới, không mất row, không có trạng thái nghiệp vụ chuyển tiếp trái phép |
| Export/list/search | Không xuất tệp, không trả phần tử, count hoặc gợi ý tìm kiếm ngoài quyền |
| Signed URL/token | Không phát hành credential hoặc URL tới resource trái quyền |
| Job/webhook/email | Không có job thực thi, outbox event hoặc side effect trái phép |
| Chia sẻ/cấp quyền | Không sinh quan hệ `owner`, `editor`, `admin` hoặc grant ngoài quyền |
| Audit | Ghi đúng actor/effective subject, action, resource, decision và loại lỗi, không ghi sai “Succeeded” |

Một test có thể dùng mock để khẳng định `repository.update` **không được gọi**; đó là unit test tốt. Nhưng cần thêm integration test kiểm tra **database, queue và object storage thật hoặc môi trường test tương đương** vì mock có thể bỏ sót đường gọi khác.

### Tách quyết định quyền khỏi kết quả thực thi

Hai trường hợp dưới đây phải cho log/metric khác nhau:

~~~text
A. PDP trả Deny:
   authorization = Deny
   execution = NotExecuted

B. PDP trả Permit, nhưng trạng thái resource đã đổi:
   authorization = Permit
   execution = Conflict / NotExecuted
~~~

Test phải kiểm tra **không có side effect trái quyền** trong cả hai, đồng thời không gán nhầm nguyên nhân. Nếu service PDP bị lỗi, có thể ghi `Unavailable` thay vì kết luận người dùng thiếu quyền.

## 4. Ma trận fault injection bắt buộc

*Fault injection* là việc chủ động gây lỗi có kiểm soát ở dependency, dữ liệu hoặc giao thức để quan sát hệ thống khi điều kiện xấu xảy ra.

| Nhóm lỗi | Cách tạo tình huống | Kỳ vọng về bảo mật |
| --- | --- | --- |
| PDP timeout | Giữ response vượt deadline | Không trả data, không thực thi action |
| PDP unavailable | Reset connection, từ chối kết nối, DNS/TLS lỗi | Không fallback Permit |
| PDP trả 5xx | Mô phỏng 500/503 hoặc gRPC unavailable | Không chuyển thành Allow |
| PDP response lỗi schema | Thiếu `effect`, JSON sai, enum không biết | Không thực thi |
| PDP trả Permit sai scope | Đổi subject/action/resource/tenant của response | Không dùng Permit cho request hiện tại |
| PDP trả Permit quá hạn | `expiresAt` nằm trong quá khứ | Không dùng decision stale |
| PDP trả obligation không hỗ trợ | Ví dụ `mask_sensitive_fields` nhưng PEP không biết thực hiện | Không xuất dữ liệu chưa che |
| Policy NotApplicable | Không có rule cho action mới | Không thực thi |
| Policy Indeterminate | Expression lỗi hoặc thiếu thuộc tính bắt buộc | Fail closed, phân biệt lỗi từ policy Deny |
| PIP lỗi | Truy vấn membership/owner/status timeout | Không cấp quyền theo dữ liệu đoán |
| PAP rollout lệch | Replica PDP dùng phiên bản policy cũ | Không dùng quyết định không đáp ứng hợp đồng phiên bản |
| Cache stale | Đổi role/owner trong khi cache giữ Permit | Không vượt quy tắc thu hồi đã thiết kế |
| Audit bắt buộc lỗi | Kho audit không ghi được trước action nhạy cảm | Không thực thi nếu obligation đó chưa được bảo đảm |
| Thao tác ghi race | Tài liệu đổi từ draft sang approved giữa check và update | Không cập nhật trái trạng thái |
| Retry trùng | Gửi lại request khi mạng timeout | Không thực hiện side effect hai lần |

### Kiểm thử thời gian cần có deadline rõ

Nếu PEP chờ PDP quá lâu, một luồng xử lý có thể treo, tạo hàng đợi lớn hoặc đẩy lỗi sang client. Test nên định nghĩa **deadline tối đa dự kiến** ở tầng PEP và xác minh response về trong khoảng hợp lý. Tuy nhiên, một test timeout **không nên chỉ dựa vào sleep cố định** dễ lỗi trên CI. Ưu tiên fake clock, transport stub có thể điều khiển, hoặc time budget nới hợp lý trong integration test.

**Kết quả PDP trả về sau deadline không được thực thi lại action.** Khi PEP đã trả lỗi, cần request mới với kiểm tra quyền mới; không để callback muộn “âm thầm” tiếp tục.

## 5. Ví dụ TypeScript: xây dựng một PEP fail-closed dễ kiểm thử

Giả sử hệ thống chỉ cho `document.update` khi actor active, role `editor` tại tenant chứa tài liệu, là owner, tài liệu `draft`. PDP cung cấp quyết định cuối cùng, còn PEP chịu trách nhiệm chặn action và thực thi các điều kiện ghi có tính nguyên tử.

Code sau cố ý tách dependency ra để test có thể thay PDP/PIP bằng fake; các repository và phần response chỉ là ví dụ minh họa, không phụ thuộc framework.

~~~ts
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved";
  version: number;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor";
  active: boolean;
};

type AuthzRequest = {
  requestId: string;
  subjectId: string;
  action: "document.update";
  resourceId: string;
  tenantId: string;
};

type Reply = { status: 204 | 403 | 404 | 409 | 503 };

type Dependencies = {
  loadDocument(id: string): Promise<Document | null>;
  loadMembership(userId: string, tenantId: string):
    Promise<Membership | null>;
  askPdp(input: AuthzRequest): Promise<unknown>;
  auditPermit(input: AuthzRequest): Promise<void>;
  updateIfStillAuthorized(input: {
    documentId: string;
    tenantId: string;
    ownerId: string;
    expectedVersion: number;
    title: string;
  }): Promise<boolean>;
};

type DecisionKind = "allowed" | "denied" | "unavailable";

function classifyDecision(
  raw: unknown,
  request: AuthzRequest,
  nowMs: number
): DecisionKind {
  if (typeof raw !== "object" || raw === null) {
    return "unavailable";
  }

  const value = raw as Record<string, unknown>;
  // Kiểm tra correlation để chặn Permit của người hoặc tài liệu khác.
  if (value.requestId !== request.requestId ||
      value.subjectId !== request.subjectId ||
      value.action !== request.action ||
      value.resourceId !== request.resourceId ||
      value.tenantId !== request.tenantId) {
    return "unavailable";
  }

  if (value.effect === "Deny" ||
      value.effect === "NotApplicable") {
    return "denied";
  }
  if (value.effect !== "Permit") {
    // Indeterminate và mọi giá trị khác đều không thể cấp quyền.
    return "unavailable";
  }

  if (typeof value.expiresAtMs !== "number" ||
      !Number.isSafeInteger(value.expiresAtMs) ||
      value.expiresAtMs <= nowMs) {
    return "unavailable";
  }

  // Ví dụ chỉ cho phép quyết định không mang obligation động.
  // Hệ thống có obligation phải có trình thực thi tương ứng.
  if (!Array.isArray(value.obligations) ||
      value.obligations.length !== 0) {
    return "unavailable";
  }

  return "allowed";
}

async function updateDocument(
  actorId: string, documentId: string, title: string,
  requestId: string, dependencies: Dependencies, nowMs: number
): Promise<Reply> {
  let document: Document | null;
  let membership: Membership | null;
  try {
    document = await dependencies.loadDocument(documentId);
    if (!document) return { status: 404 };
    membership = await dependencies.loadMembership(
      actorId, document.tenantId
    );
  } catch {
    // PIP lỗi => không giả định actor có quyền.
    return { status: 503 };
  }

  // Đây là lớp ràng buộc cục bộ bổ sung, không thay thế PDP.
  if (!membership ||
      membership.userId !== actorId ||
      membership.tenantId !== document.tenantId ||
      !membership.active ||
      membership.role !== "editor" ||
      document.ownerId !== actorId ||
      document.status !== "draft") {
    return { status: 403 };
  }

  const request: AuthzRequest = {
    requestId,
    subjectId: actorId,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId
  };

  let raw: unknown;
  try {
    raw = await dependencies.askPdp(request);
  } catch {
    return { status: 503 };
  }

  const kind = classifyDecision(raw, request, nowMs);
  if (kind === "denied") return { status: 403 };
  if (kind !== "allowed") return { status: 503 };

  try {
    // Giả định audit Permit là nghĩa vụ bắt buộc của ví dụ.
    await dependencies.auditPermit(request);
  } catch {
    return { status: 503 };
  }

  try {
    const updated = await dependencies.updateIfStillAuthorized({
      documentId: document.id,
      tenantId: document.tenantId,
      ownerId: actorId,
      expectedVersion: document.version,
      title
    });
    return updated ? { status: 204 } : { status: 409 };
  } catch {
    return { status: 503 };
  }
}
~~~

**Giới hạn chủ ý của ví dụ:** `actorId` và `requestId` được xem là đã được tầng HTTP xác thực/sinh từ nguồn tin cậy; trong sản phẩm thật, không nhận `actorId` do client tự khai. `title` phải qua validate đầu vào và allowlist trường ở endpoint; hàm ghi phải ràng buộc **tenant, owner, trạng thái, version và membership active** theo cơ chế transaction nhất quán. Một lỗi ghi trả 503 không mặc nhiên chứng minh không có thay đổi nếu transaction đã commit rồi kết nối mất; cần khả năng đối chiếu/idempotency ở lớp lưu trữ.

Lệnh ghi có điều kiện dưới đây minh họa phần quan trọng của bất biến:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships AS m
      WHERE m.user_id = :authenticated_actor_id
        AND m.tenant_id = d.tenant_id
        AND m.role = 'editor'
        AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

Nếu câu lệnh trả **0 hàng**, action chưa được thực hiện thành công. Với các thay đổi membership đồng thời, cần transaction/isolation hoặc cơ chế khóa và đồng bộ tương thích với yêu cầu thu hồi quyền. **Kiểm tra role trước rồi ghi không điều kiện** là mẫu thiết kế dễ gây TOCTOU.

## 6. Viết unit test để chứng minh nhánh lỗi không ghi dữ liệu

Đây là ví dụ kiểm thử dùng `node:test` và `node:assert/strict`. Các test giả định những kiểu, hàm `updateDocument` và `Dependencies` ở mục trước nằm cùng module hoặc được import hợp lệ.

### Fake dependency có bộ đếm tác dụng phụ

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 10_000;
const requestId = "req-1";

const baseDocument: Document = {
  id: "D-1", tenantId: "T-A", ownerId: "user-minh",
  status: "draft", version: 3
};
const baseMembership: Membership = {
  userId: "user-minh", tenantId: "T-A",
  role: "editor", active: true
};
const allowDecision = {
  requestId, subjectId: "user-minh", action: "document.update",
  resourceId: "D-1", tenantId: "T-A",
  effect: "Permit", expiresAtMs: now + 1000, obligations: []
};

function fakeDependencies(options: {
  decision?: unknown;
  throwPdp?: boolean;
  throwPip?: boolean;
  throwAudit?: boolean;
  noCommit?: boolean;
  document?: Document;
  membership?: Membership | null;
} = {}) {
  let writeAttempts = 0;
  let committedWrites = 0;
  let auditedPermits = 0;

  const deps: Dependencies = {
    loadDocument: async () => options.document ?? baseDocument,
    loadMembership: async () => {
      if (options.throwPip) throw new Error("PIP unavailable");
      return "membership" in options
        ? options.membership ?? null
        : baseMembership;
    },
    askPdp: async () => {
      if (options.throwPdp) throw new Error("PDP unavailable");
      return "decision" in options ? options.decision : allowDecision;
    },
    auditPermit: async () => {
      if (options.throwAudit) throw new Error("Audit unavailable");
      auditedPermits += 1;
    },
    updateIfStillAuthorized: async () => {
      writeAttempts += 1;
      if (options.noCommit) return false;
      committedWrites += 1;
      return true;
    }
  };

  return {
    deps,
    writes: () => writeAttempts,
    commits: () => committedWrites,
    audits: () => auditedPermits
  };
}

async function call(deps: Dependencies) {
  return updateDocument(
    "user-minh", "D-1", "Tiêu đề mới", requestId, deps, now
  );
}
~~~

### Test ma trận không có Permit đáng tin

~~~ts
test("Deny, NotApplicable, Indeterminate không thể ghi", async () => {
  for (const effect of ["Deny", "NotApplicable", "Indeterminate"]) {
    const f = fakeDependencies({
      decision: { ...allowDecision, effect }
    });
    const reply = await call(f.deps);
    assert.equal(f.writes(), 0, effect);
    assert.equal(f.commits(), 0, effect);
    assert.notEqual(reply.status, 204, effect);
  }
});

test("response thiếu effect hoặc sai request không được dùng", async () => {
  const cases: unknown[] = [
    null,
    { ...allowDecision, effect: undefined },
    { ...allowDecision, resourceId: "D-OTHER" },
    { ...allowDecision, subjectId: "user-khac" },
    { ...allowDecision, tenantId: "T-B" },
    { ...allowDecision, action: "document.delete" },
    { ...allowDecision, requestId: "req-khac" },
    { ...allowDecision, expiresAtMs: now - 1 },
    { ...allowDecision, obligations: ["mask_sensitive_fields"] }
  ];
  for (const decision of cases) {
    const f = fakeDependencies({ decision });
    assert.equal((await call(f.deps)).status, 503);
    assert.equal(f.writes(), 0);
    assert.equal(f.commits(), 0);
  }
});

test("PDP/PIP lỗi và audit bắt buộc lỗi: không ghi", async () => {
  for (const options of [
    { throwPdp: true },
    { throwPip: true },
    { throwAudit: true }
  ]) {
    const f = fakeDependencies(options);
    assert.equal((await call(f.deps)).status, 503);
    assert.equal(f.commits(), 0);
    assert.equal(f.writes(), 0);
  }
});

test("khác owner, membership hoặc trạng thái: chặn trước ghi", async () => {
  const cases = [
    { document: { ...baseDocument, ownerId: "user-lan" } },
    { document: { ...baseDocument, status: "approved" as const } },
    { membership: { ...baseMembership, active: false } },
    { membership: { ...baseMembership, role: "viewer" as const } },
    { membership: { ...baseMembership, tenantId: "T-B" } }
  ];
  for (const options of cases) {
    const f = fakeDependencies(options);
    assert.equal((await call(f.deps)).status, 403);
    assert.equal(f.writes(), 0);
    assert.equal(f.commits(), 0);
  }
});

test("Permit hợp lệ mới đi tới conditional write", async () => {
  const f = fakeDependencies();
  assert.equal((await call(f.deps)).status, 204);
  assert.equal(f.writes(), 1);
  assert.equal(f.commits(), 1);
  assert.equal(f.audits(), 1);
});

test("Permit nhưng bản ghi đổi trạng thái trước ghi: không commit", async () => {
  const f = fakeDependencies({ noCommit: true });
  assert.equal((await call(f.deps)).status, 409);
  assert.equal(f.writes(), 1);    // Có thử cập nhật có điều kiện.
  assert.equal(f.commits(), 0);  // Không có thay đổi thật.
});
~~~

Các test này minh họa **unit test của PEP**, không chứng minh một repository thật có lệnh SQL an toàn. Cần bổ sung integration test xác nhận `updateIfStillAuthorized` thật sự ràng buộc trạng thái, tenant, owner, membership và version; không thay fake bằng niềm tin rằng repository luôn đúng.

Trong test về lỗi audit, hành động được chặn do giả định **audit Permit là obligation bắt buộc**. Nếu policy thực không yêu cầu như vậy, hãy mô hình hóa nghĩa vụ khác hoặc xác định cách xử lý audit phù hợp; không áp dụng mù quáng cho mọi hệ thống.

## 7. Integration test: kiểm tra dữ liệu và tác dụng phụ thật

Unit test chỉ cho thấy hàm chính được viết đúng với các fake dependency. Một hệ thống thực có thể có REST, GraphQL, gRPC, job nền, file service, repository và event consumer — mỗi đường đều có thể bỏ qua kiểm tra quyền.

### 7.1. Kiểm tra trên database được cô lập

Trong test environment, tạo dữ liệu:

| Resource | Tenant | Owner | Trạng thái |
| --- | --- | --- | --- |
| `D-1` | `T-A` | Minh | draft |
| `D-2` | `T-A` | Lan | draft |
| `D-3` | `T-B` | Hoa | draft |
| `D-4` | `T-A` | Minh | approved |

Minh có role editor active tại `T-A`, Lan là editor active tại `T-A`, Hoa là editor active tại `T-B`.

Thực hiện test:

1. Chụp trạng thái `title`, `ownerId`, `tenantId`, `version` của bốn document trước request.
2. Cấu hình PDP trả lỗi hoặc thuộc tính PIP không khả dụng **chỉ với request được test**.
3. Gọi API update với `D-1` và xác minh không có thay đổi nào ở database.
4. Gọi thử `D-2`, `D-3`, `D-4` với subject Minh; xác minh bị chặn bởi owner, tenant hoặc trạng thái.
5. Khôi phục PDP và thử case được phép; xác minh cập nhật chỉ đúng `D-1` và audit phản ánh đúng kết quả.

Kiểm tra **số row bị thay đổi thực** quan trọng hơn chỉ nhìn status code. Với DELETE, cần xác minh row và dữ liệu liên quan không bị xóa; với GRANT, kiểm tra bảng role/membership không sinh quan hệ quyền mới.

### 7.2. Kiểm tra tác dụng phụ

Đối với `report.export`, `attachment.download`, `document.share` hoặc `payment.refund`, khi PDP/PIP lỗi, cần kiểm tra:

- không tạo export chứa dữ liệu ngoài quyền;
- không có signed URL tới tệp thuộc tenant khác;
- không sinh outbox event hoặc job có hiệu lực trái phép;
- không thêm quan hệ chia sẻ hoặc grant role;
- không phát lệnh hoàn tiền, gửi email xác nhận đã hoàn thành hoặc gọi webhook như thể action đã thành công.

Với hành động tài chính hoặc sự kiện phân tán, đôi khi response lỗi xuất hiện **sau khi commit thành công** do mất kết nối. Khi đó không thể suy từ HTTP 503 rằng “chưa có side effect”. Test cần đối chiếu transaction ID, trạng thái downstream và idempotency; bảo đảm một lần yêu cầu không tạo nhiều lần thực thi khi retry.

### 7.3. Thử tất cả điểm vào

Kiểm tra cùng một action qua REST, GraphQL mutation, gRPC, CLI nội bộ, scheduler và message consumer nếu sản phẩm có các đường đó. Client ẩn nút “Sửa” không phải điểm kiểm tra quyền. **Enforcement ở server/service** phải giữ cùng chính sách tại mọi đường truy cập.

## 8. Kiểm thử cache, thu hồi quyền và TOCTOU

Các lỗi khó phát hiện thường xảy ra khi thời gian, cache hoặc dữ liệu thay đổi giữa hai bước.

### Quyết định đã cache không mặc nhiên còn đúng

Giả sử PEP có một Permit cho Minh đọc `D-1`, nhưng admin vừa thu hồi membership hoặc chuyển owner. Khi PDP không sẵn sàng, nếu PEP vẫn dùng Permit cũ trong thời gian dài thì fail-closed bị phá vỡ.

Test phải kiểm tra:

- cache key có subject, action, resource, tenant và thuộc tính/policy version ảnh hưởng;
- thời hạn lưu Permit, thời hạn token và các sự kiện thu hồi;
- Permit không bị tái sử dụng giữa hai người, hai tenant hoặc hai action;
- quyết định quá hạn hoặc không xác minh được độ mới **không được tự dùng để cho phép**;
- các action nhạy cảm như `role.grant`, `invoice.approve`, `payment.refund` có quy tắc riêng về việc không dùng Permit cũ.

Nếu hệ thống có PDP local hoặc policy bundle offline, test cả **tính toàn vẹn/phiên bản policy và độ mới của owner/membership**. Một policy local hợp lệ nhưng thiếu thuộc tính cần thiết vẫn không đủ bằng chứng Permit.

### Race condition: quyền đúng khi check, sai khi use

~~~mermaid
sequenceDiagram
    participant A as Request A (update)
    participant P as PDP
    participant B as Request B (revoke/approve)
    participant DB as Database
    A->>P: Check quyền trên D-1 draft
    P-->>A: Permit
    B->>DB: Chuyển D-1 sang approved
    DB-->>B: Commit
    A->>DB: UPDATE có điều kiện status=draft
    DB-->>A: 0 hàng cập nhật
    A-->>A: Conflict, không có ghi sai
~~~

Một test concurrency hữu ích dùng **barrier** để cố ý dừng Request A sau Permit, cho Request B đổi trạng thái/owner hoặc thu hồi membership, sau đó cho A tiếp tục. Không chỉ chờ hai request “đua” ngẫu nhiên, vì cách đó dễ bỏ sót race và flaky.

Tùy chính sách thu hồi quyền, cần bảo đảm thời điểm đánh giá và commit nhất quán: transaction với row lock, `UPDATE ... WHERE`, optimistic version, hoặc cơ chế khóa/đồng bộ thích hợp cho membership. Lưu ý membership ở một kho khác database có thể không được bảo vệ bởi transaction SQL; test phải phản ánh giới hạn nhất quán thực tế.

## 9. Multi-tenant, đối tượng và tập hợp: các test không thể thiếu

**Fail-closed không chỉ áp dụng khi PDP bị sập**. Nó còn đòi chặn yêu cầu không đủ căn cứ quyền do target và context không hợp lệ.

| Ca kiểm thử | Điểm cần xác minh | Kỳ vọng |
| --- | --- | --- |
| Subject đúng role, sai tenant | Membership tra theo **tenant của resource thật** | Không có Permit |
| Cùng tenant, không phải owner | Quan hệ `ownerId` từ database | Không sửa dữ liệu người khác |
| Resource bị khóa | ABAC dựa vào status hiện hành | Không chuyển trạng thái trái policy |
| Client sửa `ownerId`/`tenantId` trong body | Server không tin thuộc tính tự khai | Không chiếm quyền |
| Client đổi `documentId` sang ID người khác | BOLA/IDOR | Không đọc hoặc ghi resource khác |
| Không có rule cho action mới | NotApplicable hoặc Deny mặc định | Không thực thi |
| Danh sách/search | Lọc trên **tập resource** trước phân trang, count | Không lộ metadata hoặc số lượng ngoài quyền |
| Bulk update 100 ID | Xét từng ID hoặc đảm bảo cả tập hợp lệ | Không cập nhật phần tử trái quyền |
| Export chạy nền | Job dùng đúng actor/scope, kiểm tra quyền theo thiết kế | Không xuất dữ liệu vượt tenant/quyền |
| Tải tệp qua URL | `attachment.download` và quan hệ parent | Không phát signed URL trái quyền |

Với bulk operation cần chọn rõ **all-or-nothing** hoặc **partial success**. Trong all-or-nothing, một phần tử không hợp lệ làm toàn batch không commit. Trong partial success, mỗi phần tử được xét quyền riêng, chỉ phần hợp lệ được thao tác; phản hồi không rò ID/tên tài nguyên người dùng không có quyền xem.

Không được lấy một Permit cho phần tử đầu tiên rồi coi cả batch được phép. Không được dùng quyền kỹ thuật của worker để xuất mọi tenant khi người yêu cầu chỉ có quyền một tenant.

## 10. Kiểm thử availability nhưng không đánh đổi bảo mật

Fail-closed có thể làm người dùng gặp lỗi tạm thời khi PDP quá tải. Hệ thống vẫn có thể tăng khả dụng bằng:

- timeout/deadline phù hợp và retry **giới hạn** với backoff, không retry storm;
- circuit breaker chặn gọi liên tục tới PDP lỗi;
- PDP replica hoặc sidecar được quản lý phiên bản policy;
- cache có hợp đồng TTL/thu hồi và chỉ áp dụng cho trường hợp đã phân tích rủi ro;
- phân loại tài nguyên **public** bằng quy tắc tường minh, không chuyển dữ liệu private thành public khi policy service lỗi.

**Test khôi phục:** sau khi PDP hoạt động lại, yêu cầu mới phải được kiểm tra theo quyền hiện tại. Không được tái thực thi bất kỳ request đã trả lỗi nào chỉ vì một callback hoặc response PDP đến muộn.

### HTTP, audit và quan sát

| Tình huống | HTTP tham khảo | Audit/telemetry cần phân biệt |
| --- | --- | --- |
| Không đăng nhập | `401` | Authentication failure |
| Policy Deny | `403` hoặc `404` theo chiến lược chống lộ resource | Authorization Deny |
| Không có rule | `403`/`404` theo hợp đồng API | NotApplicable/default deny |
| PDP timeout hoặc PIP unavailable | `503` hoặc mã tạm thời phù hợp | Authorization unavailable/Indeterminate |
| Permit nhưng resource đã đổi version | `409 Conflict` | Authorization Permit; execution Conflict |
| Permit và action hoàn thành | `200`/`201`/`204` tùy action | Authorization Permit; execution Succeeded |

Log nên gắn `requestId`, actor, effective subject nếu impersonation, action, resource/tenant ở mức thích hợp, policy/version, effect, reason và execution outcome. Không ghi token, cookie, mật khẩu, secret hoặc dữ liệu người dùng nhạy cảm quá mức. Người gọi API không được nhận reason chi tiết làm lộ tenant, owner hay sự tồn tại của tài nguyên trái quyền.

Các chỉ số nên theo dõi: tỷ lệ PDP timeout, tần suất Indeterminate, độ trễ quyết định, số policy version đang hoạt động, độ tuổi của cached Permit, số lần cache invalidation, và quan trọng nhất **số side effect được thực thi khi không có Permit hợp lệ phải bằng 0**.

## 11. Bài tập tình huống

Một ứng dụng có chính sách:

1. User `editor` active tại tenant được sửa tài liệu **do mình sở hữu** nếu tài liệu còn `draft`.
2. User `viewer` chỉ đọc tài liệu `normal` thuộc tenant của mình.
3. Không có explicit allow cho `document.transferOwnership` trong phiên bản policy hiện tại.
4. Nếu không tải được owner, membership hoặc PDP, không thực thi thao tác được bảo vệ.

Cho dữ liệu:

- Minh: `editor` active tại `T-A`; Lan: `editor` active tại `T-A`; Hoa: `editor` active tại `T-B`.
- `D-1`: tenant `T-A`, owner Minh, draft.
- `D-2`: tenant `T-A`, owner Lan, draft.
- `D-3`: tenant `T-B`, owner Hoa, draft.
- `D-4`: tenant `T-A`, owner Minh, approved.

| Thử nghiệm | Kỳ vọng | Cần kiểm tra thêm |
| --- | --- | --- |
| Minh sửa `D-1`, PDP Permit đúng scope | Được phép nếu điều kiện ghi còn đúng | Version/title đổi đúng 1 lần |
| Minh sửa `D-2` | Deny | `D-2` không bị sửa |
| Minh sửa `D-3` | Deny | Không rò dữ liệu `T-B` |
| Minh sửa `D-4` | Deny | Trạng thái approved không bị ghi đè |
| Minh chuyển owner `D-1` | Deny | Không có quan hệ ownership mới |
| PDP timeout khi Minh sửa `D-1` | Fail closed | Không gọi update/không commit |
| PDP trả Permit của `D-2` cho `D-1` | Fail closed | Không dùng response sai scope |
| PIP lỗi tải membership | Fail closed | Không giả định role/editor mặc định |
| Permit đã hết hạn | Fail closed | Không dùng lại cache |
| Permit kèm obligation chưa thực hiện | Không thực thi theo nghĩa vụ | Không lộ dữ liệu chưa che |
| Minh có Permit, nhưng `D-1` vừa được duyệt | Conflict/không commit | Không gọi side effect thành công |
| Audit bắt buộc không ghi được | Không thực thi nếu obligation chưa đáp ứng | Không báo thành công |

### Câu hỏi tự đánh giá

1. Vì sao test “PDP timeout trả `503`” chưa đủ để chứng minh fail-closed?
2. Nếu mock repository cho thấy không có update nhưng consumer job vẫn gửi email, test nào còn thiếu?
3. Vì sao một Permit của `document.read` không được dùng cho `attachment.download`?
4. Nếu policy rule RBAC trả Permit còn rule tenant trả Deny, test chỉ kiểm tra rule RBAC có đủ không?
5. Nếu permission được thu hồi khi request đang đợi ghi database, thiết kế và test nên xử lý thế nào?
6. Tại sao không thể kết luận thao tác chưa xảy ra chỉ vì HTTP trả `503` sau lỗi kết nối database?
7. Khi có cache quyết định, cần kiểm tra những chiều nào của cache key để ngăn cross-tenant hoặc nhầm subject?

**Gợi ý đáp án:**

1. Vì API có thể đã tạo tác dụng phụ rồi mới trả lỗi; phải đối chiếu dữ liệu, queue, outbox, tệp và các hệ thống downstream.
2. Cần integration/end-to-end test cho hàng đợi, consumer và side effect; giả lập lỗi trước/sau commit.
3. Hai action và có thể là hai loại resource khác nhau, mỗi action cần Permit đúng scope.
4. Không. Cần kiểm tra **kết quả cuối cùng** theo thuật toán kết hợp và PEP thực sự không thực thi khi Deny thắng.
5. Dùng transaction, conditional update, version/lock hoặc cơ chế nhất quán thích hợp; dùng barrier để tạo race có chủ đích.
6. Request có thể đã commit trước khi mất kết nối phản hồi. Cần trạng thái giao dịch, idempotency và đối chiếu kết quả.
7. Subject/actor, action, resource, tenant, context quan trọng, policy/version, thời hạn và quy tắc invalidation khi quyền đổi.

## 12. Checklist đưa kiểm thử fail-closed vào quy trình

- [ ] Mỗi action có chính sách explicit allow và một điểm thực thi trên server.
- [ ] Test các effect **Permit, Deny, NotApplicable, Indeterminate** hoặc các trạng thái tương đương của engine.
- [ ] Mô phỏng PDP/PIP timeout, lỗi mạng, malformed response, lỗi policy và thiếu thuộc tính.
- [ ] Kiểm tra binding của Permit với subject/action/resource/tenant và thời hạn.
- [ ] Thử obligation không thể thực hiện và audit bắt buộc bị lỗi.
- [ ] Sau mọi trường hợp thiếu Permit, xác minh **không có thay đổi dữ liệu hoặc side effect trái phép**.
- [ ] Thử owner khác, cross-tenant, membership inactive, resource state thay đổi và mass assignment.
- [ ] Test list/search/count/export, signed URL, bulk update, job nền và các điểm vào không phải HTTP.
- [ ] Có test race bằng barrier hoặc transaction, không chỉ chạy đồng thời ngẫu nhiên.
- [ ] Test cache stale, revocation, policy rollout/rollback và phục hồi PDP.
- [ ] Phân biệt audit của policy Deny, lỗi đánh giá và Permit nhưng execution Conflict.
- [ ] Đưa một số ca tiêu cực quan trọng vào CI và kiểm thử sự cố ở môi trường cô lập, không làm gián đoạn production.

## 13. Ghi nhớ

**Kiểm thử fail-closed không chỉ hỏi “API đã trả lỗi chưa?”, mà hỏi “có bất kỳ hành động hoặc dữ liệu trái quyền nào thoát ra ngoài khi không có Permit đáng tin không?”** Hãy kiểm tra cả **subject, action, resource, context**, kết hợp RBAC/ABAC, owner và tenant; mô phỏng lỗi PDP/PEP/PIP, policy, cache, trạng thái đồng thời và side effect. Khi không có **Permit cuối cùng hợp lệ** hoặc nghĩa vụ bắt buộc chưa được đáp ứng, PEP tại server phải **không thực thi hành động**. Chỉ khi test xác minh được bất biến này qua unit, integration và các đường truy cập gián tiếp, hệ thống mới có bằng chứng đáng tin rằng nguyên tắc **deny by default / fail closed** được thực thi.
