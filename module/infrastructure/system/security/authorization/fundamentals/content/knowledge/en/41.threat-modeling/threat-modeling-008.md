# Confused deputy: khi dịch vụ bị lợi dụng quyền để hành động thay người gọi

## 1. Confused deputy là gì?

**Confused deputy** là tình huống một thành phần có **quyền hạn riêng** (*deputy*, bên thực hiện thay) bị một bên có ít quyền hơn thuyết phục thực hiện hành động bằng quyền hạn của deputy, dù bên yêu cầu **không được phép** thực hiện hành động đó. Deputy có thể là API, microservice, background worker, bộ xuất báo cáo, dịch vụ lưu trữ, hoặc ứng dụng tích hợp bên thứ ba.

Ví dụ, hệ thống SaaS dùng chung `report-service` cho nhiều tenant:

1. User `user-A` chỉ có quyền xem dữ liệu trong `tenant-A`.
2. `report-service` chạy bằng service account có quyền kỹ thuật đọc dữ liệu của **nhiều tenant** để tạo báo cáo theo yêu cầu hợp lệ.
3. User gửi `POST /exports` với `tenantId=tenant-B` và `reportId=report-B-17`.
4. Nếu service chỉ kiểm tra user đã đăng nhập, rồi dùng credential mạnh của mình để xuất dữ liệu `tenant-B`, user đã **mượn quyền của service** vượt khỏi quyền thực tế của user.

Lỗi cốt lõi nằm ở **việc không gắn hành động của deputy với thẩm quyền của người yêu cầu trên tài nguyên cụ thể**. Service có khả năng kỹ thuật đọc nhiều tenant không đồng nghĩa mỗi caller được phép yêu cầu service đọc mọi tenant.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, đây là bài toán phân quyền theo **subject – action – resource – context** và đặc biệt quan trọng tại **trust boundary**. RBAC, ABAC, kiểm tra quyền cấp đối tượng, ranh giới tenant và enforcement phía server đều có thể bị vô hiệu nếu deputy dùng quyền riêng mà bỏ qua quyền của caller.

### Phân biệt với lỗi đăng nhập thông thường

Người dùng trong ví dụ **có thể đăng nhập hoàn toàn hợp lệ**. Token có chữ ký đúng và session còn hạn chỉ xác nhận danh tính; chúng chưa chứng minh user được xuất báo cáo của tenant B. Đôi khi chính deputy cũng được xác thực hợp lệ khi kết nối đến cơ sở dữ liệu. Tất cả credential đều hợp lệ mà kết quả vẫn là truy cập trái quyền.

## 2. Các vai trò và quyền phải được phân biệt

| Thành phần | Vai trò | Quyền cần kiểm tra |
|---|---|---|
| **Requester / caller** | User hoặc service đưa ra yêu cầu | Caller được yêu cầu **action** đó trên **resource** đó, trong tenant/context đó không? |
| **Deputy** | Service/worker thực thi hành động | Deputy có danh tính workload và quyền kỹ thuật cần thiết, nhưng có được phép dùng quyền đó **cho yêu cầu này** không? |
| **Resource owner / authority** | Bên quản lý dữ liệu và chính sách | Chính sách, ACL, owner, tenant và tình trạng dữ liệu có cho phép yêu cầu không? |
| **Policy Enforcement Point (PEP)** | Nơi chặn thao tác | Có thực thi `DENY`/`ERROR` trước khi truy xuất/xuất/chỉnh sửa dữ liệu không? |
| **Policy Decision Point (PDP)** | Nơi đánh giá chính sách | Quyết định có xét đúng subject, action, resource, context và phạm vi ủy quyền không? |

Khi có **delegation / acting on behalf of**, cần phân biệt **actor** (thành phần trực tiếp thực hiện) và **subject đại diện** (người hoặc workload mà actor đang thay mặt). Ví dụ: actor `export-worker` đang xử lý công việc của requester `user-A`. Audit cần biết **cả hai**, thay vì chỉ thấy `export-worker` đã đọc dữ liệu.

**Nguyên tắc bảo vệ:** quyền hiệu dụng của một yêu cầu được ủy quyền phải nằm trong **giao phần những gì caller được phép yêu cầu và những gì deputy được phép thực thi**; có thể còn bị giới hạn thêm bởi capability/ủy quyền được cấp, trạng thái tài nguyên, tenant và chính sách hiện hành. Quyền kỹ thuật rộng của deputy không được tự động “truyền ngược” thành quyền của caller.

