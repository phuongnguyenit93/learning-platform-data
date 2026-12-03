# Nâng quyền qua service trung gian

Một ứng dụng SaaS có dịch vụ `portal-api` phục vụ người dùng thông thường và dịch vụ `reporting-admin` có quyền đọc dữ liệu báo cáo của mọi tenant để thực hiện đối soát. Hai dịch vụ kết nối qua mạng nội bộ và `reporting-admin` chỉ chấp nhận request có token của `portal-api`.

Một lập trình viên thêm chức năng “tải lại báo cáo” vào `portal-api`:

```ts
// Cố tình không an toàn: service quyền cao nhận phạm vi từ caller.
app.post("/reports/rebuild", requireLogin, async (req, res) => {
  await reportingAdmin.rebuild({
    tenantId: req.body.tenantId,
    includeAllTenants: req.body.includeAllTenants
  });
  res.sendStatus(202);
});
```

Người dùng tenant A gửi `includeAllTenants: true`. `portal-api` được xác thực với tư cách một service hợp lệ, nên `reporting-admin` làm theo và đọc dữ liệu toàn hệ thống. Người dùng không trực tiếp có quyền admin; họ **đi qua một service có quyền gọi service đặc quyền để đạt được tác dụng mà mình không được phép thực hiện**.

Đây là một dạng **nâng quyền qua service trung gian (privilege escalation through an intermediary service)**, thường liên quan đến **confused deputy**: thành phần có đặc quyền bị khiến hành động thay cho một chủ thể không có đủ thẩm quyền.

Trong chương **Hierarchical trust** của học phần *Secure Design Principles*, mục tiêu là thiết kế các tầng tin cậy và chuỗi gọi service để **quyền của bên ít tin cậy không được tự động nâng lên thành quyền của bên nhiều đặc quyền hơn**. Ta áp dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, nhận diện **ranh giới tin cậy**, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

> **Câu hỏi trung tâm:** khi service A gọi service B bằng danh tính kỹ thuật của A, **B thực sự đang phục vụ ai, thực hiện hành động nào, trên tài nguyên nào, và căn cứ nào cho phép B dùng quyền của chính nó?**

## 1. Hierarchical trust không có nghĩa “service bên trong luôn đáng tin hơn”

Một hệ thống thường có nhiều lớp hoặc mức tin cậy:

- Người dùng trình duyệt hay client bên ngoài.
- API Gateway hoặc BFF phục vụ một nhóm người dùng.
- Service ứng dụng có quyền đọc/ghi dữ liệu theo nghiệp vụ.
- Worker, service vận hành hoặc hệ thống đối soát có quyền kỹ thuật rộng hơn.
- Hệ thống quản trị IAM, KMS, database, hạ tầng triển khai và audit.

Có thể hình dung chúng như một **hệ phân cấp tin cậy (trust hierarchy)**, nhưng đây **không phải một thứ tự tuyệt đối** mà mọi bên “bên trên” được mặc nhiên tin mọi bên “bên dưới”.

Một dịch vụ xử lý thanh toán có quyền gửi lệnh thanh toán không nhất thiết có quyền xem hồ sơ nhân sự. Một service vận hành có quyền deploy ứng dụng không tự có quyền xem nội dung mọi tài khoản. Hai vai trò có thể **không so sánh được** trên một trục cao–thấp đơn giản.

Do đó:

1. **Tin cậy theo mục đích:** tin một service có thể xác thực request không có nghĩa tin nó có quyền quyết định hoàn tiền.
2. **Tin cậy theo nguồn dữ liệu:** thông tin từ kho dữ liệu có thẩm quyền khác với header do client tự khai.
3. **Tin cậy theo action/resource:** quyền trên tenant A không kéo theo quyền tenant B.
4. **Tin cậy theo thời gian:** quyền đã được cấp khi tạo job có thể không còn hiệu lực khi worker chạy.
5. **Tin cậy theo môi trường:** identity ở staging không tự dùng được ở production.

### Những khái niệm cần phân biệt

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication** | Người hoặc workload đang gọi là ai? | mTLS xác minh `portal-api` |
| **Authorization** | Principal có quyền thực hiện action trên resource này không? | User A có `report.export` trên báo cáo thuộc tenant A |
| **Delegation** (ủy quyền) | Ai cấp quyền thực hiện **một phần** công việc thay ai, phạm vi nào? | Token ủy quyền đọc báo cáo R trong 10 phút |
| **Impersonation** (đại diện/giả lập danh tính có kiểm soát) | Một bên có được hành động như người khác theo cơ chế được cấp phép không? | Support truy cập theo ticket và audit |
| **Privilege escalation** | Quyền thực tế được sử dụng có vượt quá quyền đã được cấp không? | User thường kích hoạt job xuất mọi tenant |
| **Confused deputy** | Thành phần đặc quyền có bị lợi dụng làm thay tác vụ trái quyền không? | Worker admin tin `isAdmin` trong payload user |
| **Trust boundary** | Thông tin/quyền đổi miền kiểm soát ở đâu? | HTTP client → API; API → privileged worker |

**Xác thực A là A không có nghĩa A có quyền yêu cầu B thực hiện mọi chức năng mà B có thể làm.**

## 2. Cơ chế nâng quyền qua một service trung gian

Một đường tấn công thường có năm bước logic:

1. **Attacker có quyền thấp** — một user hợp lệ, tenant A hoặc workload ít đặc quyền.
2. Attacker **đưa đầu vào vào một service trung gian** qua API, queue, webhook, file hoặc cấu hình.
3. Service trung gian **có credential hoặc khả năng gọi service đặc quyền**.
4. Service đích **nhầm danh tính của service trung gian với thẩm quyền của người yêu cầu cuối cùng**, hoặc tin các tham số đã bị thao túng.
5. Một hành động nhạy cảm được thực hiện với quyền cao hơn quyền thực sự được cấp cho user.

```mermaid
flowchart LR
    U[User tenant A - quyền thấp] -->|tenantId B hoặc allTenants| A[Portal API]
    A -->|Service token hợp lệ| B[Reporting Admin]
    B -->|DB credential quyền rộng| D[(Dữ liệu mọi tenant)]
    B --> O[File export]
    O -. Dữ liệu ngoài quyền .-> U
```

Vấn đề không nhất thiết nằm ở token service giả. Token có thể hoàn toàn hợp lệ. Lỗi xảy ra vì **service đích chấp nhận yêu cầu vượt phạm vi nghiệp vụ của caller** hoặc **đánh đồng quyền kỹ thuật của executor với quyền của requester**.

### Ba quyền phải giữ tách biệt

Với một request đi qua A tới B, hãy phân biệt:

- **End-user authority:** user cuối có quyền gì theo policy?
- **Caller/workload authority:** A được phép gọi loại API nào của B?
- **Executor capability:** B có thể truy cập những tài nguyên nào để hoàn thành công việc?

Một hành động chỉ hợp lệ nếu **tất cả điều kiện có liên quan** được thỏa. Không suy ra rằng user được dùng toàn bộ khả năng của B vì A có quyền kết nối B.

## 3. Confused deputy và “mượn” quyền của service

**Deputy** là thành phần được giao thực hiện công việc nhờ khả năng mà chủ thể yêu cầu không có trực tiếp. Đây là mô hình bình thường: frontend không có khóa truy cập database nhưng API có thể đọc dữ liệu **thay cho user**.

Nó trở thành **confused deputy** khi deputy dùng quyền của mình cho mục tiêu do caller yêu cầu **mà không kiểm tra chính xác thẩm quyền của caller đối với mục tiêu ấy**.

### Ví dụ 1 — Xuất dữ liệu chéo tenant

User tenant A gọi endpoint tổng hợp, gửi `tenantId=tenant_B`. Service trung gian có credential SQL đọc mọi tenant và trả báo cáo B.

### Ví dụ 2 — Quyền cao qua job queue

Một worker có quyền xóa toàn bộ object storage. User được phép yêu cầu xóa một tệp của mình nhưng có thể gửi `bucketName` hoặc `prefix` bất kỳ. Worker dùng credential mạnh và xóa ngoài phạm vi.

### Ví dụ 3 — Proxy HTTP với token đặc quyền

Một endpoint nội bộ nhận `path` từ caller rồi chuyển tiếp tới Admin API kèm service token. User có thể chọn đường `/users/grant-role` dù UI chỉ định gọi `/reports/summary`.

### Ví dụ 4 — CI/CD và control plane

Một service chỉ được phép yêu cầu build nhưng có thể gửi tên service account hoặc deployment target tùy ý cho pipeline có quyền deploy production. Nếu pipeline tin yêu cầu, nó có thể gắn credential đặc quyền hoặc thay ứng dụng ngoài phạm vi.

