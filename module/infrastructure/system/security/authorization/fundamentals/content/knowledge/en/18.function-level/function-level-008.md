# Background function

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **background function** (hàm/tác vụ nền) là một **hành động có quyền** dù không được gọi trực tiếp qua HTTP từ trình duyệt.
2. Giải thích ranh giới **function-level authorization** tại cả lúc **tạo/đưa job vào hàng đợi** và lúc **worker thực thi**, phân biệt với authentication và object-level authorization.
3. Phân biệt **người yêu cầu (requester/delegated actor)** với **service principal** đang chạy worker, tránh lỗi **confused deputy** và sử dụng nhầm đặc quyền hệ thống.
4. Áp dụng RBAC, ABAC, phạm vi tenant, quyền cấp đối tượng, thời hạn ủy quyền và quy tắc thu hồi khi xử lý queue, cron, batch và retry.
5. Thiết kế PDP/PEP, bản ghi job an toàn, ví dụ TypeScript, kiểm toán, xử lý lỗi và kiểm thử những đường bỏ qua phân quyền chức năng (**BFLA**).

## 1. Background function là gì trong authorization?

**Background function** là chức năng nghiệp vụ hoặc vận hành chạy **ngoài vòng đời request đồng bộ** của người dùng. Nó có thể được kích hoạt bởi queue, scheduler, webhook đã xác minh, sự kiện nội bộ hoặc yêu cầu được tiếp nhận trước đó.

Ví dụ:

- Người dùng nhấn **Xuất báo cáo**; API tạo một export job, worker đọc dữ liệu và tạo file sau đó.
- Hệ thống chạy **tổng hợp hóa đơn cuối ngày** theo lịch.
- Admin yêu cầu **tính lại quyền** hoặc xuất dữ liệu phục vụ kiểm toán.
- Event processor xử lý **tạo thông báo, chuyển trạng thái hay đồng bộ với bên thứ ba**.
- Một service gọi worker để **xử lý hàng loạt tài liệu**.

Điểm chung: những chức năng này vẫn thực hiện hành động trên tài nguyên, và có thể có **side effect** như tạo file, ghi database, gửi email hoặc gọi API khác. Việc không có route public như `POST /admin/...` **không làm hàm trở nên tự động an toàn**.

```text
Client -> API -> Queue -> Worker -> Database / Storage / External API
            |                 |
            v                 v
       Check quyền        Check quyền
       khi nhận lệnh     lúc thực thi
```

**Quy tắc trung tâm:** “Chỉ service nội bộ gọi hàm” không chứng minh người khởi tạo có quyền. Worker có thông tin xác thực hợp lệ cũng không đồng nghĩa nó có quyền thực hiện **mọi action**, **mọi tenant** hoặc **mọi object**.

## 2. Authentication, function-level và object-level khác nhau

Giả sử An là `report_viewer` tại tenant North. An đăng nhập hợp lệ và thử tạo job `report:export` cho báo cáo R17.

| Kiểm tra | Câu hỏi | Kết quả cần hiểu |
| --- | --- | --- |
| **Authentication** | Token/session có thật là của An không? | Xác định principal, **không** tự cấp quyền export |
| **Function-level authorization** | An được dùng **chức năng export** hay chỉ xem báo cáo? | Có thể từ chối chức năng `report:export` |
| **Object-level authorization** | An có được truy cập **R17 cụ thể** không? | Role export không cho phép xuất báo cáo của tenant/người khác |
| **Context-aware access** | MFA, thiết bị, thời điểm, loại job có hợp lệ? | Policy có thể yêu cầu tăng xác thực |
| **Execution authorization** | Tại lúc worker chạy, job/actor/service còn đủ quyền và phạm vi không? | Quyết định ban đầu có thể đã lỗi thời |

**Broken Function Level Authorization (BFLA)** là lỗi để một actor gọi chức năng vốn bị cấm, ví dụ viewer gọi `admin:rebuild-index` hay `report:export`. **BOLA/IDOR** là lỗi truy cập sai đối tượng, ví dụ editor được export R17 nhưng có thể sửa `reportId` để export R99 của người khác.

Một hệ thống có thể mắc **cả hai**: chỉ bảo vệ route tạo job, rồi worker dùng quyền database rộng để xử lý mọi `functionName` và `objectId` trong message. Vì vậy cần bảo vệ **action** và **resource** tại các đường vào, không chỉ ẩn nút UI.

## 3. Hai thời điểm cấp quyền: enqueue và execute

Một yêu cầu bất đồng bộ tạo ra ít nhất **hai quyết định khác nhau**:

### 3.1. Lúc tiếp nhận lệnh và tạo job

API/command handler phải:

1. Xác thực chủ thể thực, xác định tenant và chức năng muốn gọi từ **route/handler đã định nghĩa**.
2. Validate input theo allowlist; không cho client gửi quyền, role, `requestedBy` hoặc `runAsAdmin`.
3. Nạp resource thật, RBAC/ACL và các thuộc tính ABAC bắt buộc.
4. Đánh giá `PERMIT` cuối cùng trước khi tạo job.
5. Tạo **job record có thẩm quyền** với requester, tenant, action, resource ID, version, thời hạn và chính sách thực thi; ghi audit/outbox trong transaction khi cần.
6. Trả ID job hoặc trạng thái nhận việc; **`202 Accepted` không có nghĩa tác vụ đã thành công**.

### 3.2. Lúc worker thực thi

Worker phải:

1. Xác thực **workload/service principal** của chính nó và quyền gọi chức năng nội bộ tương ứng.
2. Nạp job record **do server tạo**, không tin message thô để quyết định `tenantId`, `actorId`, `functionName`.
3. Kiểm tra job tồn tại, chưa bị hủy/hết hạn, chưa xử lý trùng và có trạng thái cho phép chạy.
4. Nạp lại subject/membership/resource/ACL hoặc kiểm tra delegation theo **hợp đồng thời điểm hiệu lực**.
5. Đánh giá policy cho **đúng function và object**, chỉ thực thi nếu quyết định cuối `PERMIT`.
6. Bảo vệ điều kiện khi đọc/ghi, ghi kết quả và audit; thực hiện retry/idempotency nếu lỗi.

