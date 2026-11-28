# Audit delegation: kiểm toán vòng đời và việc sử dụng quyền được ủy quyền

Một trưởng bộ phận có quyền phê duyệt chi phí cho **Tenant A** và tạm ủy quyền việc này cho nhân viên trong thời gian nghỉ phép. Khi phát hiện một khoản chi được duyệt sai, hệ thống cần trả lời không chỉ **ai đã bấm phê duyệt**, mà còn **người đó hành động bằng quyền của ai, quyền nào đã được chuyển giao, trong phạm vi nào, ai cấp và ai thu hồi, bằng chứng nào chứng minh quyền còn hiệu lực tại thời điểm sử dụng**.

**Audit delegation** là việc lưu lại có thể kiểm chứng **vòng đời ủy quyền** và **những lần sử dụng quyền ủy quyền**. Nó khác với việc chỉ ghi quyền hiện tại của một người hoặc một dòng access log. Trong chương **Audit** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, ta sẽ kết hợp subject–action–resource–context, RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi phân quyền tại server, kiểm toán và kiểm thử các lỗ hổng như confused deputy, leo thang quyền hoặc truy cập chéo tenant.

## 1. Delegation là gì và vì sao phải audit riêng?

**Delegation (ủy quyền)** cho phép một chủ thể (**delegator**, người ủy quyền) trao cho một chủ thể khác (**delegatee**, người nhận ủy quyền) khả năng thực hiện **một tập hành động có giới hạn** trong phạm vi và thời hạn được quy định.

Ví dụ:

- Mai có quyền `expense.approve` đối với các yêu cầu chi phí dưới 50 triệu đồng thuộc dự án `project-8` trong Tenant A.
- Mai được **chính sách** cho phép ủy quyền hành động này cho thành viên khác.
- Mai cấp cho Nam quyền phê duyệt chi phí **tối đa 20 triệu đồng**, trong `project-8`, từ ngày 01 đến 07/12, không được ủy quyền lại.
- Nam đăng nhập bằng tài khoản **của Nam**, gọi API phê duyệt khoản chi `expense-314` với `delegationId` đã cấp.
- Server kiểm tra grant, chính sách, bản ghi chi phí và quyết định ALLOW hoặc DENY. Event audit liên kết **Nam (actor thực thi)** với **Mai (nguồn quyền)**.

Một bản ghi chỉ lưu `approved_by=Mai` sẽ gây hiểu nhầm Nam là Mai; chỉ lưu `approved_by=Nam` lại không giải thích Nam có quyền gì để duyệt. Audit đúng cần **hai danh tính và mối quan hệ ủy quyền**.

### Phân biệt các cơ chế dễ nhầm

| Cơ chế | Ý nghĩa | Điểm cần ghi trong audit |
|---|---|---|
| **Direct permission** | Actor có quyền trực tiếp qua role/policy | Actor, action, resource, policy/role được dùng |
| **Delegation** | Actor sử dụng quyền nhận từ delegator trong phạm vi đã cấp | Actor thực tế, delegator, grantId, scope, nguồn quyền |
| **Impersonation** | Người/hệ thống được phép hành động trong ngữ cảnh của chủ thể khác | **Danh tính thật** của người vận hành, danh tính bị mạo danh có phép, lý do/phiên |
| **On-behalf-of (OBO)** | Service hoặc người được xác thực hành động thay chủ thể theo luồng ủy quyền cụ thể | Caller/service, chủ thể ủy quyền, chain/token context được xác minh |
| **Role assignment** | Thay đổi vai trò thường trực hoặc có hiệu lực đến khi thu hồi | Role trước/sau, actor cấp quyền, target, tenant |

Trong kiến trúc OAuth, token exchange/OBO có thể thể hiện quan hệ này qua thông tin do **authorization server đáng tin cậy** phát hành. Không coi một header `X-On-Behalf-Of` hoặc `delegatorId` do client tùy ý gửi là bằng chứng ủy quyền.

## 2. Mô hình quyền: người cấp quyền không được tùy ý mở rộng quyền

Một grant ủy quyền không có nghĩa “Nam được làm mọi điều Mai có thể làm”. Cần định nghĩa **phạm vi được cấp (delegated scope)** và **quyền được phép ủy quyền**.

| Thành phần | Ví dụ | Phải xác minh từ đâu |
|---|---|---|
| **Delegator** | Mai | Identity từ phiên của người cấp, membership và quyền thực tế |
| **Delegatee** | Nam | ID đích được kiểm tra tồn tại/active trong tenant |
| **Tenant** | Tenant A | Tenant đang yêu cầu và membership được xác minh phía server |
| **Action** | `expense.approve` | Policy server cho phép action này được ủy quyền |
| **Resource scope** | `project-8` | Resource và quan hệ với tenant trong database |
| **Constraint** | `amount <= 20_000_000` | Policy đã chuẩn hóa, được thực thi ở use-time |
| **Validity** | Từ `validFrom` đến `expiresAt` | Server time, giới hạn TTL tối đa |
| **Re-delegation** | `false` | Chính sách; mặc định cấm nếu chưa có nhu cầu |
| **Approval/step-up** | Xác thực lại hoặc hai người duyệt nếu rủi ro cao | Bằng chứng do server kiểm tra và liên kết đúng grant |

Chính sách mẫu:

~~~text
canCreateDelegation =
  authenticated(delegator)
  AND activeMembership(delegator, tenant)
  AND activeMembership(delegatee, tenant)
  AND allow(delegator, "delegation.create", tenant)
  AND delegatorHasDelegablePermission(action, resource, constraints)
  AND resource.tenantId = tenant
  AND delegatedScope ⊆ permittedDelegationScope(delegator)
  AND expiresAt <= serverNow + policy.maxDelegationDuration
  AND notDelegatingToSelfUnlessPolicyAllows