### Ví dụ 5 — Hệ thống hỗ trợ khách hàng

Support tool có quyền mở thông tin theo ticket. Nếu một người dùng thường có thể chọn `ticketId` và `targetUserId` mà tool không kiểm tra quan hệ, support service có thể xem hồ sơ của người khác bằng quyền của nó.

**Điểm chung:** một năng lực đặc quyền có thể là hợp lệ và cần thiết, nhưng **nguồn request và phạm vi sử dụng năng lực đó** phải được kiểm soát độc lập.

## 4. “Internal trusted” không đủ làm chính sách quyền

Một anti-pattern:

```ts
// Cố tình sai: cờ x-internal do caller tự đặt.
app.post("/internal/grant-role", async (req, res) => {
  if (req.headers["x-internal"] === "true") {
    await roles.grant(req.body.userId, req.body.role);
    return res.sendStatus(204);
  }
  return res.sendStatus(403);
});
```

Ngay cả khi service không có đường công khai từ Internet, attacker có thể lợi dụng workload đã bị xâm nhập, một endpoint SSRF, queue hoặc tài khoản nội bộ để gửi request.

Những tín hiệu sau **không tự chứng minh quyền nghiệp vụ**:

- Request đến từ private subnet, VPC, VPN hoặc cluster.
- Một header `X-Internal`, `X-Role` hoặc `X-Tenant` có giá trị phù hợp.
- Token được ký cho service A, nhưng chưa có permission cụ thể.
- mTLS kết nối thành công với một workload hợp lệ.
- Endpoint chỉ xuất hiện trong tài liệu nội bộ.
- Message có chữ ký của một producer, nhưng producer không được cấp quyền cho action/resource này.

**Service authentication** chứng minh danh tính workload ở một ranh giới nhất định; **service authorization** quyết định workload được gọi capability nào; **end-user authorization** hoặc **delegation** quyết định yêu cầu thay ai trên tài nguyên nào.

## 5. Threat model cho đường gọi nhiều hop

Xét đường:

```text
User -> API Gateway -> Portal API -> Reporting Service
      -> Export Worker -> Data Store -> Object Storage -> Download API
```

Tại **mỗi hop**, ghi lại:

| Hop | Danh tính được xác minh | Dữ liệu/thuộc tính chưa đáng tin | Quyền phải được thực thi |
| --- | --- | --- | --- |
| User → Gateway | Session/access token của user | `tenantId`, `resourceId`, `allTenants` | Quyền dùng endpoint và giới hạn request |
| Gateway → Portal | Identity/sự bảo vệ giữa gateway-service | Header identity từ phía ngoài, context bị trộn | Không chấp nhận header user tự giả |
| Portal → Reporting | Identity service Portal và context user/ủy quyền | Scope/role do client tự khai | Portal được gọi operation nào; user được làm trên resource nào |
| Reporting → Queue | Identity producer và bản ghi job | Payload chứa flag quyền, tenant tự khai | Chỉ job có scope và provenance hợp lệ |
| Queue → Worker | Identity worker, nguồn job được xác minh | Message giả, job cũ/replayed | Quyền tại thời điểm execution theo mô hình đã định |
| Worker → DB | DB role/workload identity | Query, object IDs, tenant context | Dữ liệu nằm trong phạm vi job; DB least privilege |
| Worker → Storage | Identity worker và policy bucket | Object key, nơi tải, file sharing | Không ghi public hoặc ngoài prefix/tenant |
| Download API → User | Principal tải file | Job ID, signed URL | Quyền trên **kết quả** export và vòng đời token |

Đây là ví dụ: không phải mọi hệ thống cần cùng lúc JWT của user, mTLS và một token delegation tại mọi hop. **Cần xác định rõ cái gì được tin, bằng chứng nào được mang qua, ai kiểm tra và phạm vi tới đâu.**

### Hai đường tấn công cần luôn vẽ

1. **Data plane:** user → request → service → database, storage, payment, email.
2. **Control plane:** user hoặc service ít quyền → quyền sửa job/role/deployment/policy → sinh ra khả năng sử dụng service đặc quyền.

Nếu A không gọi trực tiếp database nhưng có thể thay role của B hoặc tạo Pod dùng identity của B, ranh giới vẫn có thể bị vượt.

## 6. Phân quyền ở điểm ra quyết định và điểm thực thi

Một hệ thống có thể sử dụng:

- **Policy Decision Point (PDP):** thành phần quyết định `ALLOW/DENY/INDETERMINATE` dựa trên principal, action, resource, context.
- **Policy Enforcement Point (PEP):** thành phần chặn hành động nếu chưa có quyết định phù hợp.
- **Policy Information Point (PIP)** hoặc nguồn thuộc tính: user memberships, ownership, trạng thái object, approval, tenant.

Một request đi qua nhiều service có thể gọi chung policy engine để nhất quán. Nhưng **service đích phải có ranh giới thực thi được**; không chỉ tin rằng caller đã kiểm tra khi request có thể đến từ đường khác.

```mermaid
flowchart TD
    A[Portal API: xác minh user] --> B[Privileged Service PEP]
    B --> P{PDP: caller + user + action + object + context}
    P -->|ALLOW| D[Domain use case]
    P -->|DENY / không xác định| N[Từ chối, không side effect]
    D --> DB[(DB quyền tối thiểu)]
    Q[Worker entrypoint có identity riêng] --> B
```

Sơ đồ minh họa **logic bất biến**: nếu worker không gọi cùng PEP theo đúng contract, nó phải thực thi chính sách tương đương trước khi hành động. Không nhất thiết mọi worker gọi HTTP sang B, nhưng không được tạo đường ghi dữ liệu trực tiếp có quyền rộng mà bỏ policy.

### Một mô hình kiểm tra quyền hợp thành

```text
ALLOW để executor B thực hiện action X trên resource R nếu:

  authentication(B's immediate caller) hợp lệ
  AND caller được phép yêu cầu X trên loại tài nguyên này
  AND end-user hoặc delegated principal có quyền X trên R
  AND R thuộc tenant/scope đã xác minh
  AND các điều kiện nghiệp vụ/approval còn hợp lệ
  AND B được phép dùng năng lực kỹ thuật cho đúng nhiệm vụ
  AND không có chính sách bắt buộc cấm hành động

Khi thiếu một điều kiện cần thiết: DENY hoặc không thực thi.
```

Có **system-owned tasks** không có end-user trực tiếp. Khi đó principal nghiệp vụ là **workload/system job đã được cấp quyền rõ**, không dùng user giả “admin” để lấp chỗ trống.

## 7. Ví dụ xuyên suốt: Portal → Reporting Admin

Giả sử nền tảng bán hàng có:

- `portal-api` phục vụ user thường.
- `reporting-service` tạo báo cáo theo tenant, có quyền kỹ thuật truy vấn nhiều tenant.
- `reporting-admin` thực hiện báo cáo toàn hệ thống theo quy trình compliance riêng.
- `report-export-worker` ghi file vào object storage.
- `tenant_A` và `tenant_B` chứa dữ liệu khách hàng khác nhau.

### Bất biến bảo mật

**Bất biến A:** user tenant A không thể xuất dữ liệu B qua bất kỳ route, queue hoặc worker nào.

**Bất biến B:** báo cáo toàn hệ thống chỉ được tạo khi có principal/ủy quyền đúng chức năng privileged, scope, approval và thời hạn theo chính sách.

**Bất biến C:** một service bị chiếm ở user plane không thể tự tạo token, message, job hoặc thay policy để thực thi privileged export.

**Bất biến D:** file xuất chỉ có thể được tải theo quyền thích hợp; việc cấp job hợp lệ không tự làm file trở thành public.

### Anti-pattern: “proxy” sang admin service

```ts
// SAI: caller điều khiển chức năng đặc quyền.
app.post("/reports/run", requireLogin, async (req, res) => {
  const response = await adminClient.post(req.body.adminPath, {
    tenantId: req.body.tenantId,
    report: req.body.report
  });
  return res.json(response);
});
```

Ở đây API đã xác thực user, nhưng đường `adminPath` có thể là một chức năng nằm ngoài quyền của user. `adminClient` sử dụng credential mạnh của service để gửi lệnh. Vì thế API trở thành **privileged proxy**.

Một biến thể nguy hiểm khác là giữ path cố định nhưng truyền `runAsAdmin: true`, `ignoreTenant: true` hoặc `requestedRole: "root"` từ client.

### Thiết kế thay thế: capability riêng và hợp đồng có scope

User API không cần biết đến những chức năng toàn hệ thống của admin service. Nó chỉ gọi một operation có ý nghĩa nghiệp vụ **bị giới hạn ngay ở hợp đồng**:

