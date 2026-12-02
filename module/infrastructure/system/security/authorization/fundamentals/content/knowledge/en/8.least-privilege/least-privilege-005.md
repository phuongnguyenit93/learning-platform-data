# Least privilege cho service

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **nguyên tắc đặc quyền tối thiểu (least privilege)** đối với service, service account và workload identity; phân biệt **xác thực một service** với **cấp quyền cho từng hành động**.
2. Thiết kế quyền theo **action, tài nguyên, tenant, môi trường và thời hạn**, thay vì dùng một danh tính có quyền quản trị toàn hệ thống.
3. Hiểu sự khác biệt giữa thao tác **do service tự thực hiện** và thao tác service thực hiện **thay mặt người dùng**; tránh lỗi **confused deputy**.
4. Thiết lập các lớp kiểm soát ở IAM, API/PEP, PDP, cơ sở dữ liệu, hàng đợi, kho đối tượng và secret; bảo vệ cả khi một lớp bị vượt qua.
5. Viết chính sách và ví dụ code phía server, kiểm thử đường gọi trực tiếp, truy cập xuyên tenant, leo thang quyền, thu hồi, lỗi và kiểm toán.

## 1. Service cũng là một chủ thể cần được phân quyền

Trong hệ thống hiện đại, **subject** (chủ thể) không chỉ là người dùng. Một API backend, tác vụ nền, worker xử lý hàng đợi, dịch vụ đồng bộ dữ liệu hoặc job định kỳ có thể tự gửi yêu cầu đến hệ thống khác. Những thành phần đó cần một **principal** (danh tính bảo mật) được xác thực và phân quyền.

Ví dụ, hệ thống quản lý tài liệu có service `preview-worker` nhận nhiệm vụ tạo ảnh xem trước của tài liệu. Service cần **đọc tài liệu được giao** và **ghi kết quả preview** vào vị trí được chỉ định. Nó không cần quyền xóa tài liệu, sửa ACL, đọc tất cả tenant hoặc quản lý tài khoản người dùng.

**Least privilege cho service** nghĩa là chỉ cấp **những quyền cần thiết để hoàn thành nhiệm vụ đã xác định**, trên **đúng tài nguyên và phạm vi**, trong **khoảng thời gian cần thiết**; thu hồi hoặc thu hẹp khi không còn nhu cầu.

| Khái niệm | Vai trò trong bài | Điều không được suy diễn |
| --- | --- | --- |
| **Service/workload** | Thành phần thực hiện công việc, ví dụ `preview-worker` | Không tự nhiên có quyền admin chỉ vì chạy phía server |
| **Service principal** | Danh tính bảo mật của workload, ví dụ `service:preview-prod` | Được xác thực không có nghĩa được phép mọi action |
| **Service account / workload identity** | Cách hệ thống gắn và xác thực danh tính cho workload | Tên account không tự chứng minh quyền trên dữ liệu cụ thể |
| **Permission / grant** | Khả năng thực hiện một action trong phạm vi cụ thể | `document:read` không bao hàm `document:delete` |
| **Policy** | Quy tắc đánh giá `subject, action, resource, context` | Grant thô không thay thế kiểm tra tenant/đối tượng |
| **PEP/PDP** | Điểm cưỡng chế / nơi ra quyết định quyền | Chính sách đúng nhưng không thực thi vẫn không an toàn |

Một token hợp lệ của service chỉ trả lời **“đây là workload nào?”** (**authentication**). Phần authorization còn phải trả lời **“workload này có được phép thực hiện thao tác X trên tài nguyên Y của tenant Z lúc này không?”**.

## 2. Ít quyền hơn theo nhiều chiều, không chỉ ít tên role

Least privilege không chỉ là đổi role `admin` thành `worker`. Quyền cần được giới hạn đồng thời ở nhiều chiều:

| Chiều giới hạn | Quyền quá rộng | Quyền nên hướng tới |
| --- | --- | --- |
| **Hành động (action)** | `*` hoặc `admin:*` | `preview:generate`, `document:read-for-preview` |
| **Tài nguyên (resource)** | Mọi bucket/bảng/bản ghi | Tài liệu trong job được giao; prefix preview được phép |
| **Tenant / tổ chức** | Tất cả tenant trong hệ thống | Chỉ tenant mà workload có grant hợp lệ |
| **Môi trường** | Một danh tính dùng cả dev, staging, production | Identity và grant riêng cho mỗi môi trường |
| **Thời gian** | Credential/quyền vĩnh viễn | Phiên ngắn hạn, grant có hạn và thu hồi được |
| **Nguồn/đích gọi** | Ai cũng gọi được API nội bộ; workload gọi mọi dịch vụ | Chỉ endpoint và dependency thật sự cần |
| **Loại dữ liệu** | Truy cập nội dung nhạy cảm không giới hạn | Chỉ trường dữ liệu và mức phân loại cần cho nhiệm vụ |
| **Khả năng quản trị** | Worker tự gán role, đọc secret và sửa policy | Tách quyền vận hành khỏi quyền quản lý phân quyền |

