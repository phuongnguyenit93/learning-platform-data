# Fallback không mở rộng quyền: duy trì an toàn khi phân quyền gặp sự cố

Khi dịch vụ đánh giá quyền (PDP) bị gián đoạn, ứng dụng có thể muốn dùng bản chính sách cũ, kết quả cấp quyền đã cache hoặc một tuyến xử lý dự phòng (*fallback*) để giảm thời gian ngừng dịch vụ. Nhưng nếu chính sách mới vừa thu hồi quyền truy cập dữ liệu khách hàng mà fallback vẫn chấp nhận `ALLOW` cũ, một giải pháp tăng tính sẵn sàng lại trở thành **đường vượt qua authorization**.

**Fallback không mở rộng quyền** là nguyên tắc: phương án dự phòng **không được cho phép một hành động chỉ vì cơ chế kiểm tra chính gặp lỗi** và không được làm suy yếu các ranh giới bảo mật vốn bắt buộc. Nếu không có đủ căn cứ tin cậy rằng một yêu cầu vẫn được phép, hệ thống cần **chặn thao tác được bảo vệ** thay vì tự động cho qua.

Bài học này thuộc chương **Fail-safe** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta xét cách bảo toàn quyết định trên mô hình **subject – action – resource – context**, kết hợp RBAC, ABAC, quyền cấp đối tượng và tenant; đồng thời triển khai điểm thực thi ở server, quản trị chính sách, audit và kiểm thử sự cố.

> **Phân biệt phạm vi:** Fallback là kế hoạch xử lý khi thành phần chính không khả dụng, không phải một loại permission mới. “Read-only fallback”, “last-known-good policy” hay “cached permit” **không mặc nhiên an toàn**: dữ liệu đọc có thể bí mật và quyền đọc có thể đã bị thu hồi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thế nào là fallback **không tăng tập yêu cầu được cho phép**, và vì sao mọi sự cố kiểm tra quyền không thể mặc định thành `ALLOW`.
2. Phân loại những giải pháp dự phòng: từ chối an toàn, chức năng công khai độc lập, local evaluator, policy snapshot, permit cache và chế độ vận hành hạn chế.
3. Chỉ ra rủi ro từ role/ACL/tenant bị thu hồi, policy cũ, thuộc tính ABAC lỗi thời, nghĩa vụ bắt buộc và thao tác không đồng bộ.
4. Thiết kế nhánh fallback tại **PEP** dùng nguồn dữ liệu tin cậy, kiểm chứng phiên bản và thời hạn, không vượt phạm vi đối tượng hoặc tenant.
5. Kiểm thử tình huống policy cập nhật giữa lúc lỗi, thử truy cập xuyên tenant, hết hạn cache, dữ liệu thiếu và tác động của fallback lên hệ thống thực.

## 2. Nguyên tắc an toàn: không tăng tập quyết định PERMIT

Giả sử `Allow_current` là tập những yêu cầu được **chính sách có thẩm quyền đang có hiệu lực** cho phép, xét đủ chủ thể, hành động, tài nguyên, ngữ cảnh và dữ liệu quyền hiện hành. `Allow_fallback` là tập yêu cầu mà đường dự phòng thực sự cho thực thi.

Mục tiêu bảo mật là:

```text
Allow_fallback ⊆ Allow_current

Tương đương, với mỗi request r:
fallbackPermit(r)  =>  currentPolicyPermit(r)
```

Điều này thể hiện yêu cầu **không mở rộng quyền**. Fallback có thể từ chối một số yêu cầu bình thường đáng lẽ được phép — gây giảm tính sẵn sàng — nhưng không được tạo ra quyền mới. **Điểm khó:** khi PDP hoặc nguồn quyền đang hỏng, ta có thể **không biết chính xác** `Allow_current`. Khi không thể chứng minh quan hệ bao hàm bằng dữ liệu còn tin cậy, giải pháp an toàn là **không cấp permit**, chứ không tự khẳng định fallback là tập con.

### 2.1. Những ví dụ đúng và sai

| Phương án khi PDP lỗi | Có bảo toàn quyền không? | Giải thích |
| --- | --- | --- |
| Từ chối mọi thao tác bảo vệ, trả lỗi tạm thời | **Có** về mặt không mở quyền | Tập permit của fallback rỗng |
| Tiếp tục phục vụ tài liệu hướng dẫn **đã công khai theo cấu hình độc lập** | **Có thể** | Chỉ khi đường public được xác định tin cậy và không phụ thuộc quyền private đang lỗi |
| Tự động cấp `viewer` cho mọi user đã đăng nhập | **Không** | Một tài khoản hợp lệ vẫn có thể không được đọc tài liệu cụ thể |
| Dùng role `admin` mặc định khi không truy vấn được membership | **Không** | Thiếu dữ liệu bị biến thành đặc quyền cao |
| Dùng `PERMIT` trong cache dù user vừa bị thu hồi quyền | **Không** | Cache không còn phản ánh quyền hiện hành |
| Dùng bản policy cũ mà không biết chính sách mới có rule cấm gì | **Không thể khẳng định an toàn** | Policy mới có thể thu hẹp quyền |
| Dùng local PDP đã được kiểm chứng, đúng phiên bản, đủ dữ liệu tươi và cùng ranh giới policy | **Có thể**, nếu mọi giả định được bảo đảm | Chỉ thay nơi tính toán, không thay điều kiện cấp quyền |

