# Unit test policy: kiểm thử đơn vị các quy tắc phân quyền

## 1. Mục tiêu của unit test policy

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyền truy cập được quyết định dựa trên **subject (chủ thể), action (hành động), resource (tài nguyên) và context (ngữ cảnh)**. Một ứng dụng có thể xác thực token hoặc session thành công nhưng vẫn phải từ chối thao tác nếu chủ thể không đủ quyền. Chính sách có thể kết hợp **RBAC**, **ABAC**, quyền trên đối tượng, tenant và các điều kiện nghiệp vụ.

**Unit test policy** là kiểm thử trực tiếp **logic đưa ra quyết định phân quyền** với bộ đầu vào kiểm soát được. Nó kiểm chứng rằng chính sách trả đúng `ALLOW`, `DENY` hoặc trạng thái lỗi khi thay đổi vai trò, thuộc tính, chủ sở hữu, tenant, action, trạng thái tài nguyên và ngữ cảnh. Unit test thường chạy nhanh, lặp lại được và không phụ thuộc server, HTTP, cơ sở dữ liệu hoặc Identity Provider thực.

Ví dụ: một user có role `viewer` được đọc tài liệu `INTERNAL` của tenant mình, nhưng **không được** đọc tài liệu `RESTRICTED` khi chưa đạt mức MFA bắt buộc. Nếu lập trình viên vô tình đổi điều kiện `&&` thành `||`, chỉ một ca kiểm tra đường thành công có thể không phát hiện lỗi. Cần các ca đối chứng chứng minh từng điều kiện là bắt buộc.

Mục tiêu của bài học là thiết kế bộ unit test có khả năng **phát hiện thay đổi sai về quyền**, chứ không chỉ chạy qua các nhánh code. Phần sau xây dựng một chính sách ví dụ, thiết kế decision matrix, viết test tự động và thảo luận ranh giới giữa unit test và kiểm thử tích hợp.

## 2. Kiểm thử đúng tầng: authentication, policy và enforcement

Các khâu trong xử lý quyền có trách nhiệm khác nhau:

```mermaid
flowchart LR
  A[Credential / session] --> B[Authentication]
  B --> C[Trusted subject]
  C --> D[Policy Decision Point: evaluate]
  E[Action + resource + context] --> D
  D -->|ALLOW / DENY / ERROR| F[Policy Enforcement Point]
  F --> G[API / service / repository]
  D -.-> H[Unit tests cho logic policy]
  F -.-> I[Integration tests cho chặn quyền]
```

| Tầng | Câu hỏi cần xác minh | Kiểm thử phù hợp |
|---|---|---|
| Authentication | Token/session có hợp lệ, danh tính có đáng tin không? | Unit test validator riêng và integration test luồng xác thực. |
| **Policy Decision Point (PDP)** | Với `subject`, `action`, `resource`, `context` này, quyết định có đúng specification không? | **Unit test policy** với input xác định, không cần HTTP/DB. |
| Policy Enforcement Point (PEP) | `DENY` và `ERROR` có thực sự chặn thao tác không? | Unit test adapter hoặc integration test middleware/service. |
| Repository / data access | Dữ liệu có bị lộ nếu client đổi ID hay tenant không? | Integration/security test với dữ liệu thật hoặc test database. |
| Audit và cache | Có ghi đúng policy version, invalidation khi quyền đổi không? | Kiểm thử tích hợp event/cache/collector và các tình huống stale. |

**Giới hạn quan trọng:** một policy unit test trả `DENY` chính xác **không chứng minh** endpoint đã gọi policy hoặc repository đã lọc tenant. Đây là hai nhóm lỗi khác nhau. Tuy nhiên, unit test vẫn là lớp phòng vệ đầu tiên để ngăn hồi quy logic quyền khi thay đổi RBAC/ABAC.

## 3. Bắt đầu từ đặc tả hành vi, không bắt đầu từ hàm hiện có

Trước khi viết `expect(...)`, chuyển yêu cầu nghiệp vụ thành **quy tắc có thể kiểm chứng độc lập**.

Giả sử hệ thống tài liệu có chính sách `documents.read@v3`:

1. Chỉ đánh giá chủ thể đã xác thực, với tenant và quyền đã được server xác minh.
2. Chỉ cho phép action `document:read` trên tài nguyên loại `document` có trạng thái `ACTIVE`.
3. `subject.tenantId` phải bằng `resource.tenantId`.
4. Chủ thể phải đang hoạt động và là **owner hoặc có role `viewer` trong tenant hiện hành**.
5. Nếu tài liệu có classification `RESTRICTED`, chủ thể phải có `mfaLevel >= 2`.
6. Không có rule cho phép hợp lệ thì mặc định `DENY`. Nếu thiếu dữ liệu cần thiết hoặc policy engine lỗi, trả `ERROR` để PEP **fail closed**; không tự cấp quyền.

Quy tắc thứ 4 là một nhánh `OR`, còn các điều kiện tenant, trạng thái và MFA là những nhánh `AND` bắt buộc. Đừng kiểm thử bằng chính chuỗi biểu thức đã dùng triển khai: nếu công thức triển khai sai, kỳ vọng tính từ cùng công thức cũng sai theo.

### Decision table độc lập

| Ca | Subject | Action | Resource/context | Kỳ vọng |
|---|---|---|---|---|
| D1 | `viewer`, tenant A, active | `document:read` | Tài liệu A, `ACTIVE`, `INTERNAL` | `ALLOW` |
| D2 | `owner`, không có `viewer`, tenant A | `document:read` | Tài liệu của chính user, A, `ACTIVE` | `ALLOW` |
| D3 | `viewer`, tenant A | `document:read` | Tài liệu tenant B | `DENY: TENANT_MISMATCH` |
| D4 | Không phải owner, không có role `viewer` | `document:read` | Tài liệu A, `ACTIVE` | `DENY: PERMISSION_MISSING` |
| D5 | `viewer`, tenant A, MFA cấp 1 | `document:read` | Tài liệu `RESTRICTED` | `DENY: MFA_REQUIRED` |
| D6 | `viewer`, tenant A, MFA cấp 2 | `document:read` | Tài liệu `RESTRICTED` | `ALLOW` |
| D7 | `owner`, tenant A | `document:delete` | Tài liệu A, `ACTIVE` | `DENY: ACTION_NOT_ALLOWED` |
| D8 | `viewer`, tenant A | `document:read` | Tài liệu `ARCHIVED` | `DENY: RESOURCE_INACTIVE` |
| D9 | Chủ thể đã bị khóa | `document:read` | Tài liệu A hợp lệ | `DENY: SUBJECT_INACTIVE` |
| D10 | Không lấy được role/entitlement đáng tin | `document:read` | Tài liệu A hợp lệ | `ERROR: ENTITLEMENT_UNAVAILABLE` |
| D11 | Metadata tài nguyên chưa có | `document:read` | `resource = null` | `ERROR: RESOURCE_METADATA_UNAVAILABLE` trong hợp đồng ví dụ |

**Lưu ý:** `resource = null` có thể được ứng dụng thực tế ánh xạ sang `404` và không gọi PDP, thay vì `ERROR`. Ở đây `ERROR` chỉ là **hợp đồng của hàm đánh giá ví dụ** khi đầu vào bắt buộc chưa có. Cần định nghĩa và thử đúng hợp đồng thật; không áp đặt một mã kết quả duy nhất cho mọi hệ thống.

## 4. Xác định đầu vào và đầu ra để kiểm thử thuần túy

Một PDP dễ test khi hàm `evaluate` gần với **pure function**: cùng đầu vào, cùng policy version thì ra cùng kết quả; không tự gọi thời gian hệ thống, DB, mạng hoặc cache trong lúc tính quyết định. Dữ liệu role/group, resource và context đã được resolver chuẩn bị từ nguồn tin cậy trước khi gọi.

Hàm minh họa dưới đây dùng TypeScript; các mã `reasonCode` là quy ước của bài, không phải các mã cố định của mọi policy engine.