Ví dụ khác biệt giữa hai cấu hình:

```text
Không nên:
  identity: shared-backend-admin
  actions: *
  tenants: *
  resources: *
  expires: never

Hướng thiết kế tốt hơn:
  identity: service:preview-prod
  actions: [preview:generate]
  tenants: [tenant-A]  # Phạm vi minh họa; có thể là grant được quản lý động
  resources: tài liệu gắn với job hợp lệ tại tenant-A
  environment: production
  credential: ngắn hạn, gắn với workload xác thực
```

Lưu ý: **quyền truy cập hạ tầng** và **quyền nghiệp vụ** là các lớp riêng. Một IAM role được phép gọi `POST /internal/previews` không tự cấp quyền đọc mọi tài liệu qua endpoint đó. API vẫn phải xác minh tenant, đối tượng và nhiệm vụ được giao.

## 3. Vì sao service đặc quyền rộng nguy hiểm?

Giả sử `preview-worker` có quyền đọc toàn bộ bảng `documents`, ghi vào bất kỳ thư mục object storage nào, và tự chọn `tenantId` từ payload hàng đợi.

Khi kẻ tấn công có thể tạo hoặc sửa job `documentId=D-B42, tenantId=B`, worker có thể bị lợi dụng để đọc tài liệu thuộc tenant B rồi ghi bản preview vào nơi kẻ tấn công truy cập được. Kẻ tấn công **không cần sở hữu** credential của worker; chỉ cần điều khiển đầu vào mà một service có quyền rộng sử dụng. Đây là một biến thể **confused deputy**: service dùng quyền của chính nó để thực hiện hành động ngoài phạm vi được phép cho người yêu cầu.

Một luồng an toàn hơn:

```mermaid
flowchart TD
    U[Người dùng yêu cầu tạo preview] --> A[API xác thực và kiểm tra quyền người dùng]
    A --> B{Được phép dùng tài liệu đích?}
    B -->|Không| X[Từ chối]
    B -->|Có| J[Server tạo job có tenant, resource, actor và hạn dùng]
    J --> Q[Hàng đợi chỉ truyền job ID]
    Q --> W[Worker xác thực workload identity]
    W --> T[Đọc job từ kho tin cậy]
    T --> P[PEP hỏi PDP: action + tenant + document + job]
    P --> D{PERMIT?}
    D -->|Không| N[Không đọc/ghi; audit]
    D -->|Có| R[Đọc/ghi qua tài nguyên được giới hạn và kiểm tra lại]
    R --> L[Ghi kết quả, audit]
```

Sơ đồ minh họa hai lần kiểm soát với hai mục đích: kiểm tra quyền người dùng **khi yêu cầu được chấp nhận**, và kiểm tra quyền service **khi worker thực thi**. Với các tác vụ thay mặt người dùng, chính sách phải còn giải quyết liệu quyền người dùng có cần **được tái kiểm tra** tại thời điểm chạy hay không; không để worker dùng quyền rộng bỏ qua việc ủy quyền của actor ban đầu.

## 4. Hai kiểu quyền dễ bị lẫn: service-only và on-behalf-of

### 4.1. Tác vụ do nền tảng chủ động thực hiện

Ví dụ service dọn bản preview đã hết hạn theo chính sách lưu trữ được duyệt. Tác vụ chạy theo lịch của nền tảng, không thay mặt một người đang đăng nhập. Quyền cần dựa trên **service identity**, quy tắc vận hành có thẩm quyền, phạm vi tài nguyên, tenant và lịch.

Service có thể có permission `preview:cleanup` trên một tập dữ liệu cụ thể; quyền này **không** nên bao gồm `document:delete` hoặc quyền xóa mọi object trong bucket.

### 4.2. Tác vụ làm thay người dùng (delegation)

Ví dụ người dùng An yêu cầu xuất hóa đơn của dự án P1. Backend chuyển yêu cầu cho `export-worker` xử lý sau. Cần phân biệt:

- **Actor / initiator:** người dùng An, có quyền `invoice:export` trong phạm vi phù hợp hay không?
- **Executor:** `service:export-worker`, có quyền thực thi job export hợp lệ hay không?
- **Target:** những bản ghi nào thực sự nằm trong phạm vi được phép cho An tại tenant và thời điểm áp dụng?

Nguyên tắc thường dùng là **quyền hiệu lực không được rộng hơn giao phần quyền hợp lệ của người yêu cầu và quyền của worker**. Worker không được cho phép xuất tất cả hóa đơn chỉ vì nó có quyền đọc bảng ở DB.

