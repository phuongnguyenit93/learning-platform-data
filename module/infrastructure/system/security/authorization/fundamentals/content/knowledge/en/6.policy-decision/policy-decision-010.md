# Decision cache — Bộ nhớ đệm kết quả quyết định phân quyền

Trong chương **Policy decision** của học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, hệ thống liên tục phải trả lời một câu hỏi: **subject có được thực hiện action trên resource trong context hiện tại không?** Một ứng dụng có hàng nghìn yêu cầu mỗi giây có thể phải đánh giá cùng chính sách nhiều lần, tải role/membership, quan hệ owner, ACL và thuộc tính của tài nguyên. **Decision cache** giúp giảm số lần tính toán lặp lại bằng cách lưu tạm **kết quả đánh giá phân quyền**.

Tuy nhiên, quyết định phân quyền có **thời hạn hiệu lực phụ thuộc dữ liệu**. Một kết quả `Permit` được tính khi Alice còn là thành viên tenant A có thể trở nên sai ngay khi quyền bị thu hồi hoặc tài liệu chuyển tenant. Vì vậy, cache quyết định chỉ an toàn khi thiết kế được **phạm vi khóa, nguồn dữ liệu, cơ chế hết hạn, thu hồi và tính nhất quán**. Đây là điểm giao nhau giữa hiệu năng và bảo mật trong RBAC, ABAC, quyền theo đối tượng và hệ thống nhiều tenant.

## 1. Decision cache là gì?

**Decision cache** là nơi lưu tạm kết quả của một lần kiểm tra quyền để có thể tái sử dụng **nếu các đầu vào ảnh hưởng đến kết quả vẫn còn tương đương và quyết định vẫn hiệu lực**.

Mô hình:

```text
decision = evaluate(
  subject,
  action,
  resource,
  context,
  policy
)

cache[decisionKey] = {
  decision,
  expiresAt,
  metadataForValidation
}
```

Một kết quả có thể là `Permit` (cho phép) hoặc `Deny` (từ chối); một số PDP (Policy Decision Point) còn sử dụng `NotApplicable` và `Indeterminate`. **Không được mặc định biến** hai kết quả sau thành `Permit`. Nếu bộ nhớ đệm không có bản ghi phù hợp hoặc không chứng minh được quyết định còn hợp lệ, hệ thống phải **đánh giá lại hoặc từ chối an toàn**.

### Điều được cache và điều không được suy ra

| Dữ liệu | Có phải decision cache? | Lưu ý |
| --- | --- | --- |
| `Permit` cho `user:42` đọc `doc:17` | Có | Chỉ có thể dùng lại khi toàn bộ điều kiện quyết định còn hiệu lực |
| `Deny` cho `user:42` sửa `doc:17` | Có thể | Nên dùng TTL phù hợp; quyền có thể được cấp mới |
| Membership của user tại tenant A | Không; là **attribute/relationship cache** | Có thể được PDP sử dụng, nhưng có vòng đời riêng |
| Danh sách role → permission của policy | Không; là **policy cache** | Khi thay chính sách phải quản lý phiên bản |
| Phiên xác thực, public key/JWKS hoặc token | Không; là **authentication-related cache** | Không thay thế quyết định phân quyền trên đối tượng |
| Nội dung tài liệu đã được đọc | Không; là **data/response cache** | Phải kiểm tra quyền khi phục vụ dữ liệu từ cache |

Lỗi thường gặp là kết luận “user có token hợp lệ” hoặc “một lần trước đã được phép” nên các yêu cầu tiếp theo cũng được phép. **Xác thực danh tính** chỉ tạo principal đáng tin cậy; **phân quyền** vẫn phụ thuộc hành động, đối tượng, tenant, quan hệ và ngữ cảnh hiện tại.

## 2. Vì sao cache quyết định lại khó hơn cache dữ liệu thông thường?

Giả sử Alice là `editor` ở tenant A, tài liệu `doc_17` thuộc A và chính sách cho phép Alice đọc tài liệu. Lúc 10:00, PDP trả `Permit` và PEP lưu cache. Đến 10:01, quản trị viên thu hồi membership của Alice. Nếu PEP tái sử dụng `Permit` đến 10:15 mà không kiểm tra hiệu lực, Alice vẫn đọc được tài liệu dù đã mất quyền.

Ngoài việc thu hồi role, quyết định có thể đổi vì:

- **Subject:** tài khoản bị khóa; role hoặc group thay đổi; phiên hết hạn; trạng thái xác thực đa yếu tố không còn đáp ứng.
- **Action:** `read` khác `update`, `delete`, `export` hoặc `share`. Không được dùng kết quả của hành động này cho hành động khác.
- **Resource:** owner, tenant, ACL, phân loại, trạng thái `archived` hoặc quan hệ cha–con thay đổi.
- **Context:** thời điểm, IP, mức rủi ro, phương thức xác thực, trạng thái thiết bị hoặc giới hạn nghiệp vụ thay đổi.
- **Policy:** phiên bản quy tắc và cách kết hợp allow/deny được cập nhật.