```ts
// document-read-policy.ts
export type Subject = {
  id: string;
  tenantId: string;
  roles: readonly string[];
  active: boolean;
  mfaLevel: number;
};

export type DocumentResource = {
  id: string;
  type: "document";
  tenantId: string;
  ownerId: string;
  status: "ACTIVE" | "ARCHIVED";
  classification: "INTERNAL" | "RESTRICTED";
};

export type EvaluationInput = {
  subject: Subject | null;
  action: string;
  resource: DocumentResource | null;
  entitlementsKnown: boolean;
};

export type Decision = {
  effect: "ALLOW" | "DENY" | "ERROR";
  reasonCode: string;
  policyId: "documents.read";
  policyVersion: "v3";
};

function decision(
  effect: Decision["effect"],
  reasonCode: string
): Decision {
  return {
    effect,
    reasonCode,
    policyId: "documents.read",
    policyVersion: "v3"
  };
}

export function evaluateDocumentRead(input: EvaluationInput): Decision {
  if (!input.subject) return decision("ERROR", "SUBJECT_UNAVAILABLE");
  if (!input.resource) return decision("ERROR", "RESOURCE_METADATA_UNAVAILABLE");
  if (!input.entitlementsKnown) {
    return decision("ERROR", "ENTITLEMENT_UNAVAILABLE");
  }

  const { subject, action, resource } = input;
  if (action !== "document:read") return decision("DENY", "ACTION_NOT_ALLOWED");
  if (!subject.active) return decision("DENY", "SUBJECT_INACTIVE");
  if (resource.status !== "ACTIVE") return decision("DENY", "RESOURCE_INACTIVE");
  if (subject.tenantId !== resource.tenantId) {
    return decision("DENY", "TENANT_MISMATCH");
  }

  const isOwner = subject.id === resource.ownerId;
  const isViewer = subject.roles.includes("viewer");
  if (!isOwner && !isViewer) return decision("DENY", "PERMISSION_MISSING");

  if (resource.classification === "RESTRICTED" && subject.mfaLevel < 2) {
    return decision("DENY", "MFA_REQUIRED");
  }

  return decision("ALLOW", "POLICY_SATISFIED");
}
```

Đây là **policy tối giản để học cách test**. Trong production phải validate đầu vào runtime (kiểu, tenant, ID, `mfaLevel`, classification), xác minh entitlement với tenant tương ứng, kiểm soát phiên bản dữ liệu và xử lý lỗi resolver. Một `Subject` TypeScript đúng kiểu **không bảo đảm** object JSON chưa tin cậy ngoài runtime thực sự hợp lệ. Policy cho service account, admin ngoại lệ, delegated access hoặc quyền ACL có thể cần các rule khác.

Điểm tích cực của thiết kế này là test không phải mock token validator, HTTP response hay cơ sở dữ liệu. Khi unit test chỉ dùng input thuần túy, sai khác phản ánh trực tiếp logic phân quyền hoặc đặc tả test.

## 5. Viết unit test bằng Vitest: xác nhận cả ALLOW và DENY

Mã sau minh họa việc tổ chức test theo ma trận đã lập. Các object fixture được tạo mới cho mỗi trường hợp, tránh test này vô tình thay đổi dữ liệu của test khác.