```text
Hành động cho phép khi:
    người dùng có quyền tạo yêu cầu theo policy nghiệp vụ
AND worker có permission phục vụ loại job đó
AND job thuộc tenant và resource đã được kiểm chứng
AND các điều kiện ủy quyền/thời hạn/thu hồi còn hợp lệ
```

Với quyền nhạy cảm, có thể cần **delegated token** ngắn hạn, trao quyền phạm vi hẹp hoặc **job authorization record** phía server lưu `actorId`, `tenantId`, `action`, tập resource, thời hạn và căn cứ phê duyệt. Không nên coi hàng đợi hoặc claim tự gửi là bằng chứng quyền. Cần quyết định trước xem quyền actor được “đóng băng” lúc lập job hay kiểm tra lại khi chạy; yêu cầu thu hồi và kiểm toán có thể đòi hỏi cách thứ hai.

## 5. Tách danh tính và quyền theo service, môi trường và chức năng

Một cấu hình “toàn bộ backend cùng dùng một service account” làm tăng **blast radius**: một lỗ hổng trong service nhỏ có thể mở quyền tới tất cả dữ liệu.

**Ưu tiên danh tính riêng:** `service:preview-prod`, `service:export-prod`, `service:billing-prod`, mỗi workload mang quyền cần thiết. Tách `prod` khỏi `staging` và `dev` để tránh credential thử nghiệm truy cập tài nguyên thật.

**Phân quyền theo chức năng:** Worker tạo preview có thể cần đọc nội dung để render và ghi file preview; service thông báo chỉ cần lấy metadata và gửi thông báo. Không nên cấp cả hai tập quyền cho mọi service qua một role chung như `backend-admin`.

**Giới hạn quan hệ tin cậy:** Service A có thể được phép gọi một API B nhưng chỉ với `scope` cụ thể, `audience` đúng đích và identity đang hoạt động. B không được tin rằng “gọi từ mạng nội bộ” đồng nghĩa có quyền; mTLS hoặc token workload chứng minh danh tính kết nối, **policy** vẫn cần xét action và tài nguyên.

**Quản trị nâng quyền:** Service dùng để vận hành một chức năng thường không cần quyền cấp IAM role, tạo key mới, sửa ACL hoặc thay policy. Quyền quản trị được cấp cho luồng quản lý riêng có phê duyệt và audit.

## 6. Tạo workload identity và quản lý credential

Về xác thực service, nên ưu tiên cơ chế cấp **credential ngắn hạn gắn với workload** nếu hạ tầng hỗ trợ (ví dụ workload federation/identity, token tạm thời hoặc cơ chế tương đương). Điều này giảm nhu cầu lưu một API key vĩnh viễn trong mã nguồn hay image.

| Mẫu thực hành | Mục đích | Sai lầm cần tránh |
| --- | --- | --- |
| Mỗi workload một principal | Xác định service thật và giới hạn ảnh hưởng | Dùng chung `admin-token` cho nhiều service |
| Token có `audience`/issuer thích hợp | Chỉ chấp nhận credential dành cho dịch vụ đích | Tin token bất kỳ còn hiệu lực |
| Credential ngắn hạn, có thể thu hồi | Giảm thời gian credential thất lạc còn dùng được | Key không thời hạn trong source hoặc log |
| Secret manager/identity provider | Cấp phát và quản lý credential an toàn | Hardcode trong container image, config công khai |
| Rotation, revoke, kiểm kê | Đảm bảo credential cũ được thay hoặc vô hiệu hóa | Chỉ tạo key mới mà để key cũ còn hoạt động |
| Phân quyền dùng secret | Chỉ service cần secret được đọc nó | Cho cả namespace/workload đọc toàn bộ secret |

**Authentication không thay authorization:** Sau khi kiểm tra issuer, audience, hạn dùng và chữ ký của token, hệ thống phải ánh xạ identity tới **grant thực tế đang có hiệu lực**. Một token với claim role cũ không đảm bảo membership/permission chưa bị thu hồi. Thiết kế thời gian sống, cache và đồng bộ quyền theo mức độ rủi ro.

## 7. Các tầng phải áp dụng least privilege cho service

Vấn đề không chỉ nằm trong PDP. Cần **defense in depth**: nhiều lớp độc lập cùng giới hạn quyền, đặc biệt khi service bị khai thác hoặc có lỗi trong luồng kiểm tra.