**Điều kiện cần nhưng không đủ:** Một fallback chỉ hỗ trợ `read` và không hỗ trợ `write` có vẻ ít quyền hơn, nhưng vẫn **có thể vượt quyền đọc** với dữ liệu riêng tư. Không thể kết luận an toàn chỉ dựa trên HTTP method hoặc tên action.

### 2.2. Khác với retry và failover thông thường

Với nhiều dịch vụ nghiệp vụ, chuyển sang replica khi node chính lỗi chỉ cần bảo đảm dữ liệu nhất quán. Với authorization, **quyền là điều kiện cho phép hành động**: cache hoặc replica dùng chính sách/quyền cũ có thể tạo ra một `PERMIT` sai.

Do đó, khi chuyển PDP sang replica, sidecar hoặc bản policy dự phòng, cần kiểm chứng **độ tin cậy, thời hạn, phiên bản policy, trạng thái thu hồi và thuộc tính** — không chỉ kiểm tra rằng máy dự phòng trả HTTP 200.

## 3. Các dạng fallback và phạm vi áp dụng

### 3.1. Fallback an toàn nhất: không thực thi thao tác bảo vệ

PEP (Policy Enforcement Point) chỉ thực thi sau khi có quyết định `PERMIT` hợp lệ. Nếu PDP (Policy Decision Point) không phản hồi, trả kết quả không xác định hoặc không đáp ứng nghĩa vụ bắt buộc, PEP không cấp quyền.

```text
Yêu cầu đã xác thực ──> PDP timeout / lỗi / không có quyết định
                                   |
                                   v
                            PEP không thực thi
                                   |
                                   v
                    Phản hồi lỗi hoặc từ chối phù hợp
```

Trong nội bộ, nên phân biệt **`DENY` theo policy** với **`INDETERMINATE`/lỗi kỹ thuật** để xử lý sự cố; từ góc độ thực thi, cả hai đều **không phải permit**. API có thể trả `403`, `404` hoặc `503` tùy nguyên nhân và chính sách tiết lộ thông tin. Đừng biến việc hệ thống trả `503` thành lý do bỏ qua authorization ở lần gọi tiếp theo.

### 3.2. Chức năng công khai hoạt động độc lập

Các endpoint public **được thiết kế sẵn**, chẳng hạn tài liệu hướng dẫn công khai hoặc health check tối giản, có thể tiếp tục phục vụ theo hợp đồng độc lập. Nhưng cần tách rõ đường public khỏi đường private: không để một exception khi gọi PDP biến bất kỳ endpoint nào thành public.

Nếu một `GET /documents/:id` đôi khi đọc tài liệu công khai và đôi khi đọc tài liệu riêng tư, server vẫn cần nguồn đáng tin cậy để xác minh `visibility = public`. **Không thể coi một tài liệu là công khai chỉ vì không lấy được trường `visibility`.**

### 3.3. Local PDP hoặc policy snapshot đã kiểm chứng

Một ứng dụng có thể phân phối policy đã ký/được xác minh tới PDP nội bộ/sidecar để tiếp tục đánh giá khi **remote PDP** lỗi. Phương án này phù hợp khi:

1. **Policy dùng để đánh giá được xác minh** về tính toàn vẹn, nguồn phát hành và phiên bản được phép sử dụng.
2. **Tài khoản, membership, ACL, tenant và trạng thái tài nguyên** cần cho quyết định vẫn đến từ nguồn có thẩm quyền và đủ mới.
3. Có cơ chế xử lý **thay đổi policy và thu hồi quyền**, không sử dụng vô hạn bản từng hợp lệ.
4. Local evaluator dùng **cùng ngữ nghĩa** kết hợp rule, `deny`, obligation và validation như đường chính; không tự đơn giản hóa ràng buộc.
5. Nếu một điều kiện bắt buộc không xác minh được, đường local PDP **không cấp `PERMIT`**.

