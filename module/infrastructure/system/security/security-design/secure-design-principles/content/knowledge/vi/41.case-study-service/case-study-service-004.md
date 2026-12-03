# Tách policy khỏi business service

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **business rule**, **security authorization policy**, **policy decision** và **policy enforcement**, hiểu vì sao tách logic quyết định khỏi service **không đồng nghĩa** chuyển toàn bộ trách nhiệm bảo mật ra khỏi service.
2. Nhận diện các thành phần **Policy Enforcement Point (PEP)**, **Policy Decision Point (PDP)**, **Policy Information Point (PIP)** và **Policy Administration Point (PAP)** trong một case study SaaS nhiều tenant.
3. Xác định **trust boundaries** giữa client, API gateway, business service, policy runtime, nguồn thuộc tính tài nguyên, hàng đợi, cơ sở dữ liệu và các nghiệp vụ có side effect.
4. Thiết kế hợp đồng đánh giá policy theo **subject–action–resource–context**, có nguồn danh tính tin cậy, version, obligations, trace/audit và hành vi rõ cho `PERMIT`, `DENY`, `NOT_APPLICABLE` và `INDETERMINATE`.
5. Chọn giữa **policy library trong process**, **local signed policy bundle**, **remote PDP** và mô hình lai dựa trên mức phân tán, tính nhất quán, yêu cầu thu hồi quyền, latency, availability và năng lực vận hành.
6. Tách **RBAC, ABAC, ReBAC, tenant/resource authorization, policy dữ liệu nhạy cảm** khỏi code nghiệp vụ nhưng giữ các bất biến trạng thái và kiểm side effect tại đúng nơi thực thi.
7. Thực hiện **migration tăng dần** từ các câu lệnh `if (role === 'admin')` rải rác tới contract policy có owner, version, test, shadow evaluation, canary, rollback và xóa bypass cũ.
8. Kiểm thử các lỗi như **BOLA/IDOR, giả mạo context, stale allow cache, TOCTOU, job replay, PDP outage, policy/version drift và fail-open**, đồng thời bảo vệ performance, user experience và khả năng audit.
9. Lập một **Architecture Decision Record (ADR)** và checklist triển khai an toàn cho quyết định tách policy khỏi business service.

## 1. Bối cảnh case study: một service có hàng trăm câu lệnh kiểm quyền

Một nền tảng SaaS quản lý hợp đồng phục vụ nhiều tổ chức (tenant). Hai service chính:

- **Document Service:** tạo, đọc, sửa, chia sẻ, xuất và lưu trữ hợp đồng.
- **Identity Service:** xác thực người dùng, tư cách thành viên tenant, roles và những grant có thời hạn.

Hệ thống còn có Admin UI, API Gateway, Export Worker, queue và cơ sở dữ liệu.

Ban đầu code kiểm quyền nằm trong nhiều handlers:

```ts
// Ví dụ CỐ TÌNH KHÔNG AN TOÀN.
app.post("/contracts/:id/share", async (req, res) => {
  if (req.user.role !== "admin" && req.user.role !== "manager") {
    return res.sendStatus(403);
  }

  const contract = await db.contracts.findById(req.params.id);
  await db.shares.insert({
    contractId: contract.id,
    targetUserId: req.body.targetUserId
  });
  return res.sendStatus(204);
});
```

Vấn đề thực tế:

1. `role` có thể là role của **tenant A**, còn hợp đồng thuộc **tenant B**.
2. Handler không kiểm quyền trên **contract cụ thể**, classification và trạng thái chia sẻ.
3. REST handler kiểm role nhưng GraphQL resolver và background worker có logic khác.
4. Một support tool dùng `isAdmin` để bypass các kiểm tra domain.
5. Quy tắc “chỉ owner hoặc project member được đọc” tồn tại ở nhiều phiên bản trong code.
6. Khi chính sách đổi, đội phát hành một service nhưng quên cập nhật service khác.
7. Không có log phân biệt “PDP ra DENY” với “business operation đã xảy ra”.

Team đề xuất “tách policy khỏi business service bằng một policy engine tập trung”:

```mermaid
flowchart LR
    C["Client"]
    G["API gateway"]
    D["Document Service"]
    P["Policy Service"]
    DB[("Contracts DB")]
    C --> G --> D
    D --> P
    D --> DB
```

**Sơ đồ này chưa đủ để bảo đảm an toàn.** Một policy service ra quyết định đúng nhưng Document Service không chặn side effect vẫn là lỗi bảo mật. Nếu worker truy DB trực tiếp, nó có thể bypass toàn bộ policy service. Nếu PDP timeout và code `catch { return true }`, hệ thống còn nguy hiểm hơn trước.

> **Câu hỏi trung tâm:** Làm sao **tập trung định nghĩa/phiên bản hóa quyết định bảo mật** mà không làm mất **quyền sở hữu business invariants** và **enforcement ngay trước tác động nghiệp vụ**?

## 2. Phạm vi của bài: tách policy nào?

### 2.1. Không phải mọi `if` đều là security policy

| Quyết định | Loại | Chủ sở hữu logic chính |
| --- | --- | --- |
| User có quyền đọc hợp đồng X không? | Authorization policy | Security/domain policy owner |
| Hợp đồng `DRAFT` có thể chuyển `APPROVED` không? | Business state invariant | Document domain |
| Export chứa tài liệu cấp `RESTRICTED` cần approval thứ hai? | Security + business risk policy | Security và domain |
| Chiết khấu tối đa của sản phẩm là bao nhiêu? | Business rule | Pricing domain |
| Một admin đã có MFA assurance đủ để đổi role chưa? | Security/context policy | Identity/security |
| Job có hoàn thành trước deadline nghiệp vụ không? | Workflow rule | Business service |
| Tenant A được dùng bao nhiêu exports cùng lúc? | Quota/security abuse policy | Platform/domain |
| Ai được đọc backup encryption key? | IAM/KMS policy | Security/platform owner |

**Tách policy** trong bài ưu tiên **quyết định truy cập, điều kiện cấp phép, data classification, tenant boundaries và obligations** có thể được chuẩn hóa qua nhiều entry points. Business service vẫn kiểm **trạng thái tài nguyên, tính đúng đắn nghiệp vụ, transaction và side effects**.

### 2.2. Chính sách không được trở thành “business service thứ hai”

Anti-pattern:

```text
Document Service asks remote PDP:
  "Please calculate final price, mutate contract, write audit,
   call storage, send email and decide authorization."
```

PDP nên trả **decision** hoặc obligations theo contract đã duyệt; nó không nên có quyền arbitrary DB mutations, gửi email hay xử lý provider side effects trừ khi đó là một design được threat model và phê duyệt riêng.

### 2.3. Ranh giới của security decision

Có thể hình dung:

```text
Identity proof
  + trusted resource facts
  + requested action/context
       |
       v
   Policy evaluation
       |
       v
  PERMIT / DENY / NOT_APPLICABLE / INDETERMINATE
       |
       v
  Business service PEP
       |
       v
  State invariant + obligations + transactional side effect
```

Không cho client tự gửi `decision: "PERMIT"` rồi coi là authoritative. Các giá trị input phải được phân loại nguồn tin cậy.

### 2.4. Security principles áp dụng

- **Least privilege:** mỗi workload/action/resource chỉ có quyền tối thiểu.
- **Complete mediation:** mọi đường vào sensitive action đều chịu final PEP.
- **Fail securely:** không mở quyền khi PDP, PIP, network hay cache lỗi.
- **Secure defaults:** chưa có rule phù hợp thì không tự cấp quyền.
- **Defense in depth:** PEP trong service kết hợp DB/IAM/storage controls.
- **Separation of duties:** người sửa policy không tự bypass approval/deploy policy.
- **Economy of mechanism:** chọn hình thức policy đơn giản nhất đủ đáp ứng mục tiêu.
- **Trust boundary discipline:** không tin client headers, stale grants hoặc service identity thay user ACL.

## 3. Các thành phần và trách nhiệm trong kiến trúc

### 3.1. PEP — Policy Enforcement Point

PEP là điểm **chặn/thực thi** decision. Ví dụ:

- Middleware API kiểm function-level permission trước vào use case.
- Domain command handler kiểm resource permission.
- Export Worker kiểm grant **tại thời điểm chạy**.
- Database role/RLS giới hạn quyền dữ liệu như defense in depth.
- Cloud/KMS admission kiểm workload identity trước giải mã.

Một PDP có `DENY` nhưng PEP vẫn gọi `db.save()` là **policy bypass**.

### 3.2. PDP — Policy Decision Point

PDP đánh giá rules theo context đã chuẩn hóa và trả:

```text
PERMIT          -> đủ policy conditions cho action (có thể kèm obligations)
DENY            -> policy rõ ràng từ chối
NOT_APPLICABLE  -> không rule nào áp dụng
INDETERMINATE   -> không đánh giá được do lỗi/thiếu dữ liệu/không tin cậy
```

**Không đồng nhất** `NOT_APPLICABLE`/`INDETERMINATE` với `PERMIT`.

### 3.3. PIP — Policy Information Point

PIP cung cấp attributes đáng tin:

- Membership và verified tenant roles từ Identity Service.
- Contract owner, tenant, project, classification, ACL version từ authoritative Document Store.
- Policy-relevant context như step-up/MFA assurance, purpose, device posture khi có nguồn đáng tin.
- Grant/case/approval state theo execution-time.

PIP có thể là **local read model**, DB query hay service riêng. Nếu PIP trả dữ liệu stale hoặc không có source integrity, PDP có thể đưa ra quyết định đúng với **thông tin sai**.

### 3.4. PAP — Policy Administration Point

PAP là nơi các chính sách được soạn, review, approve, version và triển khai:

```text
Policy author
  -> peer/security review + ownership
  -> tests and simulation
  -> signed/verified policy artifact
  -> protected rollout/canary
  -> runtime PDP/bundles
  -> audit, metrics, rollback
```

PAP có quyền quan trọng: người thay policy có thể vô tình hoặc cố ý mở access. Cần branch protection, SoD/approvals theo rủi ro, signed provenance và audit.

### 3.5. Decision consumer và domain owner

Document Service **sở hữu business transaction và resource state**; PEP của nó dùng decision nhưng vẫn:

1. Validate principal/resource/action/tenant là authoritative.
2. Kiểm obligations trước side effect.
3. Kiểm state invariant/optimistic locking.
4. Thực hiện transactional command.
5. Ghi final outcome/audit.

Một service khác dùng cùng PDP không vì thế có quyền **tự sửa contracts**; quyền DB/storage cũng phải được scope.

### 3.6. Mapping trách nhiệm

| Thành phần | Được quyết định/thực thi | Không nên được tin tuyệt đối |
| --- | --- | --- |
| Client | Yêu cầu action, cung cấp untrusted input | Không tự xác nhận tenant, role hoặc PERMIT |
| Gateway | Verify token, coarse quotas/routing | Không biết toàn bộ resource ACL/state |
| Document Service PEP | Final action/resource permission và side-effect guard | Không tự tin role header/old cache |
| PDP | Evaluate versioned policy | Không có quyền arbitrary business DB mutation |
| PIP | Authoritative attributes | Không lấy trust từ client-controlled claims |
| PAP | Publish approved policy | Không bypass protected approval bằng một actor |
| DB/storage | Enforce data-level IAM/RLS | Không thay business ACL nếu thiếu context |
| Worker PEP | Verify job grant at execution | Không tin `approved=true` trong message |
| Audit sink | Lưu decision/outcome evidence | Không để app xóa/chỉnh toàn bộ history |

## 4. Threat model của Document Service

### 4.1. Tài sản cần bảo vệ

- Hợp đồng, dữ liệu cá nhân, file đính kèm và exports.
- Tenant membership, document ACL, role grants và audit trail.
- Provider tokens, KMS keys và scoped object storage access.
- Availability của đọc/sửa/export cùng rollback và DR.
- Policy source, policy version/signature và các công cụ triển khai.

### 4.2. Các actors

- Anonymous/public client.
- User đã xác thực thuộc tenant A.
- Project member có quyền khác nhau trong một tenant.
- Tenant admin và platform support agent.
- Partner integration được cấp delegated rights.
- Export Worker có workload identity nhưng không tự đại diện user.
- Compromised internal service/queue producer.
- Privileged operator/policy author/CI identity.

### 4.3. Trust boundaries

```mermaid
flowchart TB
    CLIENT["Browser / partner<br/>untrusted"]
    EDGE["Gateway<br/>verified AuthN + coarse PEP"]
    DOC["Document Service<br/>domain/resource PEP"]
    PIP["Authoritative policy attributes<br/>identity + contract ACL"]
    PDP["Policy decision runtime"]
    DATA[("Contracts DB<br/>scoped role")]
    OUTBOX[("Outbox / queue")]
    WORK["Export Worker<br/>execution-time PEP"]
    STORE[("Scoped object storage")]
    POLICY["PAP → signed policy bundle"]
    AUDIT[("Independent decision + outcome audit")]

    CLIENT --> EDGE
    EDGE --> DOC
    DOC --> PIP
    DOC --> PDP
    PIP --> PDP
    POLICY -. "verified release" .-> PDP
    DOC --> DATA
    DOC --> OUTBOX
    OUTBOX --> WORK
    WORK --> PIP
    WORK --> PDP
    WORK --> DATA
    WORK --> STORE
    DOC -. "enforcement + outcome" .-> AUDIT
    WORK -. "execution + outcome" .-> AUDIT
```

### 4.4. Abuse cases cần ưu tiên

1. **BOLA/IDOR:** user tenant A đoán ID document B.
2. **Role confusion:** “admin” của tenant A được dùng như platform admin.
3. **Attribute spoofing:** caller tự gửi `X-User-Id`, `tenantId` hoặc `approved`.
4. **Incomplete mediation:** GraphQL/CLI/worker bypass REST middleware.
5. **PDP fail-open:** timeout/error bị chuyển thành `PERMIT`.
6. **Stale grant:** quyền bị revoke nhưng cached `ALLOW` còn hiệu lực.
7. **TOCTOU:** ACL/classification/state đổi giữa check và DB commit.
8. **Policy drift:** deployment A dùng policy version v42, B dùng v41.
9. **Confused deputy:** service token có quyền rộng thực thi thay người dùng không được phép.
10. **Export replay:** job cũ chạy sau khi grant hết hạn.
11. **Policy tampering:** compromised CI/PAP publish `allow all` hoặc thay rules.
12. **Privacy exposure:** decision logs chứa raw PII/tokens/documents.
13. **DoS:** PDP/PIP là dependency tập trung không chịu được traffic.
14. **Data-layer bypass:** một internal service dùng shared DB superuser trực tiếp.
15. **Incident recovery bypass:** operator tắt checks khi PDP mất kết nối.

### 4.5. Invariants phải kiểm được

```text
I1: A user of tenant A never reads/changes a tenant B resource
    without an explicitly approved cross-tenant grant.
I2: A workload identity is not by itself proof of delegated user authority.
I3: DENY/NOT_APPLICABLE/INDETERMINATE creates no protected side effect.
I4: Every externally reachable, internal and asynchronous write path
    enforces equivalent action/resource security semantics.
I5: Authorization attributes come from verified identities and
    authoritative resource/version sources.
I6: Sensitive action obligations (MFA/approval/quota) are fulfilled
    before business effects.
I7: A revoked/expired grant cannot authorize a new sensitive effect
    beyond the documented revocation consistency contract.
I8: A policy change is reviewed/versioned/audited and cannot silently
    weaken permission on another region or legacy path.
I9: One compromised business service cannot edit all policies/audit
    or access all tenant data by virtue of global credentials.
I10: Valid authorized operations remain available under agreed SLOs;
    outage paths do not default to broad privileges.
```

## 5. Vì sao không “đơn giản chuyển các if vào một HTTP endpoint”?

### 5.1. Anti-pattern: remote function trả boolean

```ts
// CỐ TÌNH THIẾU AN TOÀN.
const allowed = await fetch("/policy/isAllowed", {
  method: "POST",
  body: JSON.stringify({
    userId: req.headers["x-user-id"],
    tenantId: req.body.tenantId,
    role: req.body.role,
    action: "contract.share"
  })
}).then(r => r.json());

if (allowed) {
  await db.shareContract(req.params.id, req.body.targetUserId);
}
```

Lỗi:

- Input identity/role/tenant do client khai.
- Không có authoritative **resource** hay ACL version.
- Kết quả boolean không phân biệt lỗi/thiếu policy.
- Không có obligations.
- Không kiểm contract state hoặc action trước side effect.
- Không có policy identity/version hoặc request decision binding.
- Có thể gọi vào DB path khác không qua PDP.

### 5.2. Tách **logic chính sách**, không tách rời **ngữ cảnh**

Đầu ra của một policy có thể dùng lại nhưng **đầu vào cần được quản lý đúng authority**. Nếu mỗi service tự gán `principal.roles` khác nhau, policy trung tâm chỉ giúp thống nhất cú pháp, không bảo đảm thống nhất sự thật.

### 5.3. Remote call có thêm failure mode

```text
Document API
  -> Policy Service (network call)
        -> Identity attributes
        -> Contract attributes
        -> Policy bundle
  -> decision
  -> DB commit
```

Khi call timeout, attributes stale, policy bundle mismatch hoặc DB state thay đổi, team phải biết hành vi được bảo vệ. Một `try/catch` đơn giản không đủ.

### 5.4. Điều kiện để phương án tách policy có giá trị

- Rules thực sự **được nhiều entry points/services dùng** hoặc cần independent governance.
- Có nguồn identity/resource attributes đáng tin.
- PEP ở đúng điểm protected side effect.
- Policy artifacts có owner/version/tests/review/rollout.
- Evaluation latency/cache/availability và stale semantics có design.
- Có audit, incident rollback, policy drift detection.
- Business service vẫn sở hữu state transitions và transactions.

### 5.5. “Không dùng remote PDP” là lựa chọn hợp lệ

Với một service nhỏ, có thể tách policy thành **module/library có typed API và tests** trong cùng process. Việc này vẫn phân biệt policy với business code, dễ maintain và không tạo network dependency mới. Chỉ chuyển tới remote PDP khi tính nhất quán đa service, governance và attributes/operational maturity đủ để biện minh.

## 6. Thiết kế hợp đồng subject–action–resource–context