Đối với RBAC, cache phải phản ánh việc gán role theo **phạm vi**. Đối với ABAC, các thuộc tính tạo quyết định có thể thay đổi thường xuyên. Với quyền theo đối tượng, `resourceId` và quan hệ như `ownerId` hoặc ACL là yếu tố thiết yếu. Ở SaaS nhiều tenant, một cache hit sai tenant là lỗi cô lập dữ liệu nghiêm trọng.

> **Nguyên tắc cốt lõi:** Chỉ dùng cache hit khi PEP/PDP có thể chứng minh nó đại diện cho **cùng yêu cầu phân quyền trên cùng trạng thái chính sách và dữ liệu liên quan**.

## 3. Decision cache nằm ở đâu trong kiến trúc PDP/PEP?

| Thành phần | Vai trò | Điều cần chú ý với cache |
| --- | --- | --- |
| **PEP — Policy Enforcement Point** | Chặn hoặc cho phép tại API/service | Không bỏ qua kiểm tra quyền vì dữ liệu/response đã có trong cache |
| **PDP — Policy Decision Point** | Đánh giá chính sách | Có thể cache quyết định sau khi xác định đầu vào và độ tươi |
| **PIP — Policy Information Point** | Cung cấp thuộc tính và quan hệ | Có thể cache thuộc tính riêng, nhưng phải bảo đảm phiên bản/TTL phù hợp |
| **PAP — Policy Administration Point** | Quản lý chính sách | Khi publish policy mới cần đổi version và vô hiệu hóa quyết định cũ |

Một cách tích hợp:

```mermaid
flowchart TD
    A[API request] --> B[PEP xác thực request]
    B -->|Không hợp lệ| X[401]
    B --> C[Nạp input và version đáng tin cậy]
    C --> D[Tạo decision cache key]
    D --> E{Cache hit và còn hiệu lực?}
    E -->|Có| F[Đọc quyết định đã cache]
    E -->|Không| G[PDP đánh giá policy]
    G --> H[Lưu quyết định nếu được phép cache]
    H --> I[PEP thực thi quyết định]
    F --> I
    I -->|Permit| J[Thao tác được bảo vệ]
    I -->|Deny hoặc không chắc chắn| K[Từ chối an toàn]
```

Cache có thể đặt bên trong PDP, gần PEP hoặc trong một dịch vụ dùng chung. **Vị trí không quyết định tính an toàn**: thành phần tái sử dụng cache vẫn phải biết khóa biểu thị những đầu vào nào, được tạo bởi policy version nào và khi nào cần đánh giá lại.

### Hai cách tổ chức điển hình

1. **Local cache tại từng service/instance:** truy cập nhanh, ít phụ thuộc mạng; đổi lại, việc thu hồi quyền và cập nhật chính sách phải được truyền tới từng instance hoặc bị chặn bởi TTL ngắn.
2. **Shared/distributed cache:** nhiều PEP/PDP có thể dùng chung bản ghi, quản lý invalidation tập trung thuận tiện hơn; nhưng phải xử lý sự cố mạng, cạnh tranh ghi, phiên bản dữ liệu, phân vùng khóa và kiểm soát truy cập vào cache.

Nếu cache không phản ánh đúng việc thu hồi quyền trong thời hạn bắt buộc của hệ thống, việc cache gần đến đâu hoặc có độ trễ thấp thế nào cũng không bù được rủi ro.

## 4. Thiết kế cache key dựa trên subject–action–resource–context

Một cache key đúng phải phân biệt **mọi đầu vào làm thay đổi quyết định**. Tập trường chính xác phụ thuộc policy, nhưng tối thiểu cần xem xét:

| Nhóm | Thành phần khóa thường cần | Nếu thiếu sẽ có rủi ro |
| --- | --- | --- |
| **Subject** | ID nội bộ ổn định; loại principal; version trạng thái tài khoản/role/membership | Dùng quyền của người khác hoặc quyền đã bị thu hồi |
| **Action** | Mã action chính xác, chẳng hạn `document:read` | Dùng `Permit read` để sửa/xóa/chia sẻ |
| **Resource** | Loại và ID resource; tenant sở hữu; version các thuộc tính quyền hoặc ACL | Quyết định trên tài liệu A bị dùng cho tài liệu B |
| **Context** | Các thuộc tính có ảnh hưởng đến quyết định: mức xác thực, phạm vi ủy quyền, risk tier, mốc thời gian... | Dùng quyền ở ngữ cảnh cũ sau khi điều kiện thay đổi |
| **Policy** | ID và version policy hoặc fingerprint của bộ chính sách | Dùng kết quả cũ khi rule mới đã được triển khai |
| **Namespace** | Phiên bản định dạng khóa, môi trường/ứng dụng nếu chia sẻ hạ tầng | Va chạm khóa hoặc tái sử dụng giữa môi trường không tương thích |

