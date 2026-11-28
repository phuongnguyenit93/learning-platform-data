# Anti-tampering: bảo vệ tính toàn vẹn của hành động rủi ro cao

Một ứng dụng SaaS có chức năng thanh toán cho đối tác. Lan là người tạo đề nghị chi `25.000.000 VND` từ tenant `T1`, Bình là người phê duyệt độc lập. Màn hình xác nhận hiển thị tài khoản nhận `ACCT-01`, nhưng một request đến API lại chứa `beneficiaryAccount=ACCT-99` hoặc `tenantId=T2`. Nếu server chỉ kiểm tra “Lan đã đăng nhập”, “Bình có role approver” rồi thực hiện theo các giá trị client gửi, hành động có thể **được thực thi với nội dung khác hẳn nội dung đã được phê duyệt**.

Đó là một dạng **tampering**: dữ liệu định nghĩa hành động, đối tượng, người nhận, điều kiện hay bằng chứng phê duyệt bị sửa đổi ngoài luồng tin cậy. Với hành động rủi ro cao, hậu quả không chỉ là một response sai; nó có thể là chuyển tiền, cấp role quản trị, tắt MFA, xóa tenant hoặc xuất dữ liệu nhạy cảm. Phòng vệ cần kiểm tra **tính toàn vẹn nội dung**, **đúng người có quyền**, **sự ràng buộc giữa ý định–phê duyệt–thực thi**, **trạng thái hiện hành** và **chống sử dụng lại**.

Bài **Anti-tampering** thuộc chương **High-risk action** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta vận dụng mô hình phân quyền **subject – action – resource – context**, tách authentication khỏi authorization, kết hợp RBAC/ABAC, quyền theo đối tượng và tenant, enforcement ở server, quản trị policy, audit và kiểm thử truy cập.

> **Nguyên tắc:** Không tin một trường chỉ vì nó nằm trong form ẩn, JWT, JSON, queue message hay approval link. **Tính toàn vẹn (integrity) không tương đương quyền (authorization).** Một lệnh chỉ được thực thi khi nội dung được giữ đúng và ràng buộc với phê duyệt hợp lệ, đồng thời actor, action, tenant, resource, trạng thái và chính sách hiện hành đều cho phép.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **tampering**, phân biệt nó với mất xác thực, BOLA/IDOR, CSRF, replay và privilege escalation.
2. Xác định dữ liệu cần bảo vệ ở một high-risk command: actor, tenant, action, resource, số tiền, người nhận, role, field, approval, version, expiry và nonce.
3. Thiết kế **server-authoritative command snapshot**, strict validation, field allowlist và bảo vệ tham số nghiệp vụ, thay vì tin form hoặc request body.
4. Phân biệt **HMAC/chữ ký số/checksum/hash**, hiểu giới hạn của token ký và thiết kế **purpose/context binding** phù hợp.
5. Liên kết **người tạo, người duyệt, người thực thi**, áp dụng Separation of Duties (SoD), MFA mới, expiry, approval snapshot và tái kiểm tra quyền.
6. Sử dụng SQL transaction, compare-and-set (CAS), resource version và idempotency để tránh thay đổi giữa check và commit (TOCTOU).
7. Kiểm soát integrity qua API, worker, message queue, webhook, export và audit; xây dựng ma trận kiểm thử các trường hợp sửa payload, tráo tenant, dùng lại approval và lỗi dependency.

## 2. Tampering chính xác là gì trong authorization?

**Tampering** là thay đổi trái phép nội dung hoặc metadata mà hệ thống dùng để ra quyết định hoặc thực thi thao tác. Không nhất thiết cần phá chữ ký mật mã: đôi khi attacker chỉ sửa được field mà server **đã không đưa vào bản phê duyệt**, hoặc đổi reference ID để API tải một bản ghi khác.

| Vị trí sửa đổi | Ví dụ | Nếu thiếu bảo vệ |
| --- | --- | --- |
| **Request body** | Đổi `amount` từ 25 triệu thành 250 triệu | Phê duyệt cho giá trị A nhưng thực thi B |
| **Route/query param** | Đổi `tenantId=T1` thành `T2`, `resourceId` thành ID khác | BOLA/IDOR, cross-tenant |
| **Hidden form field** | Đổi `requestedRole=viewer` thành `tenant_admin` | Tự nâng role bằng mass assignment |
| **Client-generated price** | Đổi `totalPrice`, `fee`, `discount` | Bypass chính sách hạn mức |
| **Approval reference** | Gửi `approvalId` của một giao dịch khác | Lấy approval của A để thực hiện B |
| **Signed link** | Đổi path, recipient hoặc query option không được ký | Truy cập/tải artifact ngoài phạm vi |
| **Queue message** | Worker nhận `approved=true` hoặc `tenantId` giả | Confused deputy, thực thi job ngoài quyền |
| **Database record** | Sửa draft sau khi reviewer đã duyệt | Approval không còn gắn với nội dung được xét |
| **Audit record** | Xóa/sửa ai phê duyệt hoặc thời điểm commit | Che dấu thay đổi trái quyền |

### 2.1. Một lệnh có nhiều phần liên quan đến quyền

Với một high-risk command:

```text
Command = {
  subject:        usr_lan
  action:         payout:create
  tenantId:       T1
  resourceId:     PAY-042
  amountMinor:    25000000   // ví dụ VND với đơn vị nhỏ nhất được quy định
  currency:       VND
  beneficiaryId:  BENEF-01
  sourceAccount:  WALLET-01
  policyVersion:  payout-policy-v7
  resourceVersion: 12
  approvalRef:    APR-900
  idempotencyKey: op-001
}
```

Trong code thực, **các giá trị này không nên được nhận trọn gói rồi tin từ client**. `subject` lấy từ authentication, `tenantId` phải xác minh membership, beneficiary/source account lấy từ dữ liệu có thẩm quyền, amount/currency phải qua business validation, `policyVersion` và `resourceVersion` lấy từ service/DB. Approval phải gắn **đúng snapshot**.

### 2.2. Tính toàn vẹn khác quyền được phép

Một payload ký hợp lệ có thể chứng minh **nội dung không đổi kể từ khi một thành phần nắm khóa tạo chữ ký**, nhưng chưa chứng minh:

- Người cầm payload **được phép** thực hiện action hiện tại.
- Người ký là **reviewer độc lập** có thẩm quyền.
- Token chưa hết hạn, chưa bị dùng lại hoặc chưa bị thu hồi.
- Resource còn ở trạng thái cho phép; tenant/ACL/role còn hợp lệ.
- Data classification, hạn mức, risk/step-up policy hiện hành cho phép thao tác.

Do đó, server phải có hai nhánh bắt buộc:

```text
Integrity / intent binding: request khớp nội dung đã xác nhận?
Authorization: actor, action, resource, context có quyền không?

PERMIT chỉ khi CẢ HAI đạt và các nghĩa vụ bắt buộc đã hoàn tất.
```

### 2.3. Phân biệt những cơ chế gần nhau

| Cơ chế | Bảo vệ chính | Không tự thay thế |
| --- | --- | --- |
| **Authentication** | Ai/ứng dụng nào trình credential? | Permission và payload integrity |
| **Authorization (RBAC/ABAC/ACL)** | Ai được thực hiện action trên resource nào? | Chống thay nội dung phê duyệt |
| **Strict input validation** | Cấu trúc/giá trị có hợp lệ theo schema? | Chữ ký, approval và current permission |
| **Integrity signature/HMAC** | Nội dung được bảo vệ khỏi sửa trái phép theo khóa tin cậy | Phê duyệt độc lập và quyền hiện hành |
| **CSRF protection** | Chặn request state-changing không có proof phù hợp từ browser | Business permission, mọi dạng tampering |
| **Replay protection** | Chặn dùng lại bằng chứng/lệnh khi không được phép | Tính toàn vẹn nội dung và authorization |
| **Idempotency** | Hạn chế side effect trùng khi retry | Quyền thực hiện operation |
| **Audit tamper-evidence** | Hỗ trợ phát hiện lịch sử bị sửa | Ngăn side effect ngay tại PEP |

Một hệ thống đủ các ô “authentication, CSRF, HMAC” nhưng thiếu **tenant/object authorization** vẫn có thể cho user T1 thực hiện action trên tài nguyên T2. Ngược lại, RBAC hoàn chỉnh nhưng approval không gắn nội dung có thể cho phép “duyệt A, thực hiện B”.

## 3. Threat model cho high-risk action

Giả sử có ba chủ thể:

- **Requester:** Lan được phép tạo đề nghị thanh toán trong T1, nhưng **không tự duyệt** giao dịch của mình.
- **Approver:** Bình có role `payout_approver` tại T1 và MFA mới; chỉ có quyền duyệt khi amount/beneficiary/state đúng policy.
- **Executor:** service `payout-worker` có quyền kỹ thuật gọi cổng thanh toán cho **job đã phê duyệt**, không mang role ứng dụng của Bình.

Một attacker có thể là user có quyền thấp, một session bị chiếm, một client sửa request, một worker nhận message giả hoặc một actor nội bộ có permission nhưng **muốn đổi điều kiện giao dịch sau approval**.

### 3.1. Ranh giới tin cậy

```mermaid
flowchart TD
    C[Browser/mobile/API client không đáng tin] --> E[PEP: authn, CSRF nếu cookie, strict parsing]
    E --> S[Service: canonical command từ dữ liệu server]
    M[PIP: IAM, membership, ACL, beneficiary, limit] --> S
    P[PAP/PDP: policy version, RBAC/ABAC, SoD] --> S
    S --> D{Requester được tạo request?}
    D -->|Không| X[DENY, audit]
    D -->|Có| R[Persist immutable request snapshot + digest]
    R --> A[Reviewer độc lập xem chính snapshot]
    A --> V{Approval bind đúng digest và reviewer có quyền?}
    V -->|Không| X
    V -->|Có| J[Pending execution job mang opaque ID]
    J --> W[Worker reload, revalidate policy/expiry/resource state]
    W --> K{Current permit + CAS + idempotency?}
    K -->|Không| X
    K -->|Có| O[Commit/outbox đúng nội dung đã duyệt]
    O --> L[Audit và đối soát side effect thật]
```

Đừng chuyển **quyền của Bình** sang worker bằng cách gửi `isApprover=true` trong queue. Worker chỉ có thể thực thi **yêu cầu đã được server phê duyệt, còn hiệu lực và đúng scope**, qua một service permission riêng.

### 3.2. Những bất biến cần thiết

1. **Tenant binding:** requester, approver, command, beneficiary, source account và worker job phải thuộc scope tenant được cho phép.
2. **Action binding:** phê duyệt `payout:create` không mở quyền `tenant:delete` hay `role:assign`.
3. **Resource binding:** approval trên `PAY-042` không thể gắn cho `PAY-043`.
4. **Content binding:** số tiền, tiền tệ, người nhận, tài khoản nguồn, hạn mức và dữ liệu trọng yếu được gắn với bản đã duyệt.
5. **Identity binding:** reviewer được xác thực tại thời điểm duyệt, thỏa SoD và policy.
6. **Temporal binding:** approval có thời điểm hiệu lực/hết hạn; revoke phải được tôn trọng.
7. **Single-use/idempotency:** một approval không được tạo các payout độc lập lặp lại.
8. **Commit binding:** trạng thái resource, role/grant/policy và snapshot được kiểm tra tại điểm tác động.
9. **Attribution:** audit tách người tạo, người duyệt và worker; không giả người duyệt là actor của side effect.