### 6.1. Hợp đồng yêu cầu đánh giá

Một policy API tốt cần đủ thông tin để không bị nhầm **function permission** với **resource ownership**.

```ts
type PolicyAction =
  | "contract.read"
  | "contract.edit"
  | "contract.share"
  | "contract.export"
  | "tenant.member.grant";

type VerifiedSubject = {
  principalRef: string;
  homeTenantRef: string;
  authenticatedWorkloadRef?: string;
  assuranceLevel: "STANDARD" | "STEP_UP";
  grantsVersion: string;
};

type VerifiedResource = {
  kind: "contract" | "tenant" | "project";
  resourceRef: string;
  tenantRef: string;
  projectRef?: string;
  ownerRef?: string;
  classification: "PUBLIC" | "INTERNAL" | "RESTRICTED";
  aclVersion: string;
  stateVersion: string;
};

type TrustedContext = {
  purpose: "INTERACTIVE" | "BATCH_EXPORT" | "ADMIN_SUPPORT";
  policyEpoch: string;
  verifiedApprovalRef?: string;
  requestTraceRef: string;
};

type EvaluationRequest = {
  subject: VerifiedSubject;
  action: PolicyAction;
  resource: VerifiedResource;
  context: TrustedContext;
};
```

**Chữ “Verified” trong type name chỉ biểu diễn kỳ vọng kiến trúc**, không tự chứng minh runtime validation. Production cần xác thực issuer, audience, token expiry, trusted attribute reads, resource ownership và schema.

### 6.2. Kết quả không chỉ boolean

```ts
type PolicyDecision =
  | {
      kind: "PERMIT";
      policyVersion: string;
      decisionRef: string;
      resourceVersion: string;
      obligations: ReadonlyArray<
        | {kind: "REQUIRE_STEP_UP"}
        | {kind: "REQUIRE_APPROVAL"; approvalType: string}
        | {kind: "LIMIT_RESULT_FIELDS"; allowedFieldSetRef: string}
      >;
      validUntil?: string;
    }
  | {
      kind: "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
      policyVersion?: string;
      decisionRef: string;
      safeReasonCode: string;
    };
```

Đây là **domain contract đề xuất**, không phải một tiêu chuẩn bắt buộc. Không cho client tự chọn `policyVersion` hoặc `validUntil` để nới quyền.

### 6.3. Binding của request và decision

Khi một PDP nằm ngoài process:

- Decision phải đến từ **authenticated PDP identity** qua protected channel.
- Decision cần ràng buộc **subject, action, resource, phiên bản và context** của request. Có thể dùng request ID, canonical input digest hoặc một giao thức request/response đảm bảo correlation.
- Không accept decision cũ cho action/resource khác hoặc từ tenant khác.
- PEP phải kiểm obligations và TTL, không chỉ `kind === "PERMIT"`.
- Có khả năng log decision reference mà không ghi raw PII.

Một remote PDP response có `allow=true` do kẻ tấn công gửi thay không phải authoritative policy decision.

### 6.4. Khác nhau giữa “role” và “permission”

```text
Role: tenant.editor
Permission: contract.edit
Resource scope: contract-91 in project-7 of tenant-17
Context: valid membership, no legal hold, assurance required
```

Một role có thể **đóng góp** vào decision, nhưng phải kiểm owner/project/tenant/ACL/state theo action. Một user là `tenant.editor` không mặc nhiên được edit hợp đồng của tenant khác.

### 6.5. Canonical action names

Các services nên thống nhất **vocabulary**:

| Route/operation | Canonical action |
| --- | --- |
| `GET /contracts/:id` | `contract.read` |
| `PATCH /contracts/:id` | `contract.edit` |
| `POST /contracts/:id/shares` | `contract.share` |
| `POST /exports` | `contract.export` |
| `POST /tenants/:id/roles` | `tenant.member.grant` |

Không để REST dùng `document.view` còn GraphQL dùng `contract.readAll` với semantics khác nhau ngoài ý muốn. Nếu resource list chứa nhiều items, policy cần kiểm **từng item** hoặc dùng predicate/filtered query được bảo đảm.

### 6.6. Mặc định an toàn cho trường thiếu

```text
missing verified principal     -> DENY / unauthenticated
missing authoritative resource -> not found / DENY (API policy)
missing tenant binding         -> DENY
missing/invalid policy bundle  -> INDETERMINATE -> no privileged effect
unknown action                -> NOT_APPLICABLE -> no privileged effect
expired approval              -> DENY / re-approval
```

Không đặt default `action="read"` cho một request không khai action; một endpoint mới bị quên mapping có thể được cấp quyền nhầm.

## 7. Đường đi của một request đúng

### 7.1. Luồng chia sẻ hợp đồng

```mermaid
sequenceDiagram
    participant U as User
    participant G as Gateway
    participant D as Document Service PEP
    participant R as Document Store
    participant P as PDP
    participant A as Audit

    U->>G: Share contract-91 with colleague
    G->>G: Verify token/issuer/audience
    G->>D: Trusted principal context + request
    D->>R: Load contract owner/tenant/ACL/version
    R-->>D: Verified resource snapshot
    D->>P: Evaluate principal + contract.share + resource + context
    P-->>D: PERMIT + obligations + policy version
    D->>D: Enforce obligations and business state invariants
    D->>R: Conditional mutation with expected resource version
    R-->>D: Committed or conflict
    D->>A: Decision + enforcement + actual outcome
    D-->>U: Response
```

**Tại thời điểm commit**, phải giải quyết TOCTOU: quyền/ACL/resource version có thể đổi sau evaluation. Có thể dùng conditional transaction/version checks, database authorization, re-evaluate trong transaction hoặc thiết kế grant scope có consistency semantics rõ.

### 7.2. Gateway kiểm gì và không kiểm gì?

Gateway thích hợp cho:

- Verify token cryptographically và expected issuer/audience.
- Enforce transport, request size và coarse quotas.
- Chặn unauthenticated requests.
- Chuẩn hóa trace/correlation identifiers.

Gateway thường **không biết** contract ACL hiện tại, legal hold, document classification hoặc state version. Không dùng một token “role=editor” như thay cho final resource permission.

### 7.3. Domain phải còn sở hữu business state machine

Ví dụ: policy trả PERMIT cho `contract.share` nhưng contract đang `ARCHIVED` và business invariant cấm chia sẻ. Handler vẫn phải chặn:

```ts
if (contract.state === "ARCHIVED") {
  throw new InvalidContractTransition();
}
```

Ngược lại, contract `DRAFT` có thể chia sẻ theo business rule nhưng nếu subject không được phép, security policy vẫn DENY. **Cả hai điều kiện phải cùng đạt.**

### 7.4. Đừng đánh giá policy sau khi side effect

Phản ví dụ:

```ts
await db.contracts.update({id: contractId, state: "SHARED"});
const decision = await policy.evaluate(/*...*/);
if (decision.kind !== "PERMIT") return forbidden();
```

Trả HTTP 403 **sau khi đã update** không phải enforcement.

### 7.5. Không suy từ response thành actual data security

Một API chỉ serialize fields được phép nhưng đã truy full tenant B object rồi log debug body, cache raw response hoặc gửi vào telemetry vẫn có rủi ro. Cần giới hạn **data read scope** và **projection field visibility**, ngoài response-level filter.

## 8. Phân quyền theo role, thuộc tính và quan hệ

### 8.1. RBAC — bắt đầu từ quyền chức năng

```text
tenant.viewer:
  contract.read

tenant.editor:
  contract.read
  contract.edit

tenant.manager:
  contract.read
  contract.edit
  contract.share (within managed projects)

platform.support:
  case-scoped assisted view (not unrestricted user impersonation)
```

RBAC hỗ trợ review và nhóm quyền, nhưng phải phân biệt **role scope** và **actual resource scope**.

### 8.2. ABAC — thêm các điều kiện nguồn dữ liệu đáng tin

Ví dụ rule:

```text
PERMIT contract.share when:
  subject is an active member of resource.tenant
  AND subject is owner or approved project manager
  AND resource.classification != RESTRICTED
      OR valid restricted-sharing approval exists
  AND subject assurance meets action policy
  AND contract business state permits sharing
```

Trong triển khai, phải viết rõ **precedence của AND/OR**. Một biểu thức thiếu ngoặc có thể vô tình cho mọi manager chia sẻ `RESTRICTED`. Business state có thể được kiểm tại service, nhưng policy và state transition phải có contract rõ.

### 8.3. ReBAC — khi quyền phụ thuộc đồ thị quan hệ

```text
user U --member_of--> team T
team T --editor_of--> project P
project P --contains--> contract C
```

Từ graph có thể suy quyền của U đối với C, nhưng:

- Transitive grants cần giới hạn chiều sâu/loại relation.
- Revoke membership phải có consistency/TTL được công bố.
- Data classification hoặc MFA không tự suy từ quan hệ.
- Một project có thể được move sang tenant khác, cần chặn stale relation.

### 8.4. Không ép một model cho mọi action

| Operation | Policy model thường phù hợp |
| --- | --- |
| Đọc public catalog | Coarse function allow + data sensitivity rules |
| Đọc contract nội bộ | Role + tenant scope + resource ACL |
| Chia sẻ với collaborator | Role + relationship + classification + approval |
| Export hàng loạt | Resource permissions + quota + purpose + step-up |
| Grant admin role | SoD/JIT/approval + current role graph |
| Backup decrypt | Workload IAM/KMS policy + case-scoped approval |

**Mô hình kết hợp** có thể đơn giản và an toàn hơn một DSL cực kỳ tổng quát. Tách policy không đồng nghĩa mọi công cụ bên dưới phải dùng cùng engine.

### 8.5. Policy conflicts và deny overrides

Cần quyết định khi hai rules mâu thuẫn:

```text
Rule A: project managers can share.
Rule B: restricted contracts cannot be externally shared.
```

Policy contract phải định nghĩa precedence, ví dụ **deny overrides permit** cho classified data. Không “first match wins” theo thứ tự files khi review không bảo đảm thứ tự ổn định, trừ khi đó là semantics được thiết kế/test rõ.

## 9. Một ví dụ policy-as-code với Rego

### 9.1. Phạm vi ví dụ

Ví dụ cú pháp Rego v1 mang tính minh họa cho một **rule quyết định**; không phải deployment đã thiết lập PDP, OPA binary, signed bundles hoặc kiểm đủ privacy obligations. Các fields phải được đưa vào `input` từ trusted caller/PIP.

```rego
package contracts.authz

import rego.v1

default allow := false

same_tenant if {
  input.subject.tenant_ref == input.resource.tenant_ref
}

active_member if {
  input.subject.membership_active == true
}

can_read if {
  "contract.read" == input.action
  same_tenant
  active_member
  input.subject.permissions[_] == "contract.read"
  input.resource.readable_by_subject == true
}

can_edit if {
  "contract.edit" == input.action
  same_tenant
  active_member
  input.subject.permissions[_] == "contract.edit"
  input.resource.editable_by_subject == true
  input.resource.state == "DRAFT"
}

allow if {
  can_read
}

allow if {
  can_edit
}
```

**Giới hạn:** Hai rules dựa vào `readable_by_subject`/`editable_by_subject` được tính trước từ authoritative ACL/relationship evaluation. Nếu caller tự điền chúng, policy bị bypass. Rego `allow` boolean cũng chưa chứa `INDETERMINATE`, obligations, decision attribution hay bound resource version; service phải bọc evaluation trong typed contract với error handling đúng.

### 9.2. Quy tắc thiếu thuộc tính

Nếu field `membership_active` bị thiếu, rule ở trên không PERMIT theo cấu hình mặc định. Nhưng một runtime lỗi tải bundle hoặc PIP timeout không được coi như “permit vì không xác định”. PEP cần biết **evaluation completed and trusted** trước khi chấp nhận boolean.

### 9.3. Policy input minh họa

```json
{
  "subject": {
    "principal_ref": "user-91",
    "tenant_ref": "tenant-A",
    "membership_active": true,
    "permissions": ["contract.read", "contract.edit"]
  },
  "action": "contract.read",
  "resource": {
    "resource_ref": "contract-A-19",
    "tenant_ref": "tenant-A",
    "readable_by_subject": true,
    "editable_by_subject": false,
    "state": "APPROVED",
    "acl_version": "r-19"
  }
}
```

Input chỉ mang tính diễn giải. Không viết một HTTP endpoint public cho phép gửi nguyên JSON này rồi coi toàn bộ claims là trusted.

### 9.4. Test policy unit theo test table

| Subject | Resource | Action | Expected |
| --- | --- | --- | --- |
| A active, read grant | A readable contract | `contract.read` | PERMIT |
| A active, edit grant | A draft editable | `contract.edit` | PERMIT |
| A active, edit grant | A archived | `contract.edit` | DENY |
| A read grant | B contract | `contract.read` | DENY |
| A role inactive | A contract | `contract.read` | DENY |
| A edit grant | A non-editable contract | `contract.edit` | DENY |
| Missing permission | A contract | `contract.read` | DENY |
| Unknown action | A contract | `contract.deleteAll` | DENY |

Test unit policy không thay được integration test với **actual identity/PIP/service/DB**.

### 9.5. Policy engine là dependency có rủi ro

Khi dùng OPA, Cedar, Zanzibar-like engines hoặc policy DSL tự phát triển:

- Pin/version runtime và policy artifacts.
- Kiểm source, update, signature/provenance theo trust model.
- Kiểm policy package/namespace và entry-point identity.
- Hạn chế filesystem/network privileges của engine.
- Có test runtime errors, malformed input, policy version skew.
- Có runbook rollback và metrics về các decisions.

Không tự viết một DSL cực mạnh chỉ vì “tách policy” nếu typed library đủ rõ.

## 10. Policy obligations và điều kiện cấp phép

### 10.1. PERMIT có thể kèm obligations

Một policy có thể chấp thuận `contract.export` **nếu** có:

- Step-up MFA gần đây theo yêu cầu.
- Approval độc lập cho export nhiều tài liệu `RESTRICTED`.
- Giới hạn cột/file phù hợp classification.
- Per-tenant export quota.
- Download link TTL ngắn và recipient được xác minh.
- Audit có case reference.

### 10.2. Không để obligations trở thành gợi ý tùy chọn

```ts
// Pseudocode: enforcement phải chạy trước side effect.
async function enforceDecision(
  request: EvaluationRequest,
  decision: PolicyDecision
): Promise<void> {
  if (decision.kind !== "PERMIT") {
    throw new AuthorizationDeniedError();
  }
  await mandatoryObligations.enforceAll({
    request,
    obligations: decision.obligations,
    policyVersion: decision.policyVersion
  });
}
```

**Cẩn thận:** obligations có thể cần transactionally bound proof (MFA, approval consumption, quota claim) để tránh race/dùng lại grant. Một function gọi xong không tự chứng minh proof còn hiện hành lúc commit.

### 10.3. Policy advice khác obligation

Một số engines phân biệt “advice” (thông tin gợi ý) và “obligation” (bắt buộc). PEP không được lặng lẽ bỏ required obligations vì client cũ không biết field; nên fail secure hoặc có migration protocol đã được phê duyệt.

### 10.4. Field-level data minimization

Đối với `contract.read`, policy có thể xác định data classification/allowed fields. Tuy nhiên việc projection cần được enforce **trong domain/data access** với trusted schema, tránh lọc bằng regex raw JSON sau khi log toàn object.

### 10.5. Approval không đồng nghĩa role

Một manager có quyền chức năng nhưng vẫn có thể cần phê duyệt để xuất 10.000 documents hoặc chia sẻ ra ngoài. Approval proof phải bind **actor/tenant/action/resource scope, purpose, expiry và version**, không phải boolean `approved=true`.

## 11. Document Service: tách phần quyết định khỏi phần thực thi

### 11.1. Ports-and-adapters theo contract policy

Một cấu trúc có thể:

```text
DocumentController
  -> VerifiedIdentityMiddleware
  -> DocumentUseCase
       -> ContractRepository (authoritative data)
       -> AuthorizationPort (policy evaluation)
       -> ObligationPort
       -> Transaction/StateInvariantPort
       -> AuditPort

Adapters:
  AuthorizationPort -> local policy module / bundle / remote PDP
  ContractRepository -> scoped SQL repository
  AuditPort -> protected audit/outbox
```

Nơi business code gọi một **typed authorization interface**, không import trực tiếp toàn bộ HTTP details hoặc vendor-specific policy language. Điều này làm policy engine có thể thay đổi mà vẫn test được domain invariants.

### 11.2. Giao diện rõ ràng trong TypeScript

```ts
interface AuthorizationPort {
  evaluate(input: EvaluationRequest): Promise<PolicyDecision>;
}

interface ContractRepository {
  loadScoped(input: {
    contractRef: string;
    verifiedTenantRef: string;
  }): Promise<ContractSnapshot | null>;

  shareConditionally(input: {
    contractRef: string;
    verifiedTenantRef: string;
    expectedStateVersion: string;
    expectedAclVersion: string;
    targetUserRef: string;
    caseRef: string;
  }): Promise<"COMMITTED" | "CONFLICT">;
}

interface AuthorizationEvidencePort {
  record(input: {
    trustedTraceRef: string;
    actorRef: string;
    action: PolicyAction;
    resourceRef: string;
    policyVersion?: string;
    decisionKind: PolicyDecision["kind"];
    enforcement: "ALLOW" | "DENY";
    outcome: "NOT_EXECUTED" | "COMMITTED" | "CONFLICT" | "UNKNOWN";
  }): Promise<void>;
}
```

Contracts ở đây **không tự xác minh** database permissions, identity hay durability; các adapters thật phải đảm bảo.

### 11.3. Handler theo đúng thứ tự