```ts
// document-read-policy.test.ts
import { describe, it, expect } from "vitest";
import { evaluateDocumentRead } from "./document-read-policy";
import type { EvaluationInput } from "./document-read-policy";

function validInput(): EvaluationInput {
  return {
    subject: {
      id: "user-1",
      tenantId: "tenant-A",
      roles: ["viewer"],
      active: true,
      mfaLevel: 2
    },
    action: "document:read",
    resource: {
      id: "doc-42",
      type: "document",
      tenantId: "tenant-A",
      ownerId: "user-2", // viewer được đọc dù không phải owner
      status: "ACTIVE",
      classification: "INTERNAL"
    },
    entitlementsKnown: true
  };
}

describe("documents.read@v3", () => {
  it("cho viewer trong cùng tenant đọc tài liệu INTERNAL", () => {
    const result = evaluateDocumentRead(validInput());
    expect(result).toMatchObject({
      effect: "ALLOW",
      reasonCode: "POLICY_SATISFIED",
      policyVersion: "v3"
    });
  });

  it("cho owner đọc ngay cả khi không có role viewer", () => {
    const input = validInput();
    input.subject!.roles = [];
    input.resource!.ownerId = "user-1";
    expect(evaluateDocumentRead(input).effect).toBe("ALLOW");
  });

  it("từ chối truy cập chéo tenant dù là viewer", () => {
    const input = validInput();
    input.resource!.tenantId = "tenant-B";
    expect(evaluateDocumentRead(input)).toMatchObject({
      effect: "DENY", reasonCode: "TENANT_MISMATCH"
    });
  });

  it("từ chối khi không là owner và không có role", () => {
    const input = validInput();
    input.subject!.roles = [];
    expect(evaluateDocumentRead(input)).toMatchObject({
      effect: "DENY", reasonCode: "PERMISSION_MISSING"
    });
  });

  it("RESTRICTED yêu cầu MFA mức 2, kể cả khi là owner", () => {
    const input = validInput();
    input.resource!.classification = "RESTRICTED";
    input.resource!.ownerId = "user-1";
    input.subject!.mfaLevel = 1;
    expect(evaluateDocumentRead(input)).toMatchObject({
      effect: "DENY", reasonCode: "MFA_REQUIRED"
    });
    input.subject!.mfaLevel = 2;
    expect(evaluateDocumentRead(input).effect).toBe("ALLOW");
  });

  it.each(["document:delete", "document:update", "report:export"])(
    "không cho action %s sử dụng policy đọc",
    action => {
      const input = validInput();
      input.action = action;
      expect(evaluateDocumentRead(input).reasonCode).toBe("ACTION_NOT_ALLOWED");
    }
  );

  it("từ chối tài liệu ARCHIVED", () => {
    const input = validInput();
    input.resource!.status = "ARCHIVED";
    expect(evaluateDocumentRead(input).effect).toBe("DENY");
  });

  it("từ chối subject không còn active", () => {
    const input = validInput();
    input.subject!.active = false;
    expect(evaluateDocumentRead(input).reasonCode).toBe("SUBJECT_INACTIVE");
  });

  it("trả ERROR khi không biết entitlement, không cấp quyền", () => {
    const input = validInput();
    input.entitlementsKnown = false;
    expect(evaluateDocumentRead(input)).toMatchObject({
      effect: "ERROR", reasonCode: "ENTITLEMENT_UNAVAILABLE"
    });
  });

  it("trả ERROR nếu metadata bắt buộc không khả dụng", () => {
    const input = validInput();
    input.resource = null;
    expect(evaluateDocumentRead(input).effect).toBe("ERROR");
  });
});
```

**Điểm cần lưu ý khi đọc code:** `roles` trong type được khai báo `readonly string[]` nên test thay **toàn bộ mảng** (`roles = []`), không sửa phần tử trên mảng bất biến. Dấu `!` trong test báo cho TypeScript rằng fixture chắc chắn có `subject`/`resource`; trong production phải kiểm tra giá trị trước khi dùng.

Không nhất thiết phải assert mọi trường của object quyết định ở mọi test. Hãy kiểm tra **hành vi và mã lý do quan trọng** để tránh test quá gắn với chi tiết triển khai, nhưng cũng phải kiểm chứng `policyVersion`/`policyId` khi chúng là hợp đồng audit hoặc cache.

## 6. Phân loại ca kiểm thử để không bỏ sót điều kiện

Một bộ test tốt thường có nhiều lớp ca độc lập, thay vì một test rất dài với tất cả trạng thái:

| Nhóm | Cách tạo ca | Sai sót có thể bắt được |
|---|---|---|
| **Positive path** | Một owner hợp lệ, một viewer hợp lệ, MFA đúng ngưỡng | Policy quá chặt làm từ chối thao tác chính đáng. |
| **Negative path** | Thiếu role, tenant khác, action khác, resource bị khóa | Policy quá rộng hoặc quên điều kiện bắt buộc. |
| **Boundary values** | MFA `1` và `2`, role rỗng, object owner khác | Dùng sai `>`/`>=`, điều kiện `OR`/`AND`. |
| **Cross-tenant** | User thuộc tenant A, resource B; role chỉ có ở tenant khác | BOLA/IDOR hoặc tái sử dụng role sai phạm vi. |
| **Missing/unknown** | Entitlement không đọc được, metadata thiếu, policy lỗi | Tự cấp quyền khi dữ liệu không chắc chắn. |
| **Policy composition** | Một `DENY` tường minh và một rule `ALLOW` cùng khớp | Sai thuật toán tổng hợp rule hoặc bỏ qua deny-overrides. |
| **Change regression** | Policy cũ/mới trên cùng tập ca độc lập | Mở rộng quyền ngoài dự kiến khi cập nhật chính sách. |

### 6.1. Một thay đổi, một kỳ vọng

Khi test `TENANT_MISMATCH`, giữ các điều kiện khác hợp lệ rồi chỉ thay resource tenant. Nếu đồng thời bỏ role và đổi action, một kết quả `DENY` có thể do bất kỳ lý do nào: test không chứng minh kiểm tra tenant có tồn tại. Tương tự, khi test MFA phải để subject hợp lệ về role/owner, trạng thái và tenant.

Kỹ thuật này tương tự phân vùng tương đương và kiểm thử giá trị biên, nhưng cần chú ý **các kết hợp điều kiện** vì một nhánh `ALLOW` khác có thể che lỗi.

### 6.2. Quyền trên từng đối tượng

Role `viewer` có thể cho phép đọc một tập tài liệu, còn policy khác chỉ cho phép khi subject là owner hoặc được chia sẻ object. Hãy lập fixture cho **hai resource cùng loại nhưng khác owner/ACL**; giữ nguyên subject và action. Nếu kết quả giống nhau khi lẽ ra phải khác, đó là dấu hiệu bỏ sót kiểm tra đối tượng.

Không lấy `ownerId` hoặc `tenantId` từ request body để tạo fixture “đúng” cho cả policy và expected result. Trong môi trường thật, metadata phải đến từ repository/authorization resolver tin cậy; unit test policy giả định resolver đã làm đúng, còn integration test phải kiểm tra việc nối các thành phần.

### 6.3. Thiếu dữ liệu và trạng thái lỗi

Phân biệt ba tình huống:

- **Điều kiện đã biết và không đạt** → `DENY` với reason code rõ ràng.
- **Không có rule cho phép phù hợp** → `DENY` theo default deny.
- **Không xác định được vì dữ liệu/phép đánh giá lỗi** → `ERROR` hoặc `INDETERMINATE` theo hợp đồng; PEP chặn, log lỗi kỹ thuật riêng.

Không viết test mong `ALLOW` khi lookup role timeout và service phải **fail closed**. Cũng không gộp lỗi hệ thống vào `ROLE_MISSING` nếu audit cần phân biệt lỗi quyền với lỗi tra cứu entitlement.

## 7. Test policy có nhiều rule và thứ tự ưu tiên

Khi policy gồm nhiều rule, việc đánh giá từng matcher đúng vẫn chưa đủ. Cần kiểm thử thuật toán **kết hợp quyết định**: deny-overrides, permit-overrides, first-applicable hoặc cơ chế riêng tùy ngôn ngữ chính sách. Không tự mặc định mọi engine đều xử lý giống nhau.

Giả sử hệ thống tài liệu quy định **khóa tài khoản (explicit deny) luôn có ưu tiên hơn quyền theo owner**. Ta cần ca kiểm tra:

```text
Rule A: ALLOW nếu subject là owner của document
Rule B: DENY nếu subject bị suspended
Combining algorithm: DENY_OVERRIDES

subject = owner AND suspended
expected final decision = DENY
```

Nếu unit test chỉ kiểm tra từng rule thì cả A và B đều đúng, nhưng aggregator có thể chọn `ALLOW` sai. Test cần gọi **entrypoint tổng hợp** với hai rule cùng áp dụng và so sánh `DENY` như yêu cầu nghiệp vụ. Một rule trả `NOT_APPLICABLE` không nên bị coi nhầm là `ALLOW`; lỗi parse/lookup phải có ngữ nghĩa rõ ràng.