### 3.3. Dữ liệu nào phải lấy từ server?

| Giá trị | Client có thể đề xuất | Nguồn sự thật khi quyết định |
| --- | --- | --- |
| `actorId` | Không | Authentication/IAM |
| `tenantId` | Có thể chọn tenant | Membership/tenant binding được server xác minh |
| `resourceId` | Có thể tham chiếu | Repository lookup đúng tenant |
| `amount`, `currency` | Có thể đề xuất | Strict business validation, ledger/fee/limit policy |
| `beneficiaryId` | Có thể chọn trong danh sách | Server repository xác minh ownership/status |
| `sourceAccountId` | Có thể chọn | Server kiểm tra chủ sở hữu, hạn mức, trạng thái |
| `role` hoặc `grant` muốn cấp | Có thể đề nghị | Permission ceiling, SoD, approval workflow |
| `approvedBy`/`approvedAt` | Không | Approval service/audit đáng tin |
| `policyVersion` | Không | PAP/policy registry |
| `resourceVersion` | Không | DB/repository |
| `nonce`/`expiresAt` | Không tự quyết định | Service tạo và quản lý theo policy |

**Client-supplied values là đề xuất, không phải quyền.** Hidden inputs, disabled form fields, localStorage, client validation và UI confirmation chỉ phục vụ UX; chúng không bảo đảm toàn vẹn hoặc authorization tại server.

## 4. Chặn tampering từ giao diện đến API

### 4.1. Hidden field không bí mật và không bất biến

```html
<!-- Ví dụ cố ý thiếu an toàn nếu server tin các field này. -->
<form action="/tenants/T1/payouts" method="POST">
  <input type="hidden" name="tenantId" value="T1">
  <input type="hidden" name="amount" value="25000000">
  <input type="hidden" name="beneficiaryId" value="BENEF-01">
  <input type="hidden" name="approved" value="true">
  <button type="submit">Tạo đề nghị</button>
</form>
```

Hidden field vẫn là input do browser gửi và có thể sửa. Trường `approved=true` **không phải** một approval. Giá trị amount/beneficiary phải được kiểm tra, và tenant/membership phải do server xác minh.

### 4.2. Strict schema và field allowlist

Ví dụ yêu cầu **chỉ chứa những giá trị user được phép đề xuất**:

```json
{
  "sourceAccountId": "WALLET-01",
  "beneficiaryId": "BENEF-01",
  "amountMinor": 25000000,
  "currency": "VND",
  "reason": "Thanh toán dịch vụ tháng 11"
}
```

Endpoint tạo đề nghị không nhận `approvedBy`, `state=APPROVED`, `isAdmin`, `tenantId`, `policyVersion`, `riskApproved` hoặc `feeOverride` từ body. Nếu body có unknown fields, policy minh họa **từ chối toàn bộ** thay vì âm thầm truyền qua ORM.

Mã mẫu:

```ts
type PayoutProposal = Readonly<{
  sourceAccountId: string;
  beneficiaryId: string;
  amountMinor: number;
  currency: "VND";
  reason: string;
}>;

function parsePayoutProposal(input: unknown): PayoutProposal {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("INVALID_BODY");
  }
  const obj = input as Record<string, unknown>;
  const expected = [
    "sourceAccountId", "beneficiaryId",
    "amountMinor", "currency", "reason"
  ];
  if (Object.keys(obj).length !== expected.length ||
      Object.keys(obj).some((key) => !expected.includes(key))) {
    throw new Error("UNKNOWN_OR_MISSING_FIELD");
  }
  if (typeof obj.sourceAccountId !== "string" ||
      !/^[A-Z0-9-]{1,64}$/.test(obj.sourceAccountId) ||
      typeof obj.beneficiaryId !== "string" ||
      !/^[A-Z0-9-]{1,64}$/.test(obj.beneficiaryId) ||
      typeof obj.amountMinor !== "number" ||
      !Number.isSafeInteger(obj.amountMinor) ||
      obj.amountMinor <= 0 || obj.amountMinor > 1_000_000_000 ||
      obj.currency !== "VND" ||
      typeof obj.reason !== "string" ||
      obj.reason.trim().length < 3 ||
      obj.reason.length > 256) {
    throw new Error("INVALID_FIELD_VALUE");
  }
  return {
    sourceAccountId: obj.sourceAccountId,
    beneficiaryId: obj.beneficiaryId,
    amountMinor: obj.amountMinor,
    currency: "VND",
    reason: obj.reason.trim(),
  };
}
```

**Giới hạn:** Đây là parser minh họa, không thay JSON parser/framework được kiểm chứng. Trong production cần xử lý duplicate JSON keys, Unicode normalization, integer/decimal units, định danh canonical, số âm/overflow, content type, request size, parser differences và giới hạn nghiệp vụ riêng. Với tiền tệ có đơn vị thập phân, dùng **integer minor units hoặc decimal chính xác**, không dựa trên floating-point để so sánh amount/fee.

### 4.3. Không tính quyền từ những gì UI hiển thị

Nếu UI ẩn dropdown chọn `tenant_admin`, caller vẫn có thể gửi `requestedRole=tenant_admin`. Phải kiểm tra **permission ceiling** và action `role:assign` tại server. Tương tự, client có thể đổi ID resource trong URL mà không cần sửa body.

```text
POST /tenants/T2/payouts
Cookie/token: subject Lan ở T1
Body: { "sourceAccountId": "WALLET-T2", ... }

Expected: DENY do tenant và resource account scope không khớp.
Không dùng bất kỳ biến body/header nào làm bằng chứng Lan thuộc T2.
```

### 4.4. Immutable snapshot thay cho “chỉnh draft đã duyệt”

Một workflow an toàn nên tách:

```text
PENDING_DRAFT
   └── Submit: server validate và đóng băng content version V7
             └── PENDING_APPROVAL
                    └── Reviewer xem CHÍNH snapshot V7
                           └── APPROVED snapshot V7
                                  └── EXECUTE V7 hoặc từ chối
```

Khi requester sửa amount hoặc beneficiary sau submit, hệ thống tạo **phiên bản mới** và vô hiệu approval đang gắn phiên bản cũ; không giữ trạng thái “APPROVED” cho nội dung mới. Một mã hash của snapshot là cách hỗ trợ so sánh, nhưng **không thay việc kiểm soát quyền ghi và version của bản ghi trong DB**.

## 5. Hash, HMAC, chữ ký số và token bảo vệ nội dung

Anti-tampering có thể dùng **cryptographic integrity**, nhưng phải chọn cơ chế theo đúng ranh giới tin cậy. Khi tất cả quyết định đều xảy ra trên cùng backend và có database đáng tin, một **immutable command snapshot lưu server-side** thường dễ kiểm soát hơn việc phát token phê duyệt tự chứa rồi tin vào dữ liệu client.

### 5.1. So sánh cơ chế

| Cơ chế | Đặc tính | Giới hạn |
| --- | --- | --- |
| Hash mật mã, ví dụ SHA-256 | Cho digest của đúng byte nội dung | Ai cũng tính lại được; **không chứng minh nguồn hay quyền** |
| **HMAC** bằng khóa bí mật của server | Kiểm tra nội dung do bên giữ secret bảo vệ khỏi sửa đổi | Các bên cùng biết secret đều tạo được MAC; không có non-repudiation |
| **Chữ ký số** (Ed25519, ECDSA, RSA...) | Bên giữ private key ký; verifier dùng public key | Phải quản lý trust/key và bind đầy đủ context; ký đúng không tự là permit |
| TLS/mTLS | Bảo vệ kênh truyền và có thể xác thực client/service | Không chứng minh nội dung lưu ở DB/queue vẫn giữ nguyên sau đó |
| Database version/CAS | Chặn update khi trạng thái khác snapshot đã kiểm tra | Không tự chứng minh actor có permission |
| Hệ thống audit bất biến/tamper-evident | Hỗ trợ phát hiện chỉnh sửa lịch sử | Không ngăn request trái quyền trước commit |

**Sai lầm:** `SHA256(amount + beneficiary)` gửi cho client cùng amount/beneficiary không ngăn được sửa giá trị, vì client tính lại hash mới. Nếu dùng MAC hoặc chữ ký, **khóa phải thuộc bên có thẩm quyền**, không nằm trong JavaScript browser, source app mobile hoặc request.

### 5.2. Ký **đủ** những trường có ý nghĩa bảo mật

Một token integrity dành cho high-risk command cần có scope ngữ nghĩa:

```json
{
  "purpose": "payout-intent-v1",
  "issuer": "payout-service",
  "audience": "payout-confirm-endpoint",
  "requestId": "PAY-042",
  "tenantId": "T1",
  "requesterId": "usr_lan",
  "resourceVersion": 12,
  "commandDigest": "server-computed-digest",
  "issuedAtMs": 1795834800000,
  "expiresAtMs": 1795835100000,
  "nonce": "unique-single-use-reference"
}
```

Đây là **payload minh họa**. Không có `approved=true` chỉ vì token intent được ký; approval phải được tạo bởi workflow riêng. Các trường có ý nghĩa bảo mật nên bao gồm **purpose, issuer/audience, actor/session binding theo yêu cầu, tenant, action, resource, version, digest, expiry và nonce**. Token dùng cho `payout-confirm-endpoint` không được dùng làm token gọi `user:delete`.

Một token có chữ ký hợp lệ nhưng không bind `tenantId` hoặc `resourceId` có thể bị **cắt–dán** vào yêu cầu khác. Một token không có `nonce/one-time state` có thể bị **replay** nhiều lần. Token hết hạn vẫn cần bị chặn, và token chưa hết hạn vẫn cần tái kiểm tra trạng thái/authorization.

### 5.3. Canonicalization: ký cùng một ý nghĩa, không ký chuỗi mơ hồ

Hai JSON có thể diễn đạt cùng một object nhưng khác thứ tự key; ngược lại, các parser khác nhau có thể xử lý duplicate keys, Unicode normalization hoặc số tiền khác nhau:

```json
{"amountMinor":25000000,"currency":"VND"}
```

```json
{"currency":"VND","amountMinor":25000000}
```

Nếu producer và verifier không thống nhất byte representation, MAC/signature có thể fail dù nội dung tương đương, hoặc tệ hơn: hai thành phần hiểu **khác nhau** về giá trị. Những quy tắc nên có:

1. **Strict parsing trước canonicalization**: từ chối duplicate JSON keys, unknown fields, object lồng không cần thiết, số không nguyên, NaN/Infinity/overflow.
2. **Schema cố định với thứ tự trường/kiểu dữ liệu xác định**, hoặc dùng một chuẩn JSON canonicalization được hỗ trợ bởi thư viện đáng tin.
3. **Amount là integer minor units/decimal chính xác**, không sử dụng floating-point tùy tiện hay định dạng ngôn ngữ địa phương.
4. **ID chuẩn hóa tại server**; không cho phép đường dẫn `/T1/../T2`, alias, Unicode confusable hoặc percent encoding khác dẫn tới object khác.
5. **Timestamp dùng instant UTC**, định dạng cố định; không tin timestamp tự khai để tăng expiry.
6. **Không ký một phần body** rồi để field ngoài chữ ký ảnh hưởng business operation.

Với dữ liệu lưu trong DB, **command digest phải được tính từ snapshot chuẩn hóa do server phát hành**, không phải digest được client gửi lên để server tự tin.

### 5.4. Token ký không phải session hoặc permission cuối

Server nhận một integrity token cần đồng thời xác minh:

```text
1. Format, signature/MAC, key ID, purpose, issuer và audience.
2. Actor/session/tenant/resource binding phù hợp.
3. Thời gian hiện tại nằm trong hiệu lực token.
4. Nonce/jti chưa sử dụng hoặc chưa bị revoke.
5. Snapshot version/digest vẫn khớp bản đang được duyệt.
6. Current RBAC/ABAC/object permission + SoD + MFA/approval đạt.
7. Resource state và external side effect policy còn cho phép.
8. Commit/idempotency guard ngăn chạy lặp hoặc chạy với dữ liệu đã đổi.
```

**Không** dùng một token tự chứa có `approval=true` thay cho PIP/DB lookup khi nghiệp vụ yêu cầu revoke tức thời. Thời gian hiệu lực của token ký có thể dài hơn thời gian quyền của actor nếu role bị gỡ giữa chừng; hệ thống phải xử lý theo revocation contract.

### 5.5. Quản lý khóa và crypto agility

Nếu dùng HMAC/chữ ký trong production:

- Secret/private key nằm trong secret manager/HSM/KMS theo rủi ro, **không** trong frontend/repository/log.
- Dùng thuật toán và độ dài khóa được duyệt; không tự thiết kế cipher.
- Có `kid` để hỗ trợ rotation; verifier **không** tin URL key do token tự chỉ định.
- Tách khóa hoặc domain separation cho các purpose khác nhau, tránh token ký ở service A được chấp nhận như token service B.
- Giới hạn lifetime, kích thước token, rate verification, đường lỗi và audit.
- Khi lộ khóa, phải có cơ chế revoke những token có thể bị forge, xử lý key rotation và ảnh hưởng tới job đang chờ.

HMAC hợp lệ chỉ chứng minh **một bên có khóa** đã tạo MAC; nếu chính service nắm khóa bị xâm phạm, integrity proof không giúp tách biệt hành động của attacker khỏi service. Với approval giá trị cao có thể cần một hệ thống phê duyệt độc lập, transaction signing hoặc chứng thực phần cứng tùy threat model.

## 6. Workflow phê duyệt: anti-tampering phải gắn nội dung và người duyệt

### 6.1. Người tạo và người duyệt khác nhau

**Separation of Duties (SoD)** giảm rủi ro một actor tự tạo và phê duyệt giao dịch nhạy cảm:

```text
Lan (requester): payout:create-request ở T1
Bình (approver): payout:approve ở T1
Payout worker: payout:execute-approved ở T1, đúng job

Forbidden:
  Lan tự approve request do Lan tạo.
  Bình duyệt T2 bằng quyền approver T1.
  Worker suy ra quyền từ header "approvedBy=Bình".
```

Role approver cũng phải có hạn mức/tenant/resource/SoD constraints. Người duyệt phải nhìn thấy **chính snapshot nội dung được đóng băng**, không một bản render khác với bản sẽ thực thi.

### 6.2. Review màn hình phải ràng buộc với snapshot

Khi hiển thị màn hình xác nhận, server tải bản immutable snapshot phiên bản V7 gồm:

| Thành phần hiển thị | Bằng chứng được lưu |
| --- | --- |
| Tenant T1 và tài khoản nguồn | Tenant/resource IDs từ DB |
| Người nhận, số tiền, tiền tệ | Server-normalized beneficiary ID, amount minor units, currency |
| Lý do và mục đích thanh toán | Nội dung chuẩn hóa và policy disclosure |
| Requester Lan | Authenticated requester ID |
| Trạng thái hạn mức/rủi ro | PIP data và policy version tại thời điểm review |
| Version snapshot V7 | Digest/canonical representation và DB version |

Sau khi reviewer bấm duyệt, server phải kiểm tra **reviewer vẫn có role, session/MFA mới, approval ticket và đúng snapshot version**. Không nhận các field `amount` hoặc `beneficiary` mới từ request duyệt. Approval endpoint có thể chỉ cần `requestId`, `expectedVersion` và proof thao tác riêng.

### 6.3. Nội dung đổi sau approval → bắt buộc reapproval

```text
t1: Lan submit amount=25m, beneficiary=B1, snapshotHash=H1.
t2: Bình xem/approve H1.
t3: Lan hoặc một integration đổi beneficiary=B2.
t4: Worker chạy với nội dung B2.

Nếu approval vẫn trỏ H1 nhưng worker thực thi B2:
  Đây là integrity/approval-binding failure.
```

Cách phòng vệ:

- Bản ghi đã submit được giữ **immutable** hoặc chuyển đổi tạo version mới.
- Nếu thay field trọng yếu, hủy approval của version cũ, mở request mới hoặc đưa về `PENDING_APPROVAL`.
- Worker tải snapshot authoritative và so **approvedDigest == currentSnapshotDigest** cùng resource version.
- Không lấy beneficiary mới từ queue mà không xác minh DB.
- Nếu state đã đổi hoặc request hết hạn, **fail closed**.

### 6.4. Fresh MFA/step-up không thay chữ ký nội dung

Một reviewer có MFA mới không bảo đảm approval gắn đúng amount/beneficiary. Ngược lại, snapshot có chữ ký chính xác không chứng minh reviewer có MFA mới. Với giao dịch có hậu quả lớn, có thể yêu cầu xác thực bổ sung **ngay khi phê duyệt**, bảo đảm UI hiển thị nội dung quan trọng và dùng transaction-specific confirmation theo threat model.

Đừng nhầm **transaction-specific confirmation** với một nút “Tôi đồng ý” trên client: server phải kiểm tra nội dung đang được xác nhận khớp với nội dung sẽ chạy; với ứng dụng đã bị XSS, một CSRF token hay hidden field không chứng minh ý định của người dùng.

### 6.5. Approval timeout, revoke, policy version

Mỗi approval nên có:

- Người duyệt được xác thực và scope tenant/action.
- Approval decision ID và **snapshot digest/version**.
- Thời điểm duyệt, hạn hiệu lực và trạng thái `ACTIVE/REVOKED/USED`.
- Policy version/approval rules đã áp dụng, cùng cơ chế xử lý khi policy mới thu hẹp quyền.
- Giới hạn sử dụng (thường một lần cho một high-risk command).

Đối với hành động nhạy cảm, nếu reviewer mất permission hoặc approval bị revoke trước commit, worker phải xử lý theo **revocation contract**; không dùng approval cũ vô hạn chỉ vì bản hash của snapshot vẫn khớp.

## 7. TypeScript: signed intent proof (mẫu bổ sung, không thay DB authorization)

Trong hệ thống có server-authoritative snapshot, đôi khi UI cần một **proof ngắn hạn** để chứng minh request xác nhận của cùng session khớp với nội dung đã được hiển thị. Ví dụ dưới dùng HMAC để minh họa **binding**, không dùng token này làm approval của reviewer hay permission trực tiếp cho payout.

### 7.1. Canonical payload được phát từ server

```ts
import {
  createHmac, randomBytes, timingSafeEqual,
} from "node:crypto";

type IntentClaims = Readonly<{
  purpose: "payout-review-confirm-v1";
  issuer: "payout-service";
  audience: "payout-confirm";
  sessionBinding: string; // ID ngẫu nhiên gắn session, KHÔNG phải session cookie/secret
  actorId: string;
  tenantId: string;
  requestId: string;
  snapshotVersion: number;
  snapshotDigest: string;
  expiresAtMs: number;
  nonce: string;
}>;

// Canonicalization cố định schema/thứ tự trường.
// Không dùng JSON.stringify() trực tiếp trên object do client gửi.
function canonicalIntent(p: IntentClaims): string {
  return JSON.stringify([
    p.purpose, p.issuer, p.audience,
    p.sessionBinding, p.actorId, p.tenantId, p.requestId,
    p.snapshotVersion, p.snapshotDigest, p.expiresAtMs, p.nonce,
  ]);
}

function macForIntent(payload: string, secret: Buffer): Buffer {
  return createHmac("sha256", secret)
    .update("intent-proof-v1.", "utf8")
    .update(payload, "utf8")
    .digest();
}

function issueIntentProof(
  serverClaims: Omit<IntentClaims, "nonce">,
  secret: Buffer,
): string {
  const claims: IntentClaims = {
    ...serverClaims,
    nonce: randomBytes(24).toString("base64url"),
  };
  const canonical = canonicalIntent(claims);
  const body = Buffer.from(canonical, "utf8").toString("base64url");
  const mac = macForIntent(canonical, secret).toString("base64url");
  return "v1." + body + "." + mac;
}
```

**Chỉ server được gọi `issueIntentProof()` sau khi đã xác minh session, tenant, action và tải đúng immutable snapshot.** `serverClaims` không lấy từ client. `sessionBinding` là một **định danh ràng buộc ngẫu nhiên, không thể dùng để xác thực**, do server quản lý riêng trong session store; **không bao giờ nhúng session ID/cookie bí mật** vào payload token vì payload HMAC không được mã hóa và client có thể đọc được. Binding này phải được thay khi session rotate/revoke. HMAC key được quản lý trong secret store; không lưu trong source frontend. Token là **proof cho thao tác confirm có thời hạn**, không phải payout access token và không tự đánh dấu APPROVED.

### 7.2. Verify proof + bind lại với context và DB