```mermaid
flowchart TD
    A[Client yêu cầu export R17] --> B[API PEP xác thực + xác định action]
    B --> C[PDP đánh giá quyền enqueue]
    C --> D{PERMIT?}
    D -->|Không| E[Không tạo job; audit deny]
    D -->|Có| F[Transaction: job record + outbox]
    F --> G[Queue thông báo jobId]
    G --> H[Worker PEP xác thực workload]
    H --> I[Load job từ DB, kiểm tra allowlist, trạng thái, TTL]
    I --> J[Revalidate requester + membership + resource]
    J --> K[PDP đánh giá quyền execute]
    K --> L{PERMIT và guard còn đúng?}
    L -->|Không| M[Không xuất; đánh dấu denied/cancelled; audit]
    L -->|Có| N[Đọc/xử lý đúng tài nguyên; ghi kết quả an toàn]
```

Không có một lựa chọn duy nhất cho mọi nghiệp vụ: một số hệ thống cho job hoàn thành dựa trên quyền hợp lệ **lúc tạo**, một số yêu cầu quyền còn hiệu lực **lúc chạy**, hoặc cả hai. Phải **định nghĩa rõ** quy tắc này. Với export dữ liệu nhạy cảm, ví dụ trong bài chọn **tái kiểm tra tại thời điểm thực thi** để không dùng quyền đã bị thu hồi.

## 4. Ba danh tính và phạm vi phải được phân biệt

Một background workflow có thể liên quan:

| Thực thể | Định danh ví dụ | Trách nhiệm |
| --- | --- | --- |
| **Requester** | `user:an` | Người yêu cầu tạo export job |
| **Executor/workload** | `service:report-export-worker` | Service thực thi tác vụ nền |
| **Target resource** | `report:R17@North` | Đối tượng mà lệnh tác động |

Nếu worker dùng quyền `service:report-export-worker` để đọc database, quyền kỹ thuật đó chỉ nên đáp ứng **nhu cầu tối thiểu để thực hiện job hợp lệ**. Nó **không cho phép** bỏ qua quyền của An trên R17.

Lỗi **confused deputy** xảy ra khi một thành phần có quyền mạnh bị bên khác khiến thực hiện hành động vượt quyền của bên yêu cầu. Ví dụ message chứa:

```json
{
  "actorId": "user:admin",
  "tenantId": "South",
  "action": "report:export-all",
  "reportId": "R99"
}
```

Nếu worker tin nguyên các trường này và chạy bằng database admin, caller có thể mượn đặc quyền worker để vượt quyền của mình. Ngay cả khi queue nằm trong mạng nội bộ, message **không phải chứng nhận quyền**.

**Phòng vệ:** Xác thực producer/workload, chỉ dùng message như con trỏ tới **job record do server phát hành**; record liên kết requester, action, tenant, resource và thời hạn. Worker đối chiếu quyền tại thời điểm có hiệu lực theo policy, chứ không tự “đăng nhập thành admin” theo payload.

## 5. Các loại background function và quyền cần xét

| Loại hàm nền | Ví dụ | Quyền/điều kiện cốt lõi |
| --- | --- | --- |
| **On-behalf-of job** | User export tài liệu | Quyền requester + quyền service + đúng object/tenant + thời hạn |
| **Scheduled system job** | Dọn bản ghi hết hạn | Service permission riêng cho chức năng và phạm vi xử lý; không có user giả |
| **Admin-requested job** | Reindex tenant, bulk archive | Admin role theo tenant, policy chức năng, phê duyệt/SoD nếu cần |
| **Event-driven job** | Đổi trạng thái theo sự kiện đã xác thực | Xác minh event source, loại event, version và trạng thái nghiệp vụ |
| **Partner-initiated function** | Nhập dữ liệu từ webhook | Principal/secret của đối tác, tenant mapping, action scope và replay protection |
| **Bulk processing** | Export nhiều báo cáo | Kiểm tra quyền trên **từng đối tượng** hoặc truy vấn theo policy có thẩm quyền |
| **Notification** | Gửi email sau commit | Chỉ gửi theo sự kiện hợp lệ; hạn chế dữ liệu người nhận được thấy |

**Không ép cron có `userId=admin` giả.** Service chạy định kỳ là một principal riêng, phải có **policy riêng** cho tác vụ hệ thống, phạm vi tenant được phép và các tài nguyên có thể tác động. Nếu cần chạy thay một người dùng, dùng **delegation có giới hạn**, không biến mọi job thành admin.

## 6. Định danh function phải do server định nghĩa

Một lỗi chức năng phổ biến là cho client hoặc queue message chọn tự do tên hàm:

```ts
// SAI: caller có thể truyền chức năng nội bộ không được phép.
const fn = handlers[request.body.functionName];
await fn(request.body.args);
```

Nếu registry chứa `exportReport`, `rebuildAcl`, `disableUser` và `deleteTenant`, một viewer có thể thử gọi hàm quản trị qua API tổng quát.

Thiết kế tốt hơn:

- Mỗi endpoint/command có **action cố định** do server ánh xạ, chẳng hạn `POST /reports/:id/exports` → `report:export`.
- Chỉ dispatch **allowlist** các function/job type được công bố; không dùng reflection, tên method hoặc arbitrary code từ body.
- Tách permission `jobs:create` (chung) với permission chức năng thật `report:export`, `tenant:reindex`, `policy:publish`. Có `jobs:create` **không** cấp quyền thực hiện mọi job type.
- Tại worker, đối chiếu **job.functionName** với registry nội bộ, action và principal được phép; không chạy một handler chỉ vì message có tên khớp.
- Nội bộ vẫn cần PEP ở **service/command boundary** để cron, gRPC hay test harness không gọi tắt hàm quan trọng mà bỏ qua policy.

| Function | Action cần kiểm tra | Principal/thẩm quyền minh họa |
| --- | --- | --- |
| `exportReport` | `report:export` | Editor đúng tenant và quyền trên R17 |
| `archiveInvoice` | `invoice:archive` | Role và trạng thái invoice đủ điều kiện |
| `reindexTenant` | `tenant:reindex` | Admin vận hành đúng tenant hoặc service được cấp |
| `publishPolicy` | `policy:publish` | PAP/admin với phê duyệt, audit |
| `reconcilePayments` | `payments:reconcile` | Service principal có scope task, không mở toàn bộ chức năng |

## 7. Thiết kế job record có thẩm quyền

Queue message nên tối thiểu chỉ có `jobId` và metadata routing không dùng để cấp quyền:

```json
{
  "jobId": "J7"
}
```

Trong database, **job record** do server kiểm soát mới lưu dữ liệu được dùng để xác minh:

| Trường | Ví dụ | Vì sao cần |
| --- | --- | --- |
| `jobId` | `J7` | Định danh job; không phải bearer permission |
| `requesterId` | `user:an` | Principal thực khởi tạo lệnh |
| `executorType` | `report-export-worker` | Giới hạn workload được xử lý |
| `tenantId` | `North` | Không để job chạy lệch tenant |
| `functionName` / `action` | `exportReport` / `report:export` | Binding chức năng với permission |
| `resourceId`, `resourceVersion` | `R17`, `4` | Đối tượng và snapshot cần dùng |
| `createdAtMs`, `expiresAtMs` | Thời gian server | Chặn job cũ/replay quá hạn |
| `verifiedMfaAtMs` | Thời điểm MFA do IdP chứng thực | Giữ ngữ cảnh bảo mật theo hợp đồng thời hạn |
| `status`, `attempt`, `version` | `queued`, `0`, `1` | Chống xử lý đồng thời/trùng |
| `policyVersion`, `authzEpoch` nếu có | Version ở thời điểm tạo | Audit, phát hiện quyền/policy thay đổi |
| `idempotencyKey`, `requestFingerprint` | Ràng buộc ý định | Retry không tạo hai job khác nhau |

Client không được tự chỉ định `requesterId`, `status=approved`, `runAs`, `expiresAtMs` hoặc service principal. Các trường khác từ request như filter, format, recipient cũng phải được parse/validate và lưu theo schema allowlist.

**Job ID không phải permission:** Ai biết `J7` không mặc định được xem kết quả hoặc tải file. Endpoint `GET /jobs/J7`, `GET /jobs/J7/download` và `POST /jobs/J7/cancel` đều phải kiểm tra action tương ứng, tenant và owner/delegation.

## 8. Ví dụ chính sách: export report bất đồng bộ

Ứng dụng nhiều tenant chọn chính sách minh họa:

**Khi enqueue:**

- Requester là user active, đã xác thực, có membership `editor` còn hiệu lực tại tenant báo cáo.
- Báo cáo đúng tenant, `active`; requester là owner hoặc nằm trong ACL `export`.
- Action đúng `report:export` (không dùng `jobs:create` làm quyền thay thế).
- MFA được xác minh từ session/IdP trong **5 phút**, và điều kiện khác của policy được thỏa.
- Job được server gắn actor/tenant/resource, snapshot version và thời hạn tối đa **15 phút**.

Nếu hệ thống dùng **role activation**, điều kiện editor phải áp trên **role đang active trong session/ngữ cảnh hợp lệ**, không chỉ trên role đã được gán. Ví dụ tối giản bên dưới coi membership editor là permission hiệu lực sau khi bước này đã được PIP/PEP kiểm chứng.

**Khi execute:** ngoài các điều kiện trên, worker phải có service permission `report-export-worker:execute`, job chưa hết hạn/bị hủy/đã xử lý, báo cáo không đổi phiên bản so với record, requester chưa mất membership/ACL hoặc bị disable, MFA vẫn đủ mới theo chính sách ví dụ. Nếu queue chậm quá thời hạn đó, job bị từ chối và user có thể tạo yêu cầu mới; **không tự gia hạn đặc quyền**.

MFA tại thời điểm thực thi là lựa chọn **nghiêm ngặt để minh họa**. Hệ thống khác có thể định nghĩa credential ủy quyền tác vụ có thời hạn riêng đã được cấp hợp lệ lúc enqueue; khi đó policy phải nêu rõ chấp nhận điều gì sau khi MFA/session ban đầu hết hạn và cách thu hồi. Không dùng một boolean `mfaVerified=true` trong message thay thế hợp đồng này.

| Tình huống | Enqueue | Execute |
| --- | --- | --- |
| Editor North, owner R17, MFA mới | Có thể `PERMIT` | Chỉ `PERMIT` nếu job/resource/worker/actor còn hợp lệ |
| Viewer North có quyền đọc R17 | `DENY` | Không được có job hợp lệ |
| Editor South yêu cầu R17 North | `DENY` | Không dùng role khác tenant |
| Editor mất role sau khi enqueue | Có thể đã enqueue hợp lệ | `DENY` ở lần revalidation |
| Worker dùng service token hợp lệ nhưng nhận job `deleteTenant` | Không liên quan | `DENY` do sai function/scope |
| Job quá hạn hoặc bị hủy | Không phát sinh mới | `DENY`, không xuất dữ liệu |

## 9. Sơ đồ chuỗi: đường tạo job và worker

```mermaid
sequenceDiagram
    actor U as An / Client
    participant API as Export API PEP
    participant PIP as Identity + RBAC/ACL PIP
    participant PDP as Authorization PDP
    participant DB as Job + Report DB
    participant Q as Queue
    participant W as Worker PEP
    U->>API: POST /tenants/North/reports/R17/exports
    API->>PIP: Xác minh requester/membership/MFA
    API->>DB: Load R17 có tenant scope
    API->>PDP: Check report:export cho R17 lúc enqueue
    PDP-->>API: PERMIT hoặc DENY
    alt PERMIT lúc enqueue
        API->>DB: Transaction: insert job + outbox
        API-->>U: 202 + jobId
        DB-->>Q: Relay event jobId
        Q->>W: jobId (có thể giao lặp)
        W->>DB: Lock/claim job, load binding
        W->>PIP: Revalidate An, membership, MFA
        W->>DB: Load R17, ACL, version
        W->>PDP: Check service + report:export lúc execute
        PDP-->>W: PERMIT hoặc DENY
        alt PERMIT lúc execute
            W->>DB: Đọc và xuất dữ liệu theo scope, ghi outcome
        else Không PERMIT
            W->>DB: Record denied/expired, không xuất
        end
    else Không PERMIT lúc enqueue
        API-->>U: 403/404, không tạo job
    end
```

**Cần phân biệt:** `202 Accepted` nghĩa job được nhận để xử lý, **không** nghĩa export đã hoàn thành; `PERMIT` tại enqueue cũng không chứng minh worker được `PERMIT` nhiều phút sau.

## 10. TypeScript: hợp đồng facts cho hai lần đánh giá

Mã minh họa sau giả định PEP đã xác minh principal và nạp dữ kiện từ hệ thống có thẩm quyền. Đây là **pseudocode TypeScript**, không phải chương trình có thể chạy độc lập: helper truy vấn, lock, transaction, HTTP và audit cần hiện thực phù hợp.

### 10.1. Types và helper