Một khóa mô tả ý tưởng:

```text
authz:v2 |
subject=user:42; subjectAuthzVersion=18 |
action=document:read |
resource=doc:17; resourceAuthzVersion=7 |
tenant=org_a |
policy=documents-read@2026-11-28.3 |
contextAuthnVersion=5
```

Đó là **biểu diễn minh họa**, không phải chuỗi khóa nên đưa nguyên vào log. Trong triển khai thật nên mã hóa tuần tự có quy tắc, chống nhập nhằng dấu phân cách, và có thể băm khóa để tránh lộ thông tin định danh khi vận hành.

### Ví dụ key sai và hệ quả

```ts
// SAI: cùng resourceId được dùng cho mọi user, action và tenant.
const key = document.id;

// VẪN CHƯA ĐỦ nếu policy còn phụ thuộc role, ACL, context và version.
const key2 = `${principal.id}:${document.id}`;
```

Nếu Alice đọc `doc_17` được `Permit` và Bob cũng gọi cùng ID, một cache chỉ khóa bằng `document.id` có thể trả `Permit` của Alice cho Bob. Nếu cùng một ID có thể xuất hiện tại các tenant khác nhau, thiếu `tenantId` còn tạo nguy cơ chéo tenant. Tách khóa theo subject và resource **chưa đủ** nếu quyền hoặc policy thay đổi mà cache không biết.

### Context theo thời gian cần cách xử lý riêng

Một chính sách như “chỉ được xuất báo cáo từ 09:00 đến 17:00” có đầu vào thời gian liên tục. Không thể bỏ thời gian khỏi key rồi dùng `Permit` đến tối. Có thể dùng **time bucket** đã chứng minh phù hợp với các mốc chính sách, đặt TTL không vượt mốc 17:00, hoặc bỏ cache quyết định loại này. Tương tự, khi MFA phải còn hiệu lực trong 5 phút, TTL của `Permit` phải kết thúc **không muộn hơn thời điểm MFA hết hạn**.

Đưa nguyên timestamp chính xác của request vào key có thể làm cache không bao giờ hit. Việc gom thời gian thành bucket chỉ an toàn khi không tạo vùng thời gian vượt qua một thay đổi quyền.

## 5. TTL, invalidation và vòng đời quyết định

**TTL (time to live)** là thời gian tối đa bản ghi có thể còn tồn tại. TTL **không phải cam kết rằng quyền không thay đổi trong thời gian đó**. Một quyền có thể bị thu hồi ngay sau khi cache được ghi.

Các chiến lược thường được kết hợp:

| Cơ chế | Ý tưởng | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **TTL ngắn** | Bản ghi hết hạn sau một khoảng nhỏ | Dễ triển khai, giới hạn cửa sổ quyền cũ | Có thể vẫn chấp nhận `Permit` lỗi thời tới hết TTL |
| **Versioned key** | Đưa version của policy/membership/resource vào khóa | Không hit bản ghi cũ khi version thay đổi | Phải đọc version đủ mới, cập nhật version cùng thay đổi quyền |
| **Invalidation theo sự kiện** | Thay ACL/role/policy gửi thông báo xóa key | Phản ứng nhanh nếu sự kiện đến đầy đủ | Trễ, mất hoặc đảo thứ tự sự kiện tạo cửa sổ thiếu nhất quán |
| **Revalidation trước dùng** | Kiểm tra metadata/version tại nguồn có thẩm quyền | Giảm dùng quyết định sai trạng thái | Có chi phí truy vấn và yêu cầu nhất quán nguồn |
| **Không cache** | Mỗi request đánh giá mới | Phù hợp hành động đặc biệt nhạy cảm | Tốn tài nguyên PDP/PIP hơn |

Thông thường, **TTL + versioned key + invalidation** được dùng cùng nhau, nhưng mỗi cơ chế chỉ an toàn khi khớp với yêu cầu thu hồi và loại dữ liệu.

### Những sự kiện bắt buộc xem xét invalidation

- Principal bị khóa, membership bị thu hồi, role/group bị thay đổi.
- ACL/grant được thêm, sửa hoặc xóa; owner hoặc tenant của tài nguyên thay đổi.
- Resource chuyển thư mục/dự án, thay phân loại, chuyển trạng thái hoặc hết hiệu lực.
- Policy mới được publish, rollback hoặc thay đổi cách kết hợp rule.
- Delegation hết hạn, phiên step-up/MFA không còn đạt điều kiện, context chuyển trạng thái.