Viết ở mức khái niệm:

```text
MayExecute(request) =
    authenticated(caller)
    AND authenticated(deputy)
    AND authorized(caller, action, resource, context)
    AND authorized_workload(deputy, operation, resource_scope)
    AND valid_delegation_or_job_binding(caller, deputy, action, resource)
    AND current_resource_and_tenant_constraints_hold
```

Đây là **một invariant thiết kế**, không phải công thức cố định cho mọi mô hình token. Nếu action được service thực hiện theo thẩm quyền riêng, không thay mặt user, hãy mô hình hóa đó là **service-initiated operation** riêng với chính sách rõ ràng; đừng gán nhãn “thay mặt user” để bỏ qua bước xét quyền.

## 3. Threat modeling theo ranh giới tin cậy

Sơ đồ sau mô tả con đường dễ xảy ra confused deputy trong quy trình xuất báo cáo:

```mermaid
flowchart LR
    U[User tenant A] -->|POST export, reportId của tenant B| API[Export API]
    API -->|Job chứa tenant/reportId| Q[(Queue)]
    Q --> W[Export worker có service identity]
    W -->|Service credential có quyền đọc nhiều tenant| DB[(Multi-tenant database)]
    DB -->|Dữ liệu tenant B| W
    W --> O[(Object storage)]
    O -->|Link / file| U
    API -.-> P[PEP/PDP: kiểm tra quyền caller]
    W -.-> PW[PEP tại worker: kiểm tra job và quyền hiện hành]
```

Những ranh giới cần đánh dấu trong **data flow diagram (DFD)**:

- **Client → API:** resource ID, tenant ID, action và các trường trong body là đầu vào có thể bị sửa. Principal chỉ được tạo từ authentication đáng tin cậy.
- **API → queue:** việc API có quyền ghi queue không biến toàn bộ nội dung job thành quyền của người dùng; cần lưu nguồn gốc, chủ thể yêu cầu, phạm vi và trạng thái phê duyệt.
- **Queue → worker:** producer có thể lỗi hoặc bị xâm nhập, event có thể bị replay, quyền user có thể đổi trong lúc job chờ. Worker phải có ranh giới xác minh của riêng mình.
- **Worker → DB/object storage:** service identity được phép thao tác về mặt hạ tầng nhưng phải giới hạn theo tenant, resource và hành động của job đã được cấp quyền.
- **Storage → người tải:** URL và quyền tải file là một lần truy cập khác; không vì worker đã tạo file mà mọi người cầm URL đều được tải vô hạn.

**Câu hỏi threat modeling:** nếu caller thay tất cả trường họ kiểm soát, deputy có còn thể thực hiện hành động vượt quyền không? Nếu một worker hoặc API đang có credential mạnh bị khai thác, quyền đó có bị dùng để truy cập các tenant hoặc hành động không liên quan không?

## 4. Những biến thể confused deputy dễ gặp

| Kịch bản | Quyền của deputy bị lợi dụng | Sai sót | Kiểm soát quan trọng |
|---|---|---|---|
| Export đa tenant | Worker đọc nhiều schema/tenant | Tin `tenantId` trong payload hoặc job | Authorize caller theo tenant, kiểm tra lại tại worker, predicate tenant lúc đọc. |
| API gọi service khác | Service A dùng token/credential gọi B | B chỉ tin caller nội bộ và bỏ quyền người yêu cầu | Kiểm tra audience, scope và delegation; PEP ở B. |
| Tạo signed download URL | Storage signer có quyền cấp URL cho nhiều object | User được ký URL cho object của người khác | Authorize object trước khi ký, ràng buộc key, thời hạn và phạm vi. |
| Bot quản trị | Automation có quyền sửa role/ACL | User thường yêu cầu bot cấp quyền admin | Authorize action quản trị theo requester, approval và tách nhiệm vụ. |
| Webhook/integration | Connector có credential của tổ chức | Client chọn tùy ý tổ chức hoặc tài nguyên đích | Bind connection với owner/tenant và scope, xác minh quyền gọi. |
| Remote URL fetcher | Service truy cập được mạng nội bộ/metadata | Caller khiến service tải URL không được phép (liên quan SSRF) | Hạn chế destination, chống redirect sang mạng nội bộ, network egress policy. |
| Đường dẫn file | Service có quyền đọc filesystem | Caller đặt path của file nằm ngoài vùng được cấp | Dùng ID/allowlist và path canonicalization đúng; tránh quyền đọc tùy ý. |
| Audit/search backend | Service query dữ liệu log nhiều tenant | User chọn bộ lọc tenant khác rồi nhận dữ liệu | Enforce phạm vi tenant ở server khi tìm kiếm và xuất log. |