Như vậy fallback chỉ thay **nơi chạy bộ đánh giá**, không phải tạo ngoại lệ cho quyền. Nếu nguồn xác nhận phiên bản hiện hành không khả dụng và policy có thể đã được thu hẹp, không thể bảo đảm tuyệt đối rằng bản snapshot cũ vẫn cho ra kết quả trong `Allow_current`.

### 3.4. Dùng bản policy last-known-good: cẩn trọng với thu hồi

**Last-known-good (LKG)** là bản policy trước đó đã được kiểm tra và phát hành thành công. LKG hữu ích khi bản phát hành mới bị lỗi cú pháp nhưng **không đồng nghĩa với current-authorized**.

Giả sử:

```text
09:00 — Policy v7 cho role analyst xem dữ liệu báo cáo.
09:10 — Policy v8 thu hồi quyền đọc dữ liệu khách hàng nhạy cảm.
09:11 — Remote PDP lỗi; API dùng lại v7.
09:12 — Analyst đọc dữ liệu mà v8 đã cấm.
```

Fallback v7 đã **mở rộng quyền so với policy hiện hành v8**, dù v7 từng hợp lệ. Vì thế phải có hợp đồng rõ ràng về việc dùng LKG, bao gồm kiểm chứng **policy epoch/version hiện hành**, kênh thu hồi, cửa sổ lệch cho phép (nếu có và được chấp nhận theo mô hình rủi ro), thời hạn và hành động không được fallback. Với thao tác cần thu hồi tức thời, **không dùng permit từ LKG nếu không xác minh được rằng nó còn hợp lệ**.

### 3.5. Permit cache và signed URL không phải nguồn quyền vĩnh viễn

Cache `PERMIT` chỉ là kết quả đã được tính **cho một đầu vào tại thời điểm nhất định**. Nó có thể lỗi thời khi subject đổi tenant, role bị thu hồi, tài liệu chuyển owner, trạng thái khóa đổi, phiên MFA hết hạn hoặc policy thay đổi.

Tương tự, signed URL cho file private là một **khả năng truy cập mang theo trong URL** (bearer capability); bất kỳ ai cầm được URL có thể dùng nó trong thời gian hiệu lực theo cơ chế storage. Khi không thể thu hồi URL đã cấp, chính sách phải tính đến thời hạn tồn tại của quyền đó. Không nên phát link vô thời hạn như một phương án né lỗi PDP.

## 4. Bảo toàn ranh giới subject, action, resource, context

Fallback an toàn phải giữ các điều kiện của **toàn bộ yêu cầu**, không chỉ một cờ `authenticated=true`.

| Thành phần | Tình trạng dễ bị lỗi | Bất biến của fallback |
| --- | --- | --- |
| **Subject** | Auth service có phiên hợp lệ nhưng user bị khóa | Không cho phép nếu không xác minh được trạng thái cần thiết |
| **Action** | Endpoint nhạy cảm không có rule trong bản policy cũ | Không tự cấp action mới, nhất là `export`, `share`, `delete`, `role:grant` |
| **Resource** | Không tải được owner hoặc classification | Không giả định owner là người gọi hay classification là public |
| **Tenant** | Role ở `T1` bị dùng để truy cập `T2` | Membership phải khớp tenant của tài nguyên |
| **Environment** | Không đọc được thời điểm MFA hoặc đánh giá rủi ro | Không tự coi MFA mới hoặc thiết bị tin cậy |
| **Policy** | Bản snapshot không đúng version, sai schema | Không chấp nhận một permit không thể xác minh điều kiện hiệu lực |
| **Obligation** | Audit bắt buộc hoặc watermark bị lỗi | Không thực thi thao tác nếu policy yêu cầu nghĩa vụ này |

Ví dụ, một user role `editor` trong `T1` có thể chỉ được sửa tài liệu của mình chưa khóa. Dù local PDP xác định được role `editor`, nếu database không trả được `ownerId`, kết luận `ALLOW` vẫn là **sai**. Trong fallback, `UNKNOWN` đối với thuộc tính bắt buộc không được biến thành `true`.

## 5. Mô hình quyết định và các nhánh sự cố

```mermaid
flowchart TD
    A[Request tại PEP] --> B[Xác thực và thu thập dữ liệu đáng tin cậy]
    B --> C{Có đủ dữ liệu bắt buộc?}
    C -->|Không| X[Không thực thi và báo lỗi]
    C -->|Có| D[Đánh giá bằng PDP chính]
    D --> E{Kết quả PDP chính}
    E -->|DENY| X
    E -->|PERMIT| G{Obligation và điều kiện còn hiệu lực?}
    E -->|Timeout hoặc lỗi| H{Có local PDP dự phòng được phép?}
    H -->|Không| X
    H -->|Có| I[Kiểm tra nguồn, policy version và hiệu lực]
    I --> J{Có thể chứng minh đủ ràng buộc?}
    J -->|Không| X
    J -->|Có| K[Local PDP đánh giá toàn bộ policy]
    K --> L{PERMIT hợp lệ?}
    L -->|Không| X
    L -->|Có| G
    G -->|Không| X
    G -->|Có| M[PEP thực thi trong phạm vi được cấp]
```