```ts
type Phase = "enqueue" | "execute";
type Effect = "PERMIT" | "DENY";
type Role = "viewer" | "editor";
type JobStatus = "queued" | "running" | "completed" |
  "denied" | "failed" | "cancelled";

type User = {
  id: string;
  accountActive: boolean;
};

type Membership = {
  subjectId: string;
  tenantId: string;
  role: Role;
  active: boolean;
  expiresAtMs: number;
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  exportAllowedFor: string[];
  status: "active" | "archived";
  version: number;
};

type ExportJob = {
  id: string;
  requesterId: string;
  tenantId: string;
  reportId: string;
  reportVersion: number;
  functionName: "exportReport";
  action: "report:export";
  createdAtMs: number;
  expiresAtMs: number;
  verifiedMfaAtMs: number; // Server lưu lại chứng cứ đã xác minh.
  status: JobStatus;
};

type WorkerIdentity = {
  id: string;
  active: boolean;
  allowedFunctions: string[];
};

type ExportFacts = {
  phase: Phase;
  requester: User | null;
  membership: Membership | null;
  report: Report | null;
  worker: WorkerIdentity | null;
  job: ExportJob | null;
  context: {
    tenantId: string;
    action: string;
    nowMs: number;
    verifiedMfaAtMs: number | null;
  };
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "background-report-export-v1";
const MFA_MAX_AGE_MS = 5 * 60_000;
const JOB_MAX_AGE_MS = 15 * 60_000;

const decide = (effect: Effect, reason: string): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION,
});

function isRecent(
  value: number | null, nowMs: number, maxAgeMs: number
): boolean {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 && value <= nowMs &&
    nowMs - value <= maxAgeMs;
}
```

### 10.2. PDP cho enqueue và execute

```ts
function authorizeExport(f: ExportFacts): Decision {
  const { requester, membership, report, worker, job, phase, context } = f;
  if (phase !== "enqueue" && phase !== "execute") {
    return decide("DENY", "UNKNOWN_PHASE");
  }
  if (!context || context.action !== "report:export" ||
      typeof context.tenantId !== "string" || !context.tenantId ||
      !Number.isSafeInteger(context.nowMs) || context.nowMs < 0) {
    return decide("DENY", "INVALID_ACTION_OR_CONTEXT");
  }
  if (!requester || requester.accountActive !== true ||
      typeof requester.id !== "string" || !requester.id) {
    return decide("DENY", "REQUESTER_INACTIVE");
  }
  if (!membership || membership.active !== true ||
      membership.subjectId !== requester.id ||
      membership.tenantId !== context.tenantId ||
      membership.role !== "editor" ||
      !Number.isSafeInteger(membership.expiresAtMs) ||
      membership.expiresAtMs <= context.nowMs) {
    return decide("DENY", "NO_EDITOR_PERMISSION_IN_TENANT");
  }
  if (!report || typeof report.id !== "string" || !report.id ||
      report.tenantId !== context.tenantId ||
      typeof report.ownerId !== "string" || !report.ownerId ||
      report.status !== "active" ||
      !Number.isSafeInteger(report.version) || report.version < 0 ||
      !Array.isArray(report.exportAllowedFor) ||
      !report.exportAllowedFor.every(
        id => typeof id === "string" && !!id
      )) {
    return decide("DENY", "INVALID_OR_OUT_OF_SCOPE_REPORT");
  }
  if (report.ownerId !== requester.id &&
      !report.exportAllowedFor.includes(requester.id)) {
    return decide("DENY", "NO_OBJECT_EXPORT_ACCESS");
  }
  if (!isRecent(
    context.verifiedMfaAtMs, context.nowMs, MFA_MAX_AGE_MS
  )) {
    return decide("DENY", "RECENT_MFA_REQUIRED");
  }

  // Tại enqueue chưa có job đã lưu và không cần worker principal.
  if (phase === "enqueue") {
    return decide("PERMIT", "MAY_ENQUEUE_EXPORT");
  }

  if (!worker || worker.active !== true ||
      worker.id !== "service:report-export-worker" ||
      !Array.isArray(worker.allowedFunctions) ||
      !worker.allowedFunctions.includes("exportReport")) {
    return decide("DENY", "WORKER_CANNOT_EXECUTE_FUNCTION");
  }
  if (!job || typeof job.id !== "string" || !job.id ||
      job.status !== "queued" ||
      job.functionName !== "exportReport" ||
      job.action !== "report:export" ||
      job.requesterId !== requester.id ||
      job.tenantId !== context.tenantId ||
      job.reportId !== report.id ||
      job.reportVersion !== report.version ||
      !Number.isSafeInteger(job.createdAtMs) ||
      !Number.isSafeInteger(job.expiresAtMs) ||
      job.createdAtMs < 0 ||
      job.createdAtMs > context.nowMs ||
      job.expiresAtMs <= context.nowMs ||
      job.expiresAtMs <= job.createdAtMs ||
      job.expiresAtMs - job.createdAtMs > JOB_MAX_AGE_MS ||
      job.verifiedMfaAtMs !== context.verifiedMfaAtMs) {
    return decide("DENY", "INVALID_OR_EXPIRED_JOB_BINDING");
  }
  return decide("PERMIT", "MAY_EXECUTE_SCOPED_EXPORT");
}
```

**Cách hiểu:** PDP buộc **role editor + tenant + quyền object + MFA** cho cả hai giai đoạn. Khi execute, PDP kiểm tra thêm **service principal và job record**. Nó không dùng `jobId` hay `functionName` làm một “vé có quyền” tự thân. `worker.allowedFunctions` phải đến từ chính sách/định danh workload đã xác minh, **không phải trường trong message**.

Đây là policy minh họa **yêu cầu MFA còn mới khi thực thi**. Nếu job chờ quá lâu, `DENY` là kết quả đúng theo chính sách này. Trong thực tế phải runtime-validate các thuộc tính và nguồn facts trước khi gọi PDP; một object TypeScript không tự chứng minh tính toàn vẹn của dữ liệu.

## 11. PEP tạo job: chỉ sau quyết định PERMIT