canUseDelegation =
  authenticated(actualActor = delegatee)
  AND grant.status = "active"
  AND grant.tenantId = request.tenantId
  AND serverNow ∈ [grant.validFrom, grant.expiresAt)
  AND requestedAction/resource/context satisfy grant.scope
  AND activeMembership(delegatee, tenant)
  AND policyAllowsDelegatedExecution(grant, requestedAction, resource, context)
~~~

Trong ví dụ bài này, `policyAllowsDelegatedExecution` còn yêu cầu **Mai vẫn giữ quyền nguồn và vẫn là thành viên active lúc Nam sử dụng**. Đây là lựa chọn có chủ đích: khi Mai mất quyền, các ủy quyền phát sinh từ quyền đó không còn được sử dụng. Một sản phẩm có thể dùng quy tắc khác (ví dụ một grant đã được phê duyệt độc lập còn hiệu lực đến khi hết hạn), nhưng phải mô tả chính xác và kiểm thử; không được suy diễn từ tên role.

**Nguyên tắc giới hạn quyền (attenuation):** tập quyền được cấp phải là tập con có điều kiện của quyền có thể ủy quyền. Chỉ kiểm tra Mai là `admin` mà bỏ giới hạn dự án, số tiền hoặc tenant sẽ tạo đường leo thang quyền. Quyền **được thực hiện action** cũng chưa chắc đồng nghĩa **được ủy quyền action đó**; đây thường là hai permission khác nhau.

## 3. Vòng đời nào cần được kiểm toán?

Audit delegation nên theo dõi ít nhất các sự kiện sau:

| Sự kiện | Khi nào ghi | Dữ liệu quan trọng |
|---|---|---|
| `delegation.requested` | Có đề nghị tạo ủy quyền theo quy trình | Người yêu cầu, delegatee dự kiến, scope, requestId |
| `delegation.granted` | Grant đã được **commit** và có hiệu lực theo chính sách | GrantId, delegator, delegatee, tenant, scope, thời hạn, approval |
| `delegation.denied` | Tạo/sử dụng/thu hồi bị policy từ chối | Actor, action, reasonCode đã xác minh, decisionId |
| `delegation.used` | Thực hiện một action thông qua grant và xác nhận outcome | GrantId, actor thực tế, resource, action, kết quả nghiệp vụ |
| `delegation.revoked` | Thu hồi grant được **commit** | Người thu hồi, thời điểm, grantId, trạng thái trước/sau |
| `delegation.expired` | Grant được chuyển trạng thái hết hạn qua quy trình xử lý | GrantId, thời điểm, nguyên nhân |
| `delegation.updated` | Nếu sản phẩm cho thay scope/TTL có kiểm soát | Before/after, version, actor, approval |

**Phân biệt thời hạn và event hết hạn:** một grant đã vượt `expiresAt` phải bị từ chối **ngay cả khi chưa có job nền chuyển trạng thái sang expired**. Không được đợi `delegation.expired` mới chặn sử dụng; event này chỉ được ghi khi quá trình thực tế đánh dấu hoặc xử lý hết hạn, không tự bịa rằng một job đã chạy.

Nếu muốn thay scope/TTL, thường an toàn và dễ truy vết hơn khi **thu hồi grant cũ rồi tạo grant mới**. Nếu cho phép UPDATE grant, phải lưu before/after và version, làm rõ tác động đến các lượt sử dụng đang chạy và không được âm thầm mở rộng scope.

Event `delegation.granted` không chứng minh rằng Nam đã dùng quyền. Event `delegation.used` mới là dấu vết của lần thực thi, và cần phân biệt **đã cho phép**, **đã thử thực thi**, **đã commit nghiệp vụ**. Với hành động rủi ro cao, ghi chi tiết outcome chính xác rất quan trọng.

## 4. Audit event cần mang những trường nào?

Bản ghi sự kiện nên có schema ổn định, định danh duy nhất và ngữ cảnh đáng tin cậy. Ví dụ grant:

~~~json
{
  "schemaVersion": "1",
  "eventId": "evt_g_901",
  "eventType": "delegation.granted",
  "occurredAt": "2026-11-28T12:40:00Z",
  "operationId": "op_8d2",
  "requestId": "req_010",
  "traceId": "trace_c12",
  "actor": { "type": "user", "id": "user-Mai" },
  "delegator": { "type": "user", "id": "user-Mai" },
  "delegatee": { "type": "user", "id": "user-Nam" },
  "tenantId": "tenant-A",
  "grantId": "grant-514",
  "scope": {
    "action": "expense.approve",
    "resourceType": "project",
    "resourceId": "project-8",
    "maxAmountVnd": 20000000,
    "canRedelegate": false
  },
  "validFrom": "2026-12-01T00:00:00Z",
  "expiresAt": "2026-12-08T00:00:00Z",
  "grantVersion": 1,
  "policyId": "delegation-policy",
  "policyVersion": "3",
  "authorizationDecisionId": "dec_981",
  "approvalId": "approval-184",
  "outcome": "committed"
}
~~~

Giờ trong ví dụ tính theo **UTC**; hệ thống phải thống nhất múi giờ khi người dùng nhìn lịch ở Việt Nam, không trộn giờ địa phương với UTC trong dữ liệu. Dữ liệu minh họa không phải yêu cầu sử dụng các ID cụ thể.

Một event **sử dụng grant** cần bảo toàn danh tính thật và nguồn quyền:

~~~json
{
  "schemaVersion": "1",
  "eventId": "evt_u_222",
  "eventType": "delegation.used",
  "occurredAt": "2026-12-02T04:15:00Z",
  "requestId": "req_522",
  "operationId": "approve-op-31",
  "actor": { "type": "user", "id": "user-Nam" },
  "onBehalfOf": { "type": "user", "id": "user-Mai" },
  "tenantId": "tenant-A",
  "grantId": "grant-514",
  "grantVersion": 1,
  "action": "expense.approve",
  "resource": { "type": "expense", "id": "expense-314" },
  "resourceScope": { "projectId": "project-8" },
  "policyId": "delegated-expense-approval",
  "policyVersion": "4",
  "authorizationDecisionId": "dec_555",
  "outcome": "committed"
}
~~~

**Không đồng nhất `actor` với `onBehalfOf`**: Nam đã thực thi action; Mai là chủ thể mà quyền được ủy quyền bắt nguồn từ đó. Nếu hệ thống có service chạy thay Nam, event cần ghi thêm caller/service principal thực sự và chuỗi đại diện đã được xác minh, tránh thay thế actor kỹ thuật bằng một ID người dùng không có bằng chứng.

| Trường | Ý nghĩa kiểm toán | Ghi chú bảo mật |
|---|---|---|
| `eventId`, `schemaVersion`, `eventType` | Nhận diện, deduplicate, nâng cấp schema | Tránh tạo event ID từ dữ liệu bí mật |
| `occurredAt`, `operationId`, `requestId`, `traceId` | Thứ tự và tương quan với lần thao tác | Timestamp lấy từ server; định nghĩa rõ thời điểm ghi |
| `actor`, `delegator`, `delegatee`, `onBehalfOf` | Xác định ai đã làm và quyền đến từ đâu | Chỉ lưu ID đã xác minh; không dùng header client tùy ý |
| `tenantId` | Giới hạn tổ chức | Dựa vào ranh giới tenant đã được server kiểm tra |
| `grantId`, `grantVersion`, `parentGrantId` | Truy xuất lịch sử grant và chain | Grant ID không được dùng làm credential vượt quyền |
| `scope`, `validFrom`, `expiresAt` | Xác định quyền đã trao | Allowlist các thuộc tính cần thiết; tránh PII |
| `action`, `resource` | Hành động thực tế đã thực hiện | ID resource có thể nhạy cảm; kiểm soát quyền đọc |
| `policyId`, `policyVersion`, `authorizationDecisionId` | Giải thích kết quả cấp quyền | Ghi version thực tế được sử dụng |
| `approvalId`, `stepUpReference` | Chứng cứ kiểm soát cấp quyền rủi ro cao | Chỉ lưu tham chiếu, không lưu OTP hay secret |
| `outcome`, `reasonCode` | Phân biệt commit, deny, rollback, hết hạn | Không phát event committed trước khi commit thành công |

Nếu cần chứng minh chính sách thời điểm sử dụng, phải giữ được tham chiếu policy version và **nội dung policy** tương ứng ở kho có quyền phù hợp. Chỉ lưu role `manager` hôm nay sẽ không giải thích đúng một quyết định trong quá khứ khi role definition đã đổi.

## 5. Luồng cấp, sử dụng và thu hồi quyền

~~~mermaid
sequenceDiagram
    participant M as Mai (delegator)
    participant N as Nam (delegatee)
    participant API as API / PEP
    participant DB as Database
    participant A as Audit pipeline

    M->>API: Tạo grant cho Nam
    API->>DB: Check actor, tenant, scope, quyền delegate
    API->>DB: BEGIN; INSERT grant + audit + outbox; COMMIT
    DB-->>API: grantId đã commit
    API-->>M: Xác nhận đã cấp
    DB->>A: Consumer chuyển delegation.granted
    N->>API: Phê duyệt expense bằng grantId
    API->>DB: Kiểm tra phiên Nam, grant, tenant, scope, TTL
    API->>DB: Kiểm tra policy và trạng thái expense
    API->>DB: BEGIN; thực thi + audit/outbox; COMMIT
    API-->>N: Kết quả
    DB->>A: Consumer chuyển delegation.used
    M->>API: Thu hồi grant
    API->>DB: BEGIN; khóa grant; revoke + audit/outbox; COMMIT
    DB->>A: Consumer chuyển delegation.revoked
    API-->>M: Xác nhận thu hồi
~~~

Trong triển khai thực tế, **kiểm tra grant và thực thi phải phối hợp trong transaction hoặc ràng buộc tương đương**. Sơ đồ rút gọn tách các bước để dễ đọc; không có nghĩa ta được phép xác minh grant ở một snapshot cũ rồi cập nhật dữ liệu bất chấp grant đã bị thu hồi.

Để giải thích timeline, luôn phân biệt:

- **Grant created:** bản ghi được tạo; có thể chưa đến `validFrom`.
- **Grant active:** status và thời gian đều hợp lệ, các điều kiện policy thỏa mãn.
- **Grant used:** một request đã thực sự sử dụng quyền ủy quyền.
- **Grant revoked:** một thay đổi trạng thái đã commit; không được sử dụng tiếp.
- **Grant expired:** đã vượt thời hạn bất kể job dọn dẹp đã chạy hay chưa.

Nếu nghiệp vụ cho phép **chỉ sử dụng một lần**, grant còn phải có `usesRemaining` hoặc dấu consumed được cập nhật **nguyên tử** cùng nghiệp vụ. Nếu grant dùng nhiều lần, mỗi action thực thi có `operationId` riêng, có cơ chế chống replay ở nơi cần.

## 6. Ví dụ dữ liệu và API cho delegation

Dưới đây là một thiết kế minh họa với PostgreSQL. Tên bảng và API có thể thay đổi theo stack, nhưng các ranh giới cấp quyền phải giữ nguyên.