**Không gọi fallback để vượt một kết quả `DENY` hợp lệ từ PDP chính.** Fallback được xét cho trường hợp đường đánh giá chính **không khả dụng**, chứ không phải một “đường thử thứ hai” cho tới khi có engine nào đó chấp nhận yêu cầu.

### 5.1. Một policy có thể cho phép chế độ suy giảm chức năng

Có những sản phẩm xác định trước một **chế độ dịch vụ hạn chế** như chỉ xem trạng thái công việc không nhạy cảm khi backend quản lý quyền không khả dụng. Điều này chỉ phù hợp nếu phạm vi dữ liệu được cấp trong chế độ suy giảm được **chứng minh an toàn độc lập**; không thể đơn giản dùng `GET` làm dấu hiệu ít rủi ro.

Ví dụ được phép: trang trạng thái dịch vụ công khai, không chứa dữ liệu tenant và không phụ thuộc vào dữ liệu bảo vệ. Ví dụ không được tự cho phép: trang tổng hợp thông tin tài khoản hoặc danh sách khách hàng với lý do “chỉ đọc thôi”.

## 6. Ví dụ TypeScript: PEP có fallback nhưng không tự mở quyền

Ví dụ minh họa một API đọc tài liệu trong hệ thống đa tenant. Khi remote PDP lỗi, ứng dụng chỉ thử local PDP nếu có **policy đã được nguồn đáng tin cậy kiểm chứng**, **phiên bản khớp bản hiện hành được xác nhận**, và các thuộc tính subject/resource còn hiệu lực. Những kiểm tra này phải diễn ra ở các thành phần **do server kiểm soát**, không nhận flag như `fallbackAllowed=true` từ client.

```ts
type Action = "document:read" | "document:update" | "document:export";
type Role = "viewer" | "editor";

type VerifiedSubject = Readonly<{
  userId: string;
  active: boolean;
  tenantId: string;
  role: Role;
  membershipValidUntilMs: number;
}>;

type VerifiedDocument = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  classification: "standard" | "restricted";
  locked: boolean;
}>;

// Các kiểu Verified* chỉ được tạo bằng adapter kiểm chứng nội bộ.
// TypeScript không tự xác minh chữ ký hoặc độ tươi của dữ liệu runtime.
type VerifiedLocalPolicy = Readonly<{
  version: string;
  validUntilMs: number;
  approvedForFallback: true;
  integrityChecked: true;
}>;

type TrustedPolicyFence = Readonly<{
  currentVersion: string;
  checkedAtMs: number;
  validUntilMs: number;
}>;

type Query = Readonly<{
  subject: VerifiedSubject;
  action: Action;
  document: VerifiedDocument;
  nowMs: number; // Đồng hồ server đáng tin cậy
}>;

type Decision =
  | { effect: "PERMIT"; source: "primary" | "local" }
  | { effect: "DENY" | "INDETERMINATE"; reason: string };

function localReadPolicy(query: Query): boolean {
  const { subject, document, action, nowMs } = query;
  // Fallback mẫu CHỈ đánh giá document:read.
  if (action !== "document:read") return false;
  if (!subject.active || !Number.isFinite(nowMs)) return false;
  if (!Number.isFinite(subject.membershipValidUntilMs) ||
      nowMs >= subject.membershipValidUntilMs) return false;
  if (subject.tenantId !== document.tenantId) return false;
  if (subject.role !== "viewer" && subject.role !== "editor") return false;
  if (document.classification !== "standard") return false;

  return document.visibility === "tenant" ||
    document.ownerId === subject.userId;
}

function evaluateLocalFallback(
  query: Query,
  policy: VerifiedLocalPolicy | null,
  fence: TrustedPolicyFence | null,
): Decision {
  const unavailable = (reason: string): Decision =>
    ({ effect: "INDETERMINATE", reason });

  if (!policy || !fence) return unavailable("TRUSTED_FALLBACK_DATA_MISSING");
  if (!Number.isFinite(query.nowMs)) return unavailable("INVALID_SERVER_CLOCK");
  if (!Number.isFinite(policy.validUntilMs) ||
      !Number.isFinite(fence.validUntilMs) ||
      !Number.isFinite(fence.checkedAtMs) ||
      !policy.version || !fence.currentVersion) {
    return unavailable("INVALID_FALLBACK_METADATA");
  }
  if (!policy.integrityChecked || !policy.approvedForFallback) {
    return unavailable("POLICY_NOT_VERIFIED");
  }
  if (query.nowMs >= policy.validUntilMs || query.nowMs >= fence.validUntilMs) {
    return unavailable("FALLBACK_DATA_EXPIRED");
  }
  if (fence.checkedAtMs > query.nowMs ||
      policy.version !== fence.currentVersion) {
    return unavailable("POLICY_VERSION_NOT_CURRENT");
  }

  // Một chính sách đầy đủ vẫn phải kiểm tra mọi điều kiện hiện hành.
  // Ví dụ này chỉ dùng local permit cho document:read với ràng buộc hẹp.
  if (!localReadPolicy(query)) {
    return { effect: "DENY", reason: "LOCAL_POLICY_REJECTED" };
  }
  return { effect: "PERMIT", source: "local" };
}

interface PolicyClients {
  primary: {
    evaluate(query: Query): Promise<"PERMIT" | "DENY" | "INDETERMINATE">;
  };
  fallback: {
    loadVerifiedPolicy(): Promise<VerifiedLocalPolicy | null>;
    loadTrustedPolicyFence(): Promise<TrustedPolicyFence | null>;
  };
}

async function decideWithSafeFallback(
  query: Query,
  clients: PolicyClients,
): Promise<Decision> {
  try {
    const primary = await clients.primary.evaluate(query);
    if (primary === "PERMIT") return { effect: "PERMIT", source: "primary" };
    if (primary === "DENY") return { effect: "DENY", reason: "PRIMARY_DENIED" };
    // INDETERMINATE không được tự chuyển thành PERMIT.
    return { effect: "INDETERMINATE", reason: "PRIMARY_INDETERMINATE" };
  } catch {
    // Chỉ thử đường local khi remote không khả dụng, không override DENY.
    try {
      const [policy, fence] = await Promise.all([
        clients.fallback.loadVerifiedPolicy(),
        clients.fallback.loadTrustedPolicyFence(),
      ]);
      return evaluateLocalFallback(query, policy, fence);
    } catch {
      return { effect: "INDETERMINATE", reason: "FALLBACK_UNAVAILABLE" };
    }
  }
}
```