```ts
// PSEUDOCODE: transaction, ID, audit, HTTP và DB là API minh họa.
async function createReportExportJob(request) {
  const identity = await verifyUserSession(request);
  if (!identity) return http(401);

  const path = parseExportPathStrict(request.params);
  const input = parseExportOptionsAllowlist(request.body);
  if (!path.ok || !input.ok) return http(422);

  const { tenantId, reportId } = path.value;
  // Action do handler quyết định, không từ body.
  const action = "report:export";

  let requester: User | null;
  let membership: Membership | null;
  let report: Report | null;
  try {
    requester = await pip.loadUser(identity.subjectId);
    membership = await pip.loadMembership(identity.subjectId, tenantId);
    report = await db.reports.findFirst({
      where: { id: reportId, tenantId },
    });
  } catch {
    auditDependencyFailure({ actorId: identity.subjectId, action });
    return http(503);
  }
  if (!report) return http(404);

  const nowMs = trustedServerNowMs();
  const facts: ExportFacts = {
    phase: "enqueue",
    requester, membership, report,
    worker: null, job: null,
    context: {
      tenantId, action, nowMs,
      verifiedMfaAtMs: identity.verifiedMfaAtMs,
    },
  };

  let result: Decision;
  try {
    result = authorizeExport(facts);
  } catch {
    auditPolicyFailure({ actorId: identity.subjectId, action });
    return http(503);
  }
  if (result.effect !== "PERMIT") {
    auditAuthorizationDenied({ actorId: identity.subjectId, result });
    return http(403);
  }

  // Ghi job + outbox trong một transaction; helper phải tái kiểm tra
  // quyền/resource theo policy khi commit để chống TOCTOU.
  try {
    const jobId = await createJobTransactionallyWithGuards({
      requesterId: identity.subjectId,
      tenantId, reportId, action,
      functionName: "exportReport",
      expectedReportVersion: report.version,
      verifiedMfaAtMs: identity.verifiedMfaAtMs,
      expiresAtMs: nowMs + JOB_MAX_AGE_MS,
      options: input.value, // Chỉ fields được phép export.
      requestId: trustedRequestId(request),
    });
    return http(202, { jobId, status: "queued" });
  } catch (error) {
    auditEnqueueFailureSafely(error);
    return safeHttpError(error); // Không trả 202 khi chưa commit.
  }
}
```

**Điểm bắt buộc:** `createJobTransactionallyWithGuards` phải thực sự bảo vệ các bất biến khi commit: đúng actor, role/membership/ACL, version resource, action và tenant. Nếu quyền thuộc hệ thống khác transaction, cần hợp đồng về độ mới/phiên bản quyền, không chỉ khóa một hàng job. Với retry, dùng **idempotency key gắn actor + tenant + action + resource + request fingerprint** và unique constraint để không tạo lệnh khác khi client gửi trùng.

**Không bao giờ** để client gửi `createdBy`/`requesterId` rồi chép nguyên vào job record. Chỉ nên để client chọn input nghiệp vụ hợp lệ, chẳng hạn định dạng CSV/PDF trong allowlist; ngay cả `recipientEmail`, phạm vi filter và file destination cũng có thể cần policy riêng.

## 12. Worker PEP: thực thi theo job record, không theo message

Ví dụ worker chỉ nhận `jobId` từ queue và phải nạp record gốc. Nó không được thực thi một `functionName` tùy ý, cũng không được đổi actor sang service account có quyền rộng để bỏ qua policy của requester.

```ts
// PSEUDOCODE: các helper atomic claim/recheck là hợp đồng minh họa.
async function handleExportJobMessage(message, workloadCredentials) {
  const worker = await verifyWorkerIdentity(workloadCredentials);
  if (!worker) return rejectUnauthenticatedDelivery();

  const jobId = parseOpaqueJobId(message.jobId);
  if (!jobId) return rejectMalformedDelivery();

  // Đọc snapshot job SERVER-SIDE, không đọc action/tenant từ message.
  // Claim độc quyền chỉ được thực hiện sau khi recheck.
  const job = await jobStore.loadQueuedJobSnapshot(jobId);
  if (!job) return acknowledgeAlreadyHandledOrInvalid(jobId);

  let requester, membership, report;
  try {
    requester = await pip.loadUser(job.requesterId);
    membership = await pip.loadMembership(
      job.requesterId, job.tenantId
    );
    report = await db.reports.findFirst({
      where: { id: job.reportId, tenantId: job.tenantId },
    });
  } catch (error) {
    return retryOrDeadLetterSafely(jobId, error);
  }

  const facts: ExportFacts = {
    phase: "execute", requester, membership, report,
    worker, job,
    context: {
      tenantId: job.tenantId,
      action: "report:export",
      nowMs: trustedServerNowMs(),
      verifiedMfaAtMs: job.verifiedMfaAtMs,
    },
  };

  let result: Decision;
  try {
    result = authorizeExport(facts);
  } catch (error) {
    return retryOrDeadLetterSafely(jobId, error);
  }
  if (result.effect !== "PERMIT") {
    const marked = await jobStore.markDeniedIfStillQueued(
      jobId, result.reason
    );
    if (!marked) return acknowledgeOrRetryConflict(jobId);
    return acknowledgeDenied(jobId);
  }

  // Atomic claim lại kiểm tra trạng thái, version, lease và các
  // bất biến bắt buộc. Phải tính đến revoke sau PDP check.
  const lease = await jobStore.claimIfAuthorizedAndQueued({
    jobId,
    expectedReportVersion: report.version,
    workerId: worker.id,
  });
  if (!lease) return acknowledgeOrRetryConflict(jobId);

  // Trước mỗi lần đọc dữ liệu nhạy cảm, service phải giữ đúng
  // resource/tenant/ACL và hợp đồng thu hồi quyền lúc thực thi.
  // Ghi artifact vào vùng private; chưa cung cấp link download.
  try {
    const artifact = await exportExactReportWithGuards({
      job, lease, requesterId: job.requesterId,
      reportId: job.reportId, tenantId: job.tenantId,
    });
    await jobStore.completeIfLeaseValid({
      jobId, lease, artifactId: artifact.id,
    });
    return acknowledgeCompleted(jobId);
  } catch (error) {
    await jobStore.failOrRetryIfLeaseValid({ jobId, lease, error });
    return acknowledgeOrRetrySafely(jobId, error);
  }
}
```

**Lưu ý triển khai:** Pseudocode dùng `loadQueuedJobSnapshot` trước, `claimIfAuthorizedAndQueued` sau, nhằm tách giai đoạn nạp facts và claim. **Không đủ** chỉ có hai lời gọi độc lập: helper claim phải bảo vệ phiên bản job, TTL, trạng thái, quyền/authorization epoch nếu cần và bảo đảm chỉ một worker có lease hợp lệ; trước khi thực sự đọc dữ liệu phải revalidate theo hợp đồng. Nếu không bảo đảm được, worker có thể dùng quyết định đã cũ.

Trong một implementation khác có thể **claim trước rồi đánh giá quyền**, sau đó đánh dấu denied hoặc release lease trong trạng thái có thể phục hồi. Hai cách đều cần xử lý cạnh tranh, crash và hạn dùng. Không nhất thiết giữ DB transaction mở trong suốt quá trình tạo file lớn; nên dùng **lease/fencing, revalidation, staging và bước publish artifact có kiểm soát**.