~~~sql
CREATE TABLE delegation_grants (
    id               UUID PRIMARY KEY,
    tenant_id        UUID NOT NULL,
    delegator_id     UUID NOT NULL,
    delegatee_id     UUID NOT NULL,
    action           TEXT NOT NULL,
    resource_type    TEXT NOT NULL,
    resource_id      UUID NOT NULL,
    max_amount_vnd   BIGINT,
    can_redelegate   BOOLEAN NOT NULL DEFAULT FALSE,
    parent_grant_id  UUID NULL REFERENCES delegation_grants(id),
    valid_from       TIMESTAMPTZ NOT NULL,
    expires_at       TIMESTAMPTZ NOT NULL,
    status           TEXT NOT NULL DEFAULT 'active',
    version          BIGINT NOT NULL DEFAULT 1,
    revoked_at       TIMESTAMPTZ NULL,
    CHECK (expires_at > valid_from),
    CHECK (status IN ('active', 'revoked', 'expired'))
);

CREATE TABLE delegation_audit (
    event_id         UUID PRIMARY KEY,
    tenant_id        UUID NOT NULL,
    grant_id         UUID NOT NULL,
    event_type       TEXT NOT NULL,
    occurred_at      TIMESTAMPTZ NOT NULL,
    operation_id     TEXT,
    actor_id         UUID NOT NULL,
    payload          JSONB NOT NULL
);
~~~

Bảng `delegation_audit` chỉ là mô hình lưu trữ đơn giản: hệ thống thật cần **ràng buộc quyền INSERT, không UPDATE/DELETE theo vai trò ứng dụng**, chỉ mục phù hợp, và outbox nếu phải chuyển event ra hệ thống khác. Nếu sử dụng UUID thì các ID ví dụ API phải là UUID hợp lệ trong triển khai thực tế; ID dạng `grant-514` ở phần diễn giải chỉ là nhãn dễ đọc.

### Tạo grant

~~~http
POST /tenants/{tenantId}/delegations
Content-Type: application/json

{
  "delegateeId": "user-Nam",
  "action": "expense.approve",
  "projectId": "project-8",
  "maxAmountVnd": 20000000,
  "validFrom": "2026-12-01T00:00:00Z",
  "expiresAt": "2026-12-08T00:00:00Z"
}
~~~

`delegatorId` **không** lấy từ body: dùng chủ thể đã đăng nhập, trừ khi có một cơ chế admin/proxy riêng được cấp phép và audit rõ. Server tính toán scope được phép, giới hạn TTL, xác minh delegatee và project thuộc cùng tenant, bảo đảm quyền `delegation.create` và quyền nguồn đang có.

API cần kiểm tra người nhận **không tự nâng quyền** bằng cách sửa ID/grant trong request. Với delegation nhạy cảm, yêu cầu step-up hoặc approval có thể gắn với một intent chứa đầy đủ scope/tenant/delegatee và không cho thay đổi payload sau khi xác nhận.

### Dùng grant

~~~http
POST /tenants/{tenantId}/expenses/{expenseId}/approve
Content-Type: application/json

{
  "delegationId": "grant-514",
  "operationId": "approve-op-31"
}
~~~

Actor của request là **Nam**, được xác thực bằng credential của Nam. Server tra grant từ database, xác minh `delegatee_id = Nam`, tenant, action, resource scope, thời hạn, trạng thái, membership và policy hiện tại. ID grant dù bị lộ cũng **không** cho phép người khác tự trở thành Nam hoặc phê duyệt ngoài scope.

Một nguyên tắc cần áp dụng cho API: không cho client gởi `approvedAs: "Mai"` để bỏ qua kiểm tra delegation. Tên người ủy quyền trong UI chỉ để người dùng hiểu hành động đang thực hiện thay cho ai; quyền truy cập phải do server xác minh.

## 7. Ví dụ TypeScript: cấp grant và ghi audit nguyên tử

Đoạn mã sau dùng các interface nghiệp vụ giả định. Nó minh họa cách phân biệt actor và delegatee, kiểm tra quyền theo tenant, rồi ghi cả grant và audit trong cùng transaction.

~~~typescript
type Principal = { userId: string }; // Xác thực từ session/token

type DelegationInput = {
  tenantId: string;
  delegateeId: string;
  action: "expense.approve";
  projectId: string;
  maxAmountVnd: number;
  validFrom: Date;
  expiresAt: Date;
};

async function grantExpenseApproval(
  db: Database,
  actor: Principal,
  input: DelegationInput,
  ctx: { requestId: string; operationId: string }
) {
  validateInputShapeAndLimits(input);

  return db.transaction(async (tx) => {
    const now = await tx.clock.now();
    const policy = await tx.policies.currentForTenant(input.tenantId);

    // Membership, policy và resource lấy từ nguồn phía server.
    const delegator = await tx.memberships.lock(
      input.tenantId,
      actor.userId
    );
    const delegatee = await tx.memberships.lock(
      input.tenantId,
      input.delegateeId
    );
    const project = await tx.projects.lock(
      input.tenantId,
      input.projectId
    );

    if (!delegator || delegator.status !== "active" ||
        !delegatee || delegatee.status !== "active" ||
        !project || project.status !== "active") {
      throw new ForbiddenError();
    }

    const allowed = await tx.policyEngine.canDelegate({
      delegator,
      delegatee,
      project,
      action: input.action,
      amountLimit: input.maxAmountVnd,
      validFrom: input.validFrom,
      expiresAt: input.expiresAt,
      at: now,
      policy
    });

    if (!allowed) throw new ForbiddenError();

    // Khóa idempotency claim cùng transaction nếu API hỗ trợ retry.
    const grant = await tx.delegations.insert({
      id: newUuid(),
      tenantId: input.tenantId,
      delegatorId: actor.userId,
      delegateeId: input.delegateeId,
      action: input.action,
      resourceType: "project",
      resourceId: input.projectId,
      maxAmountVnd: input.maxAmountVnd,
      validFrom: input.validFrom,
      expiresAt: input.expiresAt,
      canRedelegate: false,
      parentGrantId: null,
      status: "active",
      version: 1
    });

    const event = {
      eventId: newUuid(),
      eventType: "delegation.granted",
      tenantId: grant.tenantId,
      grantId: grant.id,
      actorId: actor.userId,
      delegatorId: grant.delegatorId,
      delegateeId: grant.delegateeId,
      scope: {
        action: grant.action,
        resourceId: grant.resourceId,
        maxAmountVnd: grant.maxAmountVnd
      },
      validFrom: grant.validFrom,
      expiresAt: grant.expiresAt,
      requestId: ctx.requestId,
      operationId: ctx.operationId,
      policyVersion: policy.version,
      outcome: "committed"
    };

    await tx.delegationAudit.append(event);
    await tx.outbox.appendAuditEvent(event);

    return { delegationId: grant.id, expiresAt: grant.expiresAt };
  });
}
~~~