Các lỗi BOLA/IDOR và confused deputy **có thể chồng lấp**: sửa `objectId` của người khác là đầu vào dẫn tới BOLA; khi worker có quyền rộng thay user đọc object đó, chính worker trở thành deputy bị lợi dụng. Với **SSRF**, dạng confused deputy xuất hiện nếu dịch vụ dùng quyền truy cập mạng cao hơn caller để gửi request tới đích mà caller không được phép tiếp cận. Tuy nhiên, không phải mọi BOLA hay SSRF đều có đủ cấu trúc của confused deputy.

## 5. Nguyên nhân gốc: nhầm quyền kỹ thuật với quyền được ủy thác

### 5.1. Kiểm tra vai trò của service thay vì quyền của requester

Ví dụ logic nguy hiểm:

```ts
// PSEUDOCODE KHÔNG AN TOÀN: chỉ kiểm tra danh tính của deputy.
async function exportReport(request: Request) {
  assertAuthenticated(request.user);
  const reportId = request.body.reportId;
  const tenantId = request.body.tenantId;

  // Credential của exportService có quyền đọc mọi tenant.
  const rows = await exportService.readAllRows(tenantId, reportId);
  return exportService.createDownload(rows);
}
```

**Vấn đề:** `assertAuthenticated` chỉ chứng minh một người dùng đã đăng nhập. Không có phép kiểm tra `report:export` trên báo cáo đích, owner/ACL hoặc tenant. Một user thường có thể điều khiển `tenantId` để biến credential của service thành kênh đọc dữ liệu. Đặt thêm kiểm tra `request.user.role === "viewer"` cũng chưa đủ nếu role là của tenant A còn resource nằm ở B.

### 5.2. Chấp nhận header hoặc token của caller làm thẩm quyền cho deputy

Header `X-Acting-User: admin`, trường `on_behalf_of`, `tenantId` trong job hoặc access token dành cho API A không tự trở thành bằng chứng ủy quyền tại API B. Hệ thống phải xác thực danh tính của **caller lẫn deputy**, nguồn phát hành và audience token, giới hạn delegation, thời hạn, scope, action và resource.

### 5.3. Không tái kiểm tra quyền khi hoạt động bất đồng bộ

User được phép tại lúc tạo job, nhưng role hoặc quyền chia sẻ có thể bị thu hồi trước khi job chạy. Nếu worker coi `authorized=true` trong message là phán quyết vĩnh viễn, nó có thể đọc dữ liệu sau khi quyền đã hết hiệu lực. Cần có **chính sách thời điểm ủy quyền** rõ ràng: xác nhận khi tạo, khi chạy, khi tạo file và khi tải (tùy rủi ro và mục đích). Với dữ liệu nhạy cảm, thường cần đánh giá lại quyền ở worker và/hoặc áp dụng ràng buộc nhất quán tại tầng dữ liệu.

### 5.4. Dùng quyền rộng và dữ liệu rộng sau khi đã kiểm tra một yêu cầu hẹp

API có thể kiểm tra `canRead(report-17)` đúng, nhưng worker chạy `SELECT * FROM reports WHERE tenant_id = ?` và xuất **toàn bộ** báo cáo của tenant. Kiểm tra trước đó không bao phủ tập dữ liệu thực sự được truy xuất. Deputy cần ràng buộc **đúng action, đối tượng và phạm vi** trên cả bước thực thi.

## 6. Thiết kế luồng an toàn cho API, queue và worker

Một thiết kế có thể dùng **job ID do server cấp**, một bản ghi job bền vững và outbox để gửi message. User chỉ có thể yêu cầu export theo quyền hiện hành; worker chỉ nhận `jobId`, tự đọc bản ghi job và xác minh lại toàn bộ điều kiện trước khi truy xuất dữ liệu.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Export API / PEP
    participant P as PDP / entitlement service
    participant D as DB + job store + outbox
    participant Q as Queue
    participant W as Worker / PEP
    participant S as Private storage

    U->>A: POST export(reportId)
    A->>P: canExport(user, reportId, tenant, context)?
    P-->>A: ALLOW hoặc DENY/ERROR
    A->>D: Nếu ALLOW, tạo job ràng buộc user/tenant/reportId
    D-->>Q: Publish jobId qua outbox
    Q->>W: jobId
    W->>D: Đọc job và metadata resource đáng tin
    W->>P: Re-evaluate requester + scope của worker
    P-->>W: ALLOW hoặc DENY/ERROR
    W->>D: Export có predicate tenant/resource/quyền
    W->>S: Lưu file private theo job scope
    U->>A: Yêu cầu tải job/file
    A->>P: Check quyền download hiện hành
    P-->>A: Quyết định
    A-->>U: File hoặc URL ngắn hạn theo phạm vi