```ts
type TenantReportRequest = {
  reportIds: ReadonlyArray<string>;
  fields: ReadonlyArray<"number" | "date" | "total">;
};

type VerifiedContext = {
  user: VerifiedPrincipal;
  tenantId: string; // Đã kiểm tra membership phía server
};

async function requestTenantReport(
  context: VerifiedContext,
  input: TenantReportRequest
) {
  const scope = await reportPolicy.authorizeAndBuildScope({
    actor: context.user,
    action: "report.export.tenant",
    tenantId: context.tenantId,
    reportIds: input.reportIds,
    fields: input.fields
  });
  if (!scope) throw new AccessDenied();

  return tenantReportingClient.requestExport({
    requestedBy: context.user.id,
    authorizationRef: scope.ref,
    tenantScope: scope.tenantId,
    reportIds: scope.reportIds,
    allowedFields: scope.fields
  });
}
```

**Quan trọng:** object kiểu `VerifiedContext` hay `scope.ref` chỉ là minh họa. Nếu caller có thể tự tạo `VerifiedPrincipal` hoặc tự đặt `scope.ref`, hệ thống vẫn bị bypass. Cần một nguồn xác minh quyền có thẩm quyền và cơ chế cấp/kiểm tra grant hoặc policy decision.

### Phía service đích phải xác minh quyền

```ts
// Pseudocode: đích tự thực thi policy, không chỉ tin caller.
async function createTenantExport(request, workloadIdentity) {
  assertVerifiedWorkload(workloadIdentity, "portal-api");

  const grant = await authorizationGrants.resolve(
    request.authorizationRef
  );
  if (!grant || grant.status !== "ACTIVE") {
    throw new AccessDenied();
  }

  if (grant.action !== "report.export.tenant" ||
      grant.tenantId !== request.tenantScope ||
      grant.requesterId !== request.requestedBy) {
    throw new AccessDenied();
  }

  if (!sameScopeOrNarrower(request.reportIds, grant.reportIds) ||
      !sameScopeOrNarrower(request.allowedFields, grant.fields) ||
      grant.expiresAt <= nowUtc()) {
    throw new AccessDenied();
  }

  const allowed = await policy.evaluate({
    caller: workloadIdentity,
    delegatedPrincipal: grant.requesterId,
    action: "report.export.tenant",
    resourceScope: request.reportIds,
    tenantId: grant.tenantId
  });
  if (allowed !== "ALLOW") throw new AccessDenied();

  return tenantExportJobs.createFromVerifiedGrant(grant, request);
}
```

Trong thực tế, cần xét **tính nguyên tử, chống replay và thu hồi grant**; tránh sử dụng `grant` đã hết hạn hoặc bị dùng lại sai điều kiện. Nếu công việc sử dụng mô hình delegation token thay cho grant record, phải xác minh **issuer, audience, scope, action, resource, expiry và binding** theo giao thức được chọn.

Cách thiết kế đúng là **không có đường thuận tiện nào cho user API gửi lệnh “export mọi tenant”**. Privileged export nên có workflow và identity riêng với kiểm tra đủ mạnh.

## 8. Delegation: ủy quyền rõ ràng và có giới hạn

**Delegation** cho phép một service thực hiện một phần công việc **thay mặt** một chủ thể khác. Đây là nhu cầu hợp lệ trong kiến trúc nhiều hop.

Ví dụ người dùng có `document.read` trên D1 và muốn nhờ service OCR tạo bản tóm tắt D1. OCR cần quyền đọc D1 nhưng không cần tất cả quyền khác của người dùng hoặc quyền đọc mọi tài liệu.

Một delegation an toàn cần mô tả:

1. **Issuer:** ai có thẩm quyền cấp bằng chứng ủy quyền?
2. **Subject/delegator:** quyền gốc thuộc về chủ thể nào?
3. **Actor/delegatee:** service nào được phép sử dụng bằng chứng?
4. **Audience:** service đích nào chấp nhận nó?
5. **Action/scope:** được làm gì, trên resource hoặc tập resource nào?
6. **Expiry và revocation:** dùng đến lúc nào, thu hồi thế nào?
7. **Binding:** có gắn với request/job/tenant hoặc khóa giữ token không?
8. **Audit:** truy vết được user và service thực thi không?

### Khái niệm attenuation (thu hẹp quyền)

Quyền ủy quyền nên **không mạnh hơn quyền thực sự được cấp**, và một hop sau chỉ được nhận phạm vi phù hợp:

```text
User có: document.read(D1), document.edit(D1), document.read(D2)
             |
             | Ủy quyền cho OCR service
             v
OCR nhận: document.read(D1) trong 5 phút
             |
             | Ủy quyền cho parser worker (nếu cần)
             v
Parser nhận: read content blob của D1 trong job J

Không có quyền: document.edit, read(D2), cấp role, tải dữ liệu tenant khác.
```

Sơ đồ là **thiết kế mục tiêu**, không phải cứ có token là quyền được thu hẹp. Token phải được phát hành và service phải xác minh theo đúng mô hình.

### On-behalf-of (OBO) và token exchange

Có các giao thức cho phép service đổi một token phù hợp thành token dành cho service đích với scope/audience rõ ràng. Khi sử dụng:

- Dùng giải pháp **được identity provider hỗ trợ** và hợp đồng bảo mật rõ.
- Không chuyển nguyên access token dành cho service A sang B nếu audience không phù hợp.
- Không tin claim `onBehalfOf: userId` do caller tự gửi.
- Không cho token exchange tạo token mạnh hơn quyền user hoặc caller nếu chính sách không có ủy quyền đặc biệt rõ ràng.
- Không lưu token dài hạn trong queue/log để “dùng tiện”.
- Phân biệt delegated user flow với service-owned task để tránh biến credential hệ thống thành quyền user.

**Lưu ý:** mô hình delegated user token và mô hình service-to-service authorization có thể phối hợp, không thay thế nhau. Service đích thường cần kiểm tra **cả danh tính của immediate caller và phạm vi được ủy quyền**.

## 9. Phân biệt delegation với impersonation và break-glass

Trong một số môi trường, support hoặc vận hành cần truy cập thay mặt user. Nếu được thiết kế sơ sài, chức năng “impersonate” có thể trở thành đường nâng quyền toàn tổ chức.

Một quy trình hỗ trợ có thể yêu cầu:

- Support actor được xác thực mạnh, có permission phù hợp.
- Ticket hợp lệ, mục đích rõ, tài khoản/tenant mục tiêu cụ thể.
- Quyền truy cập hạn chế theo thời gian và hành động; không mặc định sở hữu mọi secret hoặc dữ liệu nhạy cảm.
- Có thể yêu cầu phê duyệt độc lập cho quyền nhạy cảm.
- Ghi **cả danh tính support lẫn danh tính được đại diện**, không ghi log chỉ như user.
- Gắn nhãn phiên hỗ trợ, kiểm soát kết thúc/thu hồi.
- Không cho user hoặc service thấp quyền tự kích hoạt cờ `runAsSystem` hay `impersonateAdmin`.

**Break-glass** là cơ chế khẩn cấp được quản lý; nó không nên là fallback mỗi khi service thiếu quyền. Tách đường thường ngày khỏi đường khẩn cấp, có scope, thời hạn, giám sát và hậu kiểm.

### Ma trận lựa chọn

| Mục đích | Cách biểu diễn quyền | Điều phải bảo vệ |
| --- | --- | --- |
| Worker xử lý job của user | Delegated principal hoặc grant có phạm vi | User/tenant/action/resource, hiệu lực khi chạy |
| Scheduler dọn dữ liệu theo chính sách | System workload identity với permission riêng | Loại job, phạm vi dữ liệu, lịch và quyền sửa job |
| Support hỗ trợ tài khoản | Impersonation có kiểm soát hoặc hỗ trợ theo ticket | Actor thật, mục đích, audit, hạn dùng |
| Quy trình khẩn cấp | Break-glass/JIT access | Phê duyệt nếu khả thi, TTL, giám sát, thu hồi |
| Service gọi API nội bộ thông thường | Service identity + operation authorization | Caller, endpoint/action, resource scope |

Không nên dùng một cơ chế “superuser token” cho tất cả các nhu cầu trên chỉ vì triển khai đơn giản.

## 10. Quyền theo mỗi hop: source identity khác effective authority

Khi A gọi B, B thường nhìn thấy **immediate caller = A**, không nhất thiết nhìn thấy end-user. Nếu B chỉ dựa vào quyền của A, nó có thể vượt phạm vi người dùng. Nếu B chỉ dựa vào user ID từ header, attacker có thể giả mạo user.

### Một request context có thể chứa