Các hàm `validateInputShapeAndLimits`, `canDelegate`, `newUuid` và `tx.*` cần được triển khai thực tế; ví dụ chỉ thể hiện vị trí kiểm tra. `canDelegate` **phải** bảo đảm đủ các điều kiện ở mục 2, trong đó quyền nguồn, quyền cho phép delegate, mức tiền tối đa, thời hạn, đối tượng và tenant không vượt scope.

Nếu INSERT audit hoặc outbox thất bại, transaction phải rollback cả INSERT grant. Audit chỉ ghi `delegation.granted` cho grant đã được commit; trường `outcome="committed"` trong row thuộc transaction không được phát ra ngoài trước khi COMMIT thành công. Nếu sử dụng hàng đợi ngoài DB, outbox worker chỉ chuyển event **sau** commit.

## 8. Thực thi quyền ủy quyền và chống thu hồi trễ

Phần dễ sai nhất là **use-time authorization**. Server không được kết luận “grantId tồn tại” là đã được phép. Mỗi lần dùng grant cần kiểm tra:

1. Actor thực tế đã được xác thực và bằng `delegatee_id`.
2. `tenant_id` của grant, actor và tài nguyên khớp với tenant được phép.
3. Grant còn trạng thái active, chưa đến hạn hoặc chưa hết hạn và không bị thu hồi.
4. Action, project, amount và các thuộc tính ABAC của yêu cầu thuộc scope đã cấp.
5. Delegator vẫn đủ quyền theo chính sách bài này; cả delegator và delegatee còn membership active.
6. Tài nguyên hiện tại thỏa điều kiện nghiệp vụ; không chuyển sang trạng thái cấm sau khi prepare.
7. Nếu cần step-up cho action rủi ro cao, kiểm tra bằng chứng được gắn với đúng action và payload.
8. Các ràng buộc một lần/idempotency và giới hạn số lần sử dụng được áp dụng nguyên tử.

Mã giả phần kiểm soát:

~~~typescript
async function approveExpenseAsDelegate(
  db: Database,
  actualActor: Principal,
  input: {
    tenantId: string;
    delegationId: string;
    expenseId: string;
    operationId: string;
  },
  ctx: { requestId: string }
) {
  return db.transaction(async (tx) => {
    // Cùng chiến lược khóa cho revoke và use; không tái dùng
    // grant đã đọc từ cache ngoài transaction làm căn cứ.
    const grant = await tx.delegations.lockById(input.delegationId);
    const now = await tx.clock.now();

    if (!grant || grant.delegateeId !== actualActor.userId ||
        grant.tenantId !== input.tenantId ||
        grant.status !== "active" ||
        now < grant.validFrom || now >= grant.expiresAt ||
        grant.action !== "expense.approve") {
      throw new ForbiddenError();
    }

    const expense = await tx.expenses.lockInTenant(
      grant.tenantId,
      input.expenseId
    );
    const delegator = await tx.memberships.lock(
      grant.tenantId,
      grant.delegatorId
    );
    const delegatee = await tx.memberships.lock(
      grant.tenantId,
      actualActor.userId
    );

    if (!expense || !delegator || !delegatee ||
        delegator.status !== "active" ||
        delegatee.status !== "active" ||
        expense.projectId !== grant.resourceId ||
        expense.amountVnd > grant.maxAmountVnd) {
      throw new ForbiddenError();
    }

    const decision = await tx.policyEngine.evaluateDelegatedAction({
      actor: actualActor,
      delegator,
      delegatee,
      grant,
      action: "expense.approve",
      expense,
      now
    });
    if (decision.effect !== "ALLOW") throw new ForbiddenError();

    // Hàm này phải bảo đảm expense chưa được duyệt, điều kiện
    // nghiệp vụ còn hợp lệ, và dùng idempotency key của operation.
    const changed = await tx.expenses.approveOnce({
      expenseId: expense.id,
      tenantId: grant.tenantId,
      operationId: input.operationId,
      expectedVersion: expense.version
    });
    if (!changed) throw new ConflictError();

    const event = {
      eventId: newUuid(),
      eventType: "delegation.used",
      requestId: ctx.requestId,
      operationId: input.operationId,
      tenantId: grant.tenantId,
      grantId: grant.id,
      grantVersion: grant.version,
      actorId: actualActor.userId,
      onBehalfOf: grant.delegatorId,
      action: "expense.approve",
      resourceId: expense.id,
      policyVersion: decision.policyVersion,
      outcome: "committed"
    };
    await tx.delegationAudit.append(event);
    await tx.outbox.appendAuditEvent(event);

    return { approved: true, operationId: input.operationId };
  });
}
~~~