```

Trình tự này đòi hỏi worker **không lấy tenant, user hoặc report trực tiếp từ payload không tin cậy** để xác định quyền. Nó lấy bản ghi job do server tạo, kiểm tra tính toàn vẹn, trạng thái và quyền hiện hành. Nếu mô hình nghiệp vụ cho phép chạy job dựa trên quyền đã được cấp tại thời điểm tạo, cần một **capability có phạm vi, thời hạn và cơ chế thu hồi rõ ràng**; không chỉ để trường `approved=true` dễ giả mạo trong queue.

### Các ràng buộc cần có

1. **Requester identity:** lấy subject ID và tenant membership từ authentication/authorization đáng tin cậy. Nếu API hỗ trợ acting-on-behalf-of, lưu cả requester và actor được ủy quyền.
2. **Action:** ràng buộc đúng `report:export`; không suy ra quyền `report:delete`, `user:admin` hoặc quyền trên mọi báo cáo.
3. **Resource:** ràng buộc đúng report ID và tập dữ liệu export; không dùng wildcard ngoài phạm vi đã được phê duyệt.
4. **Context:** lưu những dữ kiện cần thiết như tenant đã xác minh, policy version, mục đích, thời hạn job, mức MFA; đọc lại điều kiện có thể thay đổi nếu policy yêu cầu.
5. **Workload authority:** service account chỉ được thực hiện các thao tác kỹ thuật cần thiết; tách quyền truy cập DB, queue, object storage và signing.
6. **Enforcement:** PEP ở API, worker và đường download; DB/repository có predicate bảo vệ lúc dùng dữ liệu để xử lý TOCTOU.

## 7. Ví dụ TypeScript: kiểm tra quyền ở cả API và worker

Ví dụ dưới đây giả định quy tắc nghiệp vụ: user có quyền `report:export` trong tenant của mình, báo cáo ở trạng thái `READY`, và người yêu cầu **phải còn quyền khi worker xử lý**. Đây là mã kiến trúc minh họa, các adapter cần được triển khai với transaction, tính nhất quán và validation phù hợp.

```ts
type Principal = {
  userId: string;
  activeTenantId: string; // từ server, đã xác minh membership
};

type Report = {
  id: string;
  tenantId: string;
  status: "READY" | "DISABLED";
  authzVersion: number;
};

type ExportJob = {
  id: string;
  requesterUserId: string;
  authorizedTenantId: string;
  reportId: string;
  action: "report:export";
  state: "PENDING" | "RUNNING" | "DONE" | "REJECTED";
};

async function createExportJob(
  principal: Principal,
  requestedReportId: string
) {
  // report ID là input client, resource metadata lấy từ nguồn đáng tin.
  const report: Report | null =
    await reportRepository.readAuthzSnapshot(requestedReportId);
  if (!report) throw new NotFoundError();

  const decision = await policyEngine.canExportReport({
    requesterUserId: principal.userId,
    tenantId: principal.activeTenantId,
    action: "report:export",
    report
  });
  if (decision !== "ALLOW") throw new ForbiddenError();

  if (report.tenantId !== principal.activeTenantId ||
      report.status !== "READY") throw new ForbiddenError();

  // Job + outbox được ghi trong cùng transaction.
  return jobStore.transaction(async tx => {
    const job = await tx.createJob({
      requesterUserId: principal.userId,
      authorizedTenantId: principal.activeTenantId,
      reportId: report.id,
      action: "report:export",
      state: "PENDING"
    });
    await tx.appendOutbox({ type: "ExportRequested", jobId: job.id });
    return { jobId: job.id };
  });
}