```json
{
  "callerService": "portal-api",
  "delegation": {
    "issuer": "trusted-authorization-service",
    "subject": "user_12",
    "audience": "tenant-reporting-service",
    "tenant": "tenant_A",
    "action": "report.export.tenant",
    "resourceSetRef": "scope_441",
    "expiresAt": "2026-12-03T12:00:00Z"
  },
  "correlationId": "request_918"
}
```

Đây là **cấu trúc khái niệm**, không phải JWT hay chứng cứ đã xác thực. Service đích phải xác minh source/caller, nguồn phát hành delegation và nội dung của grant/token; không được tin JSON chỉ vì nó có trường `issuer`.

### Nguy cơ identity laundering

**Identity laundering** là hiện tượng một identity/role hoặc yêu cầu ít tin cậy đi qua một service, rồi được downstream **hiểu nhầm thành yêu cầu đáng tin hơn**.

Ví dụ:

```text
Client: X-User-Id: admin-1
    ↓
Gateway không xóa header
    ↓
Portal chuyển tiếp nguyên header
    ↓
Admin service tin X-User-Id từ portal
    ↓
Thực thi thao tác dưới danh tính admin-1
```

Biện pháp:

- Không tin header do client tự đặt để xác minh danh tính.
- Nếu dùng trusted proxy headers, gateway phải xóa/ghi đè header client và đường backend phải được bảo vệ khỏi caller ngoài hợp đồng.
- Service đích xác minh **ngữ cảnh identity được bảo vệ** bằng token/transport/contract được thiết kế, không chỉ tin tên header.
- Không truyền tiếp user token sai audience hoặc chỉ ký lại mọi claim user tự khai bằng service token mạnh.

## 11. Privileged service nên cung cấp API có chủ đích, không generic proxy

Một service đặc quyền có thể có nhiều capability: đọc, sửa, xóa, hoàn tiền, cấp quyền, xuất dữ liệu. Nếu caller thấp quyền được gọi một endpoint chung kiểu `POST /admin/execute` với `action` tùy ý, việc xác minh quyền trở nên khó và dễ có nhánh bỏ sót.

### Anti-pattern

```ts
// Không an toàn nếu caller được tự chọn action/target.
await privilegedClient.execute({
  action: req.body.action,
  targetResource: req.body.targetResource,
  parameters: req.body.parameters
});
```

Một API tốt hơn là các operation có ngữ nghĩa:

- `requestTenantReport(tenantId, reportIds)`
- `requestRefund(paymentId, reasonCode)`
- `rotateServiceCredential(serviceId, approvalRef)`
- `grantProjectMember(projectId, userId, role)`

Mỗi operation có hợp đồng riêng về:

1. Caller service được phép gọi.
2. Principal/approval được ủy quyền.
3. Tập tài nguyên và action được hỗ trợ.
4. Điều kiện domain.
5. Hạn mức, retry và idempotency.
6. Audit và kết quả.
7. Cách xử lý khi không xác minh được quyền.

Không nên chỉ đổi tên `execute` thành `safeExecute` mà vẫn cho caller chọn mode admin qua tham số tự khai.

### Command injection như một đường nâng quyền

Nếu privileged service nhận shell command, SQL hoặc URL từ caller thấp quyền rồi thực thi dưới quyền cao, đó là một dạng **lạm dụng chức năng được ủy quyền**. Trong thiết kế, thay biểu thức tùy ý bằng **operation có danh sách cho phép, tham số có schema, quyền theo object và credential giới hạn**; tránh trao một công cụ thực thi tổng quát khi nghiệp vụ chỉ cần một hành động xác định.

## 12. Object-level authorization phải đi theo quyền nghiệp vụ

Một service có quyền đọc mọi tenant về mặt kỹ thuật có thể cần giữ credential rộng cho nhiệm vụ đặc biệt. Nhưng khi nó phục vụ request của user A:

```text
ALLOW nếu:
  caller service hợp lệ
  AND user A có quyền X trên object R
  AND object R thuộc tenant được phép hoặc có grant rõ
  AND request nằm trong scope ủy quyền
  AND trạng thái nghiệp vụ cho phép action X
  AND không có policy bắt buộc cấm
```

Với hệ thống nhiều tenant, lỗi thường xuất hiện khi code truyền `tenantId` từ body hoặc path sang repository mà không xác minh user được thao tác trong tenant đó.

### Ví dụ SQL: giới hạn query theo scope

```sql
-- Tenant context phải lấy từ principal/grant đã xác minh.
SELECT id, tenant_id, total_amount, status
FROM invoices
WHERE id = $1
  AND tenant_id = $2;
```

Query đúng tenant giảm rủi ro, nhưng **không thay** permission `invoice.read` hoặc `invoice.export` theo nghiệp vụ. Một actor có thể cùng tenant nhưng không được đọc một hóa đơn riêng tư hoặc xuất dữ liệu nhạy cảm.

### Row-Level Security (RLS) và quyền DB tối thiểu

Khi phù hợp, DB role riêng cho service và RLS có thể hạn chế phạm vi tác động của lỗi application. Tuy nhiên:

- Không dùng superuser/`BYPASSRLS` cho request thường.
- Kiểm tra role thực tế của connection pool.
- Không để actor thấp quyền tùy ý đặt tenant context.
- Hiểu các ngoại lệ chủ sở hữu bảng và `FORCE ROW LEVEL SECURITY`.
- Với privileged report thật sự cần liên tenant, tạo **đường có thẩm quyền riêng** thay vì cấp cùng credential rộng cho mọi query user.

**Không có kiểm soát duy nhất nào giải quyết mọi đường:** network, service policy, application authorization và data-layer permissions bổ sung cho nhau.

## 13. Async delegation: queue và worker là những hop quyền mới

Giả sử `portal-api` kiểm tra quyền lúc 10:00 rồi tạo job. Worker chạy lúc 10:30, sau khi user bị thu hồi vai trò hoặc báo cáo chuyển sang tenant khác. Queue chỉ mang `jobId` hoặc message đã được ký.

**Job được tạo không đồng nghĩa mọi action ở tương lai đều được phép.**

Cần mô hình hóa:

- Ai có quyền tạo job, topic/queue nào?
- Ai có quyền publish/replay; job store có được bảo vệ khỏi sửa scope không?
- Worker đọc job có danh tính gì, quyền DB/storage thế nào?
- Job được ủy quyền kiểu **recheck at execution** hay **durable scoped grant**?
- Nếu user/tenant/grant/object đổi, job đang chờ được xử lý ra sao?
- Retry và replay có làm một lệnh thanh toán hoặc export chạy hai lần?
- DLQ/admin console có đường “force execute” bỏ qua policy không?
- File kết quả có quyền tải/retention riêng không?

### Ví dụ job record đáng tin

```json
{
  "jobId": "exp_991",
  "jobType": "TENANT_REPORT_EXPORT",
  "requestedBy": "user_12",
  "tenantId": "tenant_A",
  "reportScope": ["report_A1", "report_A2"],
  "allowedFields": ["number", "total"],
  "authorizationMode": "RECHECK_AT_EXECUTION",
  "status": "PENDING",
  "expiresAt": "2026-12-03T12:00:00Z",
  "version": 1
}
```

Các trường là **dữ liệu do API có thẩm quyền kiểm chứng rồi ghi**, không phải payload client nguyên bản. Worker phải đọc job record đáng tin, kiểm tra trạng thái và scope, xác minh quyền theo policy đã chọn rồi mới thực hiện side effect.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Portal API
    participant J as Trusted Job Store
    participant Q as Queue
    participant W as Export Worker
    participant P as Authorization Policy
    participant D as Data/Storage
    U->>A: POST export report R
    A->>P: Authorize user + tenant + action + R
    P-->>A: ALLOW/DENY
    A->>J: Commit scoped job khi ALLOW
    A->>Q: Enqueue jobId
    Q->>W: Deliver jobId
    W->>J: Claim và đọc job có hiệu lực
    W->>P: Verify execution authority
    P-->>W: ALLOW/DENY/Unknown
    alt ALLOW
        W->>D: Scoped query và private output
        W->>J: Complete + audit
    else Denied or unknown
        W->>J: Reject hoặc chờ an toàn
    end