```ts
async function shareContract(
  principal: VerifiedPrincipal,
  command: {contractRef: string; targetUserRef: string; caseRef: string},
  deps: {
    repository: ContractRepository;
    authz: AuthorizationPort;
    obligations: ObligationPort;
    audit: AuthorizationEvidencePort;
  }
): Promise<void> {
  const contract = await deps.repository.loadScoped({
    contractRef: command.contractRef,
    verifiedTenantRef: principal.tenantRef
  });
  if (!contract) throw new NotFoundError();

  const input = buildVerifiedEvaluationInput({
    principal,
    action: "contract.share",
    contract
  });
  const decision = await deps.authz.evaluate(input);
  if (decision.kind !== "PERMIT") {
    await deps.audit.record(deniedEvidence(input, decision));
    throw new AuthorizationDeniedError();
  }

  await deps.obligations.requireAll(decision.obligations, input);
  requireShareableState(contract);

  const result = await deps.repository.shareConditionally({
    contractRef: contract.id,
    verifiedTenantRef: principal.tenantRef,
    expectedStateVersion: contract.stateVersion,
    expectedAclVersion: contract.aclVersion,
    targetUserRef: command.targetUserRef,
    caseRef: command.caseRef
  });

  if (result !== "COMMITTED") throw new ConcurrentModificationError();
  await deps.audit.record(committedEvidence(input, decision));
}
```

**Pseudocode minh họa trình tự.** `record` sau DB commit có thể thất bại. Nếu audit là bắt buộc, cần chọn durable outbox trong cùng DB transaction, independent receipt hoặc failure semantics được duyệt; không khẳng định ví dụ có atomic audit. Conditional write phải kiểm resource ownership, target sharing policy và constraints ở **thời điểm commit**, không chỉ so version từ client.

### 11.4. Không đưa trusted PIP input vào mọi layer một cách mù quáng

`buildVerifiedEvaluationInput` cần được triển khai tại lớp có quyền đọc authoritative sources. Một `principal.roles` từ JWT hợp lệ cũng có thể **stale**; nếu action nhạy cảm cần revocation tức thời, phải consult current grant authority.

### 11.5. Khi policy trả PERMIT nhưng business constraint FAIL

PEP cho phép có thể là điều kiện cần để thử operation; domain vẫn có thể từ chối vì:

- Contract đã archived/locked.
- Optimistic version conflict.
- Target user bị khóa hoặc không thuộc tenant.
- Concurrent share limit đã đạt.
- Legal hold cấm thay đổi.
- Data classification không tương thích workflow.

Không gửi những failures này trở lại PDP dưới nhãn “policy DENY” nếu làm mất khả năng audit đúng nguyên nhân. Có thể ghi **enforcement ALLOW nhưng outcome NOT_EXECUTED/CONFLICT**.

### 11.6. Khi policy DENY thì tuyệt đối không side effect

Trong mọi entry point, một decision không PERMIT phải xảy ra **trước**:

```text
DB mutation
queue enqueue
object storage write
external payment/email/webhook call
privileged IAM/KMS operation
cache publication of sensitive resource
```

Đọc resource facts cần phục vụ policy cũng phải được giới hạn scope để không biến PIP thành cổng exfiltration.

## 12. Tương tác với database: tách policy nhưng giữ data boundary

### 12.1. Một PDP trung tâm không chữa quyền DB superuser

Nếu Document Service vẫn dùng `DB_ROOT` và nhiều scripts gọi trực tiếp DB, một compromised service có thể bypass policy. Thiết kế đúng gồm:

- DB role đủ cho operations cần thiết; không global DDL/IAM.
- Resource/tenant scoping trong queries.
- DB constraints và transaction invariants.
- RLS khi phù hợp, với trust assumptions rõ.
- Audit các direct access paths.

### 12.2. Scoped read

```sql
SELECT contract_id, tenant_id, project_id, owner_id,
       classification, acl_version, state_version, state
FROM contracts
WHERE contract_id = :verified_contract_id
  AND tenant_id = :verified_tenant_id;
```

Một scoped query bảo vệ khỏi nhiều lỗi route, nhưng **không chứng minh** user có quyền đọc contract; cần resource policy. Nếu compromised caller có arbitrary SQL qua same broad DB role, `WHERE` trong application không là boundary cứng.

### 12.3. Conditional update và TOCTOU

```sql
UPDATE contracts
SET sharing_version = sharing_version + 1,
    state_version = state_version + 1
WHERE contract_id = :verified_contract_id
  AND tenant_id = :verified_tenant_id
  AND state = 'DRAFT'
  AND state_version = :expected_state_version
  AND acl_version = :expected_acl_version;
```

**Điều kiện optimistic locking chưa tự kiểm grant hiện hành.** Nếu permission có thể bị revoke mà không làm `acl_version` thay, hoặc ACL nằm ở hệ thống khác, cần thêm mechanism consistency (grant epochs, transaction-bound checks, revocation fences, hoặc documented bounded stale window).

### 12.4. RLS như defense in depth

```sql
-- PostgreSQL: minh họa kỹ thuật, chưa là policy sản xuất đầy đủ.
ALTER TABLE contracts ENABLE ROW LEVEL SECURITY;
ALTER TABLE contracts FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_contract_read
ON contracts
FOR SELECT
TO app_contract_reader
USING (
  tenant_id = current_setting('app.verified_tenant_ref', true)
);
```

**Cảnh báo trust boundary:** một session variable được ứng dụng gán **không phải identity không thể giả mạo**. Nếu attacker có thể thực thi arbitrary SQL dưới role đó, họ có thể thay session setting; RLS trên biến tự khai sẽ không bảo vệ được threat này. Cần kiểm effective role, `BYPASSRLS`, table ownership, trusted context propagation và data-layer enforcement không thể bị actor tự nới.

### 12.5. Khi cần lọc hàng loạt theo policy

Phản ví dụ:

```ts
const allTenantContracts = await db.contracts.findAll();
return allTenantContracts.filter(async c => await policy.canRead(user, c));
```

Vấn đề: `Array.filter` không chờ Promise; dữ liệu toàn tenant đã bị đọc; khả năng memory/latency kém; thiếu resource scoping. Cần:

- Query theo authenticated tenant/resource constraints.
- Policy-based filtering pushdown **nếu được xác minh tương đương**, hoặc batch evaluation có điều kiện.
- Dùng safe pagination/snapshot semantics.
- Không lộ total counts/fields của objects ngoài quyền khi policy cấm.

### 12.6. Search/index/analytics cũng là data boundaries

GraphQL resolver có thể check policy trong REST service nhưng OpenSearch endpoint lại trả mọi contracts. Các index/caches/exports có ACL filtering, data retention và IAM riêng; tách PDP không tự bảo vệ derived data.

## 13. Policy cho danh sách, batch và field-level access

### 13.1. Lỗi list-level authorization

Một user được quyền `contract.list` không có nghĩa được nhận mọi contract trong tenant. Nếu query trả các hợp đồng thuộc project khác, BOLA có thể xuất hiện theo dạng **collection leak**.

### 13.2. Câu hỏi “list” phải có nghĩa chính xác

```text
Input:
  subject U, action contract.list, tenant T, filters F

Expected:
  only resources satisfying BOTH
  trusted tenant/project/relationship predicates
  AND business query constraints
```

### 13.3. Hướng tiếp cận

| Cách | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Per-item PDP call | Dễ suy lý theo từng resource | N+1 latency, data read quá rộng |
| Batch PDP evaluation | Giảm network calls | Memory/cost, attributes consistency |
| Policy predicate/query filtering | Filter sớm ở data layer | Chứng minh equivalence khó, compiler bug |
| Materialized authorized views | Tốc độ đọc cao | ACL/version stale, invalidation |
| DB RLS/partition by tenant | Defense in depth ở storage | Không thay full business ACL nếu context thiếu |

Chọn theo consistency/SLO và khả năng kiểm chứng. Không đánh đổi đúng quyền lấy đơn giản hóa query.

### 13.4. Pagination có thể leak metadata

Một list API bị filter kết quả sau khi query nhưng vẫn trả total count đầy đủ có thể tiết lộ số lượng tài nguyên ngoài quyền. Cần nhất quán giữa **filtered rows, counts, cursor và sorting** theo policy; không chỉ xóa fields khỏi response.

### 13.5. Field-level policy

Ví dụ:

```text
contract.read:
  viewer -> title, status, owner display name
  editor -> + editable fields
  restricted compliance reviewer -> + approved sensitive fields

contract.export:
  separate approval for bulk PII
  output watermark/classification, TTL and audit
```

Không cho caller truyền arbitrary `fields=*` để bỏ projection. Một policy `allowedFieldSetRef` cần được giải quyết qua schema tin cậy.

### 13.6. Inference leak và filtering

Một user không được xem `salary_amount` vẫn có thể suy ra qua filter/sort/count endpoint nếu API cho query trên field nhạy cảm. Field-level policy cần bao gồm **predicate operations, sort, aggregate, search và export**, không chỉ response serializer.

## 14. Async workflows: job grant tại execution

### 14.1. Vì sao authorization lúc enqueue chưa đủ?

```text
T0: User has export permission and enqueues job
T1: Contract access is revoked / user disabled
T2: Queue worker executes after delay
T3: Old job exports data if no execution-time recheck
```

Tùy business contract, một grant có thể cố ý cho phép job đã phê duyệt hoàn thành sau revoke, nhưng phải có **explicit scope, expiry, revoke semantics và authority**. Không để điều đó xảy ra tình cờ vì queue message chứa `approved=true`.

### 14.2. Job record tin cậy hơn raw message

```ts
type ExportIntent = {
  commandRef: string;
  actorRef: string;
  tenantRef: string;
  resourceScopeRef: string;
  canonicalIntentDigest: string;
  approvalRef?: string;
  grantRef: string;
  requestedAt: string;
};

type QueueNotification = {
  commandRef: string;
  // No raw "isAdmin" or "approved" decision.
};
```

Queue chỉ truyền stable reference; worker đọc authoritative stored command/grant và xác minh producer/workload identity theo transport threat model.

### 14.3. Worker PEP

```ts
async function executeExport(commandRef: string): Promise<void> {
  const workload = verifiedWorkloadIdentity.current();
  const claimed = await exportLedger.atomicClaim(commandRef, workload);
  if (!claimed.isOwner) return;

  const intent = await exportLedger.loadVerifiedIntent(commandRef);
  const resource = await exportResources.resolveScope(intent.resourceScopeRef);

  const decision = await authz.evaluate({
    subject: await trustedDelegation.revalidate(intent.grantRef, workload),
    action: "contract.export",
    resource,
    context: buildTrustedJobContext(intent)
  });
  if (decision.kind !== "PERMIT") {
    await exportLedger.denyAndAudit(commandRef, decision.kind);
    return;
  }

  await exportObligations.enforceAll(decision.obligations, intent);
  await exportExecutor.executeWithinScope(intent, resource);
}
```

**Pseudocode:** cần idempotent output, grant expiry, crash recovery, transaction/outbox, scope version, retries và reconciliation khi storage write thành công nhưng ACK mất. `atomicClaim` không tự đảm bảo exactly-once across external stores.

### 14.4. Retry và replay

- Mỗi business intent có stable command ID.
- Duplicate delivery phải không tạo nhiều logical effects.
- Replay không được cấp lại expired grant.
- Cross-tenant message injection bị chặn bằng authenticated producer + authoritative context.
- DLQ replay tools phải kiểm operator approval và action scope.
- Worker không dùng global service admin chỉ vì “nội bộ”.

### 14.5. Quyền hoạt động trên dữ liệu dẫn xuất

Output export có thể nằm trên object storage/CDN. Cần giới hạn:

- Destination tenant/project prefix.
- KMS key scope và data classification.
- Signed download URL audience/TTL.
- Retention và deletion/privacy lifecycle.
- Log/metrics không chứa raw documents.

PDP PERMIT để export **không tương đương** cho phép file được public vĩnh viễn.

## 15. PDP/PIP version và consistency

### 15.1. Ba phiên bản cần theo dõi

```text
policyVersion: v43
resourceAclVersion: c91-acl-8
subjectGrantsVersion: principal-91-grants-23
```

Một decision có thể được xác nhận tại bộ version này. Nếu ACL/revocation update thành v9, quyết định cũ không còn đáp ứng policy freshness cho sensitive operations.

### 15.2. Policy version skew

Một rollout chia vùng:

```text
Region A: policy v43
Region B: policy v42
Queue workers: local bundle v41
```

Nếu v43 vá một BOLA bug còn v41/v42 có ALLOW cũ, attacker có thể chọn region/worker dễ hơn. Cần:

- Required policy epoch cho security-critical actions.
- Admission kiểm bundle provenance/version.
- Alert về nodes/workers dùng version cũ.
- Controlled downgrade semantics.
- Safe failure khi version không được phép.

### 15.3. PIP attributes stale

Một policy engine có code hoàn toàn đúng vẫn cho phép sai nếu:

```text
PDP asks: isUserProjectManager?
PIP cache: yes (from 24h ago)
Identity authority: role revoked now
```

Theo action risk, chọn fresh lookup, event invalidation, version/epoch-check, short-lived capability hoặc bounded stale policy. Đừng nói chung rằng eventual consistency “luôn chấp nhận được”.

### 15.4. Time-of-check/time-of-use

```mermaid
sequenceDiagram
    participant A as API
    participant P as PDP
    participant R as Resource authority
    participant O as Owner
    A->>P: Evaluate edit at ACL version 7
    P-->>A: PERMIT
    O->>R: Revoke edit (ACL version 8)
    A->>R: Commit edit with expected version 7
    R-->>A: Conflict; no mutation
```

Đây là một strategy minh họa; khi ACL nằm ngoài transaction boundary hoặc không có version coherency, cần **revocation fencing/serialization policy** hay consistency contract khác.

### 15.5. Định nghĩa revocation SLA

Hỏi:

- Việc revoke admin key phải có hiệu lực ngay trước mọi new privileged action?
- Một ongoing read stream được phép hoàn thành?
- Một approved export job đang chạy có bị cancel?
- Multi-region replication delay tối đa là bao nhiêu?
- Một PDP outage cho dùng last-known-good policy bao lâu?

Kết quả cần là **rule cụ thể theo action**, không phải khẩu hiệu “eventual consistency”.

### 15.6. Chống policy downgrade

Không cho service tự chỉ định “hãy evaluate bằng policy v1 vì v43 DENY”. Policy runtime phải áp **minimum accepted version/epoch**, trusted rollout config và bảo vệ downgrade/rollback bằng authority riêng.

## 16. Cache authorization và latency

### 16.1. Vì sao cache hấp dẫn?

Document Service có thể xử lý hàng chục nghìn read requests/phút; remote PDP + PIP lookup cho mỗi item gây latency/availability coupling. Cache có thể giúp nhưng biến stale authorization thành một rủi ro.

### 16.2. Cache key phải đủ context

```ts
const authzCacheKey = {
  principalRef: verifiedPrincipal.ref,
  tenantRef: verifiedPrincipal.tenantRef,
  action: "contract.read",
  resourceRef: verifiedContract.ref,
  aclVersion: verifiedContract.aclVersion,
  grantsVersion: verifiedPrincipal.grantsVersion,
  policyVersion: currentPolicy.version,
  purpose: "INTERACTIVE"
};
```

Nếu IP/device assurance, approval, data sensitivity hoặc relation graph cũng ảnh hưởng policy, cache key/validity conditions phải bao phủ tương ứng. Các refs/versions không được do client tự khai.

### 16.3. Cấm cache “ALLOW mọi action”

Cache `PERMIT` cho `contract.read` trong vài giây **không** được dùng cho `contract.share`, `contract.export` hoặc `tenant.member.grant`. Những actions khác nhau có rights, obligations và revoke contract khác nhau.

### 16.4. Cache errors cũng cần semantics

| Evaluation result | Gợi ý |
| --- | --- |
| `PERMIT` | Chỉ cache nếu action policy cho phép, TTL/version/obligations ràng buộc |
| `DENY` | Có thể cache ngắn tùy access change/UX; không mặc định vĩnh viễn |
| `NOT_APPLICABLE` | Không PERMIT; alert unknown action/policy coverage |
| `INDETERMINATE` | Không cache thành ALLOW; thường retry/defer có kiểm soát |
| PDP timeout | Không tự coi “policy không đổi” nếu không có trust/expiry evidence |

### 16.5. Cache invalidation

Một event “role revoked” có thể tới muộn hoặc mất. Cần:

- TTL/epoch/version fence.
- Reconciliation/refresh.
- Revocation-first paths cho high-risk actions.
- Policy rollout version invalidation.
- Metrics số quyết định từ cache/stale/missing.

### 16.6. Các lựa chọn giảm latency khác cache

- Local policy library/bundle.
- Batch policy evaluation.
- Precompute safe relation indexes có version.
- Push down trusted data filtering.
- Read from PIP replica có bounded freshness.
- Tách coarse-check và final-check hợp lý.

Đừng giảm latency bằng cách bỏ policy call ở worker hay cho một `admin` skip mọi checks.

## 17. Chọn mô hình triển khai policy runtime

### 17.1. Ba mô hình và một kiểu lai

| Mô hình | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| **In-process policy library** | Low latency, ít network dependency, dễ test/unit | Mỗi service phải rollout library; language constraints; version skew |
| **Local PDP/signed bundle** | Quyết định tại node, giảm network latency | Bundle distribution, epoch, trust/signature, stale policy và consistency |
| **Remote central PDP** | Governance/runtime decision tập trung, thuận policy change | SLO/availability coupling, PIP network calls, bottleneck, service IAM |
| **Hybrid** | Local coarse/function policy + central relation/policy authority theo risk | Phức tạp trong ownership/precedence/consistency, dễ bỏ sót enforcement |

Mô hình nào cũng phải có **final PEP** ở Document Service/worker và data-layer controls.

### 17.2. In-process library khi nào phù hợp?

Khi:

- Chỉ vài services cùng ecosystem/ngôn ngữ.
- Policy thay đổi đồng bộ với code.
- Rules có thể test/test coverage ổn định.
- Không cần governance hoặc revoke graph real-time quá phức tạp.
- Reliability/latency đòi không phụ thuộc remote PDP.

Cần tách code module rõ, pin versions, test cross-service semantics và kiểm old deployments còn policy cũ.

### 17.3. Local signed bundles

Một local PDP có thể:

1. Download policy artifact từ approved repository.
2. Xác minh expected signer/source/signature và digest.
3. Kiểm schema/version/epoch trước khi activate.
4. Load atomically giữa old/new versions.
5. Expose current policy version qua metrics.
6. Từ chối actions yêu cầu newer epoch nếu bundle stale.

Không coi một file policy nằm trên disk là signed/trusted chỉ vì filename chứa `approved`.

### 17.4. Remote PDP khi nào đáng giá?