| Lớp | Biện pháp cụ thể | Ví dụ quyền thừa cần loại bỏ |
| --- | --- | --- |
| **IAM / cloud API** | Chỉ action trên resource ARN/path/bucket phù hợp và đúng environment | Quyền quản trị mọi tài nguyên cloud |
| **API / PEP** | Kiểm tra service principal, action, tenant, resource và job | Gọi mọi endpoint chỉ vì có mTLS |
| **PDP / policy** | Deny-by-default, role/service grants theo action và ngữ cảnh | Role `internal` suy ra được mọi action |
| **Database** | DB user chỉ cần `SELECT`/`INSERT`/`UPDATE` trên bảng/cột liên quan; có ràng buộc tenant khi phù hợp | DB account của worker có quyền `DROP` hoặc đọc mọi bảng |
| **Object storage** | Chỉ đọc source được phép, ghi prefix/container đích được quy định | Quyền đọc/ghi tất cả bucket hoặc public bucket |
| **Message broker** | Quyền publish/consume cho đúng topic/queue | Worker có quyền đọc mọi queue hoặc tự tạo job tùy ý |
| **KMS / secrets** | Chỉ decrypt hoặc đọc secret cần thiết | Quyền xem secret của mọi service |
| **Mạng / egress** | Chỉ kết nối các dependency được phép, tách workload nhạy cảm | Worker bất kỳ được kết nối ra mọi đích |
| **Hệ điều hành/container** | Tránh chạy root, giảm filesystem và capabilities khi khả thi | Container có quyền host/admin không cần thiết |

**Giới hạn quyền DB không thay thế authorization cấp đối tượng.** Một tài khoản DB có `SELECT` trên bảng tài liệu vẫn có thể thấy nhiều tenant. Query và PEP phải lọc đúng tenant/resource; có thể bổ sung row-level security (RLS) nếu mô hình vận hành hỗ trợ, nhưng phải kiểm thử session context để không trộn dữ liệu tenant.

**Quyền mạng không chứng minh quyền nghiệp vụ.** Chặn egress và phân vùng mạng làm giảm khả năng tấn công lan rộng; nó không đủ để quyết định user/service có được đọc tài liệu D1 hay không.

## 8. Mô hình chính sách theo subject, action, resource, context

Để đánh giá quyền `preview:generate`, ta cần dữ liệu từ các nguồn tin cậy:

| Thành phần | Thuộc tính minh họa | Nguồn đáng tin |
| --- | --- | --- |
| `subject` | `serviceId`, loại principal, môi trường, active | Xác minh workload identity và danh mục service |
| `action` | `preview:generate` | Service method cố định, không lấy từ payload tự chọn |
| `resource` | `document.id`, `document.tenantId`, trạng thái, phân loại | DB nghiệp vụ với truy vấn đã kiểm chứng |
| `context` | Job được giao, deadline, tenant, môi trường, policy version | Job record và thời gian từ server |
| `grant` | Action được phép, tenant, service, hiệu lực | Policy store / bảng grant do admin kiểm soát |

Ví dụ policy:

```text
PERMIT khi và chỉ khi:
    service đã xác thực và đang active
AND service phù hợp môi trường đang chạy
AND action == preview:generate
AND job được tạo qua luồng tin cậy và đang được giao cho service
AND job chưa hết hạn và chỉ tới đúng document
AND document thuộc cùng tenant với job và request
AND service có grant active cho action tại tenant đó
AND document có trạng thái, phân loại được phép tạo preview
DENY nếu thiếu bất kỳ điều kiện bắt buộc nào.
```

Các bước cần đảm bảo **deny-by-default**. Một policy service-wide “có quyền tạo preview” vẫn không thể tự động được dùng với bất kỳ `documentId` và `tenantId` do client gửi. Nếu có thêm ACL hoặc hạn mức khác, chúng là điều kiện bổ sung; cần định nghĩa rõ hiệu lực của **explicit deny** và cách kết hợp policy.

## 9. Ví dụ TypeScript: PDP dành cho service tạo preview

Ví dụ này minh họa **kiểm tra quyền thuần tại PDP**. Đầu vào phải được **PEP lấy từ nguồn tin cậy**: service identity đã xác thực, job lấy từ DB, tài liệu thật và danh sách grant quản trị bởi server. Kiểu TypeScript không đủ để xác minh JSON lúc chạy.