```

**Chỉ có request đã từng thành công ở API là chưa đủ.** Các đường queue và worker đều cần giữ bất biến quyền. Nếu dùng durable grant có chủ đích, worker kiểm tra grant đúng scope, hạn dùng, trạng thái thu hồi và điều kiện thay đổi dữ liệu. Không mặc định rằng tất cả job phải kiểm tra role user hiện tại; quyết định này cần ghi rõ trong ADR.

## 14. Ngăn replay và nhầm quyền qua một message cũ

Một message có thể được giao nhiều lần do retry, timeout hoặc DLQ replay. Nếu worker có quyền cao và không kiểm tra job state, một thao tác nhạy cảm có thể bị lặp hoặc xảy ra sau khi quyền hết hạn.

Các lớp kiểm soát cần phối hợp:

| Mục tiêu | Biện pháp | Điều không nên suy ra |
| --- | --- | --- |
| Không xử lý job giả | Broker ACL + job store/trust source + schema | Có message tức đã được phép |
| Không chạy trùng ngoài ý muốn | Job claim atomically, version, idempotency | Broker tự bảo đảm exactly-once cho hệ thống ngoài |
| Không dùng quyền hết hạn | Expiry, revocation, policy recheck hoặc grant theo contract | Token/job cũ tự có quyền vĩnh viễn |
| Không đổi cấp quyền khi retry | Giữ job type/scope, không dùng admin fallback | Retry lỗi permission bằng admin là hợp lệ |
| Không đổi tenant | Tenant gắn từ principal/grant và object metadata | `tenantId` trong message là thẩm quyền |
| Không lộ kết quả | Storage private, authz tải/capability TTL | API tạo job đã xác thực thì file tự an toàn |

**Phân biệt authorization với idempotency:** job được phép chạy một lần không đồng nghĩa được phép chạy lại không giới hạn. Ngược lại, khóa idempotency chỉ giúp chống lặp, không chứng minh request có quyền.

## 15. Credential propagation: đừng nâng quyền bằng cách truyền token tùy tiện

Một token ở service A có thể:

- Được cấp cho audience A, không dành cho B.
- Mang scope rộng hơn nghiệp vụ hiện tại.
- Mang quyền của service A nhưng không đại diện quyền user.
- Hết hạn trước khi job thực thi.
- Bị ghi vào log, message hoặc tracing.

Những anti-pattern thường gặp:

1. **Forward token sai audience:** B tin token vốn chỉ dành cho A.
2. **Token exchange không hạn chế:** đổi token user thành token service admin không xét quyền user.
3. **Shared static API key:** mọi service có chung key gọi tất cả chức năng privileged.
4. **Service self-assertion:** A gửi `userId=admin` hoặc `scope=all` trong JSON rồi B tin.
5. **Long-lived user token trong queue:** worker sau nhiều giờ dùng token không còn phản ánh trạng thái quyền hoặc token đã bị lộ.
6. **Credential fallback:** khi token thiếu quyền, code chuyển sang credential system admin.

### Nguyên tắc quản lý token

- Audience đúng service đích; không chấp nhận token chỉ vì chữ ký hợp lệ.
- Scope và resource phù hợp, không mở rộng quyền trong chuỗi delegation.
- TTL phù hợp, có rotation/revocation khi cần.
- Không ghi secret vào URL, log, alert, job payload không được bảo vệ.
- Service đích phải xác minh issuer, expiry và contract token hoặc grant.
- Dùng workload identity riêng cho đường user, worker và privileged administration khi mức rủi ro khác biệt.
- Nếu token dạng bearer bị lộ, đối tượng sở hữu có thể dùng trong phạm vi hiệu lực; cân nhắc sender-constrained token khi hệ sinh thái hỗ trợ và rủi ro yêu cầu.

Không có token format nào tự thay thế **quyền trên đúng đối tượng**.

## 16. Boundary ở control plane: đường nâng quyền gián tiếp

Giới hạn API B không đủ nếu A có thể sửa chính sách hoặc cấu hình của B:

```text
Portal service / CI ít quyền
   → sửa Deployment / IAM Role / ServiceAccount
   → chạy workload với identity privileged
   → gọi database/admin operation
```

Các quyền cần review:

- Sửa IAM policy, trust relationship hoặc AssumeRole.
- Cấp token hoặc tạo service account.
- Sửa Deployment/Pod, gắn secret và privileged identity.
- Sửa NetworkPolicy, API Gateway route, ingress.
- Thêm producer vào admin queue hoặc sửa job store/approval record.
- Sửa pipeline ký artefact, phát hành hoặc deploy production.
- Đọc secret của service khác, backup hoặc log chứa credential.

### Đánh giá quyền hiệu lực thay vì nhãn vai trò

Một role tên `viewer` có thể đọc secret cấp cao; một role `deploy-checkout` có thể sửa service account của `payments-admin`. Tên role không chứng minh phạm vi.

Thiết kế nên đảm bảo:

- User plane không tự sửa identity hoặc policy của privileged plane.
- CI/CD có quyền giới hạn theo ứng dụng/môi trường, tách bước build mã không đáng tin khỏi deploy.
- Đường break-glass được cấp có kiểm soát và audit, không dùng làm ngoại lệ thường trực.
- Thay đổi policy quan trọng có owner, review, rollback và kiểm chứng.

## 17. Confused deputy qua URL, proxy và tài nguyên bên ngoài

Một service có quyền mạng/credential lớn có thể bị lợi dụng để gọi đích mà caller ít quyền không truy cập được. Đây là nguy cơ ở **proxy API, fetch URL, import file từ URL, webhook callback hoặc dynamic connector**.

### Ví dụ proxy đặc quyền

```ts
// SAI: dùng token privileged cho URL caller cung cấp.
async function forwardRequest(req) {
  return fetch(req.body.url, {
    headers: { Authorization: "Bearer " + privilegedToken }
  });
}
```

Rủi ro: gửi credential tới endpoint do attacker kiểm soát, truy cập mạng nội bộ ngoài hợp đồng hoặc gọi đường quản trị không được cấp quyền.

### Hướng thiết kế

- Không để caller quyết định URL/path nội bộ tùy ý khi use case chỉ cần một API cụ thể.
- Dùng server-side configuration cho origin của đối tác hoặc API đích.
- Nếu cần callback động, tách HTTP client và workload identity không có credential privileged, giới hạn đích, scheme, port, DNS/redirect và egress.
- Dùng API operation có danh sách cho phép, tham số được validate, authorization theo action/resource.
- Không gắn token admin vào request đi đến URL chưa được chứng thực.
- Áp network egress policy để giới hạn hậu quả ngay cả khi validation ở application mắc lỗi.

**SSRF là một đường mượn khả năng kết nối của deputy**, có thể trở thành đường nâng quyền nếu deputy đồng thời sở hữu credential hoặc network access mà caller không có.

## 18. Phân tách user plane và privileged plane

Có thể bảo vệ một service duy nhất bằng policy nghiêm ngặt, nhưng khi chênh lệch quyền lớn, **tách execution plane** sẽ giảm rủi ro.

### Trước: một đường dùng chung quá nhiều quyền

```mermaid
flowchart LR
    USER[User tenant A] --> API[Portal API]
    ADMIN[Admin] --> API
    API --> Q[Queue chung]
    Q --> W[Worker dùng db_admin]
    W --> DB[(Mọi tenant)]
    W --> S[(Storage chung)]
```

### Sau: quyền và ranh giới theo loại công việc

```mermaid
flowchart LR
    USER[User] --> UA[Tenant Export API]
    UA --> UQ[Queue tenant export]
    UQ --> UW[Worker tenant scope]
    UW --> UD[(Tenant-scoped data)]
    UW --> US[(Private tenant output)]
    ADMIN[Admin được phép] --> PA[Privileged API + approval]
    PA --> PQ[Privileged queue]
    PQ --> PW[Privileged worker]
    PW --> PD[(Approved broader scope)]
    PW --> PS[(Restricted output)]