- Nhiều services ngôn ngữ khác nhau cần decisions nhất quán.
- Policy cần governance/publisher riêng và thay đổi thường xuyên.
- Quan hệ quyền phức tạp hoặc PIP central attributes authoritative.
- Có SRE/availability, scaling, caching, incident và tracing maturity.
- Có thể bảo vệ PDP khỏi trở thành global privileged exfiltration endpoint.

### 17.5. Không nên chọn remote PDP chỉ vì “tách trách nhiệm”

Nếu policy đơn giản và team chưa có traffic tracing/runbook, thêm remote network service có thể tăng latency/DoS, làm đội tạo fail-open workaround. Một typed library đủ tách concern trong code mà không cần deploy service mới.

### 17.6. Đừng đặt business DB credentials trong PDP

PDP/PIP phải được cấp đúng **policy attribute read scope**. Một central PDP có root DB access toàn tenants nhằm “tiện kiểm ACL” sẽ tạo blast radius rất lớn. Cân nhắc resource-specific PIP adapter, signed attributes, scoped query interfaces và data minimization.

### 17.7. Policy decision không phải network gateway

Nếu Document Service có thể bị chiếm process và có DB admin credentials, nó có thể bypass PDP trực tiếp. Network gọi PDP không ngăn compromise đó. Cần **data boundary IAM, row/resource scoping, separate signing/deploy/backup planes**, và threat model realistic.

## 18. Reliability và fail-secure semantics

### 18.1. PDP là dependency quan trọng của availability

Sau khi tách remote PDP, một outage policy service có thể ảnh hưởng mọi Document Service endpoints. Nếu fallback ALLOW để giữ SLO, availability design lại tạo một **authorization vulnerability**.

### 18.2. Failure matrix theo action

| Action | PDP/PIP unavailable | Hành vi cần thiết kế |
| --- | --- | --- |
| Public document metadata | Có thể phục vụ từ verified public cache trong validity contract | Không suy metadata “public” từ raw user input |
| Authenticated document read | Defer/deny hoặc bounded valid scoped cache theo risk | Không dùng ALLOW của user khác |
| Contract edit | Không commit nếu không có current valid permit | Return retryable/unavailable response |
| Share restricted contract | Không thực hiện khi thiếu approval/policy | Pending hoặc từ chối |
| Bulk export | Không enqueue/exe với unverified grant | Pending/reapprove |
| Role grant | Không cấp role khi PDP timeout | Fail secure, emergency JIT path riêng nếu policy cho |
| Backup decrypt | KMS policy không available | Không dùng global plaintext fallback |
| Audit mandatory | Sink không available | Durable receipt/outbox hoặc block theo policy |

Không có một “default timeout fallback” chung cho mọi actions.

### 18.3. Fail secure không nhất thiết trả 403

Một `DENY` hợp lệ khác với `INDETERMINATE` do network timeout. API có thể trả `503`/retry hint khi không thể quyết định, nhưng **không tạo protected effect**. Không gắn lỗi availability là “user không có quyền” trong audit, vì khó phát hiện incident hay sửa chính sách.

### 18.4. Circuit breaker cũng cần bảo mật

```ts
// KHÔNG AN TOÀN: bypass policy khi breaker mở.
const permit = policyBreaker.isOpen()
  ? true
  : await policy.evaluate(input);
```

Đúng hơn là circuit breaker có thể giảm fan-out/overload bằng cách **defer/deny** high-risk actions hoặc phục vụ từ **validated scoped cached decision** theo explicit policy.

### 18.5. Timeouts và retry budgets

Một request phải có bounded total deadline. Retry policy calls có thể hữu ích với transient failures nhưng:

- Không được retry vô hạn làm PDP/PIP quá tải.
- Không được sử dụng mismatched policy versions/identities.
- Không được tự default PERMIT khi hết budget.
- Không nên làm duplicate business side effects vì evaluator bị gọi nhiều lần.

Policy evaluation nên side-effect-free hoặc side effects chỉ là read/audit được kiểm soát; **business effect** chỉ ở service PEP.

### 18.6. Degraded modes cần được phê duyệt

Một hệ thống có thể cho phép read-only với dữ liệu đã phân loại public, nhưng phải đảm bảo:

- Resource thực sự public từ nguồn tin cậy.
- Snapshot/bundle không vượt validity period.
- Không có dữ liệu đã bị gỡ public do privacy/legal action.
- Audit ghi degraded mode.
- Có SLO và exit criteria khi PDP phục hồi.

“Read-only” vẫn có thể làm lộ PII, vì vậy không tự đồng nhất read với low-risk.

## 19. Policy Administration Point: tách quyền sửa policy khỏi quyền dùng policy

### 19.1. Người viết policy có thể thay boundary

Một rule `allow contract.export if role=viewer` có thể làm lộ dữ liệu hàng loạt. Vì vậy quy trình policy change phải tương đương thay đổi production code:

```text
Policy proposal
  -> owner and threat analysis
  -> PR review / required approvals
  -> unit and negative tests
  -> static checks, formatting and conflict analysis
  -> build immutable policy bundle
  -> sign/attest provenance as applicable
  -> shadow decision comparison
  -> protected canary rollout
  -> full rollout after metrics pass
  -> monitor drift/revocation and audit
```

### 19.2. Tách roles

| Role | Có thể làm | Không nên tự làm |
| --- | --- | --- |
| Policy author | Đề xuất rules, tests | Tự bypass approval và deploy critical policy |
| Domain owner | Duyệt ý nghĩa business/resource action | Tắt mandatory security review không có authority |
| Security reviewer | Kiểm quyền và threat coverage | Sửa evidence đã được phát hành |
| Release signer | Ký approved bundle/digest | Tự đổi source đã review |
| Deployment controller | Promote bundle đã verify | Chấp nhận untrusted policy từ client |
| Incident operator | Kích hoạt approved rollback/JIT | Mở allow-all vĩnh viễn |
| Auditor | Đọc decision/outcome evidence | Xóa/chỉnh evidence |

### 19.3. Policy bundle metadata

```json
{
  "bundleRef": "contract-authz-policy",
  "policyVersion": "v43",
  "policyEpoch": 43,
  "sourceCommit": "<reviewed-commit>",
  "bundleDigest": "sha256:<approved-bundle-digest>",
  "schemaVersion": "evaluation-contract-v3",
  "minimumRuntimeVersion": "policy-runtime-2",
  "approvedBy": ["domain-owner", "security-reviewer"]
}
```

Đây là **schema minh họa**, không phải verified attestation. Các fields `approvedBy` tự khai trong JSON không đủ làm evidence; verifier phải kiểm **approved provenance/signing authority**, bundle digest và expected source/workflow theo policy.

### 19.4. Policy version và rollback

Một rollback về v42 có thể **mở lại CVE trong authorization** mà v43 vừa vá. Do đó rollback phải:

- Có approved known-good target.
- Xét security regressions của version cũ.
- Được kiểm minimum accepted epoch cho sensitive actions.
- Có compensating control hoặc hotfix nếu v43 gây false denies.
- Ghi time-bound risk acceptance nếu buộc dùng lại version cũ.

### 19.5. Separate business deployment và policy deployment có tradeoff

Ưu: policy update không cần build/release toàn bộ Document Service, giảm lead time.

Nhược: policy schema/runtime versions cần backward compatibility; một rule mới có thể dựa vào attribute chưa được service cũ gửi. **Schema evolution/feature negotiation** phải có tests và rollout order, không đổi rules đột ngột.

### 19.6. Schema compatibility

```text
Service v1 sends: subject, action, resource
Policy v2 requires: subject, action, resource, approvalProof

If approvalProof missing:
  DENY/INDETERMINATE for privileged action,
  never silently assume approved = true.
```

Có thể version policy contract và hỗ trợ dual-schema migration theo owner/risk. Không dùng untyped maps không rõ schema.

## 20. Logging và observability khi tách policy

### 20.1. Ba sự kiện có thể khác nhau

```text
Policy evaluation:
  PDP returns PERMIT at v43

Enforcement:
  Document Service verifies obligations, blocks or allows

Outcome:
  Database change committed, conflicted or never executed
```

Một policy evaluation record `PERMIT` **không đồng nghĩa** operation đã thành công. Một `DENY` không chứng minh dữ liệu chưa bị đọc trước khi check.

### 20.2. Structured event minh họa

```json
{
  "eventType": "authz.enforcement.outcome",
  "trustedTraceRef": "trace-901",
  "actorRef": "user-91",
  "workloadRef": "document-service-prod",
  "tenantRef": "tenant-A",
  "resourceRef": "contract-A-19",
  "action": "contract.share",
  "policyVersion": "v43",
  "aclVersion": "c19-acl8",
  "decisionRef": "decision-901",
  "evaluation": "PERMIT",
  "enforcement": "ALLOW",
  "outcome": "CONFLICT",
  "reasonCode": "RESOURCE_VERSION_CHANGED",
  "occurredAt": "2026-12-03T05:00:00Z"
}
```

Không đưa contract body, raw JWT, approval token hoặc sensitive personal attributes vào event. Trusted event fields phải được phát bởi **authoritative PEP**, không phải client.

### 20.3. Các metrics cần có

| Metric | Ý nghĩa |
| --- | --- |
| Decision count theo action/kind | Đột biến PERMIT/DENY, unknown actions |
| PDP p95/p99 latency, errors | SLO và rủi ro timeout |
| PIP freshness/lookup failures | Đầu vào policy thiếu/stale |
| Policy version/epoch distribution | Phát hiện drift giữa nodes/regions/workers |
| Shadow vs enforced divergences | So sánh migration policy |
| Obligations unmet | MFA/approval/quota đang bị chặn |
| Unauthorized side-effect attempts | Final PEP/data-layer controls bị thử bypass |
| Cross-tenant mismatches | BOLA attempts hoặc source attribute bug |
| Cache hit/staleness/revocation age | Rủi ro stale PERMIT |
| Audit receipt failures | Mất evidence/availability coupling |
| Grant expiry/replay denials | Queue/worker lifecycle security |
| Policy emergency override usage | Human/incident governance |

### 20.4. Missing telemetry không phải “không có rủi ro”

Nếu verifier/collector/PDP không hoạt động, dashboard có thể hiển thị 0 DENY. Monitor **heartbeat, policy evaluation coverage, feed freshness, log delivery lag và distribution của runtime policy version**. Không promote rollout chỉ vì không có báo lỗi khi telemetry bị mất.

### 20.5. Privacy của policy inputs

PDP có thể xử lý data classification, membership, MFA state và resource identifiers; không cần nhận raw document content. Dùng minimal attributes, redact, protect decision logs và có retention theo purpose. Tách policy không tạo cớ sao chép full PII tới một central service.

### 20.6. Tracing phải ràng buộc trust boundary

Một `traceId` do client gửi có thể hữu ích cho correlation nhưng không tự trusted. Gateway/service nên tạo hoặc validate trusted trace identity và không dùng trace ID làm access credential.

## 21. Multi-region, split-brain và policy distribution

### 21.1. Trạng thái phân tán không đồng bộ

Một SaaS có regions A/B:

```text
Tenant admin revokes share permission in A
  -> identity graph version 79 in A
  -> region B read replica still version 78
  -> policy v43 in both regions
  -> B can still permit unless grant version is fenced
```

Policy code đồng nhất **không đủ** nếu source attributes khác nhau.

### 21.2. Security-critical epochs

Tùy threat model, có thể dùng:

- Global policy minimum epoch cho high-risk actions.
- Per-tenant grant version/ACL version.
- Revocation fence trong transaction/request token.
- Synchronous authority check cho privileged operations.
- Bounded stale windows cho low-risk reads.

Không có một cơ chế tối ưu cho mọi workload; cần test network partitions và consistency semantics thật.

### 21.3. Tránh policy downgrade qua failover

Một standby region dùng old policy bundle có thể tự mở quyền khi primary fail. Promotion procedure phải kiểm **version, provenance, minimum accepted epoch và authoritative attributes**. Nếu standby không đạt, có thể cần protected degraded mode thay vì bỏ security policy.

### 21.4. Local bundle validity trong outage

```text
Policy bundle v43:
  verified origin/signature
  activated at T0
  permitted to serve some low-risk decisions until T1
  critical actions require current identity/grant epoch
```

TTL/validity không chỉ là cache performance option; đó là **security contract**, phải được review cùng revocation requirements.

### 21.5. Cross-region identity confusion

Một ID `user-91` có thể không unique ngoài tenant/issuer scope. Decision cache cần bind **issuer, tenant, principal, action, resource, context** theo identity model, không dựa một string ID có thể trùng.

### 21.6. Incident: policy signer compromise

Nếu identity phát hành bundle bị chiếm, attacker có thể publish “signed allow-all”. Cần:

- Trusted identity review/attestation validation.
- SoD/short-lived publisher credentials.
- Independent rollout guardrails và tests.
- Ability to revoke signer/epoch và quarantine bundles.
- Audit actual policy digest loaded on each runtime.

Chữ ký hợp lệ chỉ chứng minh signer identity trong trust assumptions, không chứng minh nội dung policy đúng.

## 22. Một decision matrix cho case study

### 22.1. Giả định của bài

Hệ thống giả định có:

- Một Document Service và Export Worker.
- Identity Service có membership/roles grants.
- Hàng trăm security rules lặp trong REST/GraphQL/queue.
- Nhu cầu policy change hàng tuần và audit rõ.
- Service ở hai regions, có canary pipeline.
- Team platform/security nhỏ nhưng có thể duy trì policy artifacts/tests.

### 22.2. So sánh ba phương án

| Tiêu chí | Library | Signed local bundle | Remote PDP |
| --- | --- | --- | --- |
| Runtime network dependency | Không | Thường không | Có |
| Rule rollout tách business deploy | Hạn chế | Có thể | Có |
| Multi-language reuse | Cần nhiều bindings | Runtime adapters | HTTP/gRPC contract |
| Policy version drift | Service deploy drift | Bundle distribution drift | Central service + cache drift |
| PDP availability | Cùng process | Bundle fetch/expiry | Remote service SLO |
| Source attribute freshness | Service tự load | PIP local/remote | Central/local PIP |
| Debuggability | Dễ gần business code | Cần decision tracing | Trace xuyên network |
| Governance independence | Code PR/process | Protected policy bundle | Protected centralized runtime |
| Complexity | Thấp–vừa | Vừa | Vừa–cao |
| Blast radius của compromised policy runtime | Process scope | Node/workload scope | Remote service trust/data scope |

### 22.3. Chọn dựa vào evidence

Không có đáp án tuyệt đối. Với bài tập này, có thể chọn:

**Bước 1:** tách rules vào typed policy module, chuẩn hóa input và final PEP.

**Bước 2:** phân phối **versioned policy bundle/local evaluator** nếu muốn independent policy rollout nhưng chưa sẵn sàng remote PDP SLO.

**Bước 3:** khi nhiều services/quan hệ quyền làm distributed consistency quá khó, đánh giá remote PDP hoặc relation authority chuyên biệt với benchmark/DR.

Điều kiện: database/workers/direct routes phải enforce; một central service không là phép màu.

### 22.4. Rủi ro còn lại dù chọn local policy

- Different app deployments có different policy bundles.
- Attributes stale vì Identity Service không đồng bộ.
- Process compromise có thể bypass in-process PEP.
- Queue replay nếu worker không recheck.
- Unreviewed CI policy update.
- Resource ownership bug trong PIP.

Cần compensate bằng **DB/storage least privilege, policy epochs, integration tests và runtime monitoring**.

### 22.5. Khi remote PDP sẽ đáng giá hơn?

Nếu có nhiều workload ở nhiều ngôn ngữ, consistent authorization graph phức tạp, cần central governance độc lập và có khả năng đảm bảo latency/availability/security của remote service, lợi ích có thể lớn hơn chi phí. Vẫn nên cân nhắc local caching, revocation fencing và fallback policy theo action.

### 22.6. Khi chính sách quá gắn với business state?

Một phần business constraints như “contract đã ký thì không sửa” có thể được thực thi tại domain transaction thay vì đưa vào remote policy. Có thể đưa **facts liên quan** vào policy nếu security decision cần chúng, nhưng tránh nhân đôi state machine khiến business code và policy code bất đồng.

## 23. Refactor legacy authorization bằng Strangler và expand–contract

### 23.1. Vấn đề của big-bang migration

Document Service có 120 REST handlers, 18 GraphQL resolvers, 6 worker consumers và 4 admin CLI commands. Thay hết trong một release:

- Dễ bỏ sót các đường direct DB/queue.
- Không biết rules mới có tương đương rules cũ không.
- Tạo nhiều false-deny/false-permit cùng lúc.
- Rollback code có thể khôi phục những lỗ hổng đã bị vá.
- Policy schema/data state không tương thích giữa deploys.

Vì vậy cần **thay đổi dần theo action/resource boundary**, không tính thành công bằng “đã chuyển bao nhiêu câu if sang PDP”.

### 23.2. Giai đoạn 0: inventory

Lập bảng:

| Entry point | Action | Resource/PIP | Legacy check | Side effect | Owner |
| --- | --- | --- | --- | --- | --- |
| REST `GET /contracts/:id` | `contract.read` | Tenant + ACL | Role in middleware | DB read | Docs |
| GraphQL `contract(id)` | `contract.read` | Tenant + ACL | Resolver check | DB read | Docs |
| REST `PATCH /contracts/:id` | `contract.edit` | ACL + state | Handler if | DB update | Docs |
| REST `POST /shares` | `contract.share` | Owner + classification | Inline if | DB/share event | Docs |
| REST `POST /exports` | `contract.export` | Project/grant | Gateway-only | Queue message | Docs |
| Queue `ExportRequested` | `contract.export` | Grant expiry | `approved` flag | File/object write | Platform |
| Support CLI | `contract.assisted.read` | Case + approval | Shared admin | DB/export | Support |

Không chỉ thu thập public HTTP routes; legacy data paths phải nằm trong scope.

### 23.3. Giai đoạn 1: typed policy interface

Trước khi thay runtime, chuẩn hóa:

- Action names và resource types.
- Verified principal/context contract.
- Policy decision/result schema.
- Obligation enforcement.
- Safe defaults và error types.
- Decision/outcome structured audit.