```ts
type Effect = "PERMIT" | "DENY";
type ServicePrincipal = {
  kind: "service";
  id: string;
  active: boolean;
  environment: "production" | "staging";
};

type PreviewJob = {
  id: string;
  tenantId: string;
  documentId: string;
  assignedServiceId: string;
  status: "queued" | "running" | "done";
  deadlineMs: number; // Kiểm soát hạn dùng của job.
};

type DocumentResource = {
  id: string;
  tenantId: string;
  status: "active" | "deleted";
  classification: "internal" | "restricted";
};

type ServiceGrant = {
  serviceId: string;
  tenantId: string;
  action: "preview:generate";
  environment: "production" | "staging";
  active: boolean;
  expiresAtMs: number;
};

type PreviewFacts = {
  subject: ServicePrincipal | null;
  action: string;
  tenantId: string;
  document: DocumentResource;
  job: PreviewJob;
  grants: ServiceGrant[];
  context: {
    environment: "production" | "staging";
    nowMs: number; // Do server cung cấp, không lấy thời gian từ client.
  };
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "preview-service-v1";
const decision = (effect: Effect, reason: string): Decision => ({
  effect,
  reason,
  policyVersion: POLICY_VERSION,
});

function authorizePreview(facts: PreviewFacts): Decision {
  const { subject, action, job, document, tenantId, grants, context } = facts;
  if (!subject || subject.kind !== "service" || !subject.active) {
    return decision("DENY", "NO_ACTIVE_SERVICE_IDENTITY");
  }
  if (!subject.id || subject.environment !== context.environment) {
    return decision("DENY", "SERVICE_ENVIRONMENT_MISMATCH");
  }
  if (action !== "preview:generate") {
    return decision("DENY", "ACTION_NOT_ALLOWED");
  }
  if (!Number.isSafeInteger(context.nowMs) || context.nowMs < 0 ||
      !Number.isSafeInteger(job.deadlineMs) ||
      !tenantId || !job.id || !job.documentId || !document.id) {
    return decision("DENY", "INVALID_POLICY_ATTRIBUTES");
  }
  if (job.status !== "running" ||
      job.deadlineMs <= context.nowMs ||
      job.assignedServiceId !== subject.id) {
    return decision("DENY", "JOB_NOT_AUTHORIZED");
  }
  if (job.tenantId !== tenantId ||
      document.tenantId !== tenantId ||
      job.documentId !== document.id) {
    return decision("DENY", "TENANT_OR_RESOURCE_MISMATCH");
  }
  if (document.status !== "active" ||
      document.classification !== "internal") {
    return decision("DENY", "RESOURCE_NOT_ELIGIBLE");
  }

  const hasGrant = grants.some(grant =>
    grant.active &&
    grant.serviceId === subject.id &&
    grant.tenantId === tenantId &&
    grant.action === "preview:generate" &&
    grant.environment === context.environment &&
    Number.isSafeInteger(grant.expiresAtMs) &&
    grant.expiresAtMs > context.nowMs
  );
  return hasGrant
    ? decision("PERMIT", "SCOPED_SERVICE_GRANT")
    : decision("DENY", "NO_APPLICABLE_SERVICE_GRANT");
}
```

**Cách hiểu ví dụ:** `ServiceGrant` cho phép chức năng `preview:generate` trong tenant, nhưng **chỉ một job hợp lệ gắn đúng tài liệu** mới đủ để thực thi. Việc phân loại `restricted` bị từ chối là lựa chọn của policy ví dụ; nếu nghiệp vụ cần xử lý tài liệu nhạy cảm, hãy thiết kế quyền và môi trường bảo vệ phù hợp thay vì xóa điều kiện kiểm tra.

Hàm không tự đọc DB, không cập nhật preview và không nhận request trực tiếp từ người dùng. Tập `grants` phải được nạp từ chính sách/DB tin cậy, không từ payload. Hệ thống thực cần schema validation, xử lý mọi lỗi PIP/PDP theo hướng **không thực thi** và kiểm soát phiên bản của policy.

## 10. PEP của worker: thực thi đúng job và giữ điều kiện khi ghi

Đặt PDP ở nơi ra quyết định không đủ; **PEP của worker** phải kiểm tra trước khi đọc/ghi dữ liệu và từ chối nếu không nhận `PERMIT` cuối cùng.

```ts
// Pseudocode: các hàm bên dưới phải được hiện thực theo hệ thống thật.
async function handlePreviewQueueMessage(message, runtimeIdentity) {
  const identity = await verifyWorkloadIdentity(runtimeIdentity);
  if (!identity) return rejectMessage("UNAUTHENTICATED");

  // Chỉ đọc job ID từ queue; không tin tenant/role/grant của message.
  const jobId = parseJobId(message);
  if (!jobId) return rejectMessage("INVALID_JOB_ID");

  // Kiểm tra trạng thái/assignment bằng dữ liệu DB tin cậy.
  const job = await loadAssignedJob(jobId, identity.id);
  if (!job) return rejectMessage("JOB_NOT_FOUND_OR_UNASSIGNED");

  const document = await db.documents.findFirst({
    where: { id: job.documentId, tenantId: job.tenantId },
  });
  if (!document) return rejectMessage("DOCUMENT_NOT_FOUND");

  const grants = await loadServiceGrants(identity.id, job.tenantId);
  const facts = {
    subject: identity,
    action: "preview:generate",
    tenantId: job.tenantId,
    document,
    job,
    grants,
    context: {
      environment: verifiedDeploymentEnvironment(),
      nowMs: Date.now(),
    },
  };

  let authz;
  try {
    authz = authorizePreview(facts);
  } catch {
    // Không xử lý tiếp khi không thể đánh giá policy.
    return rejectMessage("POLICY_EVALUATION_FAILED");
  }
  auditServiceAuthorization({
    serviceId: identity.id,
    jobId: job.id,
    tenantId: job.tenantId,
    documentId: document.id,
    decision: authz,
  });
  if (authz.effect !== "PERMIT") {
    return rejectMessage("ACCESS_DENIED");
  }

  // Tại thời điểm đọc/ghi: tái xác nhận điều kiện cần thiết,
  // claim job một lần, kiểm tra version/tenant và ghi atomically.
  // Đích ghi phải bị giới hạn bởi IAM/DB/storage policy.
  return generateAndPublishPreviewWithGuards({
    serviceId: identity.id,
    jobId: job.id,
    tenantId: job.tenantId,
    documentId: document.id,
  });
}
```