async function runExportJob(jobIdFromQueue: string) {
  // Identity của worker do hạ tầng xác thực; không đọc từ queue payload.
  const worker = await workloadIdentity.requireTrustedWorker();
  const job: ExportJob | null = await jobStore.claimPending(jobIdFromQueue);
  if (!job) return; // không chạy job lạ, trùng hoặc đã xử lý

  try {
    const requester = await identityService.loadCurrentEntitlements({
      userId: job.requesterUserId,
      tenantId: job.authorizedTenantId
    });
    const report = await reportRepository.readAuthzSnapshot(job.reportId);
    if (!requester || !report) throw new ForbiddenError();

    const decision = await policyEngine.canExportReport({
      requesterUserId: requester.userId,
      tenantId: job.authorizedTenantId,
      action: job.action,
      report,
      entitlements: requester
    });

    // Cả quyền caller và quyền workload phải đúng trong tenant/resource này.
    const workerAllowed = await workloadPolicy.canExecute({
      workloadId: worker.id,
      action: "report:export",
      tenantId: job.authorizedTenantId,
      reportId: job.reportId
    });
    if (decision !== "ALLOW" || !workerAllowed ||
        report.tenantId !== job.authorizedTenantId ||
        report.status !== "READY") throw new ForbiddenError();

    // Repository bảo vệ đối tượng và phiên bản quyền tại lúc đọc.
    const rows = await reportRepository.exportAuthorizedRows({
      reportId: job.reportId,
      tenantId: job.authorizedTenantId,
      requesterUserId: requester.userId,
      checkedAuthzVersion: report.authzVersion
    });
    await privateExportStorage.putForJob(job.id, rows);
    await jobStore.markDone(job.id);
  } catch (error) {
    await jobStore.markRejectedAndAudit(job.id, error);
    throw error;
  }
}
```

Đây **không phải code chạy độc lập**: `jobStore`, `identityService`, `policyEngine`, `workloadPolicy`, repository và storage đều là adapter. Trong production cần kiểm tra schema job, expiry, trạng thái, retry/idempotency, giới hạn kích thước, phân quyền đối với thao tác `claimPending`, và xử lý lỗi phù hợp. `claimPending` phải bảo đảm một job không bị xử lý song song ngoài ý muốn; `markRejectedAndAudit` không nên ghi secret hoặc nội dung dữ liệu export.

**Điểm bảo mật:** `exportAuthorizedRows` phải thực sự enforce tenant, resource và những điều kiện quyền còn liên quan. Chỉ truyền `requesterUserId`/`checkedAuthzVersion` vào tên hàm mà backend không dùng chúng để ràng buộc truy vấn là **chưa đủ**. Nếu quyền phụ thuộc owner, ACL, role hoặc trạng thái trong DB, phải có query predicate, transaction hoặc một cơ chế nhất quán phù hợp. File lưu ra phải private, chỉ người được phép mới tải được sau một lần kiểm tra quyền riêng.

Đối với các luồng được phép giữ hiệu lực của quyền **tại thời điểm tạo job**, thay kiểm tra lại requester bằng một **ủy quyền giới hạn có hiệu lực rõ ràng** (capability) do authorization service phát, bảo vệ chống sửa, giới hạn `aud`, `action`, `resource`, `tenant`, `exp` và khả năng thu hồi. Đó là một lựa chọn thiết kế có chủ đích; nó **khác** với việc tin một boolean `authorized` trong job payload.

## 8. Token audience, scope và delegated capability

Một nguyên nhân phổ biến của confused deputy trong hệ thống OAuth/JWT là token được phát hành cho API A nhưng API B lại chấp nhận vì chỉ kiểm tra chữ ký hoặc issuer. **Audience (`aud`)** xác định resource server được phép nhận token; **scope** xác định phạm vi hành động theo hợp đồng token; **tenant và quyền đối tượng** vẫn cần đánh giá riêng.

Ví dụ:

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-A",
  "aud": "urn:api:documents",
  "scope": "document:read",
  "tenant_id": "tenant-A"
}
```

Nếu `billing-api` chấp nhận token này để thực thi `invoice:approve`, nó đã nhầm bên nhận và phạm vi. Với mô hình **token exchange/on-behalf-of**, service A có thể xin token mới dành cho service B trong giới hạn được authorization server cho phép. Service B vẫn cần xác minh issuer, audience, loại token, scope và quyền dựa trên resource/context, thay vì hiểu rằng “service A được xác thực” là đủ để thay mặt user làm mọi việc.

Một capability dành cho worker, nếu kiến trúc dùng loại này, có thể mang các ràng buộc sau (minh họa, không phải định dạng JWT tiêu chuẩn bắt buộc):