Đoạn mã dùng các phương thức trừu tượng, không phải chương trình chạy nguyên vẹn. Ở production, cần **thiết kế thứ tự lấy khóa nhất quán** giữa cấp quyền, thu hồi, đổi membership và phê duyệt để tránh deadlock; kiểm tra SQL update bằng precondition/affected rows; ràng buộc idempotency key với actor, tenant, grant, target và payload; và chuẩn hóa cách xử lý retry sau timeout.

### Thu hồi quyền và yêu cầu đang chạy đồng thời

Giả sử Mai thu hồi grant trong lúc Nam bắt đầu phê duyệt. Cần chọn quy tắc nhất quán:

- Nếu thao tác **thu hồi commit trước**, những lần sử dụng bắt đầu đánh giá sau đó phải bị từ chối.
- Nếu một lần sử dụng đã khóa grant và transaction **commit trước khi thu hồi**, có thể chấp nhận đó là action hợp lệ tại thời điểm thực thi theo mô hình tuần tự hóa đã chọn.
- Không dựa vào cache grant với TTL dài mà bỏ qua trạng thái revoked. Nếu có cache, phải có phiên bản/invalidation và bảo đảm phù hợp với mức rủi ro.

Một cách triển khai là `SELECT ... FOR UPDATE` trên grant trong cả luồng use và revoke, đi kèm transaction/lock phù hợp với bảng nghiệp vụ. Điều này sắp thứ tự hai thao tác đối với một grant; cần kiểm tra cả quyền nguồn, membership và resource hiện tại.

Ví dụ thu hồi có điều kiện:

~~~sql
UPDATE delegation_grants
SET status = 'revoked',
    revoked_at = NOW(),
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND status = 'active'
RETURNING id, delegator_id, delegatee_id, version, revoked_at;
~~~

SQL này **chỉ thể hiện cập nhật trạng thái**, chưa kiểm tra người thu hồi có quyền; chính sách revoke phải xác minh actor (delegator, admin được phép hoặc dịch vụ được ủy quyền) **trước khi gọi**. Ghi `delegation.revoked` trong cùng transaction với UPDATE; nếu không có hàng được cập nhật, đừng tự tạo event thành công.

## 9. Chuỗi ủy quyền nhiều cấp và nguy cơ confused deputy

Một người có thể đề nghị Nam ủy quyền tiếp cho Hòa. Nếu không giới hạn, chuỗi `Mai → Nam → Hòa` làm mất khả năng xác định **nguồn quyền thực** và có thể vượt quá ý định của Mai.

**Mặc định nên cấm re-delegation**, chỉ bật khi có yêu cầu nghiệp vụ rõ ràng và policy cho phép. Nếu cho phép, mỗi grant con cần có:

- `parentGrantId` trỏ tới grant cha và mối quan hệ không tạo vòng lặp.
- Scope con là tập con của scope cha; TTL con không dài hơn thời hạn grant cha.
- `tenantId` nhất quán trên toàn chuỗi; tất cả mắt xích có hiệu lực theo policy.
- Quyền redelegate được cấp **riêng**; giới hạn độ sâu, đối tượng nhận và phạm vi.
- Trace đầy đủ `rootDelegator`, `immediateDelegator`, `delegatee`, chuỗi grant ID và policy version.
- Thu hồi/expiry grant cha ảnh hưởng grant con theo quy tắc được xác định; nếu bài này dùng chính sách quyền nguồn phải còn hiệu lực, không được bỏ qua cha khi dùng con.

**Confused deputy** xảy ra khi một service có quyền mạnh bị đánh lừa làm việc thay chủ thể không được phép. Ví dụ: worker phê duyệt hóa đơn có tài khoản service đủ quyền; một client gửi `onBehalfOf=Mai` rồi worker dùng quyền của chính mình để approve. Cách phòng tránh là worker xác thực request và delegation token/grant, kiểm tra audience/purpose và action/resource/tenant, đồng thời ghi lại **service caller thực tế** cùng identity chain được chứng minh.

Với token OBO hoặc delegation token do authorization server phát hành, server vẫn phải kiểm tra chữ ký, issuer, audience, expiry, scopes, trạng thái thu hồi nếu áp dụng và quan hệ người thực thi–người ủy quyền. Một claim `act` hoặc trường on-behalf-of phải được hiểu theo **hợp đồng token đáng tin cậy**; không tự cho rằng mọi token có trường này đều đã đủ quyền.

## 10. Bảo vệ audit trail khỏi sửa đổi và rò rỉ thông tin

Lịch sử ủy quyền có thể cho biết ai có quyền mạnh, ai vắng mặt, dự án nào nhạy cảm và quy trình phê duyệt nội bộ. Nó cần **authorization riêng** khi đọc, tìm kiếm, đếm hoặc xuất dữ liệu audit.

| Rủi ro | Biện pháp |
|---|---|
| Người bị kiểm toán tự sửa/xóa event | Kho append-only, tách quyền ghi và đọc, hạn chế UPDATE/DELETE |
| Event đã commit không được chuyển đến audit sink | Transactional outbox, retry, đo backlog/drop, reconciliation |
| Consumer nhận trùng event | Dùng `eventId`/operationId để deduplicate; giữ dấu vết retry |
| Tenant A đọc lịch sử ủy quyền của B | Tenant scope và kiểm tra người có quyền audit.read tại server |
| Lưu token, OTP, cookie hoặc approval secret | Chỉ lưu ID tham chiếu/proof status cần thiết; loại secret |
| Log injection qua note/reason/resourceId | JSON serializer, schema validation, escape, giới hạn độ dài |
| Cố che sửa đổi audit trong nội bộ | Quyền tách biệt, integrity verification, kho độc lập hoặc WORM theo nhu cầu |
| Dòng log có quá nhiều PII | Dùng định danh tối thiểu, retention, phân loại dữ liệu, hạn chế quyền export |