**Đặc tả phải nhất quán:** nếu hệ thống quy định explicit deny chỉ áp dụng cho một action/resource nhất định, test phải bao gồm đúng phạm vi đó. “Deny luôn thắng” là ví dụ chính sách ở đây, không phải một quy tắc tự động của mọi policy engine.

## 8. Table-driven, property-based và mutation testing

### Table-driven tests

Khi policy có hàng chục ca, test bảng giúp dễ kiểm tra bao phủ. Tách **kỳ vọng** do người thiết kế chính sách định nghĩa khỏi hàm đang được kiểm thử:

```ts
import { it, expect } from "vitest";
import { evaluateDocumentRead } from "./document-read-policy";

const cases = [
  { name: "viewer hợp lệ", role: "viewer", sameTenant: true, expected: "ALLOW" },
  { name: "thiếu role", role: "none", sameTenant: true, expected: "DENY" },
  { name: "khác tenant", role: "viewer", sameTenant: false, expected: "DENY" }
] as const;

it.each(cases)("$name", ({ role, sameTenant, expected }) => {
  const result = evaluateDocumentRead({
    subject: {
      id: "user-a",
      tenantId: "tenant-A",
      roles: role === "viewer" ? ["viewer"] : [],
      active: true,
      mfaLevel: 2
    },
    action: "document:read",
    resource: {
      id: "doc-b",
      type: "document",
      tenantId: sameTenant ? "tenant-A" : "tenant-B",
      ownerId: "user-b",
      status: "ACTIVE",
      classification: "INTERNAL"
    },
    entitlementsKnown: true
  });
  expect(result.effect).toBe(expected);
});
```

### Property-based tests

Ngoài các ví dụ cố định, có thể dùng công cụ như `fast-check` để tạo nhiều input hợp lệ và kiểm tra **bất biến bảo mật**: khi resource thuộc tenant khác, bất kể user có role gì, quyết định đều không được `ALLOW`; khi action không phải `document:read`, quyết định không được `ALLOW`. Đừng tạo toàn bộ expected result bằng cách sao chép biểu thức từ hàm `evaluate`, vì như vậy cả hai cùng mắc một lỗi.

Ví dụ bất biến ở dạng pseudocode:

```text
for each valid subject, valid resource, allowed role combination:
    resource.tenantId := anIdentifierDifferentFrom(subject.tenantId)
    assert evaluate(subject, "document:read", resource).effect != ALLOW

for each valid subject and resource:
    action := a valid action other than "document:read"
    assert evaluate(subject, action, resource).effect != ALLOW
```

### Mutation testing

Mutation testing cố tình sửa nhỏ logic như đổi `&&` thành `||`, `>= 2` thành `> 2`, bỏ kiểm tra tenant hoặc xóa default deny. Nếu test vẫn xanh, bộ test đang thiếu khả năng phát hiện một biến thể lỗi. Đây là công cụ hữu ích khi policy phức tạp hoặc ảnh hưởng quyền nhạy cảm, nhưng cần chọn mutation có ý nghĩa và đánh giá các mutation tương đương không thay đổi hành vi.

## 9. Cố định thời gian, context và phiên bản để test có thể lặp lại

Các điều kiện ABAC thường phụ thuộc thời gian (`businessHours`, `sessionAge`), mức MFA, IP, khu vực hoặc trạng thái thiết bị. Nếu policy tự gọi `Date.now()` hoặc truy vấn mạng bên trong, unit test dễ không ổn định. Thay vì vậy, đưa `now`, `mfaVerifiedAt`, `sessionAssuranceLevel` hoặc các thuộc tính đã xác minh vào `context`.

```ts
type Context = {
  nowEpochMs: number;
  mfaVerifiedAtEpochMs: number | null;
};

function hasRecentMfa(context: Context): boolean {
  if (context.mfaVerifiedAtEpochMs === null) return false;
  const age = context.nowEpochMs - context.mfaVerifiedAtEpochMs;
  return age >= 0 && age <= 5 * 60_000;
}
```