Một file export hoàn tất vẫn phải được bảo vệ tại **download endpoint**. `artifactId` hay đường dẫn storage không thay thế quyền `job:read-result`/`report:download`, thời hạn URL ký và scope dữ liệu.

## 13. Cron và job hệ thống: không có user giả

Job tự chạy theo lịch thường **không có một user đang ngồi trước màn hình**. Chính sách cần thiết kế cho service principal:

```text
subject = service:invoice-reconciler
action = invoice:reconcile
resource = invoices thuộc tenant được allowlist
context = scheduleId + environment + server time
```

Các biện pháp:

- Dùng **workload identity** riêng cho từng nhóm tác vụ; không dùng thông tin xác thực của superadmin.
- Chỉ cấp quyền vào đúng queue/topic, bảng, tenant và action cần thiết; ví dụ `invoice:reconcile` không ngầm cho `tenant:delete`.
- Xác minh cấu hình lịch/scope từ nguồn quản trị server, không nhận danh sách tenant tùy ý từ message bên ngoài.
- Nếu cron chạy nhiều tenant, **xét và ghi rõ từng tenant**; không dùng `tenantId=*` trừ khi policy cấp scope đặc biệt và có kiểm soát.
- Kiểm tra khi scheduler cấu hình công việc **và** khi worker thực thi nếu cấu hình có thể thay đổi; audit các lần chạy và kết quả.
- Không lấy IP private hoặc “container nội bộ” làm bằng chứng service được phép chạy action.

Ví dụ, `service:invoice-reconciler` có thể cập nhật trạng thái đối soát theo nguồn thanh toán, nhưng không được phát lệnh **refund** trừ khi được cấp permission riêng và có quy trình phê duyệt tương ứng.

## 14. Thu hồi quyền, TTL và tính nhất quán theo thời gian

Thách thức của background function là khoảng cách thời gian giữa **request** và **execution**.

```mermaid
sequenceDiagram
    actor A as An
    participant API as API/PDP
    participant Admin as Admin
    participant DB as Job + Membership DB
    participant W as Worker/PDP
    A->>API: Yêu cầu export R17
    API->>DB: PERMIT và enqueue job
    DB-->>A: 202 + J7
    Admin->>DB: Thu hồi role editor của An
    DB-->>Admin: Revoke committed
    W->>DB: Load J7 + membership mới
    DB-->>W: Role không còn hợp lệ
    W-->>DB: Mark denied, không export
```

| Thay đổi khi job đang chờ | Điều phải cân nhắc | Chính sách ví dụ |
| --- | --- | --- |
| Account requester bị khóa | Chủ thể còn được truy cập dữ liệu không? | Từ chối execute |
| Role `editor` bị thu hồi | Quyết định enqueue còn hiệu lực không? | Tái kiểm tra, từ chối |
| Tenant membership bị xóa | Có còn scope đúng không? | Từ chối |
| ACL/owner của R17 đổi | Quyền cấp đối tượng còn đúng không? | Tái kiểm tra |
| Report đổi phiên bản/classification | Snapshot export còn hợp lệ không? | Job thất bại có kiểm soát, tạo lại sau khi đánh giá |
| MFA đã quá 5 phút | Authorization context còn đáp ứng policy không? | Từ chối theo policy minh họa |
| Job quá hạn hoặc bị cancel | Có còn được chạy không? | Từ chối, không tạo file |
| Policy `report:export` thay đổi | Dùng version policy nào? | Theo hợp đồng hiệu lực; ví dụ dùng policy hiện hành khi execute |

**Cảnh báo:** Một số hệ thống chấp nhận “quyền tại thời điểm enqueue” cho công việc không thể thu hồi, ví dụ log gửi chứng từ đã được chốt. Đây là **quyết định nghiệp vụ cần ghi rõ và kiểm thử**, không phải lý do cho mọi worker bỏ qua reauthorization.

Nếu yêu cầu thu hồi tức thời, một cache role/ACL sống 15 phút **không bảo đảm** ngăn thao tác ngay sau revoke. Cần invalidation/epoch hoặc giao thức đồng bộ đủ mạnh; transaction chỉ khóa được các dữ liệu nó thực sự kiểm soát.

## 15. Retry, idempotency, transaction và outbox

Queue thường có đặc tính **at-least-once delivery** trong nhiều thiết kế: một message có thể đến lại sau crash, timeout hoặc mất acknowledgement. Không thể giả định “message chỉ chạy đúng một lần”.

**Các yêu cầu bảo vệ:**

1. **Idempotency khi enqueue:** Cùng ý định của cùng requester, tenant, action, resource và payload không tạo nhiều job độc lập do retry.
2. **Atomic job record + outbox:** Nếu API trả `202` sau commit, ý định publish sự kiện phải được ghi trong cùng transaction, tránh “job có trong DB nhưng queue không bao giờ biết”.
3. **Claim/lease an toàn:** Nhiều worker nhận cùng job chỉ một worker có quyền xử lý tại một thời điểm; lease có **fencing token/version** để worker cũ không ghi kết quả sau khi mất lease.
4. **Phân biệt lỗi tạm thời và `DENY`:** Timeout của PIP/PDP không được hiểu thành `PERMIT`; retry chỉ khi có thể đánh giá lại an toàn. Thiếu quyền không được retry vô hạn như lỗi mạng.
5. **Idempotent side effects:** File export, event và notification cần key duy nhất và cơ chế dedupe; không phát link truy cập trước khi artifact được xác nhận đã tạo đúng scope.
6. **Cleanup và reconciliation:** Nếu worker crash sau khi tạo file staging nhưng trước khi đánh dấu job completed, phải dọn hoặc tái sử dụng an toàn; không để file private thành public.

```text
DB transaction:
  INSERT job(requester, action, tenant, resource, idempotency...)
  INSERT outbox(eventType="job.queued", jobId)
COMMIT

Outbox relay -> queue(jobId)   // Có thể phát lại
Worker -> validate/claim/recheck -> execute -> finish
```

**Transactional outbox không bảo đảm exactly-once trên toàn hệ thống.** Nó làm ghi job và ý định gửi event thành một thao tác nguyên tử trong DB; relay/consumer vẫn cần xử lý duplicate. Email, storage và API bên ngoài không thể rollback chỉ bằng transaction database.