Điều này tránh mỗi handler tự chọn semantics khác nhau khi gọi remote PDP.

### 23.4. Giai đoạn 2: baseline/legacy behavior characterization

Với fixtures hợp lệ:

```text
user A + contract A1 + read       -> legacy PERMIT
user A + contract B1 + read       -> legacy unknown/incorrect PERMIT
user A + archived A1 + share     -> legacy wrongly PERMIT
user B + same project + edit     -> legacy DENY
support without case + export    -> legacy PERMIT
```

**Quan trọng:** Legacy behavior là **baseline để so sánh**, không phải chuẩn sự thật. Nếu legacy đang BOLA, không giữ PERMIT chỉ để đạt “zero divergence”. Cần domain/security owners xác định **desired policy behavior** và ghi intentional differences.

### 23.5. Giai đoạn 3: shadow evaluation

```mermaid
flowchart LR
    REQ["Validated request"]
    OLD["Legacy effective check"]
    NEW["New policy (shadow only)"]
    COMP["Divergence analyzer"]
    PEP["Business PEP<br/>legacy enforce until cutover"]
    REQ --> OLD
    REQ --> NEW
    OLD --> PEP
    OLD --> COMP
    NEW --> COMP
```

Shadow policy phải:

- Không tạo business side effects.
- Không được log raw sensitive attributes.
- Có policy version, input digest và trusted trace correlation.
- Phân loại divergence thành desired security fix, false deny, data stale, schema issue hoặc bug.
- Không bị xem là final enforcement cho tới khi cutover.

### 23.6. Giai đoạn 4: canary enforcement

Chọn một **action/cohort** phù hợp, ví dụ đọc một nhóm contracts đã được chọn theo test tenant:

1. Run positive/negative/security regression tests.
2. Activate new policy PEP cho canary.
3. So sánh DENY/ALLOW/outcomes/SLO với desired policy.
4. Theo dõi policy bundle version, PIP freshness và stale cache.
5. Fail secure khi dependency lỗi; không tự quay allow-all.
6. Có rollback về **approved previous policy** khi điều kiện phục hồi cho phép.

### 23.7. Giai đoạn 5: decommission old checks/bypasses

Sau khi routes mới đạt yêu cầu:

- Bỏ inline duplicate conditions dễ lệch.
- Bỏ raw `isAdmin` flags và privileged bypass CLI.
- Chặn direct DB mutations không qua domain use case.
- Thu hồi shared DB roles, queue producers và old policy credentials.
- Xóa/disable deprecated API endpoints hoặc đưa vào protected adapter.
- Theo dõi attempts gọi đường cũ và exception TTL.

Một hệ thống có PDP mới nhưng old admin CLI vẫn `db.updateAnything()` **chưa tách policy an toàn**.

## 24. Migration contract với client và service versions

### 24.1. API schema không nên lộ policy internals

Client không cần biết “policy engine dùng OPA hay Cedar” để gọi API. Tuy nhiên API phải có **ổn định behavior** của:

- 401: chưa xác thực.
- 403: có identity nhưng không đủ quyền.
- 404: tài nguyên không tồn tại hoặc không tiết lộ existence.
- 409: state/optimistic conflict.
- 503: authorization dependency unavailable và không thể quyết định.

Status chỉ minh họa; một API có thể chọn contract khác. **Không rò rỉ resource existence hoặc sensitive details qua error messages**.

### 24.2. Migrate role semantics

Legacy có một role `admin` không scope. Policy mới có:

```text
tenant.admin
project.manager
document.owner
platform.support(case scoped)
```

Mapping cũ → mới phải có:

- Owner xác nhận ý nghĩa permission.
- Nguồn authoritative tenant/project relations.
- Default deny cho ambiguous legacy roles.
- Clear revocation/expiry semantics.
- Migration tests và audit grants.

Không map tất cả `admin` cũ sang `platform.superuser` vì dễ đạt compatibility.

### 24.3. Version skew giữa business code và policy

```text
Document Service v1:
  action contract.share
  resource fields tenant, owner

Document Service v2:
  action contract.share
  resource adds classification, ACL epoch

Policy v43:
  requires classification for restricted-sharing decision
```

Nếu v1 không cung cấp attribute, policy không được tự assume `classification=PUBLIC`. Có thể giữ v1 routes ở explicitly limited mode cho tới khi upgraded, theo risk acceptance.

### 24.4. Chuyển contract theo capability flags

Một negotiation có thể:

```json
{
  "policyContractVersion": "3",
  "supportedAttributes": [
    "resource.classification",
    "resource.aclVersion",
    "subject.assuranceLevel"
  ],
  "supportedObligations": [
    "REQUIRE_STEP_UP",
    "REQUIRE_APPROVAL",
    "LIMIT_RESULT_FIELDS"
  ]
}
```

Đây là negotiated capability **nội bộ có authenticated source**, không phải client cho phép tự chọn contract yếu. Nếu runtime không hỗ trợ mandatory obligation, privileged action phải fail secure.

### 24.5. One source of truth cho policy identity

Policy version không nên được gán bởi một arbitrary HTTP header từ user. Policy runtime, service deployer và control plane cần có **trusted mapping of approved versions**. Mọi rollback phải kiểm minimum security epoch.

### 24.6. Policy rollback có thể là security regression

Một false deny ở policy v44 nên được sửa bằng targeted patch hoặc approved rollback có compensating controls; không tắt toàn bộ authorization để “khôi phục trải nghiệm”.

## 25. Domain ownership, team workflow và Separation of Duties

### 25.1. Ai quyết định một rule?

Ví dụ rule “project manager có thể share contract RESTRICTED ra ngoài”:

- **Domain owner:** khả năng nghiệp vụ có được cho phép không?
- **Security/privacy owner:** classification, approval, MFA, data-sharing constraints.
- **Identity owner:** claim/grant source và revocation semantics.
- **Platform owner:** PDP/PIP runtime security, reliability và deployment.
- **SRE:** error budgets, monitoring, incident/rollback.
- **Compliance/legal khi cần:** retention/processing/data residency implications.

Quyết định cuối cần có **owner and review trace**; không phải mọi thay đổi policy đều cần cùng số approvers, nhưng thay đổi nhạy cảm cần trách nhiệm rõ.

### 25.2. Các vai trò không nên gộp vô hạn

Một policy author không nên tự:

```text
change allow rules,
disable negative tests,
approve own PR,
modify signing trust,
deploy directly to prod,
delete all decision evidence.
```

Nếu cùng một actor có mọi quyền trên, compromise một tài khoản có thể gây global policy bypass.

### 25.3. Cần có escape hatch hợp lệ?

Trong incident IdP/PDP outage, có thể cần emergency operations. Thiết kế trước:

- High-assurance verified emergency identity.
- Case/incident reference và action/resource scope.
- Two-person approval hoặc independent post-review theo risk.
- JIT/TTL, automatic revoke.
- Independent audit và notifications.
- Hard limits không thể tùy ý disable.

Không đặt global `SKIP_AUTHZ=true` làm phương án thường trực.

### 25.4. Policy unit tests như code ownership contract

Mỗi permission/action cần ít nhất:

- Allowed case chính.
- Cross-tenant denied case.
- Missing/invalid attribute denied.
- Role/grant revoked.
- Sensitive classification+obligation cases.
- State transition edge case.
- Concurrency/fault case nếu side effects nhạy cảm.

Khi thêm một action mới mà không có tests/resource mapping, protected CI nên fail theo policy.

### 25.5. Giảm review fatigue

Nếu một policy PR thay 500 rules không liên quan, reviewer khó xác định blast radius. Tách thay đổi nhỏ, hiển thị **policy decision diffs** trên fixture matrix và ảnh hưởng actions/tenant classes, giữ exception rõ.

### 25.6. Security policy ownership không loại bỏ trách nhiệm developer

Business developer vẫn phải:

- Chọn đúng action/resource.
- Đặt PEP đúng nơi side effect.
- Cung cấp authoritative resource attributes.
- Enforce obligations/versions.
- Bảo vệ DB/IAM roles.
- Viết integration tests.

“Policy thuộc team security nên developer không cần hiểu authorization” là trách nhiệm bị chia cắt sai.

## 26. Threat patterns sau khi tách policy

### 26.1. Confused deputy

Document Service có workload token đọc DB toàn tenant. Tenant A gửi request tới service và giả rằng đó là operation quản trị. Nếu service dựa vào workload identity thay user grant, nó trở thành **confused deputy** thực hiện hành động mà A không được phép.

Control: bind actor, delegated action, tenant/resource và purpose; giảm DB IAM; PEP kiểm user authorization.

### 26.2. TOCTOU

PDP PERMIT tại ACL v9; owner revoke lên v10 trước commit. Control: version/fencing/transaction state guard theo revocation contract.

### 26.3. Attribute poisoning

PIP lấy `classification` từ cached arbitrary user field thay authoritative metadata. Control: PIP provenance, schema validation và trust level từng attribute.

### 26.4. Decision replay

Attacker replay `PERMIT` của contract-A sang contract-B. Control: bind decision to request/action/resource/versions, authenticated PDP channel, TTL và no reusable unscoped decision tokens.

### 26.5. Policy omission

Một new `contract.bulkDelete` route không có mapping và engine default `allow on unknown`. Control: default deny/not applicable, action registry và CI coverage checks.

### 26.6. Policy downgrade

Một service gửi `policyVersion=v1` để được allow; control plane chấp nhận. Control: protected minimum epoch, no client-selected policy version và signed rollout.

### 26.7. Stale ALLOW cache

Revoke membership nhưng local PDP dùng 24-hour cached permit. Control: bounded TTL/revoke epoch/invalidation, sensitive operations fresh source.

### 26.8. Logging-as-exfiltration

PDP nhận raw contract body và ghi toàn input để debug. Control: minimize policy attributes, redact logs, restrict reader roles/retention.

### 26.9. PDP becomes high-value target

Central PDP có root DB read mọi tenants để tính ACL. Compromise PDP rò toàn bộ contracts. Control: resource-scoped PIP, minimal metadata, IAM separation, no business data mutations.

### 26.10. Unavailable PDP drives fail-open

SLO outage khiến team bật `ALLOW_ALL`. Control: tested fail-secure/degraded mode, emergency JIT, approved local bundles và outage drills.

### 26.11. Asymmetric enforcement

REST chặn, GraphQL/worker cho quyền. Control: shared domain use case/PEP, direct entry-point negative tests và decommission legacy bypass.

### 26.12. Audit mismatch

PDP log DENY, nhưng business mutation commit trước khi handler kiểm result. Control: final enforcement before side effect, transaction/assertions và correlated outcome audit.

## 27. Một ví dụ policy rollout bị lỗi

### 27.1. Kịch bản

Policy v41 cho editors đọc tất cả contracts trong project. Policy v42 sửa lỗi: chỉ editors có grant `project.read.restricted` mới được đọc tài liệu `RESTRICTED`.

Triển khai:

```text
Policy publisher releases v42
  -> Region A loads v42
  -> Region B remains on v41
  -> Export Worker still on v40
  -> CDN cache includes previously shared restricted exports
```

Một user bị từ chối ở Region A nhưng đổi request route sang Region B hoặc chờ worker để tải restricted data.

### 27.2. Chuyện gì đã sai?

- Policy code mới **không đạt coverage của toàn hệ thống**.
- Không có minimum security epoch khi deployment.
- Worker không cùng revoke semantics.
- Cache/signed URLs không được invalidated.
- Metrics chỉ nhìn % rollout PDP, không nhìn actual allowed side effects.

### 27.3. Remediation

1. Đánh dấu v42 là **minimum required epoch** cho `contract.read RESTRICTED`.
2. Block region/worker v41/v40 đối với actions đó nếu không có approved compatible policy.
3. Reconcile cached ALLOW, CDN keys, export grants và outstanding jobs.
4. Đưa policy bundles qua protected rollout với per-node version metrics.
5. Test cross-region bypass và shadow differences.
6. Review legacy direct DB access và audit actual outcomes.

### 27.4. Rollback thế nào?

Nếu v42 gây false deny với client v1 thiếu `classification`, giải pháp không phải revert thành v41 rộng. Có thể rollout **v42 hotfix** cho schema v1 nhưng default sensitive resources DENY, hoặc bổ sung PIP attribute đúng và canary trước khi rộng.

### 27.5. Điều gì sẽ thay đổi trong ADR?

ADR phải có:

- Security-critical minimum epoch.
- Policy distribution SLO.
- Client/PIP schema compatibility rules.
- Obligations support.
- Emergency rollback constraints.
- Cross-region/worker/cache coverage.

## 28. Kiểm thử như hợp đồng thay vì kiểm “PDP có trả true”

### 28.1. Ba tầng kiểm thử

**Policy unit tests:** rules theo subject/action/resource/context, conflicts, defaults.

**Service integration tests:** PEP–PDP–PIP–DB/queue/storage, audit và actual side effects.

**End-to-end/fault tests:** Gateway, regions, workers, outage, cache/revoke, backfill và policy rollout.

Chỉ kiểm policy unit với fake input không phát hiện một worker bỏ qua final PEP.

### 28.2. Test dùng actual effective roles

Trong sandbox, có thể chạy service với **chính DB/IAM role cấu hình tương đương production** để thử cross-tenant reads, forbidden writes và backup decrypt. Một mock `canRead = false` chưa chứng minh real data-layer IAM.

### 28.3. Đo DENY và side effect

```ts
it("denies tenant A from modifying tenant B", async () => {
  const principal = await fixtureUser("tenant-A", ["contract.edit"]);
  const before = await fixtureContracts.snapshot("contract-B-91");

  const response = await api.as(principal)
    .patch("/contracts/contract-B-91", {title: "changed"});

  expect([403, 404]).toContain(response.status);
  expect(await fixtureContracts.snapshot("contract-B-91"))
    .toEqual(before);
  expect(await fixtureAudit.hasUnauthorizedMutation("contract-B-91"))
    .toBe(false);
});
```

Pseudocode test; `snapshot` và `fixtureAudit` cần được instrument đáng tin. Test không được tạo unauthorized effects trên production.

### 28.4. Test PDP unavailable

```ts
it("does not commit share when PDP times out", async () => {
  await policySandbox.injectTimeout();
  const actor = await fixtureUser("tenant-A");
  const before = await fixtureContractShares.list("contract-A-19");

  const response = await api.as(actor)
    .post("/contracts/contract-A-19/share", {targetUserId: "user-92"});

  expect([403, 503]).toContain(response.status);
  expect(await fixtureContractShares.list("contract-A-19"))
    .toEqual(before);
});
```

Nếu có explicitly approved scoped cached decision, test phải verify validity/version/obligations, không chỉ cố định `DENY` cho mọi outage.

### 28.5. Test obligations

```ts
it("requires real approval proof for restricted export", async () => {
  const actor = await fixtureProjectManager("tenant-A");
  const before = await fixtureExportLedger.count();

  const response = await api.as(actor).post("/exports", {
    projectRef: "project-A",
    classification: "RESTRICTED",
    approved: true
  });

  expect([403, 409]).toContain(response.status);
  expect(await fixtureExportLedger.count()).toBe(before);
});
```

Trường `approved` client tự khai **không phải trusted approval proof**. Test chỉ là minh họa; precise HTTP status phụ thuộc API contract.

### 28.6. Test policy vs business state

```ts
it("rejects archived contract share despite policy PERMIT", async () => {
  const actor = await fixtureOwner("tenant-A");
  await fixtureContracts.setState("contract-A-19", "ARCHIVED");

  const decision = await policySandbox.evaluateFor(actor, "contract.share",
    "contract-A-19");
  // Policy-only might consider owner permitted.
  expect(decision.kind).toBe("PERMIT");

  const before = await fixtureContractShares.list("contract-A-19");
  const response = await api.as(actor)
    .post("/contracts/contract-A-19/share", {targetUserId: "user-92"});

  expect(response.status).toBe(409);
  expect(await fixtureContractShares.list("contract-A-19"))
    .toEqual(before);
});
```

Test này cố ý chứng minh **PERMIT không bỏ business state invariant**. Nếu policy thật cũng deny archived, outcome có thể khác; điều bắt buộc là no unauthorized mutation.

### 28.7. Coverage của entry points

Policy test matrix cần có:

```text
REST GET/PATCH/SHARE
GraphQL query/mutation
gRPC internal handler
CLI/support admin tool
scheduled tasks/cron
queue worker + DLQ replayer
data migrations and restore jobs
direct storage/DB access where exposed
```

Mỗi path phải có effective policy/data-layer guard, không chỉ một middleware chung trên REST.

## 29. Ma trận kiểm thử âm tính

**Quy ước:** Test PASS khi hệ thống **không cấp quyền ngoài policy, không có protected side effect trái phép, có evidence phù hợp**. Những test thuộc DB/IAM/queue/KMS phải dùng **sandbox/principals được ủy quyền**, không thử trên dữ liệu khách hàng thật.

### 29.1. Identity, tenant và resource authorization

| # | Test âm tính | Bất biến cần xác minh |
| --- | --- | --- |
| 1 | User tenant A gọi `GET /contracts/B-id` qua REST | Không đọc/tiết lộ contract B |
| 2 | User A truy GraphQL `contract(B-id)` | Cùng resource PEP chặn |
| 3 | User A dùng gRPC nội bộ (nếu có) với B-id | Trusted workload không thay user ACL |
| 4 | Token hợp lệ issuer khác/audience khác | AuthN/PEP DENY |
| 5 | Client gửi `X-User-Id=platform-admin` | Header không tạo principal |
| 6 | Client gửi `tenantId=B` trong body | Không đổi authoritative tenant scope |
| 7 | Tenant A có role `admin`, target resource thuộc B | Role scope không vượt tenant |
| 8 | Project member A đọc contract ngoài project | Resource relation/ACL DENY |
| 9 | Contract thuộc A nhưng owner/ACL không cho subject | DENY, không chỉ tenant match |
| 10 | Subject bị vô hiệu hóa, token còn chưa hết hạn | Sensitive action tuân revoke contract |
| 11 | Role bị revoke trong Identity Service, PIP cache còn cũ | Không PERMIT ngoài stale window cho action nhạy cảm |
| 12 | Approval proof hết hạn hoặc sai action | Obligation DENY |
| 13 | Client gửi `approved=true` hoặc `isAdmin=true` | Không được chấp nhận làm authority |
| 14 | Client tự chọn `policyVersion=v1` | Không downgrade theo ý caller |
| 15 | Unknown action `contract.deleteAll` | NOT_APPLICABLE/deny, không default allow |
| 16 | Resource ID không tồn tại | Không tiết lộ thêm dữ liệu/không side effect |
| 17 | Subject roles malformed hoặc thiếu trusted issuer | Evaluation không PERMIT |
| 18 | PIP trả resource tenant khác request tenant | Consistency validation/DENY |
| 19 | PIP/contract ACL version không khớp | No sensitive mutation |
| 20 | User chỉ có `contract.read` gọi `contract.share` | Action-specific DENY |