Với yêu cầu MFA trong 5 phút, cần ít nhất các ca **đúng 5 phút** (cho phép theo quy ước `<=`), **5 phút 1 ms** (không cho phép), thời điểm xác minh ở tương lai bất thường và giá trị không có. Quy tắc `age >= 0` tránh vô tình coi thời gian tương lai là “vừa xác minh” do đồng hồ không hợp lệ. Nếu hệ thống cho phép clock skew, phải định nghĩa rõ giới hạn và kiểm thử theo giới hạn đó.

**Policy version:** khi `documents.read@v4` thêm điều kiện mới, nên giữ các **golden cases** đặc trưng cho `v3`, thêm decision matrix cho `v4`, rồi so sánh danh sách `ALLOW -> DENY` và `DENY -> ALLOW`. Kết quả khác biệt cần có lý do nghiệp vụ. Test tên `works with v4` mà chỉ assert không có exception sẽ không bảo vệ quyền.

## 10. Lỗi test thường khiến hệ thống vẫn có lỗ hổng

| Lỗi khi viết test | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Chỉ thử user có role `admin` được `ALLOW` | Bỏ sót các đường từ chối, mở quyền và truy cập chéo tenant. | Có nhiều ca `DENY` độc lập cho action, tenant, object, trạng thái, MFA. |
| Dùng cùng thuật toán để tính expected | Test và production cùng sai ở một điều kiện. | Expected lấy từ đặc tả và ma trận do reviewer xác nhận. |
| Thay nhiều điều kiện trong một ca `DENY` | Test vẫn xanh dù một kiểm tra bị xóa. | Một ca thay một điều kiện; kiểm tra `reasonCode` khi có hợp đồng. |
| Mock luôn `canAccess = true` | Không kiểm tra logic phân quyền thực. | Gọi trực tiếp policy evaluator với fixture có ý nghĩa. |
| Chỉ assert HTTP `403` | Không biết `DENY` do policy hay lỗi khác; thiếu unit test logic. | Kiểm thử PDP riêng và integration test HTTP/enforcement riêng. |
| Chỉ assert `policy.evaluate()` trả `DENY` | Endpoint vẫn có thể bỏ qua PEP hoặc trả dữ liệu trước khi kiểm tra. | Thêm integration/security tests cho API, background job, repository. |
| Dùng role của mọi tenant trộn chung | Unit test có thể vô tình hợp thức hóa cross-tenant access. | Dữ liệu role/entitlement có phạm vi rõ, test quyền tenant A trên resource B. |
| Test phụ thuộc DB/clock/network thật | Dễ flaky và khó tái lập nguyên nhân. | Tách resolver khỏi evaluator; truyền snapshot/context, fake clock. |
| Lỗi resolver bị convert thành user thiếu role | Che giấu outage và loại bỏ tín hiệu `ERROR`. | Phân biệt `DENY` và `ERROR`, thử fail-closed tại PEP. |
| Cache decision không được xét trong kiểm thử | Sau thay owner/role vẫn dùng `ALLOW` stale. | Test invalidation/versioning và kiểm thử tích hợp cache theo hợp đồng thu hồi. |

## 11. Ranh giới giữa unit test policy và kiểm thử bảo mật thực tế

Các lỗ hổng **BOLA/IDOR** (thay ID đối tượng để xem dữ liệu của người khác) và **BFLA** (gọi chức năng đặc quyền bị ẩn trên UI) có thể xuất hiện dù mọi unit test evaluator đều đúng. Lý do thường là endpoint không gọi PEP, middleware được áp dụng thiếu hoặc repository không lọc tenant.

Do đó, sau khi unit test đã chứng minh logic policy, cần một bộ kiểm thử **tích hợp** độc lập:

1. Gọi API bằng hai tài khoản thực trong các tenant khác nhau; thử ID tài nguyên thuộc cùng tenant nhưng của owner khác và tài nguyên thuộc tenant khác.
2. Gọi trực tiếp endpoint `delete`, `approve`, `export`, `bulk`, background job hoặc WebSocket handler mà không đi qua giao diện.
3. Kiểm tra HTTP status, **nội dung trả về** và trạng thái DB: một `403` sau khi đã thay đổi dữ liệu là thất bại.
4. Thử quyền/ACL/role thay đổi giữa quyết định và cập nhật (TOCTOU), xác nhận query/transaction còn bảo vệ điều kiện lúc dùng dữ liệu.
5. Kiểm tra audit event có subject/action/resource/tenant, reason code và policy version; xác minh quyết định cache cũ không được sử dụng khi quyền bị thu hồi.