**Version phải có nghĩa bảo mật cụ thể.** Nếu `resourceAuthzVersion` chỉ tăng khi nội dung tài liệu thay đổi mà không tăng khi ACL thay đổi, version đó không thể bảo vệ decision cache. Nếu cập nhật role và tăng `membershipAuthzVersion` thành hai thao tác độc lập thiếu nhất quán, vẫn có cửa sổ đọc quyền cũ.

### TTL cho Permit và Deny

Kết quả `Permit` cũ gây nguy cơ truy cập trái phép khi quyền bị thu hồi; cần chọn TTL và cơ chế invalidation theo mức nhạy cảm. `Deny` cũ thường không mở quyền, nhưng có thể ngăn người vừa được cấp quyền sử dụng hệ thống. Một số ứng dụng đặt TTL `Deny` ngắn hơn hoặc bỏ negative cache, đặc biệt khi cấp quyền cần có hiệu lực nhanh.

Không có con số TTL “chuẩn” cho mọi trường hợp. Thời gian hợp lệ phải được quyết định dựa trên **yêu cầu kinh doanh, bảo mật, độ trễ thu hồi, khả năng nhận sự kiện và độ tươi nguồn dữ liệu**. TTL 10 giây vẫn quá lâu nếu yêu cầu thu hồi tức thời; TTL 1 giờ có thể chấp nhận được với một dữ liệu công khai không biến đổi nhưng không phù hợp cho tài liệu mật.

## 6. Ví dụ TypeScript: cache có version và giới hạn thời gian

Giả sử một ứng dụng quản lý tài liệu có chính sách **minh họa**:

1. User đã xác thực và tài khoản đang `active`; server tải membership hiện tại tại tenant tài liệu.
2. Tài liệu phải `active`. Role `viewer`, `editor`, `tenant_admin` được đọc tài liệu `internal` trong tenant đó.
3. Đối với tài liệu `restricted`, chỉ owner hoặc `editor`/`tenant_admin` trong tenant được đọc **và phải có MFA đã xác minh trong 5 phút**.
4. Nếu thiếu bất kỳ điều kiện nào, trả `Deny`.
5. Mỗi thay đổi quyền có hiệu lực **phải tăng version thích hợp**. Subject/resource/version được nạp từ phía server trước khi tra cache.

Đây là quy định của sản phẩm giả định; không phải ý nghĩa mặc định của role hay tiêu chuẩn MFA cho mọi ứng dụng.

### Kiểu dữ liệu và hàm policy

```ts
type Role = "viewer" | "editor" | "tenant_admin";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
  authzVersion: number;
  expiresAtMs: number | null;
};

type Subject = {
  id: string; // từ principal đã xác thực và ánh xạ tại server
  active: boolean;
  authzVersion: number; // tăng khi account/grant liên quan thay đổi
  mfaVerifiedAtMs: number | null; // bằng chứng MFA do server xác minh
  memberships: readonly Membership[];
};

type DocumentResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "internal" | "restricted";
  state: "active" | "archived";
  authzVersion: number; // tăng khi ACL, owner, tenant, state... đổi
};

type Decision =
  | { allow: true; reason: "READ_ALLOWED" }
  | {
      allow: false;
      reason: "INACTIVE" | "NO_MEMBERSHIP" | "ROLE_DENIED" | "MFA_REQUIRED";
    };

const MFA_MAX_AGE_MS = 5 * 60 * 1000;

function evaluateRead(
  subject: Subject,
  document: DocumentResource,
  membership: Membership | undefined,
  nowMs: number
): Decision {
  if (!subject.active || document.state !== "active") {
    return { allow: false, reason: "INACTIVE" };
  }
  if (
    !membership ||
    !membership.active ||
    membership.tenantId !== document.tenantId ||
    (membership.expiresAtMs !== null && nowMs >= membership.expiresAtMs)
  ) {
    return { allow: false, reason: "NO_MEMBERSHIP" };
  }

  if (document.classification === "restricted") {
    const hasRestrictedRole =
      subject.id === document.ownerId ||
      membership.role === "editor" ||
      membership.role === "tenant_admin";
    if (!hasRestrictedRole) return { allow: false, reason: "ROLE_DENIED" };

    const mfaAt = subject.mfaVerifiedAtMs;
    if (
      mfaAt === null ||
      !Number.isFinite(mfaAt) ||
      mfaAt > nowMs ||
      nowMs - mfaAt >= MFA_MAX_AGE_MS
    ) {
      return { allow: false, reason: "MFA_REQUIRED" };
    }
  }

  return { allow: true, reason: "READ_ALLOWED" };
}
```