```json
{
  "issuer": "internal-authorization-service",
  "audience": "export-worker",
  "requester": "user-A",
  "actor": "export-api",
  "action": "report:export",
  "tenant_id": "tenant-A",
  "resource_id": "report-17",
  "job_id": "job-904",
  "expires_at": "2026-11-28T12:30:00Z",
  "delegation_id": "delegation-718"
}
```

Capability có tác dụng bảo mật **chỉ khi** worker xác minh nguồn cấp, chữ ký/MAC hoặc cơ chế lưu trữ tin cậy, audience, hết hạn, phạm vi resource, trạng thái thu hồi và ràng buộc với job; đồng thời hạn chế replay bằng ID/nonce hoặc trạng thái sử dụng khi cần. Không bao giờ cho client tự cấp hoặc chỉnh sửa capability. Cũng cần tránh tạo một token nhiều audience và scope quá rộng chỉ để giảm số lần xin token.

### Các câu hỏi quyết định mô hình delegation

- **Ai được đại diện?** User thật, service account hay một actor được ủy quyền cho user khác?
- **Deputy được làm gì?** `report:export` một report, hay mọi hành động trên mọi resource?
- **Lúc nào quyền hết hiệu lực?** Expiry, thu hồi role, user rời tenant, job hoàn tất hay phiên đăng nhập bị hủy?
- **Deputy chứng minh được phạm vi?** Service nhận token đúng audience hoặc tra cứu job/capability từ nguồn tin cậy không?
- **Ai chịu trách nhiệm khi thất bại?** PEP ở API, worker, downstream service và nơi tải file đều phải chặn theo phạm vi mình quản lý.

## 9. Defense in depth: chặn deputy bị lợi dụng ở nhiều lớp

| Lớp | Biện pháp | Rủi ro còn lại nếu chỉ dùng lớp này |
|---|---|---|
| **API authorization** | Kiểm tra caller, action, report ID, owner/ACL, tenant/context trước khi tạo job. | Role/ACL có thể đổi sau khi job được tạo. |
| **Job/capability binding** | Job ID server cấp; nội dung lưu bền vững, actor, action, tenant, resource, expiry, chính sách retry. | Worker có thể bỏ qua kiểm tra lúc thực thi. |
| **Worker authorization** | Xác thực worker; đánh giá lại requester/delegation theo yêu cầu; fail closed khi lỗi PDP. | DB query vẫn có thể lấy dữ liệu quá phạm vi. |
| **Database enforcement** | Predicate theo tenant, resource, owner/ACL, authz version hoặc row-level security đáng tin. | Dữ liệu xuất ra storage có thể bị chia sẻ sai. |
| **Storage/download** | Bucket private, key theo job, quyền download riêng và URL ngắn hạn. | Credential ký URL quá rộng hoặc URL bị rò rỉ vẫn có rủi ro. |
| **Audit/monitoring** | Liên kết actor, requester, resource, decision, policy version, job ID và kết quả. | Audit không thể thay thế việc ngăn truy cập tại PEP. |

Với **RBAC**, vai trò của caller phải áp dụng đúng tenant; vai trò “admin” của worker là quyền hạ tầng, không phải vai trò của user. Với **ABAC**, các điều kiện như MFA, trạng thái employment, trạng thái resource hay vị trí có thể đổi; cần xác định độ mới dữ liệu. Với **object-level authorization**, report ID và owner/ACL phải đến từ nguồn trusted. Với **tenant isolation**, mọi lớp thực thi và kho dữ liệu cần dùng tenant đã xác minh.

### Fail closed nhưng vẫn phân biệt lỗi

Nếu PDP, entitlement resolver hoặc job store không sẵn sàng, deputy không được coi lỗi đó là sự cho phép. Hãy chặn thao tác và ghi `ERROR`/`INDETERMINATE` phù hợp. `DENY` khi user thật sự thiếu quyền khác với `ERROR` do không xác minh được quyền, nên cần mã lỗi và metric riêng để điều tra outage mà không suy đoán người dùng đang tấn công.

## 10. Kiểm thử threat model và các trường hợp tấn công

Một kiểm thử hiệu quả phải kiểm tra **quyết định** và **tác động thực tế**. Việc API trả `403` không đủ nếu worker đã xuất CSV trước đó, hoặc URL tải cũ vẫn truy cập được dữ liệu của tenant khác.