```ts
function decodeAndVerifyIntentProof(
  token: unknown, secret: Buffer,
): IntentClaims {
  if (typeof token !== "string" || token.length > 4096) {
    throw new Error("BAD_INTENT_TOKEN");
  }
  const parts = token.split(".");
  if (parts.length !== 3 || parts[0] !== "v1" ||
      !/^[A-Za-z0-9_-]+$/.test(parts[1]) ||
      !/^[A-Za-z0-9_-]+$/.test(parts[2])) {
    throw new Error("INVALID_INTENT_FORMAT");
  }
  const canonical = Buffer.from(parts[1], "base64url").toString("utf8");
  const expectedMac = macForIntent(canonical, secret);
  const submittedMac = Buffer.from(parts[2], "base64url");
  if (submittedMac.length !== expectedMac.length ||
      !timingSafeEqual(submittedMac, expectedMac)) {
    throw new Error("INTENT_SIGNATURE_INVALID");
  }
  // Chuỗi array được parse từ dữ liệu đã xác minh MAC; runtime
  // vẫn phải kiểm tra kiểu/giới hạn trước khi sử dụng.
  const values: unknown = JSON.parse(canonical);
  if (!Array.isArray(values) || values.length !== 11 ||
      values.some((v, i) => i !== 7 && i !== 9 &&
        typeof v !== "string") ||
      !Number.isSafeInteger(values[7]) ||
      !Number.isSafeInteger(values[9])) {
    throw new Error("INVALID_INTENT_CLAIMS");
  }
  const p: IntentClaims = {
    purpose: values[0] as IntentClaims["purpose"],
    issuer: values[1] as IntentClaims["issuer"],
    audience: values[2] as IntentClaims["audience"],
    sessionBinding: values[3] as string,
    actorId: values[4] as string,
    tenantId: values[5] as string,
    requestId: values[6] as string,
    snapshotVersion: values[7] as number,
    snapshotDigest: values[8] as string,
    expiresAtMs: values[9] as number,
    nonce: values[10] as string,
  };
  if (p.purpose !== "payout-review-confirm-v1" ||
      p.issuer !== "payout-service" ||
      p.audience !== "payout-confirm" ||
      !p.sessionBinding || !p.actorId || !p.tenantId || !p.requestId ||
      !p.snapshotDigest || !p.nonce ||
      p.snapshotVersion < 1 || p.expiresAtMs <= 0 ||
      canonicalIntent(p) !== canonical) {
    throw new Error("INVALID_INTENT_SCOPE");
  }
  return p;
}
```

Ở code production cần kiểm chứng key ID/rotation, Base64URL canonical encoding, strict JSON types, byte size, Unicode/ID schema, parser exceptions và error handling bằng thư viện crypto/serialization đã được kiểm toán. Bộ kiểm tra trên là **minh họa**, không phải implementation được kiểm định độc lập; không dùng nó thay hệ thống signing/protocol chuẩn nếu đã có.

### 7.3. Điều kiện bắt buộc sau verify

```ts
// Các hàm PIP/DB dưới đây là pseudocode để nêu quy trình.
async function confirmWithIntent(
  token: unknown, currentSession: VerifiedSession,
) {
  const proof = decodeAndVerifyIntentProof(token, secretFromKms);
  const now = Date.now();
  // intentBinding lấy từ session store đã xác thực, là opaque reference
  // không phải secret/cookie mà browser có thể dùng để đăng nhập.
  if (proof.sessionBinding !== currentSession.intentBinding ||
      proof.actorId !== currentSession.actorId ||
      !currentSession.active ||
      proof.expiresAtMs <= now) {
    throw new Error("INTENT_CONTEXT_MISMATCH");
  }

  // DB/PIP phải kiểm tra nonce chưa dùng, đúng tenant,
  // đúng version+digest và actor còn permission.
  const current = await payoutRequests.loadCurrent(proof.requestId);
  if (!current ||
      current.tenantId !== proof.tenantId ||
      current.version !== proof.snapshotVersion ||
      current.digest !== proof.snapshotDigest) {
    throw new Error("SNAPSHOT_CHANGED");
  }
  await authorization.requireCurrentPermission({
    actorId: currentSession.actorId,
    action: "payout:confirm-request",
    tenantId: current.tenantId,
    resourceId: current.id,
  });
  // Nonce consumption phải đi cùng transition/commit nguyên tử.
  return payoutRequests.confirmOnceWithNonceCAS(current, proof.nonce);
}
```

**Lưu ý:** đoạn này chỉ thể hiện **confirm một request đã tạo**, không phải phê duyệt hoặc chi tiền. `confirmOnceWithNonceCAS()` phải bảo vệ nonce chưa dùng, resource version/state và commit trong transaction. Nếu chỉ kiểm tra nonce trước rồi ghi ở transaction khác, hai request đồng thời có thể vượt kiểm tra. Nếu client bị XSS, attacker chạy trong origin/session có thể dùng intent proof đang hiển thị; cần chống XSS và step-up riêng.

## 8. PostgreSQL: snapshot, approval và idempotent execution

Một HMAC trên client không đủ để ngăn thay đổi có chủ ý trong backend, thay đổi snapshot sau approval hoặc worker xử lý hai lần. **Bản ghi có thẩm quyền và điều kiện tại commit** mới quyết định liệu một giao dịch rủi ro cao có được thực thi.

### 8.1. Bảng yêu cầu và phê duyệt

```sql
-- Schema tối giản mang tính giảng dạy.
CREATE TABLE payout_requests (
  request_id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  requester_id UUID NOT NULL,
  source_account_id UUID NOT NULL,
  beneficiary_id UUID NOT NULL,
  amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
  currency CHAR(3) NOT NULL,
  command_snapshot JSONB NOT NULL,
  snapshot_digest TEXT NOT NULL,
  snapshot_version BIGINT NOT NULL CHECK (snapshot_version > 0),
  state TEXT NOT NULL
    CHECK (state IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED',
                    'DISPATCH_PENDING', 'COMPLETED',
                    'REJECTED', 'REVOKED', 'FAILED')),
  row_version BIGINT NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (row_version > 0)
);

CREATE TABLE payout_approvals (
  approval_id UUID PRIMARY KEY,
  request_id UUID NOT NULL REFERENCES payout_requests(request_id),
  reviewer_id UUID NOT NULL,
  tenant_id UUID NOT NULL,
  approved_snapshot_version BIGINT NOT NULL,
  approved_snapshot_digest TEXT NOT NULL,
  approved_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  state TEXT NOT NULL
    CHECK (state IN ('ACTIVE', 'REVOKED', 'USED')),
  policy_version TEXT NOT NULL,
  approval_version BIGINT NOT NULL DEFAULT 1,
  CHECK (approved_at < expires_at)
);

CREATE TABLE payout_executions (
  request_id UUID PRIMARY KEY REFERENCES payout_requests(request_id),
  idempotency_key TEXT UNIQUE NOT NULL,
  job_id UUID NOT NULL UNIQUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE payout_outbox (
  outbox_id UUID PRIMARY KEY,
  request_id UUID NOT NULL UNIQUE REFERENCES payout_requests(request_id),
  event_type TEXT NOT NULL,
  payload JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  dispatched_at TIMESTAMPTZ
);
```

Các cột `amount_minor`, `source_account_id` và `beneficiary_id` trùng thông tin trong `command_snapshot` để hỗ trợ truy vấn; trong production phải bảo đảm chúng **nhất quán theo một quy tắc có thẩm quyền**. Không để service cập nhật một cột nhưng quên cập nhật digest hoặc snapshot, và không để reviewer chỉ phê duyệt số tiền mà không kiểm tra người nhận.

Các mã dễ đọc như `PAY-042` và `APR-900` trong ví dụ là **nhãn nghiệp vụ**; cột SQL `UUID` cần giá trị UUID thật hoặc một ánh xạ ID được server kiểm soát. **Schema chưa tự bảo đảm:**

- `reviewer_id != requester_id` vì nằm ở hai bảng — phải kiểm soát trong service/transaction và có thể thêm trusted trigger/constraint chuyên biệt.
- `tenant_id` của approval khớp request — service/DB phải kiểm tra.
- Reviewer còn role/SoD/MFA hay approval thật sự được phát bởi hệ thống tin cậy.
- Snapshot là immutable từ lúc submit và digest được tính đúng trên canonical representation.
- Mỗi tenant/source account có đủ số dư hoặc thỏa hạn mức.
- Việc thanh toán tới external provider diễn ra đúng một lần và có thể đối soát.

### 8.2. Vì sao snapshot digest cần được ràng buộc bằng quyền ghi?

Nếu một actor có thể sửa đồng thời `command_snapshot` và `snapshot_digest` thì một hàm `sha256(command_snapshot) = snapshot_digest` không chứng minh snapshot chưa bị thay sau approval. Cần thiết kế **immutable submitted snapshot**, database write privileges tối thiểu, version fencing và approval trỏ đến digest/version của bản đã submit.

Một hướng thiết kế:

```text
Draft:
  Cho phép requester sửa field trong phạm vi quyền.
  Mọi sửa đổi tăng snapshotVersion; approval chưa có hiệu lực.

Submit:
  Server validate + canonicalize; chốt snapshotVersion V7, digest H7.
  Chuyển DRAFT -> PENDING_APPROVAL, khóa nội dung.

Approve:
  Reviewer xem snapshot V7; ghi approval(requestId, V7, H7).

Execute:
  Chỉ sử dụng nội dung V7 nếu request vẫn V7/H7
  và approval current ACTIVE, chưa expiry/revoke.

Sửa nội dung:
  Phải mở yêu cầu/phiên bản mới; approval V7 không áp sang V8.
```

Không cho request `PATCH /payouts/PAY-042` cập nhật snapshot sau khi `state=APPROVED`. Nếu có workflow chỉnh sửa, transition phải **vô hiệu approval cũ trong cùng transaction** và đưa về trạng thái cần duyệt.

### 8.3. Approval transaction và optimistic concurrency

Pseudo-SQL cho một bước duyệt:

```sql
BEGIN;

-- Service đã kiểm tra session/MFA/reviewer action,
-- ticket, SoD, hạn mức và resource scope trước đó.
-- Tải request cùng transaction và khóa bản ghi.
SELECT *
FROM payout_requests
WHERE request_id = :request_id
  AND tenant_id = :verified_tenant_id
FOR UPDATE;

-- Chỉ tiếp tục nếu:
--   state = PENDING_APPROVAL
--   requester_id <> verified_reviewer_id
--   snapshot_version, digest khớp nội dung reviewer đã thấy
--   policy/role/approval rules hiện hành hợp lệ

INSERT INTO payout_approvals (
  approval_id, request_id, reviewer_id, tenant_id,
  approved_snapshot_version, approved_snapshot_digest,
  approved_at, expires_at, state, policy_version
) VALUES (
  :generated_approval_id, :request_id, :verified_reviewer_id,
  :verified_tenant_id, :snapshot_version, :snapshot_digest,
  CURRENT_TIMESTAMP, :server_expires_at, 'ACTIVE', :policy_version
);

UPDATE payout_requests
SET state = 'APPROVED', row_version = row_version + 1
WHERE request_id = :request_id
  AND tenant_id = :verified_tenant_id
  AND state = 'PENDING_APPROVAL'
  AND snapshot_version = :snapshot_version
  AND snapshot_digest = :snapshot_digest
  AND row_version = :expected_row_version;

-- COMMIT chỉ khi UPDATE đúng 1 row và toàn bộ business checks đạt.
COMMIT;
```

**Đây là quy trình minh họa, không phải SQL script an toàn để chạy nguyên xi.** App phải kiểm tra số hàng `UPDATE` và **ROLLBACK nếu bằng 0**, trước COMMIT. PIP có thể phải dùng lock/version/epoch cho permission reviewer và chính sách để tránh race giữa revoke và approve. Việc đặt giá trị `:verified_reviewer_id` từ session không thay SoD check.

### 8.4. Conditional execution phải khớp approval với snapshot hiện tại

Một bước execution có thể chuyển state một lần qua CAS:

```sql
UPDATE payout_requests p
SET state = 'DISPATCH_PENDING',
    row_version = p.row_version + 1
WHERE p.request_id = :request_id
  AND p.tenant_id = :verified_tenant_id
  AND p.state = 'APPROVED'
  AND p.row_version = :expected_row_version
  AND EXISTS (
    SELECT 1
    FROM payout_approvals a
    WHERE a.request_id = p.request_id
      AND a.tenant_id = p.tenant_id
      AND a.reviewer_id <> p.requester_id
      AND a.approved_snapshot_version = p.snapshot_version
      AND a.approved_snapshot_digest = p.snapshot_digest
      AND a.state = 'ACTIVE'
      AND a.expires_at > CURRENT_TIMESTAMP
  )
RETURNING p.request_id, p.snapshot_digest, p.row_version;
```

Lệnh này cho thấy **ràng buộc nội dung phê duyệt tại điểm sử dụng**. Nó vẫn **chưa đủ** nếu quyền của reviewer/executor bị revoke mà policy không được kiểm tra nhất quán, hoặc có nhiều approval ACTIVE ngoài mong đợi, hoặc worker được phép thực thi sai tenant. Với thao tác rất nhạy cảm, cần lock/epoch và kiểm tra permission/service identity, approval uniqueness/consumption cũng như external-provider state trong transaction tương ứng.

Không coi `EXISTS (...)` là hàng rào đơn nhất cho mọi race giữa revoke approval và execution: isolation level, việc khóa các hàng liên quan và contract revocation phải được phân tích rõ.

### 8.5. Tạo execution ledger/outbox trong cùng transaction

```text
BEGIN
  lock/validate immutable request, approval, current authorization
  conditionally transition state -> DISPATCH_PENDING
  INSERT execution ledger (unique requestId/idempotencyKey)
  INSERT outbox event with verified snapshot fields
  audit transaction decision/commit reference
COMMIT

Separate dispatcher:
  reload current job and permitted destination
  send with stable idempotency key to external provider
  persist provider result and reconcile ambiguous timeouts
```

Nếu rollback, **không được có outbox sẵn sàng dispatch**. Nếu request timeout sau khi DB đã commit, retry phải dùng same request/idempotency semantics, không tạo một payment mới. Unique constraint và CAS giúp chặn xử lý trùng **trong database**, nhưng không tự tạo exactly-once semantics cho hệ thống thanh toán bên ngoài.

### 8.6. Idempotency khác nonce của intent proof

| Cơ chế | Vai trò | Ví dụ |
| --- | --- | --- |
| `nonce`/single-use proof | Chặn dùng một bằng chứng xác nhận nhiều lần | Một confirm proof chỉ tiêu thụ một lần |
| `idempotency_key` | Cho retry cùng business operation không nhân đôi side effect | `payout:PAY-042:execute` |
| `request_id` | Định danh resource high-risk command | `PAY-042` |
| `snapshot_version` | Chứng minh nội dung hiện hành giống nội dung đã review | V7 |
| `row_version` | Phát hiện concurrent mutation/transition | 12 |
| `approval_id` | Tham chiếu quyết định reviewer | APR-900 |

Không tái sinh một `idempotency_key` ngẫu nhiên cho mỗi retry của **cùng một payout**, vì nó có thể khiến provider coi đó là nhiều operation khác nhau. Ngược lại, đừng reuse cùng idempotency key cho hai giao dịch business độc lập khác nội dung; phải kiểm tra request fingerprint.

## 9. TOCTOU: nội dung hoặc quyền có thể đổi sau khi kiểm tra

### 9.1. Time-of-check vs time-of-use

```text
t1: Lan tạo PAY-042 với amount=25m, beneficiary=B1.
t2: Bình duyệt snapshot H1, role/SoD hợp lệ.
t3: Beneficiary B1 bị khóa; limit policy bị thu hẹp.
t4: Worker xử lý job theo kết quả ở t2.

Nếu policy hiện tại yêu cầu B1 active/limit phù hợp tại t4:
  Worker phải DENY hoặc đưa job vào review.
```

**Hash snapshot không giải quyết biến động bên ngoài snapshot**: trạng thái tài khoản nhận, hạn mức, legal hold, sanctions screening, tenant suspension, MFA/approval revoke hoặc policy version có thể thay đổi. Cần định nghĩa thuộc tính nào **đóng băng như intent** và thuộc tính nào **phải kiểm tra lại trước commit**.

### 9.2. Ba mức dữ liệu và thời điểm kiểm tra

| Dữ liệu | Quy tắc đề xuất | Tại sao |
| --- | --- | --- |
| Amount, currency, beneficiary, source, purpose | **Bất biến sau submit**, bind với approval | Không cho duyệt A/chạy B |
| Reviewer identity, MFA, SoD, approval grant | Verify lúc duyệt, theo policy revoke verify lại khi thực thi | Approval không vô hạn |
| Account status, balance, legal hold, policy limits | Tái kiểm tra tại điểm commit/dispatch phù hợp | Thế giới nghiệp vụ có thể đổi |
| Resource version/approval state | CAS/lock trong transaction | Tránh hai actor cùng đổi state |
| External provider result | Idempotency + đối soát | DB commit không bảo đảm side effect ngoài DB exactly once |

“Tái kiểm tra” không nhất thiết là gọi API PIP bất kỳ trước transaction rồi tin kết quả trong nhiều phút; phải chọn **consistency contract** và cơ chế lock/epoch tương ứng.

### 9.3. Role/approval bị thu hồi giữa hai request

Nếu Lan bị mất quyền tạo payout sau khi gửi request nhưng trước khi reviewer duyệt, workflow cần quy tắc: hủy request, buộc review lại hoặc tiếp tục do business owner đã cấp quyền riêng? **Không được ngầm chọn một đáp án** dựa vào JWT cũ. Với approval của Bình hoặc quyền executor bị revoke trước dispatch, high-risk policy thường đòi **fail closed và reapproval**.

Một authorization check trước commit cần tính đến:

- Version quyền member/role hoặc policy epoch hiện hành.
- Tình trạng tenant active/suspended.
- Approval state, expiry, reviewer/actor identity binding.
- Snapshot digest và resource version.
- Những điều kiện phụ thuộc external service có timeout/fail closed.

Nếu policy yêu cầu revoke có hiệu lực ngay, phải có cơ chế ngăn commit dựa trên snapshot cũ; **không chỉ dựa vào TTL cache** hoặc `expectedResourceVersion` khi role nằm ở bảng khác.

### 9.4. Transaction không bao phủ thế giới bên ngoài

Một DB transaction có thể đảm bảo nguyên tử khi cập nhật `payout_requests`, `payout_executions` và `payout_outbox`. Nó không tự rollback được lệnh chuyển tiền sau khi external payment gateway đã xác nhận. Cần:

1. Outbox/dispatcher với **idempotency key ổn định**.
2. Provider API có chức năng trạng thái, reconciliation và giới hạn retry.
3. Quản lý outcome `PENDING/CONFIRMED/UNKNOWN/FAILED`; không giả định timeout == chưa thanh toán.
4. Cơ chế bù trừ qua **business command mới** có approval/authorization nếu cần.
5. Không thực hiện transfer lần thứ hai chỉ vì worker không thấy response đầu tiên.

**Anti-tampering bảo vệ nội dung sẽ được gửi**, còn tính an toàn vận hành cần thêm phân biệt trạng thái idempotency và kết quả thực.

## 10. Bảo vệ API, URL, session và các ranh giới web

### 10.1. BOLA/IDOR và đổi ID trong đường dẫn

Khi client gọi:

```http
POST /tenants/T1/payouts/PAY-042/approve HTTP/1.1
Authorization: Bearer <valid-token>
Content-Type: application/json

{"expectedVersion":7}
```

server không được coi `tenant=T1` và `payout=PAY-042` là hai giá trị đáng tin chỉ vì chúng nằm trong URL. Cần:

1. Xác minh token/session dành cho API đúng issuer/audience/expiry.
2. Nạp request PAY-042 trong **tenant được xác minh** bằng query scope.
3. Xác minh reviewer có `payout:approve` ở T1, đúng action/resource và chưa tự duyệt.
4. Đối chiếu expected version/snapshot với nội dung reviewer đã xem.
5. Kiểm tra trạng thái, deadline, MFA/SoD, policy và approval uniqueness.
6. Thực thi transition bằng CAS/transaction; audit trước/sau theo contract.

Việc thay `PAY-042` bằng ID đoán được của T2 phải bị chặn **bất kể token có chữ ký hợp lệ**. Đây là sự kết hợp của **integrity binding** và **object-level authorization**.

### 10.2. CSRF khác tampering

Với ứng dụng dùng **cookie session tự đính kèm**, một trang ngoài có thể khiến browser gửi request state-changing trong phạm vi cookie policy cho phép. Do đó, các endpoint tạo/duyệt/thực thi high-risk action cần **CSRF protection** phù hợp (CSRF token gắn session, Origin/Fetch Metadata, SameSite theo kiến trúc) cùng quyền nghiệp vụ.

Một request có **CSRF token đúng** vẫn có thể chứa `amount` bị sửa hoặc ID object khác; CSRF không thay strict schema, snapshot/approval binding. Ngược lại, một body có HMAC đúng không miễn CSRF nếu nó được gửi qua cookie session và không có bằng chứng request provenance phù hợp.

Với API **bearer-only** không nhận ambient credential và client chủ động đặt `Authorization` header, CSRF cổ điển có threat model khác; vẫn phải chống bearer token theft, XSS, replay, BOLA/BFLA và token substitution.

### 10.3. Signed URL và pre-signed artifact

Một số high-risk operation phát URL tải file export hoặc upload artifact, ví dụ:

```text
https://files.example.test/export/EXP-42?expires=...&sig=...
```

Chữ ký cần bảo vệ **object key, tenant/resource scope, HTTP method, expiry, audience/purpose, disposition/constraints cần thiết** theo profile. Không ký `expires` mà bỏ `objectKey`, hoặc chỉ ký path nhưng để query parameter `format=full-private` không được bảo vệ rồi thay đổi nội dung xuất ra.

Lưu ý: pre-signed URL thông thường có tính chất **bearer capability**. Ai lấy được URL hợp lệ có thể dùng nó trong thời hạn, trừ khi có cơ chế ràng buộc bổ sung. Nên có TTL ngắn, tránh log/share URL, kiểm soát grant/export permission **trước khi cấp**, cân nhắc revoke artifact/access khi cần và bảo đảm storage/CDN không trả file của tenant khác.

### 10.4. Chống parameter pollution và parser ambiguity

Các dạng input cần test:

```text
amountMinor=25000000&amountMinor=250000000
tenantId=T1&tenantId=T2
/tenants/T1/../T2/payouts
Content-Type: application/json
Body: {"amountMinor":25000000,"amountMinor":250000000}
```

Nếu gateway, framework, validator và service có **cách chọn giá trị đầu/cuối khác nhau**, một tầng có thể kiểm tra A trong khi tầng sau thực thi B. Hãy dùng **một parser được kiểm soát**, từ chối duplicate sensitive parameters, canonicalize resource identifiers, validate content-type/body size và chỉ xác định action từ server route.