Để minh họa cache, sử dụng interface trừu tượng dưới đây. `get` và `set` được giả định xử lý hạn dùng của bản ghi, còn version luôn được tải từ nguồn có thẩm quyền. Đối với hệ thống cho phép nhiều membership/role trong một tenant, cần quy tắc hợp nhất quyền rõ ràng; ví dụ này giả định **tối đa một membership hiệu lực** cho mỗi subject–tenant.

```ts
type CachedDecision = {
  value: Decision;
  expiresAtMs: number;
};

interface DecisionCache {
  get(key: string): Promise<CachedDecision | undefined>;
  set(key: string, item: CachedDecision, ttlMs: number): Promise<void>;
}

type ReadInput = {
  subject: Subject;
  document: DocumentResource;
  policyVersion: string;
  nowMs: number; // đồng hồ server
};

async function readWithDecisionCache(
  cache: DecisionCache,
  { subject, document, policyVersion, nowMs }: ReadInput
): Promise<Decision> {
  const membership = subject.memberships.find(
    (m) => m.tenantId === document.tenantId && m.active
  );

  // Mảng với thứ tự field cố định tránh nhập nhằng khi ghép chuỗi thủ công.
  // Chỉ đúng cho policy này: không có thêm thuộc tính ngữ cảnh chưa biểu diễn.
  const cacheKey = JSON.stringify([
    "authz:v1",
    "document:read",
    subject.id,
    subject.active,
    subject.authzVersion,
    subject.mfaVerifiedAtMs,
    document.tenantId,
    document.id,
    document.ownerId,
    document.classification,
    document.state,
    document.authzVersion,
    membership?.role ?? null,
    membership?.active ?? null,
    membership?.authzVersion ?? null,
    membership?.expiresAtMs ?? null,
    policyVersion,
  ]);

  const hit = await cache.get(cacheKey);
  if (hit && hit.expiresAtMs > nowMs) return hit.value;

  const decision = evaluateRead(subject, document, membership, nowMs);
  const baseTtlMs = decision.allow ? 15_000 : 3_000; // chỉ là ví dụ

  // Không giữ Permit vượt quá thời hạn membership hoặc thời hạn MFA.
  const membershipRemaining =
    membership?.expiresAtMs === null || membership === undefined
      ? Number.POSITIVE_INFINITY
      : membership.expiresAtMs - nowMs;
  const mfaRemaining =
    decision.allow && document.classification === "restricted"
      ? (subject.mfaVerifiedAtMs ?? 0) + MFA_MAX_AGE_MS - nowMs
      : Number.POSITIVE_INFINITY;

  const ttlMs = Math.max(
    0,
    Math.min(baseTtlMs, membershipRemaining, mfaRemaining)
  );
  if (ttlMs > 0) {
    await cache.set(
      cacheKey,
      { value: decision, expiresAtMs: nowMs + ttlMs },
      ttlMs
    );
  }
  return decision;
}
```

**Vì sao ví dụ đưa các trường này vào khóa?** `subject.id` chống dùng quyết định của user khác; `action` cố định theo hàm; `document.id` và `tenantId` chống dùng kết quả ở đối tượng khác; role, membership/version, owner, phân loại và trạng thái ảnh hưởng chính sách; `policyVersion` đảm bảo thay chính sách đổi key; `mfaVerifiedAtMs` tách ngữ cảnh trước/sau xác thực lại. TTL `Permit` còn bị chặn bởi hạn membership và thời điểm MFA hết hiệu lực.

### Điều kiện để ví dụ thực sự an toàn

- **Phải xác thực request mới mỗi lần.** `subject`, `document` và các version được đọc từ nguồn đáng tin với độ tươi phù hợp **trước khi** đọc cache. Đọc lại mọi thuộc tính sẽ giảm lợi ích cache; trong thực tế có thể dùng nguồn metadata nhẹ hoặc version store, nhưng không được hy sinh độ đúng.
- **Version phải đổi khi quyền đổi** và cần được đọc nhất quán. Nếu một ACL thay đổi mà `document.authzVersion` không tăng hoặc cache không được vô hiệu hóa, mã khóa vẫn có thể trả `Permit` lỗi thời. Dữ liệu account/membership và resource phải có quy tắc cập nhật version rõ ràng.
- **Định nghĩa toàn bộ phụ thuộc của policy.** Nếu thêm thuộc tính `ipRiskLevel`, `projectId`, `delegationScope` hoặc thời gian theo lịch vào quyết định, phải cập nhật cache key/TTL/invalidation hoặc **bỏ cache**. Đoạn code chỉ đúng cho chính sách minh họa đã công bố.
- **Bảo vệ bản ghi cache.** Namespace cache cần được kiểm soát để client không thể ghi giá trị `Permit` giả; nhiều ứng dụng/tenant chia sẻ cache phải cách ly quyền ghi/đọc và định dạng dữ liệu.
- **Không dùng cache làm cơ sở cho giao dịch nhạy cảm** nếu yêu cầu thu hồi tức thời hoặc trạng thái có thể đổi giữa lúc kiểm tra và thực thi. Có thể cần kiểm tra trong transaction hoặc điều kiện cập nhật tại DB.
- **Xử lý lỗi cache an toàn.** Nếu cache lỗi, có thể đánh giá lại từ nguồn quyền đáng tin hoặc trả lỗi/từ chối. Không sử dụng bản ghi `Permit` hết hạn làm “dự phòng” cho tài nguyên được bảo vệ.