| Kịch bản | Kết quả phải xác minh |
|---|---|
| User A đúng quyền xuất report của tenant A | Tạo job hợp lệ, worker chỉ đọc report/tập dữ liệu đã cấp; download được kiểm soát. |
| User A đổi `reportId` sang report của user khác cùng tenant | Nếu policy không cho phép, API/worker chặn và không phát file. |
| User A đổi `tenantId` thành tenant B | Server không tin tenant do client đưa, không trả dữ liệu của B. |
| User A có role ở tenant A nhưng không ở B | Role không bị áp dụng xuyên tenant, kể cả worker dùng service account mạnh. |
| User được phép lúc tạo job nhưng bị thu hồi role trước lúc chạy | Worker áp dụng chính sách thu hồi đã định: kiểm tra lại hoặc kiểm chứng capability vẫn hợp lệ. |
| Worker nhận message `jobId` không tồn tại hoặc job bị sửa | Không thực thi; có audit/metric phù hợp. |
| Message cũ bị replay sau khi job hoàn tất | Không chạy lại hoặc tạo bản export trái phạm vi; xử lý idempotency. |
| Dịch vụ A chuyển token có `aud=A` sang dịch vụ B | B từ chối token sai audience, không cấp quyền theo danh tính service A đơn thuần. |
| Caller tự đặt `on_behalf_of=admin` hoặc `X-User-Id` | Server không nhận giá trị chưa được xác thực làm principal/ủy quyền. |
| Worker dùng query `WHERE id=?` bỏ tenant/owner | Negative integration test phát hiện dữ liệu quá phạm vi, bắt buộc sửa predicate. |
| API chỉ cho phép export một report nhưng worker xuất cả tenant | Kiểm thử nội dung file, số bản ghi, ID/tenant của từng hàng; phát hiện mở rộng phạm vi. |
| PDP timeout hoặc thiếu metadata resource | Không xuất dữ liệu; lỗi được log theo `ERROR`, không bị chuyển thành `ALLOW`. |
| User B lấy URL export của user A | Download bị chặn theo quyền hoặc capability chỉ dành cho đúng người/phạm vi và còn hạn. |
| Client yêu cầu service fetch URL trỏ vào mạng nội bộ | Destination policy và egress control chặn đích không được phép; test cả redirect/DNS theo mô hình. |

Trong kiểm thử **BOLA/IDOR**, dùng hai tài khoản cùng tenant nhưng quyền object khác nhau, rồi dùng thêm tenant khác để kiểm tra cô lập; thử cả đường detail, search, export và download. Với **BFLA**, gọi trực tiếp endpoint tạo job quản trị hoặc phân quyền dù UI không hiển thị. Với **TOCTOU**, cố ý đổi owner/ACL/tenant hoặc role giữa tạo job, worker chạy và tải file để kiểm tra điểm hiệu lực thu hồi quyền.

### Unit test policy và integration test cần đi cùng nhau

**Unit test** kiểm tra công thức `canExport(requester, action, resource, context)` trả `DENY` đúng khi tenant lệch, quyền thiếu hoặc report bị khóa. **Integration test** phải chứng minh API **gọi PEP**, worker **không bỏ qua policy**, repository **không truy vấn quá phạm vi**, storage **không tạo URL truy cập trái quyền**. Một PDP đúng không giúp hệ thống an toàn nếu deputy không dùng kết quả của nó.

## 11. Audit: ai yêu cầu, ai thực hiện và ai nhận dữ liệu?

Để điều tra confused deputy, log chỉ ghi `service=export-worker` là thiếu ngữ cảnh. Nên ghi **requester**, **actor/deputy**, **action**, **resource**, **tenant**, **policy version**, quyết định ở mỗi PEP, thời điểm, `job_id`/`request_id`/`trace_id` và trạng thái cuối cùng.

Ví dụ một audit event khi worker từ chối yêu cầu đã bị thu hồi quyền:

```json
{
  "event_type": "AUTHORIZATION_DECISION",
  "event_id": "1e9ff397-b0e5-4ae6-8d25-e60e4f6af17a",
  "occurred_at": "2026-11-28T12:25:00Z",
  "job_id": "job-904",
  "requester_subject_id": "user-A",
  "actor_service_id": "export-worker",
  "action": "report:export",
  "resource": { "type": "report", "id": "report-17", "tenant_id": "tenant-A" },
  "decision": "DENY",
  "reason_code": "REQUESTER_PERMISSION_REVOKED",
  "policy": { "id": "reports.export", "version": "v6" },
  "enforcement_point": "ExportWorker.runJob",
  "enforcement_result": "BLOCKED"
}
```