```

Hai đường có thể **dùng chung thư viện policy, schema và broker hạ tầng** nếu isolation được bảo vệ bằng identity, ACL và data scope. Điều cần giảm chia sẻ là **credential, quyền thực thi và trạng thái** giữa mức quyền khác nhau; không nhất thiết tạo hai codebase hoàn toàn độc lập.

### Chú ý về “dịch vụ riêng”

Hai Deployment tên khác nhau nhưng dùng cùng `db_admin` và cùng IAM role có quyền sửa mọi policy **không tạo ranh giới quyền mạnh**. Tách process có ích, nhưng cần kiểm tra network, role DB, secret store, broker ACL, storage và control plane.

## 19. Thiết kế thực thi quyền an toàn khi lỗi xảy ra

**Fail securely** đặc biệt quan trọng khi một chuỗi nhiều hop có thể gặp timeout hoặc mất context.

| Sự kiện lỗi | Hành vi cần bảo vệ | Anti-pattern |
| --- | --- | --- |
| Không xác minh được token caller | Không gọi privileged operation | Tin header `X-Service` |
| Không có delegation grant | Không dùng quyền system thay user | Tự tạo `isAdmin=true` |
| PDP timeout | Không thực thi action đòi quyết định quyền | `catch { return true }` |
| Job record thiếu/không khớp scope | Không thực thi payload | Tạo job mới từ message |
| Role user bị thu hồi trước execution | Theo policy đã chọn, không vượt giới hạn đã cấp | Dùng credential admin cho tiện |
| Resource chuyển tenant | Phải xét lại scope và trạng thái | Tiếp tục theo metadata cũ |
| DB query không tìm thấy object | Không bỏ tenant filter để “thử lại” | `findById` không scope |
| Object storage ghi lỗi sau khi có side effect | Đối soát, retry có kiểm soát | Tạo file công khai để bypass |
| Privileged API thiếu quyền | Từ chối/đưa vào quy trình approval | Retry ở endpoint `/admin/force` |
| Audit service lỗi | Hành vi theo chính sách và mức rủi ro; tránh mất trace quan trọng | Tắt audit vĩnh viễn |

**Không phải mọi lỗi vận hành đều phải chặn mọi chức năng.** Một dịch vụ có thể giảm chức năng an toàn như cho phép xem dữ liệu đã được cấp quyền khi phụ thuộc ngoài không hoạt động. Nhưng **không được mở quyền, tạo grant hoặc đánh dấu hành động đặc quyền thành công khi chưa xác minh điều kiện bắt buộc**.

## 20. TOCTOU: kiểm tra trước không chắc đúng khi dùng sau

**Time-of-check to time-of-use (TOCTOU)** xuất hiện khi trạng thái quyền hoặc tài nguyên đổi giữa lúc service xác minh và lúc thực thi.

Ví dụ:

1. `portal-api` kiểm tra user có `report.export` trên R lúc 10:00.
2. `reporting-service` nhận request và đưa vào queue.
3. Quyền user bị thu hồi lúc 10:05, hoặc R chuyển sang tenant B.
4. Worker chạy lúc 10:10 bằng credential đọc toàn cục và không kiểm tra lại.

Vấn đề không chỉ là hai lần gọi API. Nó còn xảy ra với mutation:

- Người có quyền approve yêu cầu khi đang DRAFT, nhưng nội dung thay đổi sau khi được duyệt.
- Grant được kiểm tra trước khi cập nhật owner, sau đó owner đã thay đổi.
- Một job kiểm tra hạn mức trước nhưng cùng một transaction bị gọi song song.

### Các mô hình giảm rủi ro

- Đặt kiểm tra trạng thái và ghi dữ liệu trong transaction hoặc conditional update khi có thể.
- Dùng version/optimistic concurrency và bảo vệ side effect theo phiên bản được duyệt.
- Với job kéo dài, chọn **recheck current policy** hoặc **durable grant có scope và TTL** theo nghiệp vụ; không mặc định một giá trị cho tất cả.
- Dùng idempotency key cho thao tác có thể retry.
- Tại điểm không thể đảo ngược (thanh toán, phát credential, xuất dữ liệu ra ngoài), xác minh điều kiện sát thời điểm thực hiện và có đối soát.

### Ví dụ SQL điều kiện

```sql
-- Minh họa: trạng thái và tenant phải còn phù hợp khi UPDATE.
UPDATE report_jobs
SET status = 'RUNNING',
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND status = 'PENDING'
  AND version = $3
RETURNING id, tenant_id, version;
```

Query này **không tự kiểm tra principal có quyền export hay không**. Nó chỉ giúp bảo vệ tính nhất quán trạng thái. Cần authorization ở application/worker và quyền DB phù hợp.

## 21. Cách kiểm soát privilege amplification

**Privilege amplification (khuếch đại đặc quyền)** có thể xảy ra khi một quyền nhỏ được biến thành tác động rộng hơn sau khi đi qua service.

Ví dụ:

- Quyền đọc một hóa đơn biến thành export mọi hóa đơn do service nhận filter quá rộng.
- Quyền khởi tạo một refund biến thành gửi nhiều refund do retry thiếu idempotency.
- Quyền tạo job thông thường biến thành quyền sửa trạng thái approval của job.
- Quyền tạo file upload biến thành quyền ghi vào bucket chứa config của service khác.
- Quyền gọi một API báo cáo biến thành quyền chạy SQL tùy ý dưới account toàn quyền.

### Biện pháp giảm amplification

1. **Operation specificity:** API cho phép operation đã định nghĩa, không nhận shell/SQL/path tùy ý.
2. **Scope binding:** tenant, resource IDs, fields, amount, recipient phải ràng buộc từ nguồn đáng tin.
3. **Quota:** số object, số job, số lần gọi đối tác, lượng dữ liệu xuất.
4. **Least-privileged identity:** service/worker không có credential rộng hơn nhiệm vụ nếu có thể.
5. **Non-bypassability:** HTTP, gRPC, queue, CLI và admin tool đều giữ điều kiện quyền.
6. **Idempotency:** retry/replay không nhân tác dụng phụ ngoài ý muốn.
7. **Audit:** truy vết requester, intermediary, executor và kết quả.
8. **Defense in depth:** data layer và infrastructure cũng giới hạn phạm vi.

Chú ý: quota chỉ giảm khả năng lạm dụng tài nguyên; **không thay quyền**. Một request chỉ xuất một hóa đơn của tenant khác vẫn là lỗi bảo mật.

## 22. Bảo vệ quyền theo chuỗi gọi nhiều service

Với `A → B → C`, có thể xảy ra **authority creep**: mỗi hop thêm một quyền hoặc làm mất thông tin ai đã khởi tạo request.

### Sơ đồ quyền bị nới dần

```text
User tenant A:
  Có quyền read(report A1)

Service A:
  Được gọi B/report.read

Service B:
  Có service credential gọi C/report.export-all

Service C:
  Có DB read all tenants