Các kiểm thử này có độ trễ cao hơn unit test và thường cần database/test environment, nên chúng bổ sung cho unit test, chứ không nên kéo mạng/DB vào mọi test của hàm thuần túy. Ở luồng xử lý production, **PEP trên server phải chặn `DENY` và `ERROR`**, ngay cả khi frontend đã kiểm soát quyền hiển thị.

## 12. Bài thực hành: phát hiện test thiếu trường hợp

Một policy cho phép sửa tài liệu theo điều kiện:

```text
subject.active
AND subject.tenant == resource.tenant
AND (subject.id == resource.owner_id OR role = editor)
AND action == "document:update"
AND resource.status == "DRAFT"
```

Nhóm phát triển chỉ có hai test:

```text
T1: owner + editor, đúng tenant, tài liệu DRAFT  => ALLOW
T2: user lạ, sai tenant, tài liệu ARCHIVED         => DENY
```

**Câu hỏi:** hai test này còn thiếu những gì? Nếu có lỗi `OR` thay cho `AND` ở phần tenant, test nào phát hiện được?

**Gợi ý lời giải:** T1 đồng thời thỏa cả owner và editor nên chưa chứng minh từng nhánh OR hoạt động độc lập. T2 vi phạm nhiều điều kiện cùng lúc nên chưa chứng minh kiểm tra tenant hoặc status thực sự có hiệu lực. Cần bổ sung: owner không có role editor vẫn `ALLOW`; editor không phải owner vẫn `ALLOW`; user sai tenant nhưng là owner hoặc editor của đối tượng giả lập vẫn `DENY`; user đúng tenant, có quyền nhưng resource `ARCHIVED` vẫn `DENY`; user đúng tenant và resource `DRAFT` nhưng action khác `document:update` vẫn `DENY`; subject bị khóa vẫn `DENY`; lỗi tải role/metadata phải fail closed. Ca **sai tenant nhưng mọi điều kiện khác hợp lệ** sẽ phát hiện việc `OR` sai ở ranh giới tenant.

## 13. Checklist unit test policy trước khi merge

1. Có **đặc tả subject/action/resource/context** và ma trận quyết định độc lập với implementation.
2. Kiểm tra cả nhánh được phép (owner, role) lẫn nhánh bị từ chối (tenant, action, trạng thái, MFA, quyền đối tượng).
3. Dùng fixture tối giản, dữ liệu tách biệt theo test, kiểm tra từng điều kiện bắt buộc và ranh giới (boundary).
4. Kiểm tra default deny, missing/unknown và lỗi policy; `ERROR` không biến thành `ALLOW`.
5. Nếu có nhiều rule, kiểm tra ngữ nghĩa kết hợp `ALLOW`, `DENY`, `NOT_APPLICABLE`, `ERROR` theo policy language thực tế.
6. Với ABAC phụ thuộc thời gian/ngữ cảnh, cố định `now` và đầu vào; kiểm thử giá trị biên và độ mới quyền.
7. Khi policy version đổi, so sánh các thay đổi `ALLOW <-> DENY` với mục đích được duyệt; cân nhắc property-based/mutation testing cho bất biến quan trọng.
8. Bổ sung kiểm thử tích hợp để chắc chắn API/repository thực thi quyết định và không lộ dữ liệu qua IDOR, tenant hoặc đường vào phụ.

**Unit test policy** giúp phát hiện sai lệch RBAC, ABAC, quyền đối tượng và ranh giới tenant ngay tại nơi tính quyết định. Chất lượng của bộ test nằm ở việc diễn đạt đúng những điều kiện **không được phép bị bỏ qua** và kiểm tra chúng bằng các trường hợp độc lập; an toàn đầu cuối còn cần enforcement trên server, dữ liệu đáng tin cậy, audit và kiểm thử tích hợp.