Với request ký nguyên byte, proxy thay content encoding/whitespace có thể làm signature không khớp; nếu ký nội dung đã parse, phải bảo đảm mọi tầng hiểu **cùng canonical semantics**. Không ký dạng A rồi thực thi dạng B.

### 10.5. Chống mass assignment và object mutation không cần thiết

Một API nhận patch object tổng quát:

```ts
// SAI: phép merge cho client sửa mọi thuộc tính nội bộ.
await repository.save({ ...existingPayout, ...req.body });
```

có thể vô tình ghi `approvedBy`, `tenantId`, `state`, `riskScore`, `amountMinor` sau approval. Thay bằng **operation-specific DTO/field allowlist**: draft update khác submit, approve và execute; mỗi action có PEP riêng. Với PATCH có field trái quyền, policy minh họa nên reject toàn bộ để tránh partial write.

### 10.6. Confused deputy từ API gateway đến downstream

Gateway có thể xác thực JWT nhưng **không nắm business context**. Downstream service không được tin header `X-Actor-Id`, `X-Approved-By` hoặc `X-Tenant-Id` do request ngoài tự khai. Nếu proxy truyền verified context, cần strip header client, bảo vệ provenance bằng service authentication/mTLS hoặc credential nội bộ được thiết kế an toàn; phía nhận còn phải xét action/resource.

Một payment service có quyền kỹ thuật gọi payment provider có thể trở thành **confused deputy** nếu chấp nhận `approved=true` từ các service tùy ý. Giới hạn API nội bộ theo caller identity, purpose, tenant, operation và job state.

## 11. Worker, queue, event và webhook: chống sửa đổi xuyên hệ thống

### 11.1. Queue message chỉ nên mang tham chiếu và version

Thay vì gửi cả nội dung đã duyệt trong message:

```json
{
  "jobId": "JOB-777",
  "requestId": "PAY-042",
  "expectedSnapshotVersion": 7
}
```

Worker nên tải lại **request, approval, permissions và immutable snapshot từ trusted store**, xác minh tenant/resource/purpose/expiry/version rồi tạo outbox/external request có idempotency. Cờ `authorized=true`, `approvedBy=...` hoặc chữ ký do một producer không đáng tin phát không thay PEP.

### 11.2. Xác minh producer và event integrity

Khi một event được publish:

| Câu hỏi | Kiểm soát |
| --- | --- |
| Service nào phát event? | Broker service identity, topic ACL, producer authentication |
| Event type được phép? | Schema registry/allowlist và policy publish |
| Tenant/resource của event đúng không? | Provenance từ state server, integrity envelope |
| Event có bị sửa sau publish? | Trusted broker/store, digest bảo vệ, MAC/signature nếu vượt trust boundary |
| Event có bị phát lại/trùng? | Event ID, consumer-scoped dedupe/idempotency |
| Consumer được tạo side effect này không? | Consumer PEP, mode/destination/operation policy |

Một `payloadDigest` nằm cùng message **không chứng minh nguồn** nếu attacker có thể thay payload và tính lại digest. Cần event store/transport đáng tin hoặc MAC/signature từ bên được quyền phát, kèm bảo vệ key.

### 11.3. Lịch sử hợp lệ khác quyền thực thi mới

Nếu event `PayoutApproved` được lưu ở t1 và replay ở t2 để dựng lại báo cáo, nó có thể là **fact lịch sử**. Nhưng consumer không được chuyển fact đó thành command chuyển tiền **lần nữa**. Sử dụng replay mode rõ, side-effect allowlist, idempotency ledger và permission tại điểm thực thi.

Một actor bị thu hồi role sau event không xóa fact lịch sử; đồng thời event lịch sử chứa `originalActorId` hoặc `originalDecision=PERMIT` **không cấp quyền hiện hành** cho worker.

### 11.4. Webhook xác thực chữ ký vẫn cần business authorization

Webhook có thể được bảo vệ bằng MAC/chữ ký trên **raw body + timestamp** theo provider-specific protocol. Server phải:

1. Xác minh đúng signing secret/public key của provider được cấu hình.
2. Kiểm tra signature trên **đúng representation** mà provider quy định; tránh parser biến đổi body trước verification.
3. Kiểm tra timestamp/replay window và event ID duplicate theo hợp đồng.
4. Xác minh event type, destination/account mapping và tenant/resource ownership tại server.
5. Không thực thi high-risk command chỉ dựa vào một field `status=approved` trong JSON.
6. Audit decision và side effect thực, xử lý retry/idempotency.

Một webhook payment status hợp lệ có thể xác nhận kết quả của **đúng payment operation đã tạo**, không tự được chỉ thị chuyển tiền khác. Không cho provider callback ghi tùy ý `tenantId` hoặc `role`.

### 11.5. Message signature không tự chống replay

Nếu attacker sao chép nguyên message đã ký, MAC vẫn đúng. Phải kết hợp:

```text
signature valid
AND purpose/audience/tenant/resource matching
AND timestamp/expiry valid
AND event/nonce not previously consumed
AND current job/action authorization valid
AND idempotent effect guard active
```

Với delivery at-least-once, một message hợp lệ có thể được giao nhiều lần **bởi chính broker**. Dedupe không chỉ là chống attacker; nó là yêu cầu ổn định vận hành.

### 11.6. Outbox và retry không được làm thay nội dung approved

Dispatcher phải sử dụng snapshot đã được bind vào approval, không tải “beneficiary hiện tại” từ một bảng không đồng bộ rồi tự thay người nhận. Nếu beneficiary đã khóa/chưa đáp ứng policy, **chặn hoặc đưa về reapproval**, không chuyển sang beneficiary khác mà không có quyết định mới.

Khi payment provider timeout, dispatcher cần tra trạng thái bằng operation ID/idempotency key. **Không sửa amount hay recipient giữa các lần retry** của cùng operation, vì như vậy một retry trở thành giao dịch khác.

## 12. Audit tamper-evidence: phát hiện thay đổi trái phép sau sự kiện

High-risk action cần hai năng lực khác nhau:

- **Prevention tại PEP:** ngăn lệnh trái quyền hoặc sai snapshot trước side effect.
- **Evidence sau commit:** giúp kiểm toán phát hiện sự kiện quyết định/kết quả bị sửa hoặc xóa.

Audit trail đáng tin không được dựa hoàn toàn vào log do cùng actor bị nghi ngờ có thể tùy ý chỉnh sửa.

### 12.1. Event audit cần ghi những gì?

```json
{
  "event": "high_risk.payout_execution",
  "requestId": "PAY-042",
  "tenantId": "T1",
  "requesterId": "usr_lan",
  "reviewerId": "usr_binh",
  "executorServiceId": "svc_payout_worker",
  "action": "payout:execute-approved",
  "snapshotVersion": 7,
  "snapshotDigestRef": "sha256-ref-042",
  "approvalId": "APR-900",
  "policyVersion": "payout-policy-v7",
  "authorizationDecision": "PERMIT",
  "resourceVersion": 12,
  "idempotencyRef": "op-001",
  "executionResult": "DISPATCH_PENDING",
  "externalProviderResult": "NOT_YET_KNOWN"
}
```

Đây là event **minh họa**. Audit cần cho thấy *người tạo*, *người duyệt*, *service thực thi*, *nội dung/version được quyết định*, *policy*, *thời gian* và **trạng thái side effect thực**. Không ghi password, MFA code, bearer token, session cookie, signing key, số tài khoản đầy đủ hoặc dữ liệu nhạy cảm không cần thiết.

### 12.2. Hash chaining giúp phát hiện nhưng có giới hạn

Một hệ thống audit có thể lưu các bản ghi theo chuỗi:

```text
recordHash[n] =
  SHA256(
    domainSeparator ||
    recordHash[n-1] ||
    canonicalAuditRecord[n]
  )
```

Sửa một bản ghi ở giữa làm thay đổi hash của bản ghi ấy và các bản ghi sau, **nếu người kiểm tra có một anchor/hash đáng tin từ trước để đối chiếu**. Nếu attacker có thể sửa toàn bộ chuỗi và tự tính lại hash, **hash chaining không đủ**. Cần lưu anchor định kỳ ở hệ thống độc lập/WORM/immutable log, kiểm soát quyền ghi/xóa, timestamp và giám sát mất event.

Hash cũng **không chứng minh nội dung sự kiện là đúng** ngay từ đầu: nếu service ghi `COMMITTED` khi giao dịch chưa commit, hash chỉ bảo vệ một bản ghi sai. Audit phải gắn với transaction/outbox và reconciliation.

### 12.3. Không dùng audit làm chốt chặn duy nhất

Nếu role assignment trái quyền được commit rồi hệ thống mới gửi alert “tham số bị sửa”, thiệt hại đã xảy ra. Integrity check, policy, snapshot/CAS và hard denial phải nằm **trước** thao tác hoặc tại commit. Audit phục vụ **phát hiện, giải trình và điều tra**, không thay enforcement.

### 12.4. Phát hiện dấu hiệu tampering

Theo dõi các pattern:

- Snapshot digest đổi nhưng approval không bị hủy.
- Có payment execution khi `approval.status != ACTIVE`.
- Reviewer trùng requester hoặc không còn permission.
- Request nhiều lần thay beneficiary ngay trước/sau approval.
- Request cùng ID nhưng amount/destination khác.
- Worker gửi amount khác outbox snapshot, hoặc idempotency key trùng với payload khác.
- Invalid HMAC/signature tăng, nonce bị dùng lại, link bị đổi path/tenant.
- Hành động từ tenant khác, session bị revoke hoặc service credential lạ.
- Audit event thiếu, chain anchor không khớp, số outbox/ledger không cân với external provider result.

Phản ứng phù hợp là chặn/đưa vào review, thu hồi grant/key khi cần, bảo toàn bằng chứng và đối soát state; không âm thầm “sửa giúp” request đã được duyệt thành nội dung mới.

## 13. Ma trận kiểm thử anti-tampering cho high-risk action

Kiểm thử phải chứng minh cả **integrity**, **authorization** và **side effect**. Một API trả `403` sau khi đã đẩy job hoặc phát payment instruction là **thất bại enforcement**, dù response đúng format.