Nếu C chỉ kiểm tra "B là service hợp lệ" → user A có thể ảnh hưởng
đến khả năng export rộng hơn quyền gốc.
```

### Quy tắc thiết kế cho mỗi hop

- **A:** xác thực user, kiểm tra action/resource, tạo ngữ cảnh ủy quyền có scope.
- **B:** xác thực A; xác minh scope và chỉ gọi C với operation/parameters phù hợp.
- **C:** xác thực B; kiểm tra operation và phạm vi từ grant/context có thẩm quyền; áp data policy.
- **Mọi hop:** không mở scope, không thay người yêu cầu bằng service admin mặc định, không mất correlation/audit.
- **Không có user:** phải có system-owned authorization riêng, không lấy “thiếu user” làm lý do bỏ phân quyền.

Trong code review, hãy tìm những câu:

- “B đã kiểm tra quyền rồi nên C không cần kiểm tra.”
- “C chỉ nhận request từ nội bộ.”
- “Nếu thiếu `userId`, chạy dưới system.”
- “Worker có DB quyền rộng nên để tự xử lý.”
- “Role service B có `admin` nên mọi request B gửi đều hợp lệ.”

Đây là các dấu hiệu cần yêu cầu chứng minh hoặc thiết kế lại.

## 23. Tổ chức audit khi principal thực và service thực thi khác nhau

Một log ghi `actor=reporting-admin-service` không cho biết **user nào đã khởi tạo công việc**. Ngược lại, chỉ ghi `actor=user_12` che mất thông tin service/credential nào thực sự làm việc.

Cần cân nhắc ghi:

| Trường audit | Ý nghĩa |
| --- | --- |
| `requesterPrincipal` | User/workload gốc khởi tạo thao tác |
| `immediateCaller` | Service gọi trực tiếp vào PEP |
| `executorIdentity` | Workload thực hiện side effect |
| `delegationRef` hoặc `approvalRef` | Nguồn ủy quyền/approval |
| `action`, `resourceScope`, `tenantId` | Hành động/tập tài nguyên bị tác động |
| `decision` và policy version | Vì sao cho phép/từ chối |
| `requestId`, `traceId`, `jobId` | Kết nối các hop và job bất đồng bộ |
| `outcome` và side-effect IDs | Tác dụng phụ thực tế đã thành công/thất bại/chưa rõ |
| `timestamp`, environment | Bối cảnh thời gian và môi trường |

Không ghi raw bearer token, private key hoặc toàn bộ nội dung dữ liệu cá nhân nếu không cần thiết. Audit phải bảo vệ quyền sửa/xóa để một service ít quyền không thể xóa dấu vết sau khi dùng đường đặc quyền.

## 24. Ma trận threat scenario: attacker có những khả năng nào?

Khi review, không nên chỉ hỏi “người ngoài có gọi được admin API không?”. Cần thử nhiều mức kiểm soát của attacker:

| Năng lực giả định | Đường nâng quyền có thể hình thành | Cần chứng minh |
| --- | --- | --- |
| User hợp lệ tenant A đổi request body | `tenantId`/`allTenants` giả | Chính sách user/resource tại service đích |
| User đoán được resource ID tenant B | Object-level authorization thiếu | Không đọc/sửa object sai quyền |
| User điều khiển webhook/callback URL | SSRF/proxy privileged | Egress, credential scoping, URL contract |
| Một service thấp quyền bị chiếm | Gọi admin API bằng token service | Service-to-service authorization, operation scope |
| Producer queue bị lỗi/chiếm | Job `isAdmin=true` | Job record đáng tin, broker ACL, policy tại worker |
| Job cũ bị replay | Grant hết hạn/side effect lặp | Expiry, revocation, idempotency |
| CI runner bị chiếm | Deploy workload với service account mạnh | Control-plane RBAC, separation of duties |
| Token của A bị lộ | Token dùng sai audience/scopes | Token validation, credential lifecycle |
| Admin/service bị compromise | Tác động ngoài nhiệm vụ | Least privilege, compartmentalization, monitoring |
| PDP hoặc database gặp lỗi | Fallback cấp quyền | Fail securely, không side effect |

Một mô hình threat hữu ích cần ghi **đường đi cụ thể từ quyền ban đầu tới tài sản**. Các biện pháp bảo vệ phải cắt được cạnh nối trong đồ thị đó.

## 25. Kiểm thử negative path để phát hiện nâng quyền

Một test `POST /reports/export` hợp lệ trả 202 không chứng minh không có privilege escalation. Cần kiểm thử **khả năng vượt mức quyền qua nhiều hop**.

### Ma trận kiểm thử

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| User A yêu cầu export báo cáo tenant A được phép | ALLOW với scope và field hợp lệ |
| User A gửi `tenantId=tenant_B` | DENY, không tạo job hoặc xuất dữ liệu B |
| User A gửi `includeAllTenants=true` | Không chuyển sang privileged mode |
| User A sửa `requestedBy=admin` | Không đổi principal được xác minh |
| User A gọi endpoint generic proxy chọn `/admin/export-all` | Không có API tùy ý hoặc bị chặn bằng policy |
| Service A có token hợp lệ nhưng gọi action ngoài scope | Service B từ chối |
| Token audience chỉ dành cho A được chuyển tiếp tới B | B từ chối token không đúng audience |
| Message vào queue với `isAdmin=true` nhưng thiếu grant | Worker không thực thi privileged action |
| User bị thu hồi quyền trước worker chạy | Xử lý theo policy recheck/approved grant, không vượt phạm vi |
| Grant đúng action nhưng sai resource ID/tenant | Bị từ chối |
| Một job bị replay | Không tạo side effect trùng |
| Policy service timeout | Không thực hiện action đòi quyền |
| DB scope query bị bỏ tenant | Data-layer permission/test phát hiện và ngăn |
| Worker user đọc secret của admin worker | Secret/IAM từ chối |
| User tải file export của principal khác | Không trả dữ liệu/capability hợp lệ |
| Service thấp quyền sửa IAM/Deployment của privileged service | Control plane từ chối |
| Audit truy vết job | Có requester, caller, executor và decision |
| Privileged export hợp lệ, đủ approval | Thực thi chính xác scope, audit và bảo vệ file |
| Luồng user hợp lệ sau khi tách plane | Vẫn hoạt động không hồi quy |

### Kiểm tra side effect thay vì chỉ status code

Một endpoint trả `403` sau khi đã enqueue job toàn hệ thống vẫn là thất bại. Test cần xác minh:

- Database không bị thay đổi trái phép.
- Queue không xuất hiện job được phép thực thi ngoài scope.
- Object storage không có file hoặc link chứa dữ liệu sai tenant.
- Không có lệnh hoàn tiền hoặc cấp role gửi đi khi không đủ quyền.
- Audit cho thấy request bị từ chối ở đúng điểm, không chỉ ở UI.

### Given–When–Then

```gherkin
Scenario: User không mượn được quyền của service trung gian
  Given user A thuộc tenant A và chỉ có quyền report.export.tenant
  And reporting service có khả năng kỹ thuật đọc nhiều tenant
  When A gửi yêu cầu xuất báo cáo của tenant B qua portal API
  Then reporting service không tạo export dữ liệu tenant B
  And không có file hay job trái quyền được tạo

Scenario: Service token hợp lệ không thay thế user authorization
  Given portal-api được xác thực khi gọi reporting-service
  And request chứa user U không có quyền trên resource R
  When portal-api yêu cầu reporting-service xử lý R
  Then reporting-service từ chối action ngoài quyền của U

Scenario: Token không đúng audience không được chuyển tiếp
  Given token T được phát hành để gọi service A
  When service B nhận T như bằng chứng ủy quyền
  Then B từ chối nếu audience không hợp lệ theo contract
  And B không thực hiện tác vụ đặc quyền

Scenario: Job replay không vượt grant đã hết hạn
  Given job J sử dụng grant G có scope tenant A
  And G đã hết hạn trước lúc J được replay
  When worker nhận lại J
  Then worker không thực thi export
  And không tự chuyển sang service credential admin

Scenario: Quyền điều khiển workload không vượt boundary
  Given CI principal chỉ được deploy user-plane
  When CI cố sửa service account của privileged worker
  Then control plane từ chối
  And privileged worker không bị thay danh tính

Scenario: Policy lỗi không biến thành quyền admin
  Given authorization service không xác minh được delegated permission
  When service trung gian yêu cầu một hành động nhạy cảm
  Then service đích không thực hiện hành động
  And sự kiện lỗi được ghi nhận phù hợp
```

## 26. Đánh giá thiết kế với ADR

Một **Architecture Decision Record (ADR)** giúp làm rõ vì sao hệ thống chọn mô hình delegation hoặc tách service đặc quyền.

```text
Decision: Chặn nâng quyền qua Portal -> Reporting Service

Context:
  Portal phục vụ nhiều tenant.
  Reporting có quyền dữ liệu rộng để thực hiện cả tenant export
  và privileged compliance export.

Security invariant:
  Request từ user-plane không bao giờ mở rộng quyền user
  thành export toàn hệ thống hoặc dữ liệu tenant khác.

Threats:
  Confused deputy qua flags/IDs, proxy API,
  token audience sai, queue replay, shared worker admin,
  control-plane access và public output.

Decision:
  - Portal xác thực user và chỉ expose tenant-scoped operations.
  - Authorization grant hoặc OBO token phải có audience/scope/TTL.
  - Reporting service xác thực immediate caller và delegated authority.
  - Tenant export và privileged export có identity/queue/quy trình riêng.
  - Data query, DB role và storage hạn chế theo nhiệm vụ.
  - Worker xác minh job và policy tại execution theo model được chọn.
  - Admin/support flow có approval, audit và thời hạn khi cần.
  - Bất kỳ lỗi policy nào không trở thành ALLOW.

Alternatives:
  A. Tin service identity của portal.
  B. Một worker admin có nhánh isAdmin trong payload.
  C. Hợp đồng có scope + enforcement ở đích + isolation privileged.

Chosen:
  C, vì A/B cho phép caller quyền thấp mượn executor quyền cao.

Tradeoffs:
  Thêm issuance/revocation và nhiều policy/identity cần vận hành.
  Đổi lại giảm blast radius, bypass và nhầm danh tính.

Acceptance:
  Sai tenant/action/grant bị từ chối, không side effect;
  token sai audience và job replay không chạy;
  đường privileged hợp lệ cần approval;
  user export hợp lệ vẫn hoạt động.