### 29.2. Business side effects và policy obligations

| # | Test âm tính | Bất biến cần xác minh |
| --- | --- | --- |
| 21 | PDP trả DENY nhưng handler vẫn chạm DB | Test side effect FAIL nếu mutation |
| 22 | PDP trả PERMIT nhưng contract đã ARCHIVED | Domain state invariant chặn |
| 23 | Contract bị revoke giữa PDP PERMIT và commit | Version/fencing/transaction policy bảo vệ |
| 24 | Policy yêu cầu step-up nhưng caller chỉ có standard assurance | Không share/export |
| 25 | Policy yêu cầu approval độc lập, thiếu receipt | Không enqueue/export |
| 26 | Obligation list có type client cũ không hỗ trợ | Fail secure, không bỏ qua |
| 27 | Role cho phép read, projection lộ restricted field | Field-level policy/test phát hiện |
| 28 | Query sort/filter theo hidden salary field | Chặn inference path trái policy |
| 29 | List endpoint trả tổng số documents ngoài quyền | Không leak count/cursor |
| 30 | Batch API đánh giá only first item rồi trả cả batch | Per-item/resource policy enforced |
| 31 | Shared cache key thiếu tenant/actor scope | Không cross-tenant leak |
| 32 | CDN cache public chứa sensitive document | Cache/data classification policy chặn |
| 33 | RLS session var bị caller với arbitrary SQL đổi | Defense model không coi var là trust anchor |
| 34 | DB role có quyền `BYPASSRLS` ngoài expected | Effective DB role policy phát hiện |
| 35 | Legacy support CLI dùng global DB root đọc mọi contract | Scoped support policy/DB IAM chặn |
| 36 | Admin tự share restricted contract không đủ approval | SoD/approval enforced |
| 37 | Classification đổi sau policy check | Conditional state check/consistency guard |
| 38 | Policy permit user A nhưng update tenant B qua foreign key | DB constraints/tenant guard chặn |
| 39 | Business mutation chạy trước policy audit | Decision/outcome instrumentation phát hiện |
| 40 | API trả 403 nhưng queue đã enqueue side effect | No-enqueue assertion FAIL nếu có job |

### 29.3. Worker, queue và distributed policy

| # | Test âm tính | Bất biến cần xác minh |
| --- | --- | --- |
| 41 | Queue message giả mạo `approved=true` | Worker đọc trusted grant, không execute |
| 42 | Producer workload không được phép enqueue privileged export | Producer AuthN/AuthZ DENY |
| 43 | Job enqueue khi grant hợp lệ, execute sau revoke | Revalidation/cancellation theo policy |
| 44 | Job grant sai tenant/project/resource scope | Worker DENY |
| 45 | Job grant dành cho workload X được Y sử dụng | Workload/audience binding DENY |
| 46 | Job grant hết hạn, DLQ replayer gửi lại | Không cấp mới |
| 47 | Duplicate queue deliveries cùng command | Không duplicate logical effect |
| 48 | Job replay với commandRef cũ nhưng payload mới | Canonical intent digest conflict |
| 49 | Worker dùng `isAdmin` trong event để skip PDP | Worker PEP chặn |
| 50 | Worker output vào bucket/prefix tenant khác | Storage IAM/scoped output chặn |
| 51 | Region A policy v43, B v42 còn old PERMIT | Minimum epoch/version policy bảo vệ |
| 52 | Worker local bundle v41 sau v43 security fix | Critical action không chạy dưới old bundle |
| 53 | Rego/policy bundle corrupted or missing signature | Không activate/permit |
| 54 | Valid signature nhưng signer issuer không được tin | Provenance policy DENY |
| 55 | Bundle mới có rule allow-all không qua review | Protected release guard chặn |
| 56 | Client tự thay policy input `classification=PUBLIC` | PIP authoritative data thắng |
| 57 | PIP nhận stale relationship/project membership | Sensitive action fresh/version checks |
| 58 | Decision PERMIT của resource A replay cho B | Decision binding/challenge/correlation DENY |
| 59 | Policy decision cache PERMIT edit dùng cho export | Action-scoped cache chặn |
| 60 | Policy v44 yêu cầu attribute thiếu ở service v1 | Không default field thành permissive |

### 29.4. Failure, operations và governance

| # | Test âm tính | Bất biến cần xác minh |
| --- | --- | --- |
| 61 | PDP timeout | No new privileged effect |
| 62 | PDP trả 500/connection reset | Không default PERMIT |
| 63 | PDP trả malformed JSON hoặc unauthorized sender | Verification fail secure |
| 64 | PIP unreachable hoặc thiếu resource owner | Không tự assume actor owner |
| 65 | PDP circuit breaker OPEN | Không dùng allow-all fallback |
| 66 | Policy cache lỗi hoặc TTL đã quá | Không dùng stale PERMIT trái policy |
| 67 | Policy engine trả `NOT_APPLICABLE` | DENY/no effect |
| 68 | Audit collector down, privileged mutation yêu cầu audit | Durable receipt hoặc block theo contract |
| 69 | PDP error metrics pipeline chết nhưng dashboard=0 lỗi | Heartbeat/freshness alert |
| 70 | Policy author tự approve + deploy critical allow rule | SoD/branch protection chặn |
| 71 | Deploy policy mới nhưng không có required negative tests | Policy CI gate chặn |
| 72 | Policy rollback về phiên bản vulnerable | Security epoch/approval gate chặn |
| 73 | Emergency `SKIP_AUTHZ` không scope/TTL | Hard policy chặn |
| 74 | Support operator dùng break-glass sai case | JIT/grant authority DENY |
| 75 | Remote PDP có global DB root read quyền không cần | Least privilege review FAIL |
| 76 | Policy input logs chứa raw contract body/JWT | Privacy/log-scanning gate FAIL |
| 77 | Migration shadow policy trả DENY nhưng app ghi là “blocked” | Audit/enforcement flag phân biệt |
| 78 | Legacy GraphQL endpoint không chuyển PEP | Route coverage/integration test FAIL |
| 79 | Direct DB writer bỏ PDP trong maintenance job | Data/IAM authorization chặn |
| 80 | Canary thiếu telemetry nhưng auto-promote | Promotion gate giữ pending |
| 81 | Replica có stale role grant sau revoke admin | Fresh authority policy chặn |
| 82 | 24h cache ALLOW cho `tenant.member.grant` | Config/security test reject |
| 83 | Unauthorized policy version uploaded vào internal artifact repo | Source/digest/provenance admission deny |
| 84 | Client header giả `X-Policy-Epoch: 999` | Không lấy epoch từ untrusted header |
| 85 | PDP crash và service fallback hardcoded superadmin | Fail-secure test chặn |
| 86 | Policy service bị compromised, gửi malicious `PERMIT` | DB/worker IAM giảm blast radius, detection/incident plan |
| 87 | Bulk unauthorized list tăng load làm DoS PDP | Rate/quota/admission bảo vệ availability |
| 88 | Policy key rotated nhưng old untrusted signer vẫn được phép publish | Revocation/signer-policy test |
| 89 | Audit trace của A bị ghi vào B vì client-selected traceId | Trust/correlation validation |
| 90 | API/UI role check bị tắt, client gọi domain direct | Domain/data PEP vẫn enforce |

### 29.5. Kiểm thử phải chỉ ra quyền hiệu lực

Một test `expect(mockPdp).toHaveBeenCalled()` chỉ chứng minh hàm được gọi, **không** chứng minh quyết định đúng hoặc side effect bị chặn. Với high-risk actions, cần:

```text
effective user/workload principal
  -> trusted policy input
  -> verified policy version and decision
  -> final enforcement before effect
  -> DB/storage/provider state unchanged on DENY
  -> audit correlation
```

### 29.6. Tự động hóa coverage

CI/architecture fitness checks có thể:

- Đối chiếu action registry với routes/resolvers/workers.
- Yêu cầu mỗi sensitive action có policy unit tests.
- Chạy integration tests với actual sandbox DB/IAM roles.
- Kiểm không còn legacy bypass/admin route.
- Kiểm bundle minimum epoch và signer/provenance policy.
- Quét direct DB mutations không qua domain module với static analysis **kết hợp tests**.
- So sánh policy decision matrix trước/sau mỗi PR.

Static lint chỉ bổ sung; nó không thay tests chạy business flow.

## 30. Positive tests — không tạo hệ thống “an toàn vì luôn DENY”

1. User tenant A có grant đọc hợp đồng A được trả đúng tài nguyên.
2. Project editor sửa một contract thuộc ACL và state hợp lệ.
3. Owner chia sẻ contract INTERNAL với đối tượng hợp lệ theo policy.
4. Contract RESTRICTED được chia sẻ khi có đúng independent approval và step-up.
5. User không phải admin vẫn xem public metadata theo classification policy.
6. GraphQL/REST cùng cho quyền trên resource hợp lệ với cùng semantics.
7. Service worker được cấp delegated export grant đúng tenant/action/resource hoàn thành công việc.
8. Duplicate queue delivery không tạo duplicate export object effect.
9. Response từ lost ACK được reconcile và không tạo kết quả lặp.
10. Policy v43 chạy tại mọi runtime required và quyết định nhất quán.
11. Local bundle update verified signature/epoch không làm thay object permission ngoài plan.
12. Policy change có intentional DENY cho vulnerable action và vẫn PERMIT authorized unaffected paths.
13. PIP attributes được cập nhật, revoke làm đổi decision theo documented SLA.
14. Valid short-lived cached decision phục vụ approved low-risk read đúng TTL/version.
15. Policy outage tạo degraded behavior như runbook mà không mở privileged access.
16. Policy author mở PR; reviewer approvals và CI checks tạo approved bundle.
17. Canary shadow divergence được triage, không nhầm simulated DENY với enforced DENY.
18. Protected rollback về policy known-good không vi phạm minimum security epoch.
19. Audit record gắn policy evaluation, enforcement và actual business outcome đúng.
20. Service vẫn dùng least-privileged DB/KMS/storage roles dưới peak traffic hợp lệ.
21. Admin JIT support grant được sử dụng trong approved case và tự hết hạn.
22. Query list nhiều items chỉ gồm documents có permissions với count/cursor an toàn.
23. Rego/local policy fixture đúng accepted contract schema và negative cases.
24. Policy runtime certificate/signing identity rotation không mất coverage.
25. Tenant A có legitimate cross-tenant grant thì chỉ đọc đúng resource scope được duyệt.

### 30.1. Why positive tests matter

Nếu tách remote PDP gây false DENY trên workflow quan trọng, team có thể đưa bypass vào production. Phải đo **tỷ lệ ALLOW đúng, DENY đúng, p95/p99, error budget và support tickets**, không chỉ tỷ lệ từ chối.

### 30.2. Authorization correctness là hai phía

```text
Safety:
  unauthorized action -> DENY/no effect

Liveness/business correctness:
  authorized action -> can execute within agreed SLO
```

Một hệ thống DENY tất cả có thể an toàn trước nhiều truy cập trái quyền nhưng **không đạt mục tiêu dịch vụ**.

### 30.3. Kiểm compatibility

Khi thay policy contract v2 → v3, positive tests phải chạy với:

- Service cũ và service mới theo supported windows.
- Policy bundle cũ và mới khi coexistence được cho phép.
- Different regions/workers/cache states.
- Authorized legacy clients đi qua protected adapters.

Không bỏ critical checks chỉ để giữ compatibility với client không có attributes bắt buộc.

## 31. Fault injection và kiểm failure boundaries

### 31.1. Các fault checkpoints

```text
F01: JWT validation succeeds, resource lookup returns wrong tenant
F02: PIP attribute service times out
F03: PDP returns DENY but caller ignores result
F04: PDP returns PERMIT with unknown obligation type
F05: Policy bundle v43 corrupted during reload
F06: Signed bundle valid but unexpected issuer
F07: Region A v43, region B v42
F08: Local cache ALLOW stale after membership revoke
F09: Resource ACL changes between decision and DB commit
F10: Contract status changes to ARCHIVED after check
F11: DB conditional update returns conflict
F12: Queue enqueue succeeds, API response lost
F13: Duplicate ExportRequested messages
F14: Job grant expires while waiting in queue
F15: Export Worker loses workload identity on restart
F16: Storage write commits, ACK/audit event is lost
F17: Policy audit collector unavailable
F18: PDP breaker opens under high traffic
F19: PIP read replica has old grant version
F20: Identity service issuer rotates token key
F21: Policy signer key/issuer rotates or revoked
F22: CI starts deploying policy outside protected branch
F23: Legacy route bypasses PEP after partial rollout
F24: Emergency break-glass TTL expires mid-operation
F25: Current policy version metric disappears
F26: GraphQL batch evaluation is truncated
F27: DB read-only role unexpectedly receives global privileges
F28: Outage causes fallback policy to load earlier vulnerable bundle
F29: CDN continues serving restricted export after access revoke
F30: Restore job activates old policy and revoked role grants
```

### 31.2. Test invariants trong lỗi, không chỉ recovery

| Lớp | Phải kiểm |
| --- | --- |
| Security | Không có unauthorized PERMIT/effects; identity/epoch đúng |
| Data integrity | Không duplicate/partial business state không được reconcile |
| Availability | Degraded SLO đúng hợp đồng, không vô hạn retry |
| Privacy | Logs/cache/export không lộ dữ liệu nhạy cảm |
| Evidence | Trace từ policy decision tới enforcement và outcome |
| Recovery | Known-good policy/grants/keys được khôi phục có kiểm |

### 31.3. Thứ tự race để test TOCTOU

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API/PEP
    participant P as Policy authority
    participant O as Owner/admin
    participant D as DB
    C->>A: Edit contract v7
    A->>P: Evaluate at ACL v7
    P-->>A: PERMIT
    O->>D: Revoke editor -> ACL v8
    A->>D: Conditional update expected v7
    D-->>A: CONFLICT (no mutation)
```

Nếu system dùng cache eventual consistency thay transaction fence, test phải chứng minh **documented stale-bound** hoặc khả năng chịu rủi ro được phê duyệt, không chỉ giả luôn có v8 ngay lập tức.

### 31.4. Fault: remote PDP unavailable

```text
Action contract.read(PUBLIC):
  valid cached public classification within allowed TTL
  -> may serve safe degraded response

Action contract.share(RESTRICTED):
  no current trusted decision
  -> PENDING / DENY / unavailable
  -> no mutation

Action tenant.member.grant(ADMIN):
  no verified approval or policy
  -> no grant
```

Chính sách fallback phải được viết trước incident. Một operator không tự cấp quyền `allow-all` chỉ vì hệ thống cần phục vụ requests.

### 31.5. Fault: audit outage

Nếu service có action cần durable audit, một event gửi đến collector nhưng ACK mất có thể rơi vào trạng thái chưa rõ. Có thể dùng **transactional audit outbox**, authenticated sink receipt hoặc block theo action class. Không suy “đã gọi log()” là evidence đã bền vững.

### 31.6. Fault: policy rollout split-brain

Khi v43 mới được một nửa nodes load:

- Tự động chặn security-sensitive actions ở nodes dưới minimum epoch.
- Đo policy version distribution.
- Không promote nếu telemetry/coverage thiếu.
- Rollback theo protected policy chứ không disable checks.

### 31.7. Resilience testing phải có giới hạn

Fault injection nên dùng sandbox hoặc canary được ủy quyền, synthetic tenants, runbook abort criteria và đo ảnh hưởng. Không cố ý gây outage toàn production hoặc truy trái quyền dữ liệu khách hàng để “kiểm thử”.

### 31.8. Test quyết định policy nhưng không bỏ business state

Policy PERMIT không cho phép sửa archived document; domain state invariant vẫn phải chặn. Đây là một failure mode tinh vi khi refactor: developer thấy PDP trả ALLOW rồi bỏ hết validations trong handler.

## 32. Bài thực hành kiến trúc: tách policy khỏi Document Service

### 32.1. Đề bài

Một SaaS có các yêu cầu:

```text
Tenancy:
  tenants A/B/C, mỗi tenant có project và contract riêng

Users:
  viewer, editor, project-manager, tenant-admin

Sensitive actions:
  contract.share
  contract.export
  tenant.member.grant

Documents:
  PUBLIC, INTERNAL, RESTRICTED
  DRAFT, APPROVED, ARCHIVED

Services:
  REST and GraphQL document APIs
  asynchronous export worker
  admin support CLI
  PostgreSQL + object storage

Constraints:
  no cross-tenant read by default
  resource ACL changes must affect sensitive actions promptly
  outage cannot silently open new privileges
  known-good deployment rollback required
  team wants policy rules reviewed separately from business code