| Nhóm | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Authentication | Không có session/access token | **DENY**, không tạo request |
| Authentication | Token giả, hết hạn, sai audience | **DENY** trước business operation |
| Session | Session requester bị revoke | **DENY** dù intent proof chưa hết hạn |
| Actor binding | Intent token của Lan được Bình trình lại | **DENY** nếu proof bind Lan/session |
| Tenant | Lan chỉ thuộc T1 gửi `tenantId=T2` | **DENY**, không truy cập T2 |
| Tenant | Thay `T1` trong route thành `T2` | **DENY** theo object/tenant policy |
| Tenant | Source account thuộc T2, request ở T1 | **DENY** resource scope |
| Tenant | Beneficiary không thuộc scope được phép | **DENY** theo business policy |
| Function-level | Viewer gọi `payout:approve` | **DENY** dù có intent token |
| Object-level | Approver đúng role nhưng request nằm ngoài scope | **DENY** |
| Field-level | Body thêm `approvedBy`, `state`, `isAdmin` | Strict parser reject |
| Field-level | Body thêm `feeOverride` hoặc `riskApproved` | Không ghi được field trái quyền |
| Hidden field | Sửa `amount`, `beneficiary` trong HTML form | Server re-validate và bind snapshot |
| Query parameter | Dùng duplicate `tenantId`/`amount` | Reject parser ambiguity |
| JSON | Duplicate key `amountMinor` | Strict parser reject |
| JSON | Số tiền dạng string, âm, floating-point, overflow | Reject theo schema |
| JSON | Unknown currency hoặc field | Reject |
| JSON | Payload lớn bất thường | Request size limit |
| Canonical | Hai thứ tự key tương đương | Cùng semantics/canonical representation |
| Canonical | Unicode confusable/normalization không thống nhất | Reject/normalize theo contract |
| Canonical | Encoded path dẫn tới resource khác | Resolve canonical ID và scope |
| Integrity | Sửa 1 byte của token đã ký | MAC/signature invalid |
| Integrity | Chỉ SHA-256 do client tự tính | Không được coi như authenticity |
| Integrity | Token dùng key không tin cậy | **DENY** |
| Integrity | Token dùng thuật toán ngoài allowlist | **DENY** |
| Integrity | Token dùng `purpose` khác | **DENY** |
| Integrity | Token ký cho endpoint confirm dùng ở approve | **DENY** |
| Integrity | Token ký T1 nhưng request T2 | **DENY** |
| Integrity | Token ký PAY-042 nhưng request PAY-043 | **DENY** |
| Integrity | Token ký version V7 nhưng DB ở V8 | **DENY** |
| Integrity | Token HMAC đúng nhưng thiếu role hiện hành | **DENY** |
| Integrity | Secret/token xuất hiện trong log | Redaction test fail nếu có |
| Key rotation | Token ký bằng key đã revoke | **DENY** theo key policy |
| Expiry | Time == expiresAtMs | **DENY** |
| Expiry | Time trước not-before (nếu profile có) | **DENY** |
| Nonce | Token đã xác nhận trước đó được gửi lại | Một transition; retry an toàn |
| Nonce | Hai request đồng thời cùng nonce | Atomic single-use/CAS |
| Approval | Requester tự approve | **DENY** SoD |
| Approval | Reviewer T2 duyệt T1 | **DENY** |
| Approval | Reviewer role vừa bị revoke | **DENY** theo revocation contract |
| Approval | Reviewer thiếu MFA mới | **DENY/STEP-UP** |
| Approval | Reviewer duyệt snapshot H1, execution thấy H2 | **DENY/reapproval** |
| Approval | Approval tồn tại nhưng `REVOKED` | **DENY** |
| Approval | Approval hết hạn | **DENY** |
| Approval | Approval được dùng cho request khác | **DENY** |
| Approval | Approver đổi beneficiary sau khi duyệt | Vô hiệu approval cũ, yêu cầu version mới |
| Approval | Policy version mới giảm hạn mức | Re-evaluate/deny theo policy current |
| Command state | Trả về DRAFT nhưng đã có approval ở DB | Test state machine consistency |
| Command state | Hai reviewer duyệt đồng thời | CAS/unique rules bảo đảm trạng thái hợp lệ |
| Command state | Request đã COMPLETED được chạy lại | Không tạo payout mới |
| TOCTOU | Source account bị khóa sau approval | Chặn dispatch theo current state |
| TOCTOU | Beneficiary đổi/không còn active | Reapproval hoặc fail closed |
| TOCTOU | User role bị revoke giữa check và commit | Version/lock/epoch chặn theo contract |
| TOCTOU | Tenant bị suspend giữa check và commit | **DENY** theo policy |
| TOCTOU | Data/approval status đổi trong transaction khác | CAS/lock/consistent recheck |
| Worker | Queue có `approved=true` tự khai | Không tin cờ từ payload |
| Worker | Job ID đúng nhưng expectedVersion cũ | **DENY/reload** |
| Worker | Service token staging gọi production | **DENY** môi trường/service IAM |
| Worker | Worker publish tới topic/payment account khác | **DENY** destination scope |
| Worker | Job có intent signature đúng nhưng permission worker bị revoke | **DENY** |
| Worker | Queue duplicate delivery cùng job | Một side effect business |
| External | Provider timeout sau khi đã chuyển tiền | Reconcile; không tạo lệnh mới |
| External | Retry với cùng key nhưng khác amount | Reject fingerprint mismatch |
| External | Hai worker chạy đồng thời | Ledger/outbox/CAS ngăn duplicate |
| External | Lỗi sau DB commit nhưng trước HTTP response | Retry idempotent, audit đúng |
| External | Outbox event bị sửa giữa DB và dispatch | Integrity/reload snapshot chặn |
| Web | Cookie session có role hợp lệ nhưng thiếu CSRF proof | **DENY** cho route cookie-authenticated |
| Web | CSRF proof đúng nhưng amount khác approved | **DENY** |
| Web | Token bearer hợp lệ trên object khác tenant | **DENY** BOLA |
| Signed URL | Thay path hoặc object key | Signature/resource check thất bại |
| Signed URL | Link export hết TTL hoặc bị revoke | Không được truy cập artifact |
| Webhook | Provider signature sai | **DENY**, không đổi payment state |
| Webhook | Event ID đã xử lý, gửi lại | Dedupe theo contract |
| Webhook | Signature đúng nhưng account mapping T2 | **DENY** tenant/resource mismatch |
| Audit | Người tạo/duyệt/worker bị ghi chung một actor | Test phát hiện attribution sai |
| Audit | State báo COMMITTED dù DB rollback | Audit phải phản ánh kết quả thực |
| Audit | Audit chain bị sửa nhưng hash tự tính lại | External anchor phát hiện |
| Dependency | PIP/approval store timeout | **Fail closed** |
| Dependency | Signer/KMS không sẵn sàng | Không tạo proof giả/không mở quyền |
| Dependency | Audit bắt buộc không lưu được | Không commit trái contract; transaction/outbox |
| Exception | Catch lỗi policy rồi fallback `allow=true` | Test phải thất bại, sửa thành deny |

### 13.1. Kiểm thử theo hai hướng

**Positive test:** requester T1 hợp lệ tạo PAY-042, reviewer độc lập T1 có role/MFA mới duyệt **đúng snapshot**, worker có service permission, beneficiary active và payout chưa thực thi. Kết quả có thể chuyển `DISPATCH_PENDING` một lần, outbox mang đúng nội dung.

**Negative test:** thay **một trường quan trọng ở mỗi lần thử** — amount, beneficiary, tenant, actor, approval ID, version, nonce, purpose, expiry, worker destination hoặc idempotency key — rồi chứng minh không có side effect mới. Trường hợp payload có chữ ký đúng nhưng role bị thu hồi cũng phải bị chặn.

### 13.2. Unit test cho integrity proof và business decision

```ts
// Pseudocode test runner, không phải test file chạy độc lập.
const proof = issueIntentProof(serverClaims, testHmacKey);
const verified = decodeAndVerifyIntentProof(proof, testHmacKey);
expect(verified.requestId).toBe("PAY-042");
expect(verified.tenantId).toBe("T1");

// Sửa byte thật trong payload, giữ nguyên MAC của thông điệp cũ.
const [prefix, encodedBody, originalMac] = proof.split(".");
const changedBody = Buffer.from(encodedBody, "base64url");
changedBody[4] ^= 0x01;
const tampered = [
  prefix, changedBody.toString("base64url"), originalMac
].join(".");
expect(() => decodeAndVerifyIntentProof(tampered, testHmacKey))
  .toThrow();

const wrongKey = randomTestKey();
expect(() => decodeAndVerifyIntentProof(proof, wrongKey))
  .toThrow();

// Kiểm tra quan trọng: signature hợp lệ vẫn không phải
// quyền approve/execute theo chính sách hiện hành.
await expect(approveAsRequester(proof)).rejects.toThrow();
await expect(executeAfterApprovalRevoked(proof)).rejects.toThrow();
```

**Cảnh báo testing:** sửa ký tự cuối của Base64URL có thể, với một số encoding không canonical, không đổi byte giải mã. Test ở trên sửa **byte thực trong payload có MAC** để chắc chắn thông điệp thay đổi; đồng thời phải kiểm thử Base64URL canonical encoding để không có biểu diễn thay thế bất ngờ.

### 13.3. Integration test kiểm tra side effect thực

```ts
// Mã giả kiểm thử qua API + DB + queue + mock payment provider.
const beforeProviderCalls = paymentProviderSpy.callCount();
const beforeLedger = await ledger.readByRequest("PAY-042");
const beforeOutbox = await outbox.listForRequest("PAY-042");

const result = await apiAs("usr_lan").post(
  "/tenants/T1/payouts/PAY-042/execute",
  { amountMinor: 250000000, approvedBy: "usr_binh" }
);

expect([400, 403, 409]).toContain(result.status);
expect(await ledger.readByRequest("PAY-042")).toEqual(beforeLedger);
expect(await outbox.listForRequest("PAY-042")).toEqual(beforeOutbox);
expect(paymentProviderSpy.callCount()).toBe(beforeProviderCalls);
```

Request `execute` trực tiếp do requester gửi trong ví dụ này trái workflow; kết quả mong đợi là **không đổi trạng thái**. Với action hợp lệ, kiểm tra payment provider spy chỉ nhận **một operation cùng snapshot**, kể cả khi có retry hoặc queue delivery trùng.

### 13.4. Kiểm thử thời gian và độ tươi

Nếu intent proof hết hạn lúc 10:00:00 UTC:

| Thời điểm server | Kỳ vọng |
| --- | --- |
| 09:59:59.999 | Có thể còn hiệu lực, vẫn cần permission |
| 10:00:00.000 | **Hết hạn** |
| 10:00:00.001 | **Hết hạn** |

Không dùng `Date.now()` lấy từ client làm current time. Nếu thư viện JWT/identity có một clock skew tolerance riêng, đừng tự kéo dài approval/business lease quá hạn theo tolerance ấy. Kiểm thử timestamp/đơn vị giây–mili-giây, đồng hồ ở service khác nhau và policy hết hạn trong lúc transaction/dispatch.

### 13.5. Fuzzing và property-based tests

Những thuộc tính hữu ích:

- Thay bất kỳ field có ý nghĩa bảo mật ngoài approved snapshot → **không thể dẫn tới execution thành công** mà không reapproval.
- Với cùng request ID/idempotency key, số side effect business được commit không lớn hơn một theo contract.
- Mọi payout `COMPLETED` có approval đúng request/tenant/snapshot/version/reviewer SoD.
- Không có request từ T1 gây external transfer từ tài khoản thuộc T2.
- Không có effect phát sinh sau khi job/approval bị revoke theo mốc hiệu lực đã cam kết.
- Mọi audit event `COMMITTED` có thể đối chiếu transaction/outbox/provider result phù hợp.