Đây là **pseudocode minh họa**, không phải worker có thể chạy ngay: các hàm `verifyWorkloadIdentity`, `loadAssignedJob`, `rejectMessage`, `generateAndPublishPreviewWithGuards` và lớp lưu trữ cần triển khai cụ thể. Cơ chế idempotency, xử lý job trùng lặp, retry/dead-letter, khóa hoặc conditional update cần đảm bảo cùng job không bị dùng lại trái phép. **Dữ kiện có thể đổi giữa PDP và lúc ghi**, chẳng hạn job bị hủy, grant bị thu hồi hoặc document đổi trạng thái; điều kiện thực thi phải được bảo vệ phù hợp với yêu cầu nhất quán.

Nếu job chạy **thay mặt người dùng**, `generateAndPublishPreviewWithGuards` còn cần tuân theo **hợp đồng ủy quyền** của actor ban đầu: quyền nào phải được kiểm tra lại, thời hạn và phạm vi của job là gì. Không coi grant của service là quyền vô hạn để làm thay user.

## 11. Các lỗi phổ biến và cách xử lý an toàn

| Lỗi | Rủi ro | Khắc phục |
| --- | --- | --- |
| Một credential admin dùng cho nhiều service | Một service bị lộ ảnh hưởng toàn hệ thống | Mỗi workload/môi trường một principal, grant hẹp |
| Service nhận `tenantId`/`role` từ body rồi tin ngay | Truy cập chéo tenant, nâng quyền | Nạp tenant, job, grant và resource từ nguồn tin cậy |
| API chỉ kiểm tra token/mTLS | Service gọi được action không thuộc nhiệm vụ | Kiểm tra action và tài nguyên ở PEP/PDP |
| IAM role cho phép đọc toàn bộ bucket | Rò rỉ dữ liệu dù policy nghiệp vụ bị lỗi | Hạn chế prefix/resource, dùng identity và bucket policy thích hợp |
| DB user được `SELECT/UPDATE` toàn bộ bảng | BOLA/IDOR hoặc thay dữ liệu tenant khác | Query theo tenant, PEP cấp đối tượng, DB grants/RLS khi phù hợp |
| Worker sử dụng `PERMIT` cũ khi quyền bị thu hồi | Dữ liệu bị đọc/ghi sau thời điểm quyền hết hiệu lực | TTL/cache invalidation, tái kiểm tra khi thực thi |
| Job chứa quyền tự khai hoặc scope quá rộng | Confused deputy, tạo giao dịch trái quyền | Job record do server tạo, khóa scope và giao nguồn dữ liệu |
| Service tự tạo key/cấp role cho mình | Leo thang quyền vĩnh viễn | Tách quyền quản trị IAM, phê duyệt và audit |
| PDP/PIP lỗi nhưng PEP cho chạy tiếp | Fail-open khi lỗi hạ tầng | Chỉ thực thi khi `PERMIT` cuối cùng, fail closed |
| Chỉ kiểm tra ở HTTP gateway | Worker/GraphQL/service method bypass | Cưỡng chế ở mọi điểm vào nghiệp vụ và tầng dữ liệu |
| Log chứa secret hoặc toàn bộ document | Lộ dữ liệu qua hệ thống quan sát | Chỉ log ID, decision, reason, policyVersion và kết quả |

**Một nguyên tắc kiểm tra:** Hãy giả định một container worker đã bị xâm nhập. Nếu kẻ tấn công cầm được **danh tính và quyền thực tế của container đó**, họ làm được những gì? Least privilege tốt sẽ giới hạn số tenant, hành động, secret, topic, bucket và dữ liệu có thể bị ảnh hưởng ngay cả trong tình huống xấu này.

## 12. Giám sát, kiểm toán và rà soát định kỳ

Mọi quyền service nên có **chủ sở hữu**, mục đích sử dụng, môi trường, phạm vi và lịch rà soát. Khi bỏ một tính năng hoặc tách service, cần thu hồi grant cũ thay vì để “phòng khi cần”.