**Giải thích các bảo đảm và giới hạn:**

1. `loadVerifiedPolicy()` phải kiểm tra nguồn/phát hành, chữ ký hoặc cơ chế toàn vẹn tương đương và chỉ trả policy được phép fallback. Một trường boolean `integrityChecked` tự khai **không phải chứng cứ bảo mật**; client không được tạo đối tượng này.
2. `loadTrustedPolicyFence()` phải cho biết **phiên bản policy có thẩm quyền** theo cơ chế riêng vẫn còn đáng tin cậy trong thời hạn cho phép. Nếu mất cả nguồn xác nhận phiên bản, fallback **không thể giả định policy cũ vẫn đúng**.
3. `VerifiedSubject`, `VerifiedDocument` phải chứa thuộc tính từ nguồn server đáng tin cậy. Ví dụ ràng buộc `membershipValidUntilMs` không thay thế cơ chế thu hồi membership; muốn bảo đảm thu hồi tức thời, cần kiểm tra **trạng thái thu hồi mới nhất** trước khi permit.
4. `localReadPolicy()` chỉ là ví dụ minh họa cho một policy đọc hạn chế. **Sự hạn chế này không tự chứng minh nó là tập con của policy hiện hành**: cần có kiểm chứng/test tương đương hoặc chứng minh phù hợp giữa bản local và policy đã phát hành. Nếu policy hiện hành còn yêu cầu MFA, ACL riêng, consent hoặc điều kiện nào khác thì local evaluator phải kiểm tra những điều kiện đó, hoặc từ chối.
5. Cần timeout cho `primary.evaluate()` và các call fallback. `primary` chỉ được chấp nhận sau khi xác thực nguồn trả lời, schema, policy version và obligation của chính quyết định; giao diện mẫu tập trung vào nhánh lỗi nên chưa thực hiện các kiểm chứng hạ tầng đó.

Ở endpoint thật, **PEP chỉ thực thi khi quyết định `PERMIT` còn tin cậy** và nghĩa vụ bắt buộc đã hoàn thành. `DENY`, `INDETERMINATE`, timeout, exception hoặc policy/fence hết hạn đều không được chuyển thành cho phép. Nếu hệ thống yêu cầu nguồn dữ liệu được kiểm chứng tức thời mà fallback không thể đáp ứng, giải pháp đúng là **không dùng nhánh permit local**.

### 6.1. Một tích hợp PEP tối giản