**Không ghi raw access token, refresh token, session cookie, OTP, khóa ký hoặc toàn bộ body của yêu cầu nghiệp vụ.** Nên có `requestId`, `grantId`, `operationId` và ID được kiểm soát; đối với tài nguyên đặc biệt nhạy cảm, có thể token hóa định danh ở kho log phổ thông và lưu tham chiếu có bảo vệ tại audit store.

Lưu event bằng transaction bảo đảm với thay đổi **trong cùng database**. Nếu thực thi quyền qua hệ thống bên ngoài (cloud IAM, SaaS, tài khoản của nhà cung cấp), không thể dùng transaction SQL để chứng minh thay đổi đã áp dụng ở hệ đó. Cần workflow trạng thái `requested → applied/failed`, xác minh phản hồi/đối soát, idempotency và event audit đúng outcome đã xảy ra.

Append-only ở mức API **không bảo đảm tuyệt đối chống sửa** nếu người có quyền quản trị hạ tầng có thể thay trực tiếp dữ liệu. Cân nhắc tách quyền sở hữu audit, chữ ký/chuỗi hash có bảo vệ khóa, lưu trữ chống sửa và đối chiếu độc lập theo mức rủi ro.

## 11. Điều tra và cảnh báo từ lịch sử ủy quyền

Một số truy vấn kiểm toán hữu ích:

1. **Ai đã cấp quyền?** Liệt kê `delegation.granted` của một tenant theo delegator, delegatee, scope và thời hạn.
2. **Ai thực sự sử dụng?** Nối `delegation.used` với `grantId`, tìm actor, resource, policy version và kết quả.
3. **Quyền bị thu hồi còn được dùng?** Đối chiếu thời điểm `delegation.revoked`, `used` và thứ tự commit/transaction; điều tra hành động commit sau khi thu hồi theo policy.
4. **Quyền hết hạn hoặc vượt phạm vi?** Tìm `delegation.denied` với `EXPIRED`, `ACTION_OUT_OF_SCOPE`, `RESOURCE_OUT_OF_SCOPE`, `DELEGATOR_NO_LONGER_AUTHORIZED`.
5. **Ủy quyền quyền cao bất thường?** Grant scope quá rộng, TTL sát trần, sử dụng ở tenant khác hoặc có re-delegation không được phép.
6. **Thay đổi dây chuyền?** Khi role/policy/membership nguồn đổi, rà soát grant phụ thuộc theo chính sách và kiểm tra các sự kiện dùng grant sau đó.

Một event `delegation.denied` cần reason code trung tính khi chưa thể biết tài nguyên có tồn tại. Query có scope trả 0 hàng **không chứng minh** đây là truy cập chéo tenant. Không bypass quyền truy cập chỉ để ghi log chi tiết. Client có thể nhận **403** hoặc **404** để che sự tồn tại; kho audit được phân quyền có thể lưu reason đáng tin cậy theo chính sách.

Cần phân biệt với **401** khi không có credential hợp lệ: đó là lỗi authentication, không tự biến thành một decision của delegation policy đã đánh giá. Truy vấn audit chỉ được dùng dữ liệu mà người vận hành có quyền xem, kể cả count/export và các bản ghi ở tenant khác.

## 12. Ma trận kiểm thử Audit delegation

Tạo hai tenant A/B, ba người Mai/Nam/Hòa, tài nguyên ở các project khác nhau, grant còn hạn/hết hạn/bị thu hồi và hệ thống policy có khả năng mô phỏng thay đổi membership. Kiểm tra **trạng thái nghiệp vụ, response, audit event và idempotency**, không chỉ mock một hàm `canUseDelegation`.

| Kịch bản | Kết quả truy cập/ủy quyền | Audit mong đợi |
|---|---|---|
| Mai đủ quyền cấp cho Nam action/project/amount trong A | Tạo grant hợp lệ | Một `delegation.granted` đúng Mai–Nam–scope–tenant |
| Mai chỉ được approve, không có quyền delegation.create | 403, không tạo grant | `delegation.denied` với reason quyền cấp không đủ |
| Mai đề nghị amount > mức được ủy quyền | Từ chối | Không có event `granted` |
| Mai cố cấp grant ở Tenant B | Từ chối, không lộ resource của B | Không tạo grant B; event deny an toàn nếu có |
| Nam dùng grant đúng action, project, amount và TTL | Approve hợp lệ | `delegation.used` đúng actor Nam và onBehalfOf Mai |
| Hòa lấy được `delegationId` của Nam | 403/404, không approve | Deny, không giả mạo actor là Nam |
| Nam dùng grant của A để approve ở B | Từ chối | Deny/cross-tenant nếu xác minh được; không lộ B |
| Nam approve resource thuộc project khác | Từ chối | Reason `RESOURCE_OUT_OF_SCOPE` nếu được xác minh an toàn |
| Nam approve khoản lớn hơn giới hạn grant | Từ chối | Reason `CONSTRAINT_NOT_SATISFIED` |
| Nam dùng sau `expiresAt` khi job expiry chưa chạy | Từ chối ngay | Deny do hết hạn, không yêu cầu đã có event `expired` |
| Mai thu hồi grant rồi Nam thử dùng | Từ chối | `delegation.revoked` và deny của use, không có `used committed` |
| Mai mất quyền nguồn hoặc bị thu hồi membership | Theo chính sách bài này: từ chối | Deny với reason chính sách nếu đủ bằng chứng |
| Nam bị vô hiệu hóa membership | Từ chối | Deny, không có `used committed` |
| Nam cố ủy quyền tiếp cho Hòa | Từ chối theo `canRedelegate=false` | Không có grant con, có deny nếu ghi |
| Hai use request và một revoke chạy đồng thời | Không có lần dùng sau revoke đã commit theo thứ tự tuyến tính | Event khớp kết quả thực tế và thứ tự commit |
| Request approve retry cùng operationId/payload | Không approve lần hai | Không tạo event `used committed` trùng |
| Retry cùng operationId nhưng payload khác | Conflict / từ chối | Không lấy event cũ hợp thức hóa hành động mới |
| INSERT audit thất bại trong transaction cấp grant | Toàn bộ grant rollback | Không có quyền đã cấp mà thiếu audit |
| INSERT audit thất bại trong transaction approve | Toàn bộ approve rollback theo chính sách audit bắt buộc | Không có outcome committed giả |
| Pipeline outbox chuyển event hai lần | Nghiệp vụ không bị thực thi lặp | Consumer dedupe eventId, giữ khả năng điều tra |
| Worker/service OBO dùng header giả mạo Mai | Từ chối khi thiếu bằng chứng hợp lệ | Lưu caller thật và reason an toàn |
| Reader audit tenant A truy vấn event tenant B | 403/404 theo chính sách | Không lộ event hoặc count của B |
| Trường note chứa newline/control chars | Không log injection | Schema serializer escape và giới hạn input |