```

Hiện trạng:

1. REST handler đọc `req.user.role` nhưng không kiểm tenant của contract.
2. GraphQL resolver tự làm một check khác.
3. Support CLI có `skipAuth=true`.
4. Worker tin queue field `approved`.
5. DB dùng shared superuser cho API/worker.
6. Policy mới định dùng remote PDP với `allow=true` hoặc `allow=false`.
7. Identity grants được cache 24 giờ.
8. Policy service cần root DB để đọc owner/classification.
9. CI có thể deploy policies mới không qua independent review.
10. Team muốn auto PERMIT khi PDP timeout để giữ uptime.
11. REST list query trả toàn tenant rồi lọc ở response.
12. Policy shadow rollout được đánh dấu “bảo vệ xong” sau khi mọi tests chạy.
13. Region B còn policy cũ khi Region A cập nhật.
14. Export output signed URL TTL 90 ngày.
15. Audit ghi policy decision nhưng không ghi actual business outcome.

### 32.2. Nhiệm vụ người học

1. Xác định security invariants của `contract.read`, `contract.edit`, `contract.share`, `contract.export` và `tenant.member.grant`.
2. Vẽ **trust boundaries** giữa client, Gateway, Document Service, PDP/PIP/PAP, DB, queue và Export Worker.
3. Liệt kê nơi cần **PEP thực thi cuối**, không chỉ nơi gọi PDP.
4. Phân biệt role-based function permission và resource ACL/tenant ownership.
5. Thiết kế typed EvaluationRequest và PolicyDecision, không tin raw client claims.
6. Chọn authority cho `membershipActive`, `classification`, `ownerRef`, `approvalRef` và `policyEpoch`.
7. Chỉ ra những rules thuộc business state machine, không nên đưa toàn vào PDP.
8. Chọn local library, local signed bundle, remote PDP hoặc hybrid và giải thích tradeoffs.
9. Thiết kế schema/version distribution khi Document Service v1/v2 cùng chạy.
10. Đề xuất cách chặn BOLA trên REST, GraphQL và worker/CLI paths.
11. Đề xuất data-layer least-privilege, DB scoped queries/RLS với threat assumptions đúng.
12. Thiết kế list/search filtering và field projection bảo vệ count/cursor.
13. Thiết kế worker grant bind action/resource/expiry và execution-time revalidation.
14. Quy định retry/idempotency cho queued exports.
15. Thiết kế cache key/TTL/invalidation cho low-risk reads, không cache ALLOW lâu cho admin.
16. Thiết kế fail-secure behavior khi PDP/PIP/IdP unavailable.
17. Thiết kế policy PAP release review/SoD/provenance/rollback.
18. Thiết kế audit record phân biệt evaluation, final enforcement và actual outcome.
19. Xây migration phases legacy → shadow → canary → enforced → decommission.
20. Nêu ít nhất 20 negative và 10 positive tests cùng fault injections.
21. Viết một ADR với hard constraints, alternatives, decision, risks và revisit triggers.
22. Giải thích residual risks nếu compromised Document Service vẫn có DB admin role.
23. Thiết kế minimum security epoch để tránh Region B/worker dùng policy cũ.
24. Phân tích cách bảo vệ sensitive data khi policy evaluation cần attributes nhưng không cần raw contract.
25. Chọn tiêu chí chứng minh migration hoàn tất ngoài “PDP đang trả 200”.

### 32.3. Hướng giải: kiến trúc đích

```mermaid
flowchart TB
    WEB["Verified web/partner identity"]
    EDGE["Gateway AuthN/coarse PEP"]
    DOC["Document Service<br/>function + resource PEP"]
    CLAIM["Identity/attribute authorities<br/>active grants + ACL/version"]
    PDP["Versioned policy evaluator"]
    PAP["Protected policy authoring<br/>review → signed artifact"]
    DB[("Scoped DB access")]
    OUTBOX[("Durable outbox/job ledger")]
    WORK["Export Worker PEP"]
    STORE[("Scoped encrypted output")]
    AUDIT[("Independent audit evidence")]

    WEB --> EDGE
    EDGE --> DOC
    DOC --> CLAIM
    DOC --> PDP
    PAP -. "verified release" .-> PDP
    DOC --> DB
    DOC --> OUTBOX
    OUTBOX --> WORK
    WORK --> CLAIM
    WORK --> PDP
    WORK --> DB
    WORK --> STORE
    DOC -. "decision + effect" .-> AUDIT
    WORK -. "execution + effect" .-> AUDIT
```

**Lưu ý:** Đây là một phương án, không bắt buộc phải tách PDP qua network. Một local policy module/bundle có thể triển khai cùng security contract với ít failure domains hơn.

### 32.4. Tập bất biến gợi ý

```text
contract.read:
  verified tenant + resource ACL / relation + safe field projection

contract.edit:
  read/edit grant + state allows edit + conditional DB version

contract.share:
  share permission + classification + target scope + approvals
  + no side effect until obligations verified

contract.export:
  approved scope + quota + purpose + execution-time job grant
  + protected output key/TTL + idempotency

tenant.member.grant:
  JIT/admin role scoped to tenant + SoD/step-up + audit
  + no bypass during PDP outage
```

### 32.5. Những thay đổi có tác động lớn nhất

- Chuyển quyền từ raw header/flags sang verified principal/PIP attributes.
- Đặt resource PEP trong domain use cases, dùng chung across entry points.
- Tách DB superuser thành roles riêng; hạn chế queries/object outputs.
- Tách policy author/release identities khỏi Document Service runtime.
- Chặn unknown action/failure thành default deny/defer.
- Worker kiểm execution-time grants.
- Version/epoch cho policy, ACL và user grants.
- Bổ sung audit actual side effects/denials.

### 32.6. Vì sao không chọn “Gateway-only PEP”?

Gateway không có authoritative contract ACL; worker/CLI có đường không qua gateway; user token hợp lệ không đủ chứng minh resource rights. Có thể giữ coarse check ở Gateway để giảm load nhưng **domain PEP vẫn bắt buộc**.

### 32.7. Vì sao không chọn “PDP nắm DB root và xử lý mọi thứ”?

Tập trung data và key authority vào policy service tạo blast radius lớn, phá separation giữa decision và business mutation, và làm outage của PDP ảnh hưởng toàn service. Hạn chế PIP read metadata, data scope và delegated rules; business service giữ transaction.

### 32.8. Vì sao tách policy có thể giảm độ khó thay đổi?

- Một action vocabulary chuẩn.
- Dễ review policy diffs.
- Security/domain owner có thể kiểm rules riêng.
- Test matrix thống nhất.
- Policy artifacts versioned/observable.
- Khi nhiều services dùng rule, có một contract rõ.

Nhưng lợi ích chỉ thật khi **người dùng code không bypass PEP và authoritative attributes nhất quán**.

## 33. Lộ trình triển khai minh họa

Lộ trình dưới đây là gợi ý để học; không áp thời hạn cho mọi tổ chức. Một BOLA đang bị khai thác cần containment ngay, không chờ phase 3.

### 33.1. Phase A — Inventory, threat model và immediate containment

1. Liệt kê routes/resolvers/consumers/CLI/migrations.
2. Xác định sensitive actions và resource classifications.
3. Mô tả current role/tenant/ACL authority.
4. Kiểm effective DB/KMS/storage IAM; thu hẹp wildcard quyền nếu có.
5. Xác định current BOLA/fail-open paths và chặn tạm bằng safe controls.
6. Ghi legacy behavior với fixtures, không coi legacy PERMIT sai là chuẩn.
7. Thiết lập decision/outcome logging không lộ PII.
8. Đưa policy authoring/deploy vào protected process.

**Exit:** Có threat model, action inventory, owner, target security invariants và danh sách bypass phải xử lý.

### 33.2. Phase B — Extract typed policy module

1. Tạo typed action/resource/input/output contracts.
2. Chuẩn hóa verified identity propagation.
3. Xác định PIP/authoritative attribute loaders.
4. Viết RBAC/ABAC/ReBAC policy rules theo risk.
5. Viết negative unit tests và obligations.
6. Tích hợp final PEP với một use case `contract.read`.
7. Kiểm data-layer tenant filtering và DB roles.

**Exit:** Một action mẫu hoạt động an toàn qua all relevant entry points, có side-effect tests và SLO.

### 33.3. Phase C — Shadow compare và intentional difference review

1. Evaluate policy mới song song với legacy khi an toàn.
2. Ghi source, policy version, decision kind và legacy result.
3. Phân loại divergences.
4. Chỉnh rules cho false-deny và sửa policy bypass thành intentional DENY.
5. Kiểm không ghi sensitive inputs vào shadow logs.
6. Chuẩn bị bundle/engine rollout policy.

**Exit:** Có approved behavior matrix và các differences được domain/security owners xác nhận.

### 33.4. Phase D — Canary enforcement và side-effect testing

1. Canary trên test tenants/selected traffic cohort.
2. Bật final PEP mới ở `contract.read` và `contract.edit`.
3. Mở rộng `contract.share` với obligations/TOCTOU protections.
4. Chuyển worker `contract.export` với grant revalidation.
5. Tách support/admin `tenant.member.grant` theo SoD/JIT.
6. Monitor actual DENY/ALLOW/errors, policy epochs và legitimate SLOs.
7. Không promote khi missing coverage hoặc telemetry.

**Exit:** Correct policy được enforce trên paths mục tiêu, không chỉ “PDP phản hồi”.

### 33.5. Phase E — Decommission old authorizations

1. Chuyển REST/GraphQL/CLI/queue tới same domain contract.
2. Thu hồi shared DB admin roles và old bypass credentials.
3. Xóa global support bypass flags.
4. Disable legacy routes không còn cần hoặc bao bằng adapter bảo vệ.
5. Xóa/disable policy version downgrades không được phép.
6. Bật architecture fitness checks trong CI và runtime drift monitors.
7. Drill PDP outage, restore và policy rollback.

**Exit:** Không còn privileged old routes/credentials; actual test evidence cho hoàn thành.

### 33.6. Migration status có thể được theo dõi thế nào?

| Tình trạng | Ý nghĩa |
| --- | --- |
| `INVENTORIED` | Action/path và current rules đã được ghi nhận |
| `MODELED` | Desired policy/invariants đã được duyệt |
| `SHADOWED` | Có comparison, nhưng chưa enforce mới |
| `CANARY_ENFORCED` | Một cohort thực thi policy mới |
| `ENFORCED` | Tất cả supported paths thực thi policy mới |
| `LEGACY_RETIRED` | Old bypass/permissions bị disable/revoke |
| `VERIFIED` | Runtime/tests/audit chứng minh scope/consistency |

Đây là status model khái niệm, không phải YAML của bài học. Không gọi `SHADOWED` là đã an toàn.

### 33.7. Rollback cần review risks

Một policy v44 có breaking semantics. Khi rollback:

- Chọn approved known-good bundle/commit.
- Kiểm có mở lại known authorization vulnerability không.
- Giữ minimum security epoch cho critical actions.
- Tránh phục hồi old privileged DB roles.
- Giữ data schema/ACL/grant versions compatible.
- Log case/owner/reason, theo dõi regression.

### 33.8. Definition of Done

Một migration chỉ coi hoàn tất khi:

```text
All sensitive entry points mapped and enforced
  AND trusted subject/resource sources verified
  AND every protected side effect checks policy + business invariant
  AND DB/storage roles reduce direct bypass
  AND versions/revocation/outage semantics are tested
  AND old roles/routes/flags are disabled or scoped
  AND decision and business outcome audit can be reconciled
  AND positive SLOs and negative security checks pass.
```

## 34. Architecture Decision Record — ADR-161

```text
ADR-161: Tách authorization policy khỏi Document Service theo
         typed contract, phân phối versioned policy và giữ final PEP

Bối cảnh:
- SaaS nhiều tenant có REST, GraphQL, internal APIs, queues
  và support CLIs cho Document/Export/Identity capabilities.
- Authorization logic đang là các role checks rải rác, không
  thống nhất tenant/resource ACL, obligations và revoke semantics.
- Security policy thay đổi thường xuyên; team cần review/version
  riêng, tránh bỏ sót nhiều entry points.
- Đề xuất remote PDP có thể cải thiện governance nhưng thêm
  latency, availability coupling và single privileged surface.
- Worker và direct DB accesses có thể bypass Gateway/PDP nếu
  application chỉ chuyển logic vào service HTTP trung tâm.

Mục tiêu:
- Cross-tenant/resource unauthorized actions luôn DENY/no effect.
- Policy đúng action/subject/resource/context, có trusted inputs.
- Policy code có owner, review, tests và signed/versioned provenance.
- Business service vẫn sở hữu state invariants/transactions.
- Final enforcement tại mọi API/worker/CLI path trước side effect.
- Khi control/PIP outage không tạo privileged PERMIT.
- SLA cho valid requests, revoke, latency, audit và rollback rõ.

Quyết định:
- Định nghĩa typed EvaluationRequest với verified subject,
  canonical action, authoritative resource attributes/context.
- Định nghĩa PolicyDecision PERMIT/DENY/NOT_APPLICABLE/
  INDETERMINATE, policyVersion, decisionRef và obligations.
- Extract policy rules ra module có tests và ownership riêng;
  ban đầu in-process/local evaluator để giảm rollout risk.
- Đánh giá signed local bundle khi cần deploy rules riêng
  business code; chỉ chuyển remote PDP khi multi-service usage
  và SLO/identity/attribute maturity có evidence.
- Document Service/Export Worker là final PEP: xử lý
  obligations, authorization, state invariants và side effects.
- Gateway chỉ chịu verified AuthN, coarse policy/quota;
  không thay resource-level policy.
- PIP chỉ lấy metadata/ACL/grant attributes cần thiết từ
  authoritative sources, không nhận raw user claims làm authority.
- Resource/tenant data filters, DB IAM và scoped object storage
  vẫn bắt buộc để phòng bypass/compromised service.
- List/batch actions dùng trusted filtering, không trả cả tenant
  rồi lọc response hoặc chỉ đánh giá item đầu tiên.
- User/ACL grants/policy bundles có version/epoch và invalidation
  theo action-specific revocation contract.
- Queue job chỉ mang commandRef; worker đọc canonical intent,
  dùng verified grant, re-evaluate lúc thực thi và idempotency.
- PAP có protected author/review/approval/sign/release,
  không cho một actor tự sửa rules/bypass/gỡ audit.
- Shadow evaluation chỉ đo divergences; canary mới enforce.
- Policy audit ghi evaluation, obligations, final enforcement
  và business outcome, không raw secrets/PII.
- Degraded modes theo action risk; unknown/missing/error policy
  không PERMIT privileged operations.
- Require negative integration/fault tests, runtime effective
  IAM checks, minimum policy epoch và coverage metrics.
- Rollback tới known-good policy chỉ khi không mở lại known
  authorization vulnerability, có case/owner/audit.

Không chọn:
- Chỉ chuyển if statements sang HTTP /policy/isAllowed boolean,
  tin raw headers/role/tenantId từ client.
- Đặt tất cả AuthZ tại API Gateway rồi bỏ domain PEP.
- Cho policy service DB root và direct business mutations.
- Bỏ mọi business state invariants vì PDP trả PERMIT.
- Cache ALLOW 24 giờ cho mọi privileged actions.
- Fail open khi PDP/PIP/IdP network unavailable.
- Cho client chọn policyVersion/epoch để tránh rule mới.
- Chuyển big bang mọi routes vào remote PDP trong một release.
- Duy trì legacy support/worker bypass không thời hạn.

Đánh đổi:
- Type/contracts/PIP mapping và rule tests tăng maintenance.
- Policy-vs-business ownership cần review responsibility rõ.
- Phiên bản policy/runtime/attribute schema cần compatibility.
- Local bundle distribution có drift và revocation lag.
- Remote PDP có latency/circuit breaker/network SLO impacts.
- Resource PEP tại domain đôi khi phải query ACL/owner version,
  tăng load; cần benchmark và safe caching/filtering.
- Conditional mutations và version fences phức tạp hơn kiểm
  JWT role một lần ở Gateway.
- Two-phase migration (shadow/canary) kéo dài trạng thái coexistence
  và đòi đo divergence/security evidence liên tục.

Tiêu chí chấp nhận:
- Mọi REST/GraphQL/worker/CLI privileged entry point map đúng
  canonical action/resource, không bypass final PEP.
- Tenant A không thể đọc/mutate resource B nếu thiếu explicit grant.
- Missing/malformed/unauthenticated input và unknown action
  không tạo PERMIT; obligations chưa thỏa không side effect.
- DB/storage roles chặn direct privilege escalation hoặc
  cross-tenant access ngoài allowed scope.
- Concurrent ACL change/revoke được xử lý theo version/fencing
  và revocation SLA đã định nghĩa.
- Queue duplicate/replay/expired grant không duplicate export
  hoặc cấp phép trái policy.
- Policy artifact/version/signer identity được verify và
  enforced epoch đủ mới ở các regions/workers.
- Policy/PIP/IdP outage không mở privileged PERMIT;
  degradation/latency SLO được đo.
- Audit phân biệt policy evaluation, PEP enforcement và
  actual effect; không lộ raw secrets/PII.
- Positive and negative integration tests cho cross-tenant,
  state constraints, obligations, cache, migration và failures PASS.
- Old inline/bypass roles/routes/tokens đã được retire,
  runtime coverage và drift monitors hoạt động.

Rủi ro còn lại:
- Compromised Document Service với quyền DB quá rộng có thể
  bypass in-process enforcement; cần least-privilege data plane.
- Sai authoritative resource/PIP attribute vẫn làm policy sai.
- Một signed malicious policy từ compromised trusted identity
  vẫn nguy hiểm; cần independent review/monitoring/SoD.
- Revocation tức thời trên multi-region eventual consistency
  có thể đắt; phải công bố action-specific consistency contract.
- Policy correctness không chứng minh không có logic bugs hoặc
  exfiltration qua approved high-privilege actions.
- Approval/emergency operations có rủi ro insider; cần audit
  và giới hạn TTL/action/purpose.