```ts
// Pseudocode: requireAuthentication, repository và clients là dependency ứng dụng.
app.get("/tenants/:tenantId/documents/:id", requireAuthentication,
  async (req, res) => {
    // Không lấy principal, role hoặc tenant membership từ request body.
    const subject = await directory.loadVerifiedMembership(
      req.auth.userId, req.params.tenantId,
    );
    if (!subject) return res.sendStatus(403);

    const document = await documents.findByTenantAndId(
      req.params.tenantId, req.params.id,
    );
    if (!document) return res.sendStatus(404);

    const decision = await decideWithSafeFallback({
      subject,
      action: "document:read", // Action cố định theo endpoint.
      document,
      nowMs: Date.now(),
    }, policyClients);

    auditAuthorization(req.auth.userId, document.id, decision);
    if (decision.effect !== "PERMIT") {
      return res.sendStatus(decision.effect === "DENY" ? 403 : 503);
    }

    return res.json(toAuthorizedDocumentView(document));
  });
```

Đây là pseudocode về trách nhiệm, **không phải ứng dụng chạy độc lập**. Trong triển khai thật, mọi exception khi lấy membership/resource hoặc khi thực thi obligation cũng phải **dừng** yêu cầu trước khi trả dữ liệu. Đối với tài nguyên private, cần xử lý chính sách che giấu sự tồn tại của tài liệu (`404`) phù hợp. Không cho API tự tạo `VerifiedSubject` từ header như `X-Role: admin`.

## 7. Tại sao fallback không được bỏ qua nghĩa vụ và đường thực thi khác?

Một quyết định `PERMIT` đôi khi đi kèm **obligation** như ghi audit bắt buộc, áp watermark, ghi lý do nghiệp vụ hoặc xác minh MFA tăng cường. Nếu đường chính thực thi các nghĩa vụ này nhưng đường fallback thì không, hai đường **không còn tương đương về chính sách**.

Các đường phải được bảo vệ nhất quán:

- **API đồng bộ:** không trả dữ liệu chỉ vì đã có session hợp lệ.
- **Background job:** không dùng `allowed=true` trong payload hàng đợi mà không kiểm tra phạm vi/hiệu lực khi thực thi.
- **Download/export:** file được tạo khi còn quyền không mặc nhiên được tải sau khi bị thu hồi; cần policy ở thời điểm tải.
- **CDN/signed URL:** URL đã phát có thể sống lâu hơn quyền; thời hạn và cơ chế revoke phải phù hợp.
- **Search/cache:** kết quả theo quyền của An không được trả cho Bình, kể cả khi policy service bị lỗi.
- **Bulk operation:** permission hành động không thay thế việc kiểm tra từng ID và từng tenant.

Với thao tác ghi, còn có rủi ro **time-of-check to time-of-use (TOCTOU)**: giữa lúc kiểm tra và cập nhật, tài liệu bị khóa hoặc chủ thể mất quyền. Fallback không được bỏ qua transaction, cập nhật có điều kiện hoặc kiểm tra lại tại ranh giới commit khi cần.

## 8. Triển khai chế độ dự phòng an toàn trong vận hành

### 8.1. Thiết kế trước khi xảy ra sự cố

Không nên đợi đến khi PDP lỗi mới quyết định “tạm cho phép role X”. Hãy có tài liệu điều hành và policy rõ ràng cho từng lớp tài nguyên:

| Mức độ tài nguyên/thao tác | Ví dụ | Hành vi dự phòng thận trọng |
| --- | --- | --- |
| **Public độc lập** | Nội dung trợ giúp đã công khai | Tiếp tục nếu không cần dữ liệu private |
| **Dữ liệu private** | Tài liệu khách hàng, danh sách user | Chỉ dùng PDP/policy còn hiệu lực đầy đủ; nếu không thì chặn |
| **Thao tác nhạy cảm** | Export, duyệt hóa đơn, cấp role, chuyển tiền | Không fallback từ cached permit cũ; yêu cầu kiểm tra quyền và nghĩa vụ đầy đủ |
| **Thao tác nội bộ hạn chế** | Xem dashboard vận hành không nhạy cảm | Chỉ khi có chính sách độc lập và dữ liệu được xác định không nhạy cảm |
| **Đường khẩn cấp (break-glass)** | Khắc phục sự cố đặc biệt | Cơ chế riêng đã được phê duyệt, danh tính mạnh, phạm vi hẹp và audit; không phải “bỏ qua authorization” |

### 8.2. Chính sách về phiên bản và thu hồi

PAP (Policy Administration Point) nên phát hành policy có **ID, version, thời gian hiệu lực, danh mục action và bản ghi phê duyệt**. Khi policy thay đổi, phải có cơ chế cập nhật hoặc vô hiệu hóa policy snapshot/cache trên các PDP/PEP liên quan.