### Những kiểm tra bổ sung

- **Đúng nguồn dữ liệu:** actor, tenant, role, policy, scope và delegator được xác minh phía server; không dựa vào client-supplied `actAs`/role.
- **Đúng before/after:** event grant/update/revoke nêu được trạng thái và version khi có thay đổi; không ghi `committed` cho rollback.
- **Đúng thời gian:** kiểm tra boundary `validFrom`, `expiresAt`, timezone, thay đổi đồng hồ và độ trễ giữa các service.
- **Đúng concurrency:** sử dụng cơ sở dữ liệu và transaction thật để kiểm chứng khóa, version, revoke và idempotency.
- **Đúng policy:** thử các biến thể RBAC, ABAC, quyền đối tượng, tenant, bước xác thực tăng cường và thay policy sau khi cấp.
- **Đúng audit read:** danh sách, count, tìm kiếm, export, quyền quản trị của tenant khác đều có scope và quyền kiểm toán phù hợp.

## 13. Checklist triển khai

- [ ] Phân biệt **actor thật**, **delegator**, **delegatee**, **onBehalfOf/service caller** và mối quan hệ được chứng minh.
- [ ] Grant chứa **action, resource/tenant scope, ràng buộc ABAC, TTL**, cờ redelegate và định danh duy nhất.
- [ ] Kiểm tra quyền tạo delegation **riêng** với quyền thực hiện action; chỉ cho ủy quyền trong scope được cấp.
- [ ] Tại **mỗi lần sử dụng**, xác minh actor–grant–action–resource–context, trạng thái, expiry, revoke, quyền nguồn theo policy.
- [ ] Ghi `granted`, `used`, `revoked`, `denied`, `expired` theo **sự kiện thực sự xảy ra**; phân biệt allow decision với commit nghiệp vụ.
- [ ] Cập nhật grant/nghiệp vụ và audit/outbox **nguyên tử** nếu cùng DB; có workflow đối soát khi tác động hệ ngoài.
- [ ] Chống race, idempotency và replay; test revoke đồng thời với use, TTL boundary và grant cha/con.
- [ ] Giữ `policyVersion`, `grantVersion`, `requestId`/`decisionId`/`operationId` để tái dựng lịch sử.
- [ ] Bảo vệ audit khỏi sửa/xóa và xem vượt quyền; không ghi secret, PII dư thừa hoặc raw request.
- [ ] Kiểm thử trực tiếp HTTP, service, repository, background worker và OBO với các tenant và principal khác nhau.

### Tự kiểm tra

1. Nếu Nam phê duyệt thay Mai, trong audit `actor` và `onBehalfOf` là ai? Điều gì mất đi nếu chỉ lưu một trường `userId`?
2. Vì sao một grant còn `status=active` trong database chưa đủ chứng minh có quyền dùng nó?
3. Việc Mai có quyền `expense.approve` có đồng nghĩa Mai được phép cấp `expense.approve` cho mọi người không?
4. Vì sao không được tự tạo event `delegation.expired` chỉ vì `expiresAt` đã qua mà chưa có quy trình đánh dấu hết hạn?
5. Khi Mai thu hồi grant cùng lúc Nam phê duyệt, cần tổ chức khóa/giao dịch như thế nào?
6. Tại sao `delegation.used` với `outcome=committed` không được ghi khi nghiệp vụ vẫn có thể rollback?
7. Nếu service có quyền hệ thống thực thi theo một header `X-On-Behalf-Of`, nguy cơ confused deputy xuất hiện ở đâu?
8. Muốn kiểm toán chuỗi ủy quyền Mai → Nam → Hòa, cần lưu những mối quan hệ, phiên bản và giới hạn gì?

**Ghi nhớ:** Audit delegation phải chứng minh được **quyền bắt nguồn từ đâu, đã được trao trong phạm vi nào, ai thực sự sử dụng, việc sử dụng có hợp lệ khi diễn ra và hậu quả nào đã commit**. Một hệ thống chỉ lưu grantId hoặc role hiện tại chưa đủ; cần chính sách thực thi theo chủ thể–hành động–tài nguyên–ngữ cảnh, lịch sử sự kiện có tương quan và lớp bảo vệ audit độc lập với quyền được ủy quyền.