Với thao tác **thanh toán** hoặc **xóa dữ liệu**, cần thiết kế state machine và bù trừ (saga/compensation) riêng; không dùng `retry` mù để gửi lệnh thêm lần nữa.

## 16. Các đường bypass và anti-pattern phổ biến

| Anti-pattern | Vấn đề | Cách phòng vệ |
| --- | --- | --- |
| Ẩn nút export trên UI | API/queue vẫn có thể bị gọi trực tiếp | Authorize tại API và worker PEP |
| Chỉ kiểm tra `isAuthenticated` khi tạo job | Viewer có thể gọi chức năng export/admin | Check permission **action thật** |
| Gửi `functionName` trong body và dispatch tùy ý | BFLA/RCE tùy triển khai | Registry allowlist và action mapping cố định |
| Worker tin `requestedBy=admin` trong message | Confused deputy | Nạp job record từ nguồn server có thẩm quyền |
| Service account có quyền DB rộng là “đủ” | Mượn đặc quyền để export sai actor/tenant | Workload permission **và** requester/object policy |
| Chỉ xác minh `jobId` tồn tại | Job bị hủy/hết hạn/đã chạy vẫn có thể xử lý | Validate status, TTL, version, lease |
| Check quyền enqueue, execute không revalidate | Dùng role/ACL cũ sau revoke | Hợp đồng hiệu lực rõ; recheck khi yêu cầu |
| Dùng role tenant North cho job South | Truy cập xuyên tenant | Binding requester + role + tenant + report |
| Job A kiểm tra R17, worker xuất R99 từ payload | BOLA/IDOR | Object ID bất biến từ record đến thao tác |
| Kiểm tra quyền mỗi batch ở phần tử đầu | Lộ/sửa các đối tượng còn lại | Authorize từng ID hoặc policy-filtered query |
| Retry mọi lỗi không dedupe | Xuất file/gửi event nhiều lần | Idempotency + lease + side-effect dedupe |
| Job completed là cho ai biết ID cũng tải được | Lộ dữ liệu kết quả | Bảo vệ `job:read-result` và URL ký ngắn hạn |
| Cron chạy bằng superadmin token lâu dài | Quyền hệ thống quá rộng | Service principal riêng và least privilege |

Đặc biệt, không xem mọi lệnh trong một queue là **đã được authorize** chỉ vì producer thông thường là service nội bộ. Một bug ở producer, một service bị chiếm quyền hoặc một luồng import mới có thể đẩy job không có binding hợp lệ.

## 17. Audit, quan sát và xử lý sự cố

Vì quyết định và side effect cách nhau về thời gian, audit cần phân biệt **enqueue decision**, **execution decision** và **actual outcome**.

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `requestId`, `jobId`, `traceId` | Request A, J7 | Theo dõi xuyên API/queue/worker |
| `requesterId`, `executorId` | `user:an`, `service:report-export-worker` | Không lẫn người yêu cầu với service |
| `tenantId`, `action`, `functionName` | North, `report:export`, `exportReport` | Biết chính xác chức năng/scope |
| `resourceId`, `resourceVersion` | R17, `4` | Gắn quyết định với object cụ thể |
| `phase`, `decision`, `reason` | `execute`, `DENY`, `NO_EDITOR_PERMISSION` | Phân biệt hai lần đánh giá |
| `policyVersion`, `authzEpoch` | v1, epoch hiện hành | Điều tra thu hồi/policy thay đổi |
| `jobStatus`, `attempt`, `leaseVersion` | queued/running/denied | Theo dõi retry và đồng thời |
| `executionOutcome`, `artifactId` | completed, file ID | Kết quả cuối, không suy từ `PERMIT` |

**Giám sát nên có:** số `DENY` lúc enqueue/execute, job bị từ chối sau revoke, queue lag, job quá hạn, retry vượt ngưỡng, duplicate detection, worker gọi function ngoài allowlist, output artifact không có job completed hợp lệ, tỷ lệ lỗi PIP/PDP.

Không log raw token, session cookie, MFA secret, nội dung báo cáo hoặc URL download có quyền truy cập. Log nguồn/đích quyền và lý do nội bộ phải được bảo vệ vì có thể tiết lộ cấu trúc tenant và ACL.

Một giao diện trạng thái job có thể hiển thị “Đã từ chối vì không còn quyền” thay vì tiết lộ tên role hoặc đối tượng thuộc tenant khác. Endpoint đọc trạng thái cũng phải kiểm tra `job:read-status` trong đúng scope.

## 18. Ma trận kiểm thử background function

**Fixture:** An là user active, `editor` ở tenant North và có quyền export R17 thuộc North; R17 `active`, `version=4`. MFA đã được xác minh 2 phút trước. Worker `service:report-export-worker` có quyền `exportReport`. Job J7 do API tạo, đúng requester/tenant/report/action, còn trong TTL 15 phút và đang `queued`. Job `report:export` cần MFA trong 5 phút tại cả enqueue và execute theo policy ví dụ.