Nếu yêu cầu **thu hồi ngay lập tức**, đường fallback phải kiểm tra được nguồn thu hồi mới nhất hoặc **không cấp permit**. Nếu tổ chức chấp nhận một **cửa sổ dữ liệu lỗi thời có giới hạn** vì tính sẵn sàng, đó phải là quyết định rủi ro được phê duyệt và đo lường; **không thể khẳng định bất biến không mở rộng quyền tuyệt đối** trong cửa sổ mà chính sách hoặc quyền đã thay đổi nhưng đường fallback chưa biết.

### 8.3. Timeout, retry, circuit breaker và phục hồi

- Giới hạn timeout của PDP để request không treo quá lâu; khi chưa có permit, trả lỗi/chặn.
- Có thể retry idempotent, có giới hạn, nhưng **không retry một thao tác ghi đã thực thi một phần** mà thiếu cơ chế kiểm soát trùng lặp.
- Circuit breaker giúp tránh gây quá tải cho PDP lỗi; khi mạch mở, không tự động mở quyền.
- Rollback policy phải có thẩm quyền, lịch sử thay đổi và kiểm tra rằng bản rollback không tái cấp quyền đã thu hồi trái chính sách.
- Giám sát tình trạng policy distribution, độ tươi của thuộc tính, timeout, cache hit và kết quả thực thi thực tế.

## 9. Audit và tín hiệu giám sát

Phải phân biệt **quyết định từ chối theo policy** với **chặn do fallback không đủ căn cứ**, vì cách khắc phục khác nhau. Ví dụ:

```json
{
  "requestId": "req_731",
  "subjectId": "usr_an",
  "tenantId": "T1",
  "resourceId": "DOC-42",
  "action": "document:read",
  "decision": "INDETERMINATE",
  "enforcement": "BLOCKED",
  "path": "fallback",
  "reason": "POLICY_VERSION_NOT_CURRENT",
  "fallbackPolicyVersion": "documents-v7",
  "requiredPolicyVersion": "documents-v8"
}
```

Không ghi access token, signed URL còn hiệu lực, mật khẩu, raw cookie hoặc nội dung tài liệu riêng tư vào log. Các tín hiệu vận hành quan trọng gồm: tỷ lệ request vào fallback, tỷ lệ fallback bị chặn, số lần dùng policy version sai, thời gian độ tươi membership/ACL, số trường hợp obligation lỗi, độ trễ thu hồi và **bất kỳ trường hợp fallback permit nhưng đường authoritative từ chối** (dấu hiệu nguy hiểm cần điều tra tức thì).

Không nên dùng số lần `ALLOW` tăng như thước đo fallback thành công: mục tiêu của fallback bảo mật là **không làm tăng truy cập trái quyền**, đồng thời giảm gián đoạn trong phần nghiệp vụ thật sự có thể hoạt động an toàn.

## 10. Ma trận kiểm thử fallback không mở rộng quyền

Cần unit test hàm quyết định lẫn integration/fault-injection test tại PEP, PDP, PIP, policy distribution, cache và storage. Đặc biệt phải thử **policy/quyền thay đổi trong lúc hệ thống lỗi**.

| Trường hợp | Tình huống giả lập | Kỳ vọng |
| --- | --- | --- |
| PDP chính hoạt động, cho phép | Đủ role, tenant, owner và context | Thực thi theo `PERMIT` và obligation |
| PDP chính từ chối | `DENY` vì sai owner | **Không** thử fallback để override |
| PDP timeout, không có local PDP | Không nhận permit | Không thực thi, có lỗi dịch vụ phù hợp |
| Local PDP có policy/current fence hợp lệ | Policy và thuộc tính đã kiểm chứng, đủ điều kiện | Chỉ có thể permit trong phạm vi đã chứng minh |
| Không có policy fence | Không biết phiên bản hiện hành | Fallback **không** cấp permit |
| Bản snapshot sai phiên bản | Policy local `v7`, hiện hành `v8` | Fallback **không** cấp permit |
| Policy hết hạn | `now >= validUntilMs` | Fallback **không** cấp permit |
| Membership hết hạn | `now >= membershipValidUntilMs` | **DENY**, không gia hạn ngầm |
| User bị thu hồi quyền | Session còn hợp lệ, role đã bị xóa | Không dùng permit cũ; **DENY** |
| Dữ liệu thiếu | Không xác minh được tenant, owner, classification | Không mặc định an toàn; **chặn** |
| Truy cập xuyên tenant | Role `T1`, tài liệu `T2` | **DENY** |
| Tài liệu riêng tư của người khác | Cùng tenant, không phải owner | **DENY** theo policy minh họa |
| Chỉ hỗ trợ đọc nhưng dữ liệu restricted | Fallback read-only, resource restricted | **DENY**; read-only không đủ |
| Action nhạy cảm | `document:export`, `role:grant`, `invoice:approve` | Không vượt qua kiểm tra bắt buộc |
| Nghĩa vụ bắt buộc lỗi | Audit/watermark theo policy thất bại | PEP không thực thi |
| Cache cross-user | An và Bình cùng query nhưng khác quyền | Không dùng permit của An cho Bình |
| Signed URL cũ | Quyền thu hồi sau khi URL được phát | Hành vi phải tuân theo giới hạn revoke/expiry đã thiết kế; không cấp link mới trái quyền |
| Job nền xử lý muộn | User mất quyền sau khi gửi job | Không thực thi dựa trên flag permit cũ |
| Policy v8 thu hẹp v7 khi remote PDP lỗi | Local vẫn giữ v7 | **Không** fallback permit v7 khi không chứng minh được tính hợp lệ |
| Dùng cache với policy cũ | Permit còn TTL nhưng policy/ACL đổi | Cache không vượt yêu cầu thu hồi |
| API quên PEP | Endpoint tải file không gọi kiểm tra quyền | Integration test phải phát hiện bypass |