Code tập trung minh họa mô hình đúng; chưa bao gồm repository, cache adapter, retry, instrumentation hoặc xử lý exception. Không mặc nhiên đưa snippet vào production nếu chưa đáp ứng các điều kiện trên.

## 7. Cache có tác động thế nào tới RBAC, ABAC, ReBAC và multi-tenant?

| Mô hình | Dữ liệu khiến quyết định đổi | Cơ chế cần theo dõi |
| --- | --- | --- |
| **RBAC** | Role mới/bị thu hồi; scope role theo tenant/project | Version assignment và policy; không cache role như thuộc tính toàn cục |
| **ABAC** | Thay department, classification, trạng thái tài khoản, mức bảo đảm xác thực, thời điểm | Các thuộc tính policy thực sự dùng; TTL theo mốc hết hiệu lực |
| **Quyền theo đối tượng** | Owner, ACL, grant, trạng thái tài nguyên thay đổi | Resource/ACL version và invalidation khi thay quan hệ |
| **ReBAC** | Cạnh `viewer`/`editor`, membership nhóm, quan hệ cha–con bị thêm/xóa | Thay đổi đồ thị/namespace/version; thu hồi quyền qua mọi đường hợp lệ |
| **Multi-tenant** | Subject đổi tenant, resource chuyển tenant, chia sẻ xuyên tenant | Tenant sở hữu thật và chính sách share được duyệt phải nằm trong quyết định và phạm vi cache |

Ví dụ trong ReBAC: Bob được đọc tài liệu vì có `viewer` trên folder cha. Owner di chuyển tài liệu sang folder hạn chế. Ngay cả khi ACL trực tiếp của tài liệu không đổi, **đường suy diễn quyền đã thay đổi**, nên cache `Permit` từ folder cũ phải bị vô hiệu hóa hoặc khóa cũ không còn khớp. Version chỉ dựa trên ACL trực tiếp của tài liệu sẽ bỏ sót yếu tố này.

Đối với chia sẻ cross-tenant có chủ đích, policy có thể xét cả tenant nguồn và tenant nhận. Cần dùng đúng hai phạm vi đó nếu chúng ảnh hưởng quyết định; không suy từ `tenantId` do client gửi hoặc tái sử dụng kết quả của một yêu cầu share trước đó.

## 8. Quyết định cache trên endpoint đọc và ghi

**API đọc** thường có nhiều lần kiểm tra quyền giống nhau, nên decision cache có thể hữu ích. Nhưng API cần kiểm tra quyền **trước khi trả dữ liệu**, kể cả khi nội dung đã nằm trong response/data cache hoặc CDN. Đối với dữ liệu riêng tư, CDN phải có cấu hình cache phù hợp với danh tính/quyền; nếu không thể bảo đảm, tránh cache response chung.

**API ghi**, chẳng hạn `document:update`, `invoice:approve`, `share:create`, `share:revoke`, cần kiểm soát cả **trạng thái tại lúc ghi**. Một `Permit` được cache trước đó không chứng minh hóa đơn vẫn đang chờ phê duyệt hoặc người duyệt còn đủ hạn mức khi transaction được commit.

Ví dụ luồng an toàn cho `share:create`:

```text
1. Xác thực actor và tải tài nguyên, người nhận, membership hiệu lực
2. Đánh giá chính sách share (thường không dùng Permit cache dài hạn)
3. Trong giao dịch hoặc cơ chế cập nhật có guard:
   - xác nhận actor vẫn được cấp quyền theo các ràng buộc bắt buộc
   - xác nhận resource và recipient vẫn hợp lệ
   - ghi grant, version mới và audit
4. Invalidate những quyết định có thể bị ảnh hưởng bởi grant mới
```

Nếu kiểm tra quyền tách xa bước ghi, sự thay đổi đồng thời có thể tạo lỗi **TOCTOU (time of check to time of use)**. Decision cache không giải quyết được TOCTOU; đôi khi còn tăng khả năng dùng quyết định cũ. Với nghiệp vụ nhạy cảm, cần cơ chế khóa/transaction hoặc kiểm tra điều kiện nhất quán ngay tại điểm thực thi.