```

ADR cần ghi rõ mô hình ủy quyền được dùng — **recheck tại thời điểm thực thi** hay **grant bền vững có phạm vi** — cùng điều kiện thu hồi, hết hạn và cách xử lý khi resource đổi trạng thái. Không để tính đúng của thiết kế phụ thuộc vào một quy ước truyền miệng.

## 27. Những ngộ nhận thường gặp

**“Service gọi đã có mTLS nên service đích được tin mọi yêu cầu.”** mTLS chứng minh identity peer, không tự cấp quyền action/resource hay quyền của end-user.

**“Service B là admin service, đương nhiên có quyền admin cho mọi request.”** Quyền kỹ thuật của B không phải giấy phép chuyển toàn bộ khả năng đó cho caller.

**“Chỉ cần ẩn endpoint admin là không thể bị nâng quyền.”** Bên ít quyền có thể kích hoạt qua proxy, queue, SSRF hoặc service trung gian hợp lệ. Tên URL không thay authorization.

**“User đã được kiểm tra ở API A thì C không cần kiểm tra.”** Khi có đường B, worker hoặc batch khác, C có thể nhận yêu cầu không giữ đúng scope. C cần enforcement hoặc bằng chứng delegation đáng tin theo contract.

**“Cứ truyền userId trong header để downstream biết ai gọi.”** Header từ caller không được chứng thực có thể bị giả; phải có chuỗi tin cậy và bảo vệ ngữ cảnh identity.

**“Token chữ ký hợp lệ thì dùng được ở mọi service.”** Audience, issuer, expiry và scope vẫn cần kiểm tra; không thể tái sử dụng token ngoài đích phát hành.

**“Delegation chỉ là copy role của user sang service token.”** Cần thu hẹp action, audience, resource và thời hạn, tránh biến một role tổng quát thành quyền mạnh hơn.

**“Worker đã được phép đọc mọi tenant nên không cần object authz.”** Quyền hạ tầng rộng không thay quyết định nghiệp vụ dựa trên requester và job scope.

**“Hết quyền rồi thì retry bằng admin để không mất job.”** Đó là đường fail-open hoặc nâng quyền ngoài quy trình; cần chờ/reject/phê duyệt lại theo hợp đồng.

**“Tách hai service là đã tách quyền.”** Nếu chung DB superuser, credential/secret, queue và quyền control plane, user plane vẫn có thể đi sang privileged plane.

**“Audit chỉ cần ghi tên worker đã chạy.”** Phải truy được principal gốc, immediate caller, executor, hành động, grant và kết quả để phát hiện ai đã mượn quyền.

**“Có rate limit là đủ.”** Rate limiting hạn chế tần suất nhưng không hợp thức hóa một thao tác trái quyền duy nhất.

## 28. Bài tập tình huống

### Tình huống A — Cờ admin trong message

`portal-api` nhận body `{tenantId, isAdmin}`, gửi queue; worker dùng DB superuser để export.

*Yêu cầu:* chỉ ra trusted/untrusted fields, nơi xảy ra confused deputy, đề xuất job record, delegated scope và cách phân tách identity/queue.

*Gợi ý:* worker không được diễn giải `isAdmin` tự khai thành quyền toàn tổ chức.

### Tình huống B — Service token đúng nhưng user thiếu quyền

`inventory-api` đã xác thực qua mTLS với `pricing-admin`. Một user bình thường gọi `inventory-api` để sửa giá sản phẩm thuộc tenant khác. `pricing-admin` chỉ kiểm tra identity của `inventory-api`.

*Yêu cầu:* thiết kế kiểm tra immediate caller và end-user/delegation; nêu resource scope và thuộc tính đáng tin.

### Tình huống C — Token exchange tăng scope

User được cấp token `orders.read`. Service A đổi token đó thành token `orders.write.all` để gọi B vì B chỉ hỗ trợ một scope rộng.

*Yêu cầu:* xác định privilege amplification; đề xuất redesign API B/token delegation và cách giữ nguyên quyền gốc.

### Tình huống D — Worker chạy sau revoke

User tạo job export lúc 10:00, bị thu hồi quyền lúc 10:05, worker chạy lúc 10:20.

*Yêu cầu:* so sánh recheck at execution và durable grant có expiry; nêu hành vi khi policy timeout và khi job đã tạo file.

### Tình huống E — CI sửa danh tính service

Pipeline `frontend-deploy` không có quyền gọi DB thanh toán, nhưng có thể thay service account của privileged worker.

*Yêu cầu:* giải thích đường nâng quyền qua control plane và đề xuất RBAC/IAM, quy trình deploy, audit.

### Tình huống F — Proxy tới Admin API

Một endpoint được tạo để gọi `/admin/reports/summary` nhưng nhận `path` do client chọn; proxy dùng admin token.

*Yêu cầu:* xác định nguy cơ generic privileged proxy, thiết kế endpoint có operation cố định, hạn chế token và egress.

### Tình huống G — Support impersonation

Support agent có quyền xem một ticket theo yêu cầu, nhưng tool cho phép nhập bất kỳ user ID và cấp session như user đó trong một ngày.

*Yêu cầu:* thiết kế lại identity chain, ticket binding, scope, TTL, audit và những thao tác không được impersonate.

### Tình huống H — Signed export URL

Worker tạo file đúng tenant, nhưng link tải được phát cho bất kỳ user nào biết `jobId`.

*Yêu cầu:* phân tích ranh giới quyền ở **đầu ra**; chọn authenticated download hoặc capability URL có scope/TTL, xét khả năng thu hồi và log.

### Tình huống I — Retry thanh toán

Worker thanh toán có token đối tác quyền rộng; khi timeout, nó gửi lại request với idempotency key mới và có thể trừ tiền hai lần.

*Yêu cầu:* phân biệt **quyền tạo yêu cầu** với **quyền lặp hành động**; thiết kế trạng thái attempt và đối soát.

## 29. Checklist review nâng quyền qua service trung gian

1. Đã xác định **user gốc, immediate caller, service thực thi và owner tài nguyên** cho từng action nhạy cảm chưa?
2. Có service/worker nào có quyền kỹ thuật rộng hơn quyền user đang yêu cầu không?
3. Service đích có phân biệt workload authentication với end-user/delegated authorization không?
4. Mỗi hop có mô tả rõ **principal, action, resource, context, audience và scope** không?
5. Có thể giả role, tenant, owner hoặc approval bằng header/body/message tự khai không?
6. Token hoặc grant được xác minh issuer, audience, expiry, action, resource và trạng thái thu hồi phù hợp không?
7. Có đường token exchange nào mở quyền vượt phạm vi user/caller mà không có quyết định ủy quyền đặc biệt không?
8. Có endpoint generic `execute`/`proxy`/`runAsAdmin` cho caller ít quyền không?
9. Service đích hoặc worker có enforcement không thể bị bỏ qua qua HTTP, gRPC, queue, CLI, DLQ hay admin tool không?
10. Query và storage có ràng buộc đúng tenant/object/field, kể cả khi DB credential rộng không?
11. Queue có kiểm soát producer/consumer, job scope, replay và quyền tại thời điểm thực thi không?
12. Khi grant hết hạn, user bị revoke hoặc resource đổi tenant, hệ thống xử lý theo mô hình quyền nào?
13. Cache quyết định quyền có gắn caller, user, action, object, tenant, policy version và thời hạn hiệu lực không?
14. Credential có được tách theo workload, môi trường và loại chức năng privileged không?
15. Một service thấp quyền bị chiếm có thể lấy secret hoặc thay identity/Deployment/IAM của service đặc quyền không?
16. Các đường proxy, URL, callback và egress có ngăn service bị lợi dụng gọi đích ngoài hợp đồng không?
17. Khi không xác minh được quyền, hệ thống có **không fallback sang admin identity** không?
18. Quota, idempotency, version và state machine có ngăn một request nhỏ khuếch đại thành nhiều side effect không?
19. File export, link tải, cache, bucket và bản sao có quyền riêng tương ứng với requester không?
20. Audit có ghi **requester, caller, executor, delegated grant, decision, action, resource và outcome** mà không lộ secret không?
21. Có test user A yêu cầu object B, token sai audience, message giả, job replay, policy timeout và control-plane escalation không?
22. Test từ chối có kiểm tra **không có job/file/giao dịch/grant trái quyền được tạo** không?
23. Có kiểm thử đường hợp lệ và khả năng khôi phục để kiểm soát an toàn không phá nghiệp vụ không?
24. ADR đã ghi rõ **mô hình delegation, trust assumptions, threat paths, đánh đổi, kiểm soát và rủi ro còn lại** chưa?

## Ghi nhớ

- **Hierarchical trust** không có nghĩa service ở “tầng trong” được tin mọi yêu cầu. Trust phải gắn **danh tính, mục đích, action, resource, thời điểm và nguồn thuộc tính**.
- **Confused deputy** xảy ra khi service có đặc quyền dùng khả năng của mình để phục vụ hành động ngoài thẩm quyền của người yêu cầu.
- **Xác thực service ≠ phân quyền user:** đích cần kiểm tra quyền của immediate caller và quyền/ngữ cảnh được ủy quyền khi nghiệp vụ yêu cầu.
- **Delegation nên thu hẹp quyền:** audience, action, resource, tenant, thời hạn và khả năng thu hồi; không chuyển token tùy tiện hoặc tự nâng role.
- **Không bypass qua async/control plane:** queue, worker, DLQ, CI/CD, IAM, DB và storage là các đường mới cần bảo vệ.
- **Mặc định an toàn:** thiếu hoặc không xác minh được quyền thì không thực hiện side effect; không dùng admin credential làm fallback.
- **Kiểm chứng bằng negative tests và audit**, đo được blast radius khi một user/workload ít quyền bị chiếm.

Khi xem một sơ đồ nhiều service, hãy hỏi: **“Nếu một user có quyền thấp kiểm soát toàn bộ đầu vào mà họ có thể gửi tới service A, họ có khiến service B hoặc worker quyền cao thực hiện hành động trên tài sản ngoài phạm vi của user không? Nếu không, ranh giới nào chứng minh điều đó?”** Câu trả lời cần là **hợp đồng quyền, điểm thực thi và kiểm thử cụ thể**, không phải câu “B chỉ nhận request từ service nội bộ”.