### 10.1. Kiểm thử tính chất bất biến

Với một tập request thực tế (đúng tenant, sai tenant, nhiều owner, nhiều role, nhiều trạng thái), hãy chạy **cả policy chính có thẩm quyền lẫn fallback** trong môi trường kiểm thử có dữ liệu đồng nhất:

```text
for every request r:
    if fallback(r) == PERMIT:
        assert authoritativeCurrentPolicy(r) == PERMIT
```

Test này giúp phát hiện việc fallback bỏ sót điều kiện ABAC hoặc cấp action quá rộng. Nhưng **test trên dữ liệu cố định không thể thay thế cơ chế nhận biết thu hồi/quyền hiện hành trong sản xuất**. Bắt buộc bổ sung fault injection: cắt kết nối PDP, làm mất policy fence, đổi role hoặc owner, hết hạn MFA, thay version, giả response bất hợp lệ và kiểm tra rằng **không có dữ liệu bí mật bị trả ra hoặc thay đổi ngoài quyền**.

### Bài tập tình huống

Lan có role `analyst` tại tenant `T1`. Lúc 09:00 policy `v3` cho Lan đọc báo cáo khách hàng `R-15`; 09:05 policy `v4` thu hồi quyền đó. Đến 09:06 remote PDP lỗi, còn local PDP giữ bản `v3`. Sau đó Lan yêu cầu đọc `R-15`, và một đồng nghiệp ở tenant `T2` thử tải `R-15` bằng ID.

**Câu hỏi:** Local PDP có được trả `PERMIT` từ `v3` không? Điều gì xảy ra với người ở `T2`? Nếu hệ thống vẫn phục vụ trang thông báo bảo trì công khai, có mâu thuẫn với fail-safe không?

**Đáp án:** Local PDP **không được cấp permit từ `v3`** vì policy hiện hành `v4` đã thu hồi quyền; nếu không biết `v4` có tồn tại hay không, cũng không thể khẳng định bản `v3` là tập con của quyền hiện tại. Người ở `T2` phải bị chặn theo ranh giới tenant. Trang bảo trì **được thiết kế công khai và độc lập** có thể tiếp tục hoạt động nếu không đọc dữ liệu bảo vệ và không phụ thuộc vào giả định quyền bị lỗi. Cả ba kết quả đều tuân theo mục tiêu **không tạo thêm quyền truy cập**.

## 11. Ghi nhớ

- **Fallback không mở rộng quyền** nghĩa là mọi thao tác được fallback cho phép phải vẫn được cho phép theo chính sách có thẩm quyền hiện hành; nếu không chứng minh được, **không cấp permit**.
- **Deny by default và fail closed** là nền tảng: `DENY`, `INDETERMINATE`, timeout, lỗi policy hoặc thiếu thuộc tính bắt buộc đều không tự thành `ALLOW`.
- **Last-known-good, cached permit và read-only mode không mặc nhiên an toàn**. Quyền, ACL, tenant, policy version hoặc ngữ cảnh có thể thay đổi và làm bản fallback lỗi thời.
- **PEP chỉ thực thi permit đáng tin cậy**, giữ nguyên điều kiện RBAC/ABAC, quyền cấp đối tượng và tenant, obligation và kiểm tra trên mọi đường API, job, cache, download.
- Có thể duy trì **chức năng public độc lập** hoặc đánh giá bằng **local PDP đủ điều kiện**, nhưng phải có bằng chứng về nguồn, phiên bản, hiệu lực, độ tươi và cơ chế thu hồi tương ứng.
- **Vận hành và kiểm thử** phải tập trung vào policy drift, thu hồi quyền, thiếu dữ liệu, phiên bản cũ, failover, audit và bất biến rằng fallback không thể tạo thêm truy cập trái quyền.