Không ghi JWT, API key, refresh token, toàn bộ message hay nội dung báo cáo trong audit log. Nếu user truy cập qua ủy quyền hợp lệ, nên ghi cả danh tính actor và subject được đại diện, cùng định danh/phiên bản ủy quyền khi cần. Cũng cần kiểm toán hành động **tạo capability**, **ký URL**, **đổi quyền role/ACL**, và **tải file** để xác định dữ liệu đã thực sự được đưa ra ngoài hay chưa.

Phát hiện các dấu hiệu đáng điều tra như một user yêu cầu nhiều report của tenant khác, một deputy có lượng export vượt mức bình thường, nhiều lần `INVALID_AUDIENCE`, nhiều job bị chặn sau thu hồi hoặc sự chênh lệch giữa số job được phê duyệt và số file được tạo. Những dấu hiệu này chỉ là tín hiệu; phải đối chiếu access log, decision log và business audit log trước khi kết luận sự cố.

## 12. Bài thực hành: service account đủ quyền có làm cho yêu cầu hợp lệ?

Hệ thống bán hàng có `invoice-worker` chạy với service account có quyền kỹ thuật `invoice:approve` trên tất cả tenant. User `user-7` là `accountant` ở `tenant-A`, **không** có quyền duyệt hóa đơn, nhưng API cho phép tạo message:

```json
{
  "action": "invoice:approve",
  "tenantId": "tenant-B",
  "invoiceId": "invoice-B-88",
  "onBehalfOf": "admin-B"
}
```

Worker đọc message, xác thực được service account của chính mình rồi cập nhật invoice sang `APPROVED`.

**Câu hỏi:** đây có phải confused deputy không? Những ranh giới nào đã thiếu kiểm soát? Cần bổ sung những kiểm thử nào?

**Gợi ý lời giải:** Đây là **confused deputy**: user không có quyền `invoice:approve`, nhưng worker dùng credential mạnh để duyệt hóa đơn thay user. Client còn kiểm soát `tenantId` và `onBehalfOf` nên có nguy cơ giả danh và truy cập chéo tenant. Cần kiểm tra quyền user ở API trên invoice thực và tenant đã xác minh; lưu job server-side ràng buộc requester/action/resource; worker xác thực nguồn message, kiểm tra delegation và quyền requester hiện hành theo hợp đồng; cập nhật DB với điều kiện tenant/invoice/status và transaction phù hợp; audit cả requester, deputy, policy và kết quả. Kiểm thử user thiếu quyền ở tenant A, đổi tenant B, tự nhận admin, replay message, quyền bị thu hồi và lỗi PDP; phải xác nhận **invoice không đổi trạng thái** trong mọi ca bị từ chối.

## 13. Checklist phòng tránh confused deputy

1. **Vẽ đường ủy quyền:** nhận diện requester, deputy, owner/resource, actor và mọi trust boundary từ client tới kho dữ liệu.
2. **Tách quyền:** credential của deputy chỉ phục vụ thao tác kỹ thuật; quyền requester được kiểm tra theo subject, action, resource, tenant/context.
3. **Chống giả mạo:** không tin `userId`, role, tenant, `onBehalfOf` hoặc flag `approved` từ client/queue; dùng identity và dữ liệu được xác minh.
4. **Ràng buộc delegation:** token/capability đúng issuer/audience, scope, resource, tenant, thời hạn, người yêu cầu và cơ chế thu hồi; service-to-service có identity riêng.
5. **Có PEP ở mọi đường thực thi:** API, worker, downstream API, repository, search/export và download; mọi lỗi policy quan trọng phải fail closed.
6. **Giảm quyền và blast radius:** workload identity tối thiểu, giới hạn network/DB/storage, không dùng một service credential toàn quyền khi có thể chia phạm vi.
7. **Bảo đảm tính nhất quán:** quy định thời điểm quyền có hiệu lực, reauthorization khi cần, xử lý TOCTOU và cache stale; kiểm tra phạm vi dữ liệu xuất ra.
8. **Đối chiếu bằng chứng:** audit requester + deputy + resource + policy version, cảnh báo bất thường, thử BOLA/BFLA, token replay, thu hồi quyền và job bất đồng bộ.

**Confused deputy** cho thấy một dịch vụ được xác thực và có quyền kỹ thuật mạnh vẫn có thể trở thành đường vượt quyền nếu nó quên kiểm tra **người yêu cầu đang được phép làm gì**. Mỗi lần thực hiện thay người gọi phải gắn với một ủy quyền có phạm vi rõ, xác minh qua trust boundary và thực thi ở phía server đến tận thao tác trên dữ liệu.