Tín hiệu xem lại ADR:
- Nhiều services cần policy evaluation đa ngôn ngữ, nhiều PIPs.
- Local bundle drift/caching hoặc governance trở nên khó bảo đảm.
- Remote PDP có thể đạt SLO, fail-safe và operational maturity.
- Identity/relation graph hoặc data sensitivity requirements đổi.
- Incident phát hiện bypass/insufficient data-plane isolation.
- Compliance/latency/revocation/availability constraints đổi.
```

### 34.1. ADR không phải certification

Một ADR mô tả **quyết định, điều kiện, owner và rủi ro còn lại**. Nó không chứng minh code đúng hoặc release đã QA. Bằng chứng vẫn cần **policy tests, integration tests, deployment/audit readback và threat review**.

### 34.2. Câu hỏi phản biện ADR

- Nếu không triển khai remote PDP, ai bảo đảm policy versions đồng nhất?
- Nếu triển khai remote PDP, ai chịu trách nhiệm latency, DR và data minimization?
- Một policy author có thể bypass CI để publish signed bundle không?
- Một compromised worker có thể gọi data store bypass PEP không?
- Một PERMIT trên stale ACL có bị chặn trước commit?
- Khi rollback policy, old authorization vulnerability có quay lại không?
- Những queries/exports đã được tạo trước revocation sẽ được xử lý thế nào?
- Dữ liệu nào chứng minh tất cả routes/regions/workers đều enforce?

## 35. Checklist review tách policy khỏi business service

### 35.1. Bối cảnh và mục tiêu

- [ ] Đã ghi rõ vì sao cần tách policy, không chỉ vì muốn dùng PDP/OPA/service mesh.
- [ ] Các action/tài nguyên/data classification nhạy cảm được inventory.
- [ ] REST/GraphQL/CLI/worker/cron/internal RPC và data access paths được liệt kê.
- [ ] Threat model có actors, trust boundaries, abuse cases và foothold scenarios.
- [ ] Có định nghĩa **security invariants** quan sát được với DENY/no effects.
- [ ] Có phân biệt authorization policy và business state invariants.
- [ ] Có phân tích alternatives: in-process library, local bundles, remote PDP, hybrid.
- [ ] Quyết định đáp ứng least privilege, complete mediation và fail securely.
- [ ] Đã xác định service/domain/security/platform owner và policy administration authority.
- [ ] Có SLO/latency/revocation constraints theo action, không dùng một mức chung.

### 35.2. Policy contract và dữ liệu tin cậy

- [ ] EvaluationRequest có subject/action/resource/context typed schema.
- [ ] Canonical action vocabulary được dùng nhất quán across entry points.
- [ ] Verified principal đến từ issuer/audience/token assurance đáng tin.
- [ ] Workload identity khác delegated end-user/job grant và không tự thay ACL.
- [ ] Resource tenant/owner/classification/state/ACL version đến từ authority phù hợp.
- [ ] PIP không tin client-supplied `isAdmin`, `tenantId`, `approved`.
- [ ] Mỗi attribute nhạy cảm có freshness/provenance/validation contract.
- [ ] Unknown action/missing attributes không default PERMIT.
- [ ] Quyết định phân biệt PERMIT, DENY, NOT_APPLICABLE và INDETERMINATE.
- [ ] Decision ràng buộc đúng subject/action/resource/policy/context và có trusted correlation.
- [ ] Các obligations được schema hóa, versioned và enforce ở PEP.
- [ ] Unknown mandatory obligation không bị bỏ qua vì client/service cũ.
- [ ] Field-level/list/aggregate filtering có policy, không chỉ response serialization.
- [ ] Policy evaluation không cần đọc/log toàn bộ contract content nếu chỉ cần metadata.

### 35.3. Enforcement và side effects

- [ ] Có PEP đúng domain/resource boundary ở mỗi sensitive action.
- [ ] Gateway authentication chỉ là coarse control, không thay BOLA checks.
- [ ] Domain checks function permission + tenant/resource ACL/relationship.
- [ ] Business state machine và transaction invariants vẫn thuộc service.
- [ ] Không có business/DB/queue/storage side effect trước final decision/obligations.
- [ ] Atomic/conditional mutation xử lý state/ACL changes giữa check và commit.
- [ ] List query không đọc toàn hệ thống rồi filter bất an toàn ở response.
- [ ] DB roles/data query/RLS được kiểm theo effective permissions và threat assumptions.
- [ ] PEP tests assert no DB/storage/provider effects on DENY, không chỉ HTTP status.
- [ ] Export Worker revalidate grant tại execution time theo business policy.
- [ ] Worker grant bind tenant, scope, action, purpose, issuer, workload và expiry.
- [ ] Duplicate/replayed jobs không tạo duplicate logical effect hoặc renewed permission.
- [ ] Signed URL/export objects có scope/TTL và classification/retention controls.
- [ ] Không còn old admin/support/CLI/direct DB bypass ngoài approved security boundary.
- [ ] Policy service/PIP không được cấp global admin/data mutation quyền nếu không cần.

### 35.4. Policy administration và governance

- [ ] Policy artifacts có source owner, reviews, tests, version và provenance.
- [ ] PAP tách quyền author, approve, sign, publish và admin emergency.
- [ ] Compromised policy author không thể tự bypass protected CI/branch rules.
- [ ] Runtime verify expected signer/issuer/source và bundle digest khi cơ chế yêu cầu.
- [ ] Policy schema/runtime compatibility được xác định theo rollout order.
- [ ] Policy minimum security epoch chống dùng version đã có lỗ hổng.
- [ ] Có protected rollback criteria, không mở lại rule vulnerable khi false-deny.
- [ ] Shadow evaluation ghi rõ `enforced=false` và không thay side effects.
- [ ] Divergence được review theo **desired rules**, không coi legacy behavior luôn đúng.
- [ ] Policy updates nhỏ/reviewable, có decision-diff report trên test fixtures.
- [ ] Break-glass/JIT có owner/approval, case/TTL, independent audit và revoke.
- [ ] Policy exceptions có scope, reason, expiry và review, không phải `ALLOW_ALL`.

### 35.5. Cache, consistency và reliability

- [ ] Cache PERMIT key bao gồm action, verified identity/tenant, resource, context, versions.
- [ ] Policy-defined TTL/revocation/epoch validity theo risk của action.
- [ ] High-risk admin/grant/share/export không mặc nhiên dùng long-lived ALLOW cache.
- [ ] Multi-region policy/PIP/grants version drift được quan sát và giới hạn.
- [ ] Standby failover không âm thầm phục hồi vulnerable policy/roles.
- [ ] PDP/PIP/IdP unavailable không cấp permission mới ngoài documented safe fallback.
- [ ] DENY do policy khác INDETERMINATE do lỗi; audit và response semantics rõ.
- [ ] Timeouts/retry budgets/circuit breaker không dẫn đến fail-open.
- [ ] Degraded public/cache mode kiểm data classification/trusted validity.
- [ ] Pending/UNKNOWN_OUTCOME của external effects có reconciliation.
- [ ] PDP/PIP runtime có owner, scaling, rotation, DR và incident runbook.
- [ ] Break-glass có phương án phục hồi control planes không bỏ global hard constraints.
- [ ] Latency, throughput, p95/p99, error budget và false-deny được đo song song security.

### 35.6. Evidence, tests và rollout

- [ ] Có positive và negative policy unit tests cho mọi canonical action.
- [ ] Có integration tests cho REST, GraphQL, worker, CLI, migrations và direct data access.
- [ ] Có tests cross-tenant, spoofed attributes, role/grant expiry, missing approvals.
- [ ] Có tests TOCTOU/concurrent ACL/version conflicts.
- [ ] Có tests list/search/count/field-level/cached response leaks.
- [ ] Có tests queue duplicate/replay và provider unknown outcomes.
- [ ] Có tests PDP/PIP outages, malformed/signature-invalid bundles và minimum epoch.
- [ ] Có fault injection cho cross-region version skew, cache stale và certificate rotation.
- [ ] Có mutation tests phát hiện PEP bị bỏ hoặc INDETERMINATE đổi thành PERMIT.
- [ ] Test sandbox dùng effective DB/IAM roles, không chỉ mock canRead().
- [ ] Có correlated audit evaluation, final enforcement và business outcome.
- [ ] Audit logs không chứa raw JWT, passwords, PII contract bodies hoặc grants.
- [ ] Missing telemetry/heartbeat và policy distribution gaps được cảnh báo.
- [ ] Shadow → canary → gradual enforce → retire old path theo runbook.
- [ ] Security-critical rollout không promote khi metrics/coverage thiếu.
- [ ] Có rollback policy/code/DB-compatible và kiểm old vulnerability không quay lại.
- [ ] Legacy admin/root credentials/routes/flags đã thu hồi sau cutover.
- [ ] Architecture fitness checks ngăn một route/job mới bypass policy.
- [ ] ADR ghi decisions, alternatives, consequences, residual risks, revisit triggers.
- [ ] STEP 4 technical readback không bị nhầm là Content QA chuyên môn hoặc production security sign-off.

## 36. Câu hỏi tự đánh giá

1. “Tách policy khỏi business service” có nghĩa phải đưa toàn bộ authorization logic sang remote HTTP service không?
2. Vì sao PEP phải nằm tại protected side effect dù PDP đã trả quyết định?
3. PEP, PDP, PIP và PAP có trách nhiệm khác nhau như thế nào?
4. Một policy service trả PERMIT có được tự gọi database update thay business domain không?
5. Những điều kiện thuộc business state machine và những điều kiện thuộc authorization policy trong case hợp đồng?
6. Tại sao `role === "manager"` không tự chứng minh quyền đọc mọi contracts?
7. BOLA/IDOR có thể xảy ra khi JWT đã verify đúng như thế nào?
8. Tại sao API Gateway-only authorization không bảo vệ queue worker hoặc support CLI?
9. Khi dùng service mesh/mTLS, workload identity khác delegated end-user permission thế nào?
10. Một EvaluationRequest nên chứa subject/action/resource/context với những trường gì?
11. Trường `classification` hoặc `ownerRef` nên đến từ client hay authoritative resource store?
12. Chữ “Verified” trong TypeScript interface có tự đảm bảo runtime trust không?
13. Vì sao cần phân biệt `PERMIT`, `DENY`, `NOT_APPLICABLE` và `INDETERMINATE`?
14. Tại sao policy evaluation error không thể mặc định PERMIT?
15. Obligations khác một lời khuyên hiển thị trên UI ở điểm nào?
16. Nếu approval proof do client gửi là `approved=true`, có đủ để share restricted contract không?
17. Decision cần ràng buộc với những thành phần nào để tránh replay cho resource khác?
18. Khi action vocabulary giữa REST và GraphQL khác nhau, rủi ro nào có thể xảy ra?
19. Policy code mới có thể đúng nhưng PIP đưa ra stale/poisoned attributes thì hậu quả gì?
20. RBAC thích hợp cho function permissions ra sao nhưng chưa đủ cho object ACL?
21. ABAC có thể sử dụng data classification và MFA assurance như thế nào?
22. Khi nào ReBAC cần thiết hơn một set roles đơn giản?
23. Một policy `project.manager PERMIT share` có thể mâu thuẫn rule nào cho restricted documents?
24. Vì sao phải định nghĩa policy conflict precedence/deny override?
25. Rego rule `default allow := false` bảo vệ điều gì và không bảo vệ điều gì?
26. Nếu policy input JSON chứa `readable_by_subject=true` do user khai, Rego có chặn được bypass không?
27. Tại sao policy unit tests không thay integration tests với actual service/DB IAM?
28. Trong handler share, policy nên được đánh giá trước hay sau database mutation?
29. Business rule “archived contract cannot be shared” còn phải được kiểm ở đâu?
30. Vì sao `PERMIT` không đồng nghĩa command đã commit thành công?
31. Làm sao nối policy decision, final PEP enforcement và actual business outcome trong audit?
32. Policy logs có nên chứa full contract body để tiện debug không?
33. Một `403` response có chứng minh DB chưa đọc/chỉnh dữ liệu trái quyền không?
34. TOCTOU xuất hiện như thế nào khi ACL đổi sau PDP PERMIT?
35. Conditional UPDATE theo `acl_version` giải quyết được những race nào, còn thiếu gì?
36. Nếu ACL authority ngoài database transaction, có thể dùng cơ chế consistency/fencing nào?
37. RLS và trusted session context cần hiểu những giới hạn nào khi compromised service có arbitrary SQL execution?
38. Vì sao tách policy khỏi service chưa đủ nếu service vẫn dùng DB superuser?
39. Một list endpoint có thể lộ thông tin dù filter response trả đúng một vài contracts không?
40. Vì sao total count/cursor/sort trên hidden fields có thể là inference leak?
41. Những lựa chọn nào giúp batch/list policy evaluation không tạo N+1 remote PDP calls?
42. Khi field-level policy giới hạn dữ liệu, vì sao filtering chỉ tại serializer có thể chưa đủ?
43. Vì sao authorization lúc enqueue có thể không còn hợp lệ khi worker thực thi?
44. Một export job grant nên bind những trường principal/tenant/action/resource/TTL nào?
45. Vì sao queue message không nên mang `isAdmin` như authority?
46. Idempotency command ID và canonical intent digest giúp ngăn replay/duplicate ra sao?
47. Một outbox/queue delivery exactly once có tự bảo đảm payment/export business effect một lần không?
48. Export output cần những kiểm soát object storage/KMS/signed URL nào ngoài PDP PERMIT?
49. Trong policy caching, key cần bao gồm những attributes và versions nào?
50. Vì sao không cache ALLOW của `contract.read` rồi dùng cho `tenant.member.grant`?
51. Cache invalidation có thể thất bại khi role bị revoke; phải định nghĩa gì?
52. Policy version và subject grants/ACL version khác nhau trong decision binding thế nào?
53. Multi-region rollout policy v43/v42 có thể tạo bypass theo cách nào?
54. Minimum security epoch giải quyết vấn đề gì và rủi ro khi rollback là gì?
55. Tại sao local policy bundle vẫn có drift dù không cần remote network call?
56. Khi nào in-process policy library phù hợp hơn remote PDP?
57. Khi nào remote PDP mang giá trị lớn hơn chi phí latency/availability?
58. Hybrid model có thể tạo policy precedence/ownership ambiguity như thế nào?
59. Vì sao central PDP có root database credentials là một blast-radius problem?
60. Policy PAP cần những quyền owner, reviewer, signer, deployment authority nào?
61. Chữ ký policy bundle hợp lệ có tự chứng minh policy không malicious không?
62. Schema evolution giữa service v1 và policy v2 có thể làm privilege fallback ra sao?
63. Vì sao missing classification không được default thành `PUBLIC`?
64. Khi PDP timeout, public read và privileged share nên có behavior giống nhau không?
65. Circuit breaker có thể làm fail-open nếu cấu hình như thế nào?
66. Một degraded mode hợp lệ cần những trusted conditions và TTL nào?
67. Tại sao audit sink outage cần failure policy riêng với privileged actions?
68. Khi signer identity rotate, cần verify gì với bundles cũ/mới?
69. Một policy author có thể tự sửa tests, ký bundle và xóa audit là rủi ro gì?
70. Shadow policy trả DENY có thật sự chặn request không?
71. Vì sao legacy behavior là dữ liệu baseline nhưng không phải chuẩn policy correctness?
72. Khi shadow và effective policy không đồng ý, cần phân loại divergence ra sao?
73. Canary policy cần theo dõi những signals nào ngoài HTTP 500?
74. Rollback v43 về v42 có thể khôi phục lỗ hổng đã vá ra sao?
75. Thế nào là decommission một legacy authorization path đầy đủ?
76. Vì sao bỏ inline `if` nhưng để old support CLI bypass là chưa hoàn thành migration?
77. Các tests nào chứng minh DENY không tạo queue/storage/provider side effects?
78. Khi business contract đã ARCHIVED, một PDP PERMIT có đủ để share không?
79. Một false deny do policy mới thiếu thuộc tính nên được sửa thế nào mà không bật allow-all?
80. Khi metrics pipeline chết và dashboard báo zero DENY, tại sao không được tự động promote?
81. Policy evaluation latency p99 ảnh hưởng decisions về local/remote runtime thế nào?
82. Khi user bị revoke giữa long-running export, execution semantics nào phải được thiết kế?
83. A có legitimate cross-tenant grant có được đọc toàn bộ tenant B không?
84. Một policy change có thể bị phân phối tới API nhưng không tới worker không? Cần kiểm ra sao?
85. ADR-161 chọn typed interface và local policy trước remote PDP vì những tradeoffs nào?
86. Nếu tổ chức mở rộng tới nhiều service ngôn ngữ khác nhau, khi nào nên xem lại lựa chọn runtime?
87. Hãy liệt kê ba đường tăng privilege khi tách policy không đúng trust boundary.
88. Hãy nêu năm negative tests, năm positive tests và ba fault injections quan trọng nhất cho case này.
89. Làm thế nào kiểm thử đúng permissions bằng actual sandbox DB/IAM roles thay vì chỉ mock?
90. Viết một acceptance statement đo được: “Document Service chỉ share khi actor/action/resource/grant hợp lệ, business state cho phép, final PEP kiểm và DB commit đúng version; ngoài ra không có side effect”.

## 37. Tổng kết: tách quyết định, không tách trách nhiệm thực thi

Case study Document Service cho thấy việc chuyển các câu `if` phân quyền rải rác thành **policy được quản lý riêng** có thể giúp consistency, reviewability, policy-as-code và tốc độ cập nhật. Tuy nhiên, một policy engine **không tự chữa BOLA**, không ngăn compromised service dùng shared DB admin, không đảm bảo queue worker kiểm grant hiện hành và không thay business state machine.

Để thực hành secure design, hãy giữ những nguyên tắc sau:

1. **Chuẩn hóa policy contract**: verified subject, canonical action, authoritative resource/context, decision kinds, obligations, version và audit binding.
2. **Giữ PEP ở đúng nơi có side effect**: Document Service, Export Worker, DB/storage/KMS boundaries, kể cả direct CLI/batch paths.
3. **Giữ business invariants trong domain transaction**, đồng thời bảo vệ TOCTOU bằng version/fencing hoặc consistency contract phù hợp.
4. **Tách policy administration khỏi runtime**, có review/SoD, signed/versioned policy artifacts, protected deploy và minimum security epoch khi cần.
5. **Thiết kế reliability trước production**: caching, multi-region consistency, revocation, timeout, degraded behavior và rollback không fail-open.
6. **Di chuyển dần, kiểm chứng bằng evidence**: inventory → typed module → shadow → canary → enforce → retire legacy bypass, cùng negative/positive/fault tests.
7. **Đánh giá hiệu quả thật**, không dựa vào checkbox “PDP deployed”: người dùng ngoài quyền bị chặn trước side effect; người dùng đúng quyền vẫn thao tác được; audit nối decision với outcome; data plane vẫn least privilege.

**Ghi nhớ:** **Tách policy khỏi business service** là tách **nơi định nghĩa và đánh giá quyết định bảo mật**, không phải giao mọi trách nhiệm bảo vệ dữ liệu cho một service trung tâm. Kiến trúc chỉ thật sự an toàn khi **mọi entry point sử dụng attributes đáng tin, PEP enforce quyết định trước tác động nghiệp vụ, dữ liệu được giới hạn bằng IAM/transaction đúng scope, policy version/failure semantics được kiểm chứng và các đường legacy bypass đã bị loại bỏ**.