Fuzz input với unknown/duplicate fields, Unicode, percent encoding, amount boundaries, expired proof, revoked roles, concurrent approvers, duplicate queue messages và DB timeouts. Với distributed transaction, dùng fault injection ở các điểm **sau insert ledger, trước outbox, sau outbox, trước external call, sau external call, trước ghi ack** để phát hiện trạng thái không nhất quán.

## 14. Bài tập tình huống và lời giải

Một hệ thống T1 có workflow:

```text
1. Lan submit PAY-042: amount=25m VND, beneficiary=B1.
2. Server lưu snapshot V7, digest H7.
3. Bình xem và approve request V7/H7.
4. Queue chứa jobId=J42; worker reload DB trước dispatch.
5. Provider chuyển tiền theo một idempotency key cố định.
```

Tại thời điểm thực thi, hệ thống nhận các tình huống:

- **A:** Client gửi `amountMinor=250000000` nhưng đính kèm proof H7.
- **B:** Dữ liệu snapshot trong DB bị sửa thành beneficiary B2, digest hiện hành H8, approval vẫn là H7.
- **C:** Request vẫn V7/H7 nhưng Bình bị revoke `payout_approver` trước dispatch.
- **D:** Worker nhận lại cùng queue message sau khi provider đã xác nhận.
- **E:** Người ngoài có pre-signed URL tải báo cáo PAY-042, nhưng URL đã hết hạn.
- **F:** User T2 đoán được ID PAY-042 và gửi approval ID hợp lệ của một request khác.

**Câu hỏi:**

1. Tại sao HMAC H7 không cho phép A được chạy?
2. B phải xử lý thế nào để không “duyệt A, chạy B”?
3. C có được phép nếu H7 vẫn khớp không?
4. D phải dùng điều kiện nào để tránh chuyển tiền lần hai?
5. E cần kiểm tra những gì?
6. F cần kiểm soát tại đâu?
7. Nếu actor được cấp quyền nhưng tampering check lỗi timeout, có nên cho qua để tránh chậm hệ thống không?

**Lời giải:**

1. HMAC (nếu bao trùm amount/command digest đúng) bảo vệ **snapshot H7**, không cho client sửa amount và vẫn dùng proof cũ. API cũng không nên lấy amount từ body ở bước execute: phải dùng snapshot server-authoritative.
2. **DENY và đưa về reapproval**. Worker phải so `approvedDigest=H7` với `currentDigest=H8`, không dùng approval cũ. Nếu thay đổi hợp lệ, tạo version mới, hủy approval cũ và áp lại workflow.
3. Không tự động. H7 chứng minh content chưa đổi, còn quyền approver hiện hành/revocation policy là câu hỏi khác. Nếu yêu cầu thu hồi có hiệu lực trước dispatch, **DENY/review lại**.
4. Giữ **idempotency key của cùng business operation**, ledger/unique constraint và reconcile provider outcome. Không phát payment mới chỉ vì broker giao lại message hoặc response trước bị timeout.
5. Verify signature, object key/scope, audience/purpose, expiry, grant/artifact state và các ràng buộc khác của signed URL. Link hợp lệ trong quá khứ không tự được kéo dài quyền.
6. Xác thực user T2, PEP kiểm tra tenant/resource/action/approval binding và worker DB scope. ID hoặc approval ID đúng định dạng không phải quyền.
7. **Không.** Fail closed: nếu không kiểm chứng được integrity hoặc permission bắt buộc, không tạo side effect. Trả lỗi thích hợp và audit sự cố, không sử dụng fallback `allow=true`.

### Bài thực hành: thiết kế một lệnh cấp quyền quản trị

Đổi bài toán từ payout thành `role:assign`:

```text
Requester: tenant admin xin cấp role "editor" cho user U trong T1.
Approver: security reviewer độc lập, có quyền cấp role trong T1.
Command: tenantId, targetUserId, requestedRole, scope, expiry,
         requesterId, policyVersion, resourceVersion.
Execution: IAM service áp thay đổi role chỉ khi approved snapshot
           chưa đổi và current permission/SoD còn hợp lệ.
```

Hãy tự trả lời: những field nào nằm trong snapshot, những field nào phải re-evaluate tại execution, signer/MAC có purpose binding gì, làm sao chặn requester đổi `editor` thành `tenant_admin`, và idempotency của role assignment được định nghĩa thế nào?

**Gợi ý:** permission ceiling quan trọng không kém signature. Nếu reviewer được phép duyệt `editor` nhưng không được cấp `tenant_admin`, một token ký chính xác cho `tenant_admin` cũng **không** tự tạo thẩm quyền.

## 15. Checklist triển khai anti-tampering và ghi nhớ

Để đưa một high-risk action vào production, hãy kiểm tra đầy đủ các nhóm sau.

### 15.1. Trước khi tạo yêu cầu

1. **Action tường minh:** API map `payout:create-request`, `payout:approve`, `payout:execute-approved` thành các operation khác nhau; endpoint mới mặc định không có quyền.
2. **Actor và tenant đáng tin:** subject từ authentication/IAM; membership, resource và tenant binding từ server, không dùng body/header làm grant.
3. **Schema nghiêm ngặt:** từ chối unknown/duplicate fields, kiểu sai, amount overflow, alias/encoding mơ hồ.
4. **Field permission:** requester chỉ được đề xuất những field đúng action; không cho sửa status, approval metadata, policy version.
5. **Business validation:** nguồn tiền, người nhận, trạng thái, hạn mức và object/tenant scope được kiểm tra.
6. **CSRF khi cần:** browser dùng cookie tự đính kèm phải có proof request phù hợp; bearer-only có threat model khác nhưng vẫn cần authz.

### 15.2. Khi submit và phê duyệt

7. **Immutable snapshot:** đóng băng toàn bộ field có ảnh hưởng nghĩa vụ/rủi ro, dùng version và digest canonical từ server.
8. **Approval binding:** reviewer thấy đúng snapshot; quyết định gắn request ID, tenant, action, digest, version và expiry.
9. **Separation of Duties:** requester không tự duyệt; reviewer có role, scope, hạn mức và independence phù hợp.
10. **Step-up assurance:** MFA mới hoặc transaction-specific confirmation khi policy yêu cầu; không dùng MFA như thay thế content binding.
11. **Thay nội dung phải reapproval:** approval cũ không có hiệu lực cho version/digest mới.
12. **MAC/chữ ký nếu dùng:** key server-only, purpose/audience/actor/tenant/resource binding, TTL, nonce, key rotation và strict canonicalization.

### 15.3. Khi thực thi

13. **Worker identity:** executor có service permission đúng tenant/job/destination, không tin cờ `approved=true` trong queue.
14. **Current policy:** recheck trạng thái resource, tenant suspension, reviewer grant/revocation, limit/risk theo consistency contract.
15. **CAS và transaction:** kiểm tra state/version/approval digest ngay tại commit, không dùng kết quả quá cũ.
16. **Chống replay:** nonce/single-use state không thể được tiêu thụ hai lần trong race.
17. **Idempotency:** một business operation có key ổn định, outbox/ledger và đối soát kết quả provider.
18. **Fail closed:** thiếu dữ liệu PIP, KMS lỗi, approval invalid hoặc policy không xác minh được thì không thực thi.

### 15.4. Sau khi commit

19. **Audit đúng nguồn:** tách requester, approver, executor; ghi digest/version, decision, idempotency, kết quả commit/provider thực.
20. **Không log secrets:** bearer token, cookie, signing key, MFA code, số tài khoản đầy đủ và dữ liệu nhạy cảm không cần thiết phải được redacted.
21. **Tamper-evident evidence:** có integrity protection cho audit/outbox, quản lý quyền xóa/sửa và anchor độc lập nếu dùng hash chain.
22. **Kiểm thử âm tính:** thử thay từng field, scope và thời điểm; assert **không có DB write/job/payment/email/webhook** ngoài quyền.
23. **Kiểm thử cạnh tranh:** reviewer/worker concurrent, approval revoke trước dispatch, provider timeout, queue duplicate và retry.
24. **Rà soát chính sách:** phiên bản policy, key rotation, quyền service, SoD, dữ liệu trong cache và tất cả entry point được kiểm tra định kỳ.

### 15.5. Những nhận định cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “User có token đăng nhập, nên payload đáng tin.” | Authentication không bảo đảm body, route hay field không bị sửa |
| “Có HMAC nghĩa là user được phép.” | HMAC kiểm tra nguồn/integrity theo key; còn cần RBAC/ABAC và SoD |
| “Reviewer bấm Approve tức là mọi giá trị tương lai đều được duyệt.” | Approval phải bind **đúng nội dung và version** |
| “MFA mới nên không cần kiểm tra beneficiary.” | MFA không chứng minh account/amount không bị tráo |
| “Digest giống nhau nên permission chắc còn.” | Role, grant, risk, resource state có thể đổi sau digest |
| “Hệ thống có idempotency nên không có tampering.” | Idempotency xử lý trùng, không xác minh actor, tenant hoặc nội dung |
| “Chữ ký trên queue bảo đảm không bị replay.” | Message ký vẫn có thể được phát lại; cần nonce/idempotency/current policy |
| “Đã ghi audit nên có thể chấp nhận rồi xử lý sau.” | Audit không thay chốt chặn trước side effect |
| “Client ẩn nút nguy hiểm thì không ai gọi API được.” | Chỉ PEP/server enforcement mới chặn gọi trực tiếp |

**Ghi nhớ trọng tâm:**

- **Anti-tampering bảo vệ sự nhất quán giữa ý định, nội dung được xét, approval và operation thực tế.** Nó phải đi cùng authentication và authorization, không phải phép thay thế.
- **Một high-risk command là một tập ràng buộc**: subject, action, tenant, object, amount/field, version, policy, approval, expiry và nguồn dữ liệu đáng tin.
- **Tạo snapshot bất biến ở server và gắn approval vào digest/version** giúp tránh “duyệt A, chạy B”; sửa nội dung phải reapproval.
- **Hash không chứng minh authenticity; HMAC/chữ ký không tự cấp permission; CSRF, MFA và idempotency cũng không thay RBAC/ABAC/SoD.**
- **Mọi ranh giới phải enforce**: browser/API, reviewer, database transaction, queue/worker, downstream provider và audit.
- **TOCTOU, revocation, replay và external side effects** cần version fences, transaction/outbox, idempotency key và reconciliation.
- **Khi thiếu integrity proof hoặc current authorization, deny by default/fail closed**; đừng mở quyền để giảm lỗi vận hành.

**Kết luận:** Một hệ thống bảo vệ hành động rủi ro cao phải trả lời đồng thời: **Ai đang thực hiện? Có quyền trên đúng tenant/tài nguyên không? Chính xác nội dung nào đã được phê duyệt? Nội dung có bị thay trước khi sử dụng? Approval và điều kiện thực thi còn hiệu lực không? Side effect có thể lặp không?** Chỉ khi những câu hỏi này đều có bằng chứng tin cậy, hệ thống mới nên thực thi.