## 9. Sự cố và chế độ xử lý lỗi an toàn

| Sự cố | Hành vi có rủi ro | Hành vi nên thiết kế |
| --- | --- | --- |
| Cache không truy cập được | Tự cho phép để tránh giảm hiệu năng | Gọi PDP/nguồn quyền tin cậy; nếu không được thì từ chối hoặc trả lỗi an toàn |
| PDP lỗi/`Indeterminate` | Dùng một `Permit` cũ bất chấp TTL hoặc version | Không cấp quyền khi chưa thể chứng minh quyết định hợp lệ |
| Không đọc được policy version | Mặc định version cũ | Bỏ cache/đánh giá lại bằng policy đáng tin hoặc từ chối |
| Invalidation event bị mất | Các instance giữ `Permit` sau thu hồi | Có version revalidation/TTL giới hạn và kế hoạch khôi phục sự kiện |
| Cache bị xóa hàng loạt | Thời gian phản hồi tăng đột ngột | Giới hạn tải lên PDP, dự phòng hiệu năng, nhưng không bỏ authorization |
| Race giữa nhiều yêu cầu miss cache | Gọi PDP lặp lại và tải cao | Dùng single-flight hoặc batching phù hợp; không đổi ngữ nghĩa quyền |
| Clock lệch giữa các instance | Entry còn được dùng sau khi hết hiệu lực | TTL tương đối do cache quản lý, đồng hồ đáng tin; giới hạn bảo thủ |

**Fail closed** nghĩa là không cho phép thao tác được bảo vệ khi không thể khẳng định quyền hợp lệ. Không nhất thiết mọi lỗi đều phải trả cùng mã HTTP: `401` là vấn đề xác thực, `403` là không đủ quyền; lỗi phụ thuộc hạ tầng có thể trả `503`. Điểm bất biến là **không tự biến lỗi thành Permit**.

## 10. Kiểm toán, quan sát và quản lý quyết định đã cache

Decision cache cải thiện hiệu năng nhưng có thể làm giảm khả năng nhìn thấy một số lần gọi PDP. Nếu yêu cầu kiểm toán quy định **mỗi lần truy cập** phải có log, PEP vẫn phải ghi nhận lần truy cập ngay cả khi quyết định đến từ cache.

Các chỉ số hữu ích:

- `cache_hit`, `cache_miss`, `cache_expired` theo action, nhóm tài nguyên và nhóm quyết định (không cần gắn user ID trực tiếp vào metrics).
- Tỷ lệ `Permit`/`Deny`, độ trễ PDP/PIP, thời gian đọc cache.
- Độ trễ **từ khi quyền bị thu hồi tới khi cache không còn Permit**, bao gồm các instance khác nhau.
- Số invalidation, lỗi phân phối sự kiện, version mismatch và số bản ghi bị bỏ vì không đủ độ tươi.
- Tần suất dùng cache cho action nhạy cảm, các lần bypass và sự cố không đọc được policy/attribute version.

Bản ghi audit có thể chứa `subjectId`, `action`, `resourceId`, `tenantId`, quyết định, lý do, policy version, thời điểm và cờ `fromCache`. **Không ghi token, secret, nội dung tài liệu hoặc toàn bộ cache key chứa dữ liệu nhạy cảm**. Đối với hệ thống lớn, có thể dùng hash ổn định của key cho chẩn đoán, với chính sách bảo vệ dữ liệu phù hợp.

Trong quản lý chính sách, PAP phải công bố phiên bản policy có thể đối chiếu và có quy trình invalidation/đánh giá tác động khi deploy hoặc rollback. Việc thu hồi quyền nhạy cảm cần có **mục tiêu độ trễ thu hồi đo được**, không chỉ dựa vào một TTL được chọn tùy ý.

## 11. Ma trận kiểm thử decision cache