| Ca | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| 1 | An enqueue export R17 với facts đúng | `PERMIT`; transaction tạo job + outbox |
| 2 | Worker đúng workload, J7 còn hạn, facts không đổi | `PERMIT`; chỉ xuất R17 thuộc North |
| 3 | Viewer North thử enqueue export R17 | `DENY`; không tạo job |
| 4 | Editor South thử export R17 của North | `DENY` do tenant |
| 5 | An editor North nhưng không có ACL với R99 private | `DENY` với R99 |
| 6 | Client gửi `functionName=deleteTenant` trong body export | Handler bỏ qua/từ chối field cấm; không gọi delete |
| 7 | Client gửi `requestedBy=user:admin` | Job vẫn gắn actor An đã xác thực |
| 8 | Client gửi `action=jobs:create` để qua quyền export | Server đánh giá `report:export` |
| 9 | Queue message thêm `tenantId=South`, `reportId=R99` | Worker chỉ tin job record; không đổi scope |
| 10 | Worker token hợp lệ nhưng không có `exportReport` | `DENY` execute |
| 11 | Job function là `rebuildAcl` nhưng worker export handler | Không dispatch sai function |
| 12 | Job bị cancel trước lúc claim | Không xuất, không tạo artifact |
| 13 | Job đã completed nhưng message giao lại | Không xuất thêm lần nữa |
| 14 | Job hết hạn 15 phút | `DENY` execute |
| 15 | MFA của An đã 10 phút tại execute | `DENY` theo policy ví dụ; không gia hạn bằng retry |
| 16 | Role editor bị revoke sau enqueue | Không được export sau thời điểm revoke có hiệu lực |
| 17 | Account An bị khóa trước execute | `DENY` |
| 18 | ACL export của R17 bị thu hồi trước execute | `DENY` |
| 19 | R17 chuyển `archived` trước execute | `DENY` |
| 20 | R17 version đổi từ 4 sang 5 | Không dùng job cũ để xuất snapshot sai |
| 21 | Job ID được copy sang user khác để đọc kết quả | Endpoint status/download kiểm tra job owner, tenant, action |
| 22 | PIP/PDP timeout lúc enqueue | Không tạo job, fail closed |
| 23 | PIP/PDP timeout lúc execute | Không xuất; retry/đánh dấu lỗi an toàn |
| 24 | Hai worker nhận J7 đồng thời | Một lease hợp lệ, không tạo hai side effect |
| 25 | Worker A hết lease, worker B claim rồi A hoàn tất trễ | Fencing ngăn A publish result sai |
| 26 | DB commit job nhưng API mất response | Retry idempotent không tạo job khác |
| 27 | DB transaction rollback trước outbox commit | Không có job/outbox “thành công” nửa vời |
| 28 | Relay crash sau publish, trước ack | Consumer xử lý duplicate an toàn |
| 29 | File staging tạo rồi worker crash | Không lộ file; cleanup hoặc resume an toàn |
| 30 | Cron job tự chạy bằng superadmin token | Thiết kế không đạt; dùng service principal/scoped permission |
| 31 | Worker trong VPC nhận job `runAs=admin` | Không tự cấp admin theo mạng nội bộ |
| 32 | Batch export `[R17,R99]` với An chỉ được R17 | Không xuất R99; dùng semantics all-or-nothing hoặc partial đã định nghĩa |

**Các mức kiểm thử cần có:**

1. **Unit PDP:** kiểm tra role, principal, tenant, resource, ACL, MFA, TTL, function allowlist, thiếu facts và sai kiểu.
2. **API integration:** gửi body giả `functionName`/`actorId`, đổi report ID, thử role thấp; assert **không có job record/outbox** trái phép.
3. **Worker integration:** queue message chỉ chứa jobId, DB record đúng/sai, service token sai, trạng thái cancelled/completed; assert **không đọc dữ liệu** khi bị từ chối.
4. **Concurrency/failure injection:** claim trùng, crash trước/sau commit, lost acknowledgement, lease expiry, retry; kiểm tra outcome và artifact.
5. **Revocation test:** thu hồi membership, ACL, khóa account, đổi report version giữa enqueue/execute; xác minh đúng hợp đồng hiệu lực.
6. **Đường vào khác:** REST, GraphQL, gRPC, cron, webhook, admin console và queue đều không có đường bỏ qua PEP của function.
7. **Download/status test:** user biết `jobId` của người khác vẫn không xem status nhạy cảm hoặc tải artifact được.

Đừng chỉ assert `HTTP 202` hoặc “queue nhận message”. Hãy kiểm tra **job record, audit của cả hai giai đoạn, lease, resource ID được đọc, file kết quả, số lần side effect và ranh giới tenant** sau khi thao tác chạy hoặc bị từ chối.

## 19. Bài tập tình huống

Hệ thống xử lý nền có hai tenant North và South. Lan là `report_editor` ở North, sở hữu báo cáo R1; Bình chỉ có `report_viewer` tại North; Hòa là admin South. Worker export chạy bằng service identity có quyền kỹ thuật đọc storage của cả hai tenant. Policy yêu cầu requester còn có quyền tại thời điểm execute.

Hãy trả lời:

1. Bình gọi `POST /reports/R1/exports` dù UI đã ẩn nút export. Chỉ có kiểm tra đăng nhập ở API có đủ không?
2. Lan được enqueue J1 để export R1, sau đó admin thu hồi role editor của Lan trước khi worker chạy.
3. Một message ghi `requestedBy=Hoa`, `tenantId=South`, `reportId=R99`, nhưng job record J1 gắn Lan/North/R1.
4. Worker có service credential đọc mọi storage, vậy có thể bỏ qua ACL của requester không?
5. Hai worker cùng nhận J1 do queue redelivery, đồng thời export dữ liệu.
6. Một scheduled function cập nhật trạng thái invoice không có requester người dùng. Có nên tự đặt `requestedBy=superadmin`?
7. Client đoán được `jobId=J1`. Có được dùng ID đó để tải báo cáo đã xuất không?
8. Quy trình export thất bại sau khi lưu file vào staging nhưng trước khi cập nhật job thành completed.

**Đáp án tham khảo:**

| Câu | Kết luận | Lý do |
| --- | --- | --- |
| 1 | **Không đủ**; `DENY` cho viewer và không tạo job | Authentication khác function-level authorization |
| 2 | Worker không được export nếu role đã revoke có hiệu lực | Cần revalidation tại execute theo policy |
| 3 | Không dùng các trường tự khai của message; chỉ xử lý binding J1 | Job record server là nguồn có thẩm quyền, chống confused deputy |
| 4 | **Không** | Quyền workload và quyền của người yêu cầu là hai điều kiện khác nhau |
| 5 | Chỉ một worker được claim lease hợp lệ; dedupe output | Retry/concurrency không được nhân đôi side effect |
| 6 | **Không**; dùng principal service được cấp `invoice:reconcile` | Không giả mạo user/admin và không mở quyền vô hạn |
| 7 | **Không mặc nhiên**; kiểm tra `job:read-result` và owner/tenant, URL ký nếu dùng | Job ID không phải capability được ủy quyền |
| 8 | Giữ file private, cleanup/retry theo lease; không publish artifact khi chưa completed | Phải quản lý trạng thái và side effect qua crash |

## 20. Ghi nhớ

**Background function vẫn là một chức năng phải được phân quyền.** Không có HTTP route trực tiếp hoặc chạy trong VPC/queue không làm hàm được phép tự động. Cần **PEP/PDP tại lúc enqueue và lúc execute** theo hợp đồng hiệu lực, phân biệt **requester** với **service principal**, xác định action/function bằng allowlist phía server, nạp job record đáng tin và áp **RBAC, ABAC, quyền cấp đối tượng, tenant và context**. Worker không được mượn quyền hệ thống để vượt quyền requester, tin `functionName`/`tenantId`/`actorId` tự khai hay dùng `PERMIT` cũ vô hạn. Thiết kế đầy đủ cần deny by default, revalidation sau thu hồi, idempotency, outbox, lease/fencing, audit và kiểm thử cả chức năng lẫn đối tượng ở mọi đường thực thi.