### Thông tin audit nên ghi

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `timestamp`, `requestId`/`jobId` | Mốc thời gian và ID tương quan | Ghép luồng API, queue, worker |
| `servicePrincipalId`, `environment` | `service:preview-prod`, `production` | Workload nào đang thực thi |
| `actorId` (nếu ủy quyền) | `user:an` | Ai khởi tạo yêu cầu nghiệp vụ |
| `tenantId`, `action` | `tenant-A`, `preview:generate` | Phạm vi và loại quyền |
| `resourceType`, `resourceId` | `document`, `D42` | Tài nguyên thực bị tác động |
| `decision`, `reason`, `policyVersion` | `DENY`, `NO_APPLICABLE_SERVICE_GRANT`, `v1` | Giải thích quyết định và phiên bản |
| `executionOutcome` | `blocked`, `committed`, `failed` | Phân biệt cho phép với thực thi thành công |

Không lưu nguyên access token, secret, thông tin xác thực DB hoặc nội dung tài liệu nhạy cảm. Bảo vệ quyền đọc log và thời hạn lưu. Với chuỗi job bất đồng bộ, phải giữ ID tương quan giữa người yêu cầu, API, queue và worker.

### Quy trình rà soát

1. **Kiểm kê** principal, IAM role, DB account, grants, queues, bucket và secret thật sự được dùng.
2. **Đối chiếu với nhu cầu** action/resource/tenant của từng service; loại wildcard, quyền admin và quyền không còn dùng.
3. **Giới hạn thời gian** cho quyền tạm thời, kiểm tra chính sách rotation và thu hồi credential.
4. **Đọc audit và cảnh báo** cho các sự kiện như access denied xuyên tenant, service gọi action lạ, tải dữ liệu tăng bất thường, thay đổi role ngoài quy trình.
5. **Kiểm thử regression** trước và sau khi thu hẹp quyền để tránh làm hỏng nghiệp vụ hợp lệ; không mở quyền rộng trở lại như giải pháp mặc định.

Trong tình huống khẩn cấp (break-glass), nếu tổ chức cần quyền tạm thời rộng hơn thì phải có quy trình phê duyệt, ghi nhận lý do, thời hạn tự hết hiệu lực và hậu kiểm. Không giữ token admin lâu dài trong worker để làm “đường lui”.

## 13. Ma trận kiểm thử least privilege cho service

Giả sử `service:preview-prod` hoạt động ở `production`, có grant `preview:generate` **chỉ tại tenant A**, job J1 đang `running` được giao cho service đó, gắn tài liệu D1 ở A; D1 `active` và phân loại `internal`, job và grant chưa hết hạn.

| Ca | Tình huống thay đổi | Kết quả PDP | Kỳ vọng khi thực thi |
| --- | --- | --- | --- |
| 1 | Job J1 và D1 hợp lệ tại A | `PERMIT` | Chỉ tạo preview được phép cho D1 |
| 2 | Cùng service yêu cầu `document:delete` | `DENY` | Không xóa tài liệu |
| 3 | Queue message đổi `tenantId=B` nhưng job J1 thật vẫn ở A | Không dùng tenant tự khai; chỉ theo job DB | Không đọc/ghi tài nguyên B |
| 4 | Job J1 đổi `documentId` sang D2 không được giao | `DENY` nếu dữ kiện không trùng | Không tạo preview D2 |
| 5 | Document thật thuộc tenant B nhưng job thuộc A | `DENY` | Không đọc chéo tenant |
| 6 | Worker `preview-staging` dùng identity ở `staging` nhưng request chạy ở `production` | `DENY` | Không dùng quyền staging ở production |
| 7 | Job hết hạn hoặc status `done` | `DENY` | Không thực hiện lại job |
| 8 | Grant `preview:generate` bị thu hồi hoặc hết hạn | `DENY` | Không được tạo preview |
| 9 | D1 chuyển sang `restricted` | `DENY` | Không render nội dung nhạy cảm |
| 10 | Service identity bị vô hiệu hóa | `DENY` | Không xử lý job |
| 11 | PIP không tải được grants; PDP lỗi | Không có `PERMIT` hợp lệ | Worker fail closed, không đọc/ghi |
| 12 | Một user có quyền tạo job nhưng không được xem D2 | Request tạo job phải bị từ chối | Không được lợi dụng worker để xem D2 |
| 13 | Grant bị thu hồi khi job đang ghi | Phụ thuộc thời điểm quyết định | Đáp ứng hợp đồng thu hồi bằng guard phù hợp |
| 14 | Queue giao lại cùng J1 sau khi xử lý thành công | `DENY` với job `done` | Không tạo kết quả lần hai ngoài ý muốn |

Các lớp kiểm thử:

- **Unit test PDP:** Phủ đủ `subject/action/resource/context`, tenant, phân loại, deadline, status, environment và grant. Kiểm tra mặc định `DENY`.
- **Contract test PEP:** Giả lập `PERMIT`, `DENY`, lỗi, timeout và dữ liệu thiếu; chỉ `PERMIT` cuối cùng mới cho phép thao tác, mọi nhánh bị từ chối đều không có side effect.
- **Integration test IAM/DB/storage:** Thử thực hiện thao tác ngoài quyền **bằng chính identity của worker**; xác minh API/DB/bucket/queue cũng chặn. Unit test policy không chứng minh quyền hạ tầng đã thu hẹp.
- **Kiểm thử liên tenant và đối tượng:** Đổi tenant, ID trong job, queue message, đích lưu và đường gọi; chứng minh service không đọc/ghi dữ liệu trái phạm vi (**BOLA/IDOR**).
- **Concurrency và thu hồi:** Thay grant, khóa dữ liệu, hủy job, rotate credential khi worker xử lý; kiểm chứng kết quả và khả năng hồi phục an toàn.
- **Đường gọi thay thế:** Worker chạy lại, import/export, endpoint nội bộ, GraphQL và scheduled tasks đều phải có điểm cưỡng chế.

Việc test lỗi từ chối cần **kiểm chứng trạng thái lưu trữ không thay đổi** và log/audit đủ dữ kiện, chứ không chỉ kiểm tra status code.

## 14. Bài tập vận dụng

Một hệ thống thương mại điện tử có các service:

- `order-api` nhận yêu cầu tạo đơn.
- `invoice-export-worker` xuất hóa đơn theo job của người dùng.
- `notification-worker` gửi thông báo hoàn thành.
- Dữ liệu tenant `North` và `South` phải được tách biệt.

Hiện tại cả ba service dùng chung `service:platform-admin`, có quyền đọc/ghi mọi bảng, đọc tất cả secret và truy cập mọi bucket.

**Yêu cầu:** Đề xuất chính sách quyền mới để giảm blast radius, và giải thích các tình huống:

1. `notification-worker` có nên đọc trực tiếp toàn bộ bảng hóa đơn và secret thanh toán không?
2. `invoice-export-worker` có role đọc mọi tenant, nhưng user An chỉ có quyền xuất hóa đơn của `North`. Job gửi lên yêu cầu xuất `South` thì xử lý thế nào?
3. Worker được phép xuất hóa đơn `North` nhưng job hết hạn trước khi chạy.
4. Job hợp lệ và PDP trả `PERMIT`, nhưng quyền xuất của An bị thu hồi trước lúc thực thi.
5. Sau khi bỏ quyền DB admin, job xuất hợp lệ bị lỗi do thiếu một permission tối thiểu. Nên khôi phục wildcard admin không?

**Gợi ý giải pháp và đáp án:**

| Câu | Hành vi / thiết kế cần có | Lý do |
| --- | --- | --- |
| 1 | **Không**. Chỉ cấp quyền lấy metadata cần thông báo và quyền gửi qua provider | Giảm rò rỉ dữ liệu và secret khi service bị xâm nhập |
| 2 | **Từ chối** request/job vượt phạm vi An được phép, kiểm tra lại theo hợp đồng ủy quyền | Không để quyền của service mở rộng quyền của người dùng |
| 3 | **Từ chối** hoặc đưa vào luồng yêu cầu cấp phép lại | Job hết hạn không còn là cơ sở thực thi |
| 4 | Tuân theo **hợp đồng thu hồi**: với quyền phải thu hồi ngay, tái kiểm tra trước khi truy xuất/ghi; chặn khi không còn hợp lệ | `PERMIT` cũ không tự bảo đảm tính hợp lệ lúc chạy |
| 5 | **Không**. Xác định action/resource thực sự thiếu, cấp grant hẹp có review, test rồi triển khai | Tránh tái tạo điểm yếu ban đầu |

Một thiết kế tốt sẽ dùng ít nhất **ba service identity riêng**, quyền IAM/API/DB phù hợp chức năng, job record đáng tin, kiểm tra `actor + service + tenant + resource` ở điểm thực thi và ghi audit toàn chuỗi.

## 15. Ghi nhớ

**Least privilege cho service** không dừng ở việc bỏ role `admin`. Cần đồng thời giới hạn **danh tính workload, action, resource, tenant, môi trường, dữ liệu, thời hạn và quyền quản trị**, và phải thực hiện tại **PEP ở server**, kết hợp policy của PDP với nguồn dữ liệu tin cậy. Đối với tác vụ **on-behalf-of**, quyền của service không thể thay thế quyền của người dùng khởi tạo. Kết hợp credential ngắn hạn, IAM/DB/storage grants hẹp, kiểm soát queue/job, deny-by-default, kiểm toán và kiểm thử các đường gọi khác nhau sẽ giảm thiệt hại khi lỗi cấu hình hoặc một service bị khai thác.