Không chỉ kiểm tra “cache hit nhanh hơn”. Các test quan trọng nhất phải chứng minh cache **không làm thay đổi đúng/sai của quyết định**.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Alice đọc tài liệu A hai lần, mọi đầu vào như cũ | Lần sau có thể hit; kết quả giống PDP |
| Bob đọc cùng tài liệu A | Không dùng `Permit` của Alice; đánh giá theo Bob |
| Alice yêu cầu `document:update` sau khi được `document:read` | Không dùng `Permit read` để cấp quyền update |
| Alice có role ở tenant A, tài liệu B thuộc tenant khác | Không dùng kết quả A; phải đánh giá B theo tenant thật |
| Thu hồi role/membership của Alice | Sau mốc cam kết thu hồi, cache không trả `Permit` cũ |
| ACL/owner tài liệu thay đổi | Key hoặc invalidation phản ánh thay đổi; không trả quyền cũ |
| Tài liệu di chuyển sang folder/project mới | Quyền kế thừa được đánh giá lại, kể cả nếu ACL trực tiếp giữ nguyên |
| Chính sách mới cấm xuất báo cáo | `Permit` tính dưới policy version cũ không còn hiệu lực |
| MFA vừa hết hạn 5 phút | Không hit `Permit` yêu cầu MFA sau thời điểm hết hiệu lực |
| Context rủi ro/IP đổi và policy phụ thuộc context đó | Khóa hoặc bypass phản ánh context mới |
| Recipient được cấp quyền sau `Deny` cache | `Deny` không tồn tại quá độ trễ cấp quyền chấp nhận được |
| Cache backend/PDP/version store lỗi | Không trả `Permit` cũ không được xác minh; xử lý lỗi an toàn |
| Hai luồng cùng thay quyền và truy cập | Không có cửa sổ cấp quyền vượt cam kết nhất quán |
| Chạy nhiều instance, một instance nhận invalidation chậm | Quyền thu hồi tuân thủ mục tiêu độ trễ hoặc instance từ chối an toàn |
| Mã client gửi `isAdmin=true` hoặc `tenantId` giả | Không ảnh hưởng cache key đáng tin và kết quả quyền |

### Một thử nghiệm hồi quy đặc biệt quan trọng

Tạo một tình huống:

1. Bob có `viewer` tại tenant A; gọi API đọc `doc_17` và nhận `Permit` (cache đã được làm nóng).
2. Quản trị viên thu hồi quyền Bob hoặc chuyển `doc_17` sang tenant B.
3. Trước và sau mốc thu hồi đã cam kết, Bob lặp lại **cùng API, cùng token, cùng resource ID**.
4. Xác minh không còn `Permit` sau mốc được bảo đảm, cả trên nhiều instance và khi sự kiện invalidation bị trễ.

Bài kiểm tra này mô phỏng sát rủi ro thực tế: một API vẫn “kiểm tra quyền” theo code nhưng trả lại **kết quả cũ** khi dữ liệu phân quyền đã thay đổi.

### Câu hỏi tự đánh giá

**Câu 1.** Cache key chỉ dùng `userId + resourceId`. Sau khi role của user bị thu hồi, API vẫn cho đọc vì `Permit` còn trong cache. Sửa gì?

**Trả lời:** Phải đưa những yếu tố ảnh hưởng đến quyền vào mô hình khóa/validation, như action, tenant, policy version, membership/ACL version hoặc cơ chế invalidation đáng tin; bảo đảm độ trễ thu hồi phù hợp.

**Câu 2.** API phê duyệt hóa đơn được trả `Permit` từ cache 30 phút trước. Hóa đơn hiện đã `approved` và người duyệt đã bị hạ hạn mức. Có thể dùng `Permit` đó để cập nhật lần nữa không?

**Trả lời:** Không. Trạng thái và hạn mức là dữ liệu quyết định đã thay đổi. Cần đánh giá lại và kiểm tra nhất quán ngay tại giao dịch ghi.

**Câu 3.** Đã cache `Deny` vì Alice chưa có membership. Ngay sau đó Alice được mời vào dự án. Vì sao API có thể tiếp tục từ chối?

**Trả lời:** `Deny` cache trở nên lỗi thời. Cần version/invalidation hoặc TTL ngắn để quyền mới có hiệu lực trong giới hạn mong muốn.

**Câu 4.** Vì sao đưa `policyVersion` vào cache key vẫn chưa đủ chống quyết định cũ?

**Trả lời:** Vì role, ACL, owner, tenant và context có thể đổi **khi policy không đổi**. Key/version hoặc invalidation phải bao phủ cả dữ liệu đầu vào của policy.

## 12. Nguyên tắc ghi nhớ

**Decision cache là tối ưu hóa việc đánh giá phân quyền, không phải nguồn tạo quyền độc lập.** Một cache hit chỉ hợp lệ khi gắn với **đúng subject, action, resource, context và policy** trên một trạng thái dữ liệu còn hiệu lực.

Để triển khai an toàn, hãy xác định mọi phụ thuộc của quyết định; thiết kế cache key có phạm vi tenant và version; giới hạn TTL theo mốc hết hiệu lực; lập kế hoạch invalidation khi role, ACL, quan hệ hoặc policy đổi; xử lý lỗi bằng cách đánh giá lại hoặc từ chối an toàn; và kiểm thử thu hồi quyền sau khi cache đã được làm nóng. Với những thao tác thay đổi quyền, phê duyệt hoặc dữ liệu nhạy cảm, ưu tiên quyết định mới cùng kiểm tra nhất quán ngay tại server và giao dịch ghi.
