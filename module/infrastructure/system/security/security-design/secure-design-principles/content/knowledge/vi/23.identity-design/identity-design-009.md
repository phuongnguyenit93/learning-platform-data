# Identity trong asynchronous workflow

Một khách hàng của nền tảng SaaS gửi yêu cầu xuất báo cáo tài chính. API xác thực người dùng, kiểm tra quyền, tạo một job trong database rồi publish message vào queue. Vài phút sau, worker với một service account riêng thực thi job; nếu lỗi, broker gửi lại message; nếu lỗi nhiều lần, operator có thể replay từ dead-letter queue. Khi file hoàn tất, một email thông báo được gửi và người dùng tải kết quả qua object storage.

Câu hỏi bảo mật không thể trả lời bằng “worker đã được xác thực”. **Ai đã yêu cầu job? Quyền của người đó còn hiệu lực khi worker chạy không? Worker có thể dùng quyền của chính nó để đọc báo cáo tenant khác không? Ai đã phê duyệt thao tác? Message có được tạo từ một API hợp lệ hay bị publish trực tiếp? Replay có thay đổi quyền? Và hệ thống ghi lại actor nào trong audit?** Nếu chỉ có trường userId hoặc approved=true trong message, các câu hỏi đó chưa được giải quyết.

**Identity trong asynchronous workflow** là cách biểu diễn, xác minh, bảo toàn và thực thi **chuỗi trách nhiệm và phạm vi quyền** khi một công việc được tạo ở thời điểm này, thực hiện bởi thành phần khác ở thời điểm khác, có thể trải qua queue, retry, fan-out, saga, scheduled task, webhook và thao tác vận hành. Thiết kế phải phân biệt **người yêu cầu, người phê duyệt, producer, broker, executor và người nhận kết quả** thay vì gom tất cả vào một danh tính “system”.

Bài học thuộc chương **Identity design** của mô-đun **Secure Design Principles**, kết nối trực tiếp với **least privilege, secure defaults, defense in depth, fail secure, complete mediation, separation of duties, trust boundaries và giảm attack surface**. Mục tiêu là biết xây dựng workflow vừa bảo vệ quyền truy cập dữ liệu, vừa có thể giải thích và kiểm chứng trước khi triển khai.

Sau khi học, bạn có thể vẽ đường đi danh tính trong workflow, thiết kế **job context đáng tin** không phụ thuộc token người dùng dài hạn, xác định chính sách **ủy quyền theo thời điểm**, bảo vệ consumer đặc quyền trước message giả/phát lại, tách quyền của worker, xử lý thu hồi quyền và audit actor–executor, rồi chuyển thiết kế thành kiểm thử và ADR.

## 1. Vì sao danh tính phức tạp hơn trong workflow bất đồng bộ?

Với request đồng bộ, một API có thể xác thực user và kiểm tra quyền ngay trước khi trả kết quả. Trong luồng bất đồng bộ, **thời điểm, tiến trình và danh tính kỹ thuật của bên thực thi đã thay đổi**.

Ví dụ:

~~~text
09:00  User A đăng nhập và yêu cầu export report A-17
09:00  API lưu job, publish event chứa jobId
09:02  Export worker W1 nhận message
09:03  Worker bị lỗi sau khi ghi file nhưng trước khi ack
09:04  Broker gửi lại message cho worker W2
09:05  User A bị thu hồi quyền report.export
09:06  Operator replay một message cũ từ DLQ
09:07  File được tạo hoặc được tải qua URL đã cấp trước đó

Identity cần được kiểm chứng tại nhiều thời điểm, không chỉ lúc 09:00.
~~~

Những khác biệt đáng chú ý:

- **Tách chủ thể yêu cầu và chủ thể thực thi:** user hoặc partner đưa ra yêu cầu; workload làm công việc bằng credential của nó.
- **Tách thời điểm:** quyền, trạng thái tài nguyên, tenant membership và chính sách có thể thay đổi trong khi job chờ.
- **Tách miền tin cậy:** API, broker, worker, storage và provider có identity/protocol riêng.
- **Nhiều đường khởi phát:** UI, webhook, cron, API nội bộ, DLQ replay và support tool có thể cùng dẫn đến một operation.
- **Có thể xử lý trùng:** ít nhất một lần giao message, retry, crash và out-of-order không thể coi là ngoại lệ hiếm.
- **Quyền tồn tại dưới nhiều dạng:** session, access token, job approval, capability, service account, database role và signed URL.
- **Audit cần nhiều danh tính:** chỉ ghi service account không đủ xác định user hoặc automation nào đã làm phát sinh side effect.

Vì thế, một worker chạy bằng tài khoản service hợp lệ **không tự chứng minh công việc mà nó được giao là hợp lệ về nghiệp vụ**.

## 2. Phân biệt các vai trò danh tính trong một job

Đặt tên rõ cho từng vai trò trước khi viết code.

| Vai trò | Câu hỏi | Ví dụ |
|---|---|---|
| **Requester / initiating actor** | Ai khởi tạo yêu cầu nghiệp vụ? | User A, scheduled rule, partner integration. |
| **Authenticated principal** | Bằng chứng nào đã được một boundary xác minh? | (issuer, sub) của user A, workload identity API. |
| **Approver** | Ai phê duyệt hành động rủi ro cao, dựa trên policy nào? | Finance manager B, approval service. |
| **Producer** | Workload nào thực sự ghi message vào broker? | report-api-prod hoặc job-dispatcher-prod. |
| **Scheduler** | Thành phần nào chọn thời điểm kích hoạt? | Cron service, orchestration engine. |
| **Executor** | Workload nào thực thi side effect? | export-worker-prod, payment-processor-prod. |
| **Delegating authority** | Bằng cơ chế nào executor được phép hành động trong phạm vi yêu cầu? | Approved job registry, scoped delegated token. |
| **Resource owner / tenant** | Tài sản thuộc phạm vi nào? | Report A-17 của tenant A. |
| **Recipient / downloader** | Ai được nhận kết quả cuối cùng? | User A hoặc nhóm được cấp quyền tải. |
| **Operator / replay actor** | Ai thay đổi trạng thái, retry hoặc can thiệp thủ công? | SRE C với quyền replay giới hạn. |

Các vai trò có thể trùng nhau trong một chức năng nhỏ, nhưng cần phân biệt về mặt mô hình để **không vô tình chuyển quyền**.

### 2.1. Danh tính khác quyền

Danh tính là câu trả lời có bằng chứng cho “ai đang hành động trong miền tin cậy nào?”. Authorization trả lời “danh tính đó có thể làm **action** này trên **resource** này ở **context** này không?”. Một principal đã được xác thực hoặc sở hữu credential hợp lệ không có quyền mặc định trên mọi tenant.

### 2.2. Identity of actor và identity of executor

User A có thể đủ quyền tạo yêu cầu export. Worker W có thể đủ quyền thực thi đúng loại job theo IAM. **Cả hai điều kiện cùng cần**, nhưng không thay thế nhau. Một worker có quyền đọc DB về mặt kỹ thuật không nên được phép làm mọi thao tác chỉ vì message ghi requestedBy=user-A.

### 2.3. Identity provenance

Không chỉ giữ chuỗi userId; phải biết **nguồn nào đã xác minh userId**, nguồn nào xác định tenant membership và owner của tài nguyên, cũng như ai được ghi các trường đó. Một JSON được gửi từ client có hình dạng giống VerifiedPrincipal vẫn là dữ liệu chưa được tin.

## 3. Các ranh giới tin cậy phải mô hình hóa

Một luồng điển hình:

~~~mermaid
flowchart LR
    U["User hoặc partner"]
    G["Ingress: authentication"]
    API["API: policy enforcement"]
    REG[("Job registry + outbox")]
    Q["Broker: topic ACL"]
    W["Worker: workload identity"]
    P["Policy / state"]
    DB[("Tenant-scoped DB")]
    OUT[("Private output")]
    D["Download broker"]
    U -->|"B1: session, token, request"| G
    G -->|"Verified requester context"| API
    API -->|"B2: authorized job"| REG
    REG -->|"B3: jobId event"| Q
    Q -->|"B4: delivery"| W
    W -->|"B5: trusted job + current state"| REG
    W --> P
    W -->|"B6: scoped query"| DB
    W -->|"B7: object of job"| OUT
    U -->|"B8: download request"| D
    D --> OUT
~~~

Các câu hỏi bắt buộc:

- **B1:** Gateway đã xác minh user/partner theo issuer, audience, credential và context nào? Có thể giả header không?
- **B2:** Ai được tạo job và phê duyệt resource/action? Record được ghi bằng role nào?
- **B3:** Ai được publish topic? Message chứa điều gì, có thể sửa hoặc giả mạo không?
- **B4:** Worker có nhận biết producer thực tế không, hay chỉ thấy broker? Có subscriber/consumer khác?
- **B5:** Job registry có phải nguồn có thẩm quyền, hay cũng chấp nhận payload tự khai?
- **B6:** DB role giới hạn bảng/hàng/tenant; quyền requester đã được xét chưa?
- **B7:** File lưu private, ownership và người được tải đã được ràng buộc chưa?
- **B8:** Người tải được xác thực và phân quyền ở thời điểm tải hay chỉ có URL được cấp sẵn?

**Đừng nhầm broker-authenticated connection với authenticated origin của từng message.** Tùy broker và cơ chế phân phối, consumer có thể không nhận được principal ban đầu của producer dưới dạng bằng chứng không thể giả. Nếu tính chất này quan trọng, phải thiết kế đường provenance phù hợp: ACL tại publish, record có thẩm quyền, envelope được xác thực hoặc cơ chế native của nền tảng.

## 4. Bất biến an ninh cho một asynchronous workflow

Trước khi chọn công nghệ, ghi bất biến có thể kiểm thử:

1. **Không job trái quyền:** API không tạo job có side effect khi caller không được phép với action/resource/tenant.
2. **Không tin payload về quyền:** userId, tenantId, isAdmin, approved và outputKey trong message không tự trở thành quyết định quyền.
3. **Không thực thi ngoài scope:** worker chỉ làm operation đã cho phép đối với tài sản và trường dữ liệu thuộc job.
4. **Không vượt quyền kỹ thuật:** quyền broker/DB/storage/KMS của worker không rộng không cần thiết, độc lập tương đối với kiểm tra ở API.
5. **Không sai danh tính khi retry:** cùng logical job luôn có identity chain/operation ID phù hợp, không biến thành lệnh mới với quyền mới.
6. **Không bypass qua replay:** cron, DLQ, support và retry đều dùng enforcement đã xác định.
7. **Không sử dụng grant cũ tùy ý:** expiry, revocation và resource version được xử lý theo chính sách đã công bố.
8. **Không có protected side effect khi DENY/INDETERMINATE**, kể cả khi policy service lỗi.
9. **Đầu ra riêng tư:** file, URL và thông báo không đi tới tenant/recipient ngoài quyền.
10. **Audit có trách nhiệm:** ghi requester, approver nếu có, producer/executor, operation/resource và outcome theo chính sách mà không log credential nhạy cảm.

Một kiến trúc chưa chứng minh được các bất biến này không thể được coi là an toàn chỉ vì “mọi service đều có mTLS”.

## 5. Thiết kế identity context bền vững cho job

Một quyết định cốt lõi là **những gì tồn tại sau khi HTTP request kết thúc**. Job phải giữ thông tin đủ để kiểm tra và audit, nhưng không nên biến queue thành kho session token.

### 5.1. Các trường tối thiểu thường cần

Một record do server tạo và quản lý có thể gồm:

~~~json
{
  "jobId": "job-0184",
  "jobType": "REPORT_EXPORT",
  "requestedBy": {
    "issuer": "https://login.example.test",
    "subject": "subject-user-42",
    "accountId": "acct-42"
  },
  "origin": {
    "channel": "USER_API",
    "producerWorkload": "report-api-prod"
  },
  "scope": {
    "tenantId": "tenant-a",
    "reportId": "report-a-17",
    "action": "report.export",
    "allowedFields": ["title", "amount", "date"],
    "resourceVersion": 12
  },
  "approval": {
    "kind": "POLICY_DECISION",
    "policyVersion": "policy-21",
    "approvedAt": "2026-12-03T02:00:00Z"
  },
  "lifecycle": {
    "state": "PENDING",
    "version": 1,
    "expiresAt": "2026-12-03T03:00:00Z"
  },
  "operationId": "op-export-0184"
}
~~~

Đây là **mẫu minh họa**, không phải chuẩn token và không có nghĩa được copy record này vào queue cho producer khác tùy ý sửa. Các trường quan trọng cần lấy từ nguồn có thẩm quyền: user từ authentication boundary, tenant membership/owner từ identity/resource store, policy từ PDP, operation ID và expiry từ server.

### 5.2. Không lưu credential mạnh khi chỉ cần identity reference

Thông thường job registry cần **tham chiếu đến requester và scope**, không cần refresh token, session cookie hoặc password. Raw token người dùng đưa vào queue hoặc database dài hạn có thể:

- Hết hạn trước khi worker xử lý, dẫn đến workaround bỏ xác minh.
- Có audience khác, bị dùng sai cho nhiều service.
- Bị đọc bởi subscriber/DLQ/operator không nên có quyền người dùng.
- Bị lộ trong log, trace, backup hoặc retry payload.
- Vô tình cấp nhiều quyền hơn job cần nếu bị copy.

Với nghiệp vụ thực sự cần truy cập API khác thay user, cân nhắc **delegated token/exchange có audience, scope, TTL và cách quản lý riêng**, thay vì lưu credential phiên rộng.

### 5.3. Mỗi trường cần provenance và write permission

| Thuộc tính | Nguồn có thẩm quyền | Ai có thể ghi/thay | Sai lầm thường gặp |
|---|---|---|---|
| requestedBy | Session/token server đã xác minh. | API tạo job sau authentication. | Đọc userId từ request body. |
| tenantId | Membership/active tenant đã xác minh + resource metadata. | API/domain workflow. | Tin tenantId từ queue. |
| action | Operation server được định nghĩa. | Domain API. | Client chọn action=admin qua tham số. |
| resourceId/version | Resource store. | Domain job creation. | Tin owner/version từ client. |
| allowedFields | Policy nghiệp vụ. | PDP/domain sau kiểm tra quyền. | Frontend tự đặt fieldSet đầy đủ. |
| expiresAt | Job/grant policy. | Workflow controller. | Để job vô hạn không giới hạn. |
| job state/version | State machine/transaction. | Job ledger theo quyền. | Cho operator sửa raw state tùy ý. |
| operationId | Server tạo và liên kết logical operation. | Job registry hoặc workflow. | Mỗi retry tạo ID mới. |

## 6. Message tối thiểu, registry có thẩm quyền

Một thiết kế thường hiệu quả là **lưu approved job context trong registry**, còn event chỉ mang ID và metadata vận chuyển cần thiết.

~~~json
{
  "type": "ReportExportRequested",
  "schemaVersion": 1,
  "eventId": "evt-job-0184",
  "jobId": "job-0184"
}
~~~

Worker không được tin eventId/jobId chỉ vì chúng có định dạng hợp lệ. Worker phải xác minh kênh được chấp nhận, kiểm tra **job tồn tại, type, state, expiry, version, tenant và scope do server ghi**, cùng chính sách execute.

### 6.1. Lợi ích và đánh đổi

- **Giảm lộ dữ liệu:** message không chứa PII, token hay toàn bộ báo cáo.
- **Giảm giả mạo quyền:** producer khó tự làm một job APPROVED mới nếu chỉ được publish, không được sửa registry.
- **Dễ thu hồi:** job có thể bị CANCELLED/REVOKED ở nguồn có thẩm quyền.
- **Audit rõ:** registry liên kết requester với executor.
- **Đánh đổi:** worker cần đọc registry đáng tin, tăng dependency/độ trễ và yêu cầu chiến lược khi registry lỗi.

Không nên dùng registry làm “nguồn tin cậy” nếu tất cả producer đều có quyền UPDATE mọi row. **Phân quyền ghi registry và trạng thái là điều kiện thiết yếu**.

### 6.2. Không khẳng định message tối thiểu là giải pháp duy nhất

Một số kiến trúc dùng signed envelope hoặc delegated capability chứa scope thay vì truy cập DB registry mỗi lần. Cách này có thể hợp lý nếu thực hiện xác minh chữ ký/MAC, issuer, audience, action, resource, TTL, nonce và thu hồi theo threat model. **Độ tin cậy vẫn đến từ issuer, khóa, quyền phát hành và enforcement**, không đến từ việc JSON có trường signature.

## 7. Phân quyền tại thời điểm tạo job

Ngay lúc ingress nhận yêu cầu, API cần xây **verified requester context** và quyết định user có được khởi tạo operation cụ thể không.

### 7.1. Ví dụ nguy hiểm: tin claims trong body

~~~typescript
// KHÔNG AN TOÀN: caller tự khai cả quyền và phạm vi dữ liệu.
async function createExport(req: HttpRequest) {
  await broker.publish("export-jobs", {
    requestedBy: req.body.userId,
    tenantId: req.body.tenantId,
    reportId: req.body.reportId,
    approved: req.body.approved,
    outputKey: req.body.outputKey
  });
  return { status: 202 };
}
~~~

Ngay cả khi API có middleware xác thực, dữ liệu body vẫn do client kiểm soát. Một user đã login có thể gắn reportId của tenant khác và approved=true.

### 7.2. Ví dụ tốt hơn: xác minh trước khi persist

~~~typescript
type VerifiedPrincipal = Readonly<{
  issuer: string;
  subject: string;
  accountId: string;
  activeTenantId: string;
}>;

async function requestReportExport(
  principal: VerifiedPrincipal,
  input: unknown
) {
  const parsed = exportRequestSchema.parse(input);

  // Metadata owner và version lấy từ nguồn có thẩm quyền.
  const report = await reportRepository.getAuthMetadata(parsed.reportId);
  if (!report) return { status: 404 };

  const decision = await policy.evaluate({
    subject: { issuer: principal.issuer, id: principal.subject },
    accountId: principal.accountId,
    action: "report.export",
    resource: {
      id: report.id,
      tenantId: report.tenantId,
      version: report.version
    },
    context: { activeTenantId: principal.activeTenantId }
  });

  if (decision.effect === "DENY") return { status: 403 };
  if (decision.effect !== "ALLOW") return { status: 503 };

  // Chỉ lưu field set và constraints mà policy thực sự cấp.
  const result = await jobRepository.createWithOutboxTransaction({
    requestedBy: principal,
    jobType: "REPORT_EXPORT",
    tenantId: report.tenantId,
    reportId: report.id,
    resourceVersion: report.version,
    allowedFields: decision.allowedFields,
    policyVersion: decision.policyVersion,
    expiry: approvedJobExpiry(decision),
    operationId: newLogicalOperationId()
  });

  return { status: 202, jobId: result.jobId };
}
~~~

**Mã minh họa, không phải thư viện có thể chạy ngay.** Authentication boundary phải bảo vệ nguồn VerifiedPrincipal; schema cần giới hạn kích thước/giá trị; repository có transaction/outbox phù hợp; phải xử lý lỗi/TOCTOU và quota. Nếu một field mask bắt buộc không được hỗ trợ, **không tạo job rồi mặc định xuất toàn bộ**.

### 7.3. Tạo job là một side effect có quyền

Một endpoint trả 202 không có nghĩa authorization đã được xử lý đúng. Test cần chứng minh user không có quyền **không để lại job được chạy, outbox event, file, provider call hay notification nhạy cảm**, kể cả khi lỗi xảy ra giữa các bước.

## 8. Identity của producer và bảo vệ điểm publish

Producer không đồng nghĩa requester. Một API có thể nhận user token của Alice, nhưng broker thường xác thực **API workload identity** khi publish.

### 8.1. ACL cần hẹp

- Chỉ producer được duyệt mới publish tới topic nhạy cảm.
- Quyền publish khác quyền subscribe/read/DLQ/replay/admin.
- Không dùng một credential broker admin cho mọi API, plugin và job.
- Hạn chế khả năng tạo topic, đổi ACL hoặc sửa retention.
- Bảo vệ transport và xác minh danh tính broker/client theo chính sách.
- Rotate/thu hồi secret/certificate cho từng workload, không dùng chung quá lâu.

### 8.2. Broker ACL không thay authorization nghiệp vụ

Một producer được cấp publish có thể bị lỗi hoặc bị chiếm, gửi jobId của tenant khác, event giả hoặc hàng triệu event. Consumer phải **kiểm tra registry/state, quota và quyền thực thi**, dù message đến qua kết nối broker có TLS/mTLS.

### 8.3. Provenance của event

Nếu cần biết producer ban đầu, hãy thiết kế nguồn chứng cứ không dễ sửa. Một chuỗi producerName trong payload không phải bằng chứng. Hệ thống có thể dựa vào publisher ACL và registry/outbox tin cậy, hoặc envelope được ký/MAC theo kênh phù hợp. Phải ghi **điều gì được xác minh và điều gì vẫn là thuộc tính do producer tự khai**.

## 9. Identity của worker và quyền kỹ thuật tối thiểu

Worker chạy với **workload principal** riêng, không mượn session của requester. Một worker được phép thực thi export theo job có thể cần đọc một nhóm bảng và ghi file vào prefix output, nhưng không cần quyền thay role, ký thanh toán hoặc đọc mọi bí mật.

| Năng lực | Export worker nên có | Không nên mặc nhiên có |
|---|---|---|
| Queue | Consume đúng topic export, ack/retry theo policy. | Publish mọi topic nhạy cảm hoặc sửa broker ACL. |
| Job registry | Read job/approved scope, transition state có điều kiện. | Rewrite requester, approvals, tenant hoặc policy tùy ý. |
| Database | Read những dữ liệu/phạm vi cần xuất. | DB superuser, sửa role hoặc đọc payment secret. |
| Storage | Write/read output của job trong namespace riêng. | Delete bucket chung hoặc đọc mọi private object. |
| KMS | Operation/key cần cho export nếu có. | Sign payment hoặc decrypt mọi key. |
| Audit | Append metadata theo schema. | Xóa/sửa log và backup. |
| Control plane | Không cần đa số quyền quản trị. | Tự cấp IAM admin, thay certificate trust hoặc deploy mã tùy ý. |

### 9.1. Runtime identity có thể bị chiếm

Một kiểm tra quyền nghiệp vụ đúng ở worker không tự giảm hậu quả nếu attacker thực thi mã với credential DB admin. Do đó cần kết hợp **workload IAM/DB role, network/egress segmentation, secret isolation và giới hạn resource**.

### 9.2. Không giữ user token chỉ để dễ gọi downstream

Worker chỉ nên nhận **approved job context** hoặc delegated token có scope/audience riêng nếu thật sự cần gọi API bên ngoài thay người dùng. Không nên lưu refresh token của người dùng vào message hoặc truyền cookie phiên qua nhiều service.

### 9.3. Workload identity không tự giải quyết object-level auth

mTLS chứng minh service là export-worker-prod trong một miền tin cậy, nhưng service đó vẫn có thể nhận input sai tenant. Worker cần kiểm chứng **job phù hợp loại operation, tài nguyên, policy, version, recipient và quyền dữ liệu**.

## 10. Phân quyền lại tại thời điểm thực thi

Trong asynchronous workflow, chính sách tạo job và chính sách chạy job có thể khác nhau. Cần chọn rõ **mô hình thời gian**, không để worker tự suy đoán.

### 10.1. Hai mô hình thường gặp

| Mô hình | Ý nghĩa | Phù hợp khi | Rủi ro cần xử lý |
|---|---|---|---|
| **Re-evaluate at execution** | Worker kiểm tra quyền requester và state hiện tại khi chạy. | Hành động nhạy cảm, yêu cầu thu hồi gần tức thời. | Phụ thuộc IdP/PDP/PIP, quyền thay đổi làm job bị hủy. |
| **Time-bounded approved grant** | Job lưu scope/expiry đã duyệt và có thể thực hiện theo grant đó. | Công việc đã cam kết, workflow dài, business approval độc lập. | Grant cũ tồn tại sau thay role; cần giới hạn, revoke, audit. |

Hai mô hình có thể kết hợp: job cần grant được phê duyệt **và** trạng thái hiện tại phù hợp; một số action phải recheck membership, những action khác tuân theo phê duyệt đã phát hành. Cách chọn phải được ghi trong ADR theo rủi ro và nghĩa vụ nghiệp vụ.

### 10.2. Điều kiện chạy một job

Một worker có thể cần kiểm tra đồng thời:

1. Message có cấu trúc hợp lệ, đến qua tuyến được cho phép.
2. JobId tồn tại trong registry có thẩm quyền.
3. Job type thuộc nhiệm vụ của worker.
4. State có thể chuyển từ PENDING/RETRYABLE sang RUNNING.
5. Job chưa hết hạn và chưa CANCELLED/REVOKED.
6. Actor/tenant/resource/action/field set có nguồn server-side và không bị sửa trái phép.
7. Approval/step-up/separation of duties còn có hiệu lực theo mô hình đã chọn.
8. Policy hiện tại được đánh giá lại nếu quy định yêu cầu.
9. Resource version/state phù hợp hoặc điều kiện thay đổi được xử lý.
10. Logical operation chưa được hoàn tất, hoặc retry theo semantics idempotency.
11. Worker principal có permission kỹ thuật tối thiểu.
12. Output destination/recipient thuộc approved scope.

Nếu policy trả **INDETERMINATE** hoặc thiếu metadata cần cho quyền, không được coi như ALLOW. Retry tạm thời có giới hạn hoặc đánh dấu blocked theo contract.

## 11. Consumer an toàn: kiểm tra danh tính và trạng thái

Ví dụ worker không nhận nguyên user token mà chỉ nhận jobId:

~~~typescript
async function handleExportDelivery(
  rawMessage: unknown,
  transport: VerifiedDeliveryContext
) {
  const event = exportEventSchema.parse(rawMessage);

  // VerifiedDeliveryContext phải có nguồn do adapter/broker
  // thực sự bảo vệ. Không tin producerId tự khai trong JSON.
  if (!allowedExportRoutes.has(transport.routeId)) {
    return quarantine("UNEXPECTED_ROUTE");
  }

  const job = await jobRegistry.get(event.jobId);
  if (!job || job.type !== "REPORT_EXPORT") {
    return quarantine("UNKNOWN_OR_WRONG_JOB");
  }
  if (job.state === "COMPLETED") return ackAsDuplicate();
  if (job.state === "REVOKED" || job.state === "CANCELLED") {
    return rejectWithoutSideEffect();
  }

  const decision = await executionPolicy.evaluate({
    requester: job.requestedBy,
    executor: transport.workerIdentity,
    action: job.scope.action,
    tenantId: job.scope.tenantId,
    resourceId: job.scope.reportId,
    resourceVersion: job.scope.resourceVersion,
    approval: job.approval,
    jobExpiry: job.expiresAt
  });
  if (decision === "DENY") return rejectWithoutSideEffect();
  if (decision !== "ALLOW") return boundedRetryOrBlock();

  const reservation = await jobLedger.reserveOnce({
    jobId: job.id,
    expectedVersion: job.version,
    operationId: job.operationId
  });
  if (reservation.kind === "ALREADY_DONE") return ackAsDuplicate();
  if (reservation.kind !== "RESERVED") return boundedRetryOrBlock();

  // Chỉ dùng scope server-side sau khi đã được xác minh.
  const rows = await scopedReportReader.read({
    reportId: job.scope.reportId,
    tenantId: job.scope.tenantId,
    fields: job.scope.allowedFields,
    resourceVersion: job.scope.resourceVersion
  });
  await privateOutputStore.writeForJob(job, rows);
  await jobLedger.recordCompleted(reservation);
  return ackDelivery();
}
~~~

**Đây là pseudocode hướng dẫn**, không phải triển khai hoàn chỉnh. Các helper được giả định có quyền và semantics rõ. Thực tế cần xử lý crash sau khi ghi file nhưng trước recordCompleted, concurrent deliveries, obligations, data masking, object cleanup, audit failure và transaction boundaries. **Một trạng thái RESERVE trong DB không tự bao trùm external side effect**; muốn chống duplicate cần cơ chế idempotency/đối soát thích hợp ở đích.

### 11.1. VerifiedDeliveryContext không thể chỉ là kiểu TypeScript

Nếu dữ liệu được parse từ payload rồi cast thành VerifiedDeliveryContext, tên kiểu không tạo bằng chứng. Adapter phải xác minh endpoint/broker/workload hoặc nguồn job phù hợp; quyền route/topic ở hạ tầng phải thật sự được áp dụng.

### 11.2. Tách lỗi quyền và lỗi vận hành

- **DENY/CANCELLED/REVOKED:** không làm action, ghi outcome phù hợp.
- **BAD_MESSAGE/UNKNOWN_JOB:** quarantine hoặc reject có kiểm soát, không retry vô hạn.
- **PDP_UNAVAILABLE:** không cấp quyền, retry giới hạn khi có khả năng hồi phục.
- **CONFLICT/STALE_VERSION:** đánh giá lại state; không dùng ALLOW cũ cho resource đã đổi.
- **UNKNOWN_EXTERNAL_OUTCOME:** đối soát trước khi retry hành động có side effect.

Việc trả ack/nack cần được thiết kế theo broker, nhưng **không được biến retry thành đường bỏ authorization**.

## 12. Bảo vệ state machine và concurrency

Các job có thể được nhận đồng thời bởi nhiều worker; cùng một job có thể được giao lặp hoặc đến sai thứ tự. **Đóng gói state in-memory không đủ để bảo vệ thao tác phân tán**.

### 12.1. Transition có điều kiện

~~~sql
-- Pseudocode SQL: dựa trên transaction/locking semantics của DB.
UPDATE export_jobs
SET state = 'RUNNING',
    version = version + 1,
    executor_id = :verified_workload_id
WHERE id = :job_id
  AND tenant_id = :approved_tenant_id
  AND state IN ('PENDING', 'RETRYABLE')
  AND version = :expected_version
  AND expires_at > CURRENT_TIMESTAMP;

-- Nếu số dòng được cập nhật khác 1:
-- Không tự coi là sở hữu job hoặc được phép tạo output.
~~~

Câu lệnh này **không thay quyền requester hoặc policy nghiệp vụ**. Nó chỉ bảo vệ một phần chuyển trạng thái khỏi race, cần kết hợp authorization và cơ chế unique/idempotency phù hợp.

### 12.2. Một logical operation xuyên retry

Định nghĩa operationId ổn định qua retry. Ví dụ refund/transfer cần idempotency key do server gắn với **một yêu cầu nghiệp vụ đã duyệt**, không tạo khóa mới khi broker redeliver. Tùy provider, idempotency có giới hạn về thời gian và phạm vi, nên phải hiểu contract thực tế và có quy trình đối soát khi timeout.

### 12.3. TOCTOU và thay đổi quyền

Check ở thời điểm T1 và dùng ở T2 có thể khác: report chuyển tenant, invoice được đóng sổ, amount được sửa hoặc user rời tổ chức. Job context nên gắn **resource ID/version hoặc snapshot được phê duyệt**, kèm rule kiểm tra state ở thời điểm side effect. Không dùng quyết định ALLOW của resource version 1 để thực hiện action trên version 2 nếu điều kiện đã thay đổi có ảnh hưởng quyền.

## 13. Retry, redelivery và replay không tạo danh tính mới

**Retry** không phải một request mới đã được user phê duyệt. Khi job được phát lại:

- Requester gốc không thay đổi chỉ vì một operator bấm Replay.
- Executor có thể thay đổi từ worker W1 sang W2; phải audit đúng.
- Producer/replayer hiện tại cũng cần được ghi nhận.
- Operation ID và scope không được bị tự ý mở rộng.
- Nếu job hết hạn hoặc bị hủy, retry không tự làm nó trở lại APPROVED.
- Bất kỳ đường bypass policy nào cũng cần một workflow phê duyệt đặc quyền riêng, không chỉ cờ force=true.

### 13.1. Dead-letter queue là một trust boundary

DLQ thường cho phép người vận hành xem và phát lại message. Cần tách quyền **read, inspect, edit, replay, purge**; hạn chế ai sửa payload và ai gửi tới topic sản xuất. Nếu UI replay cho chọn requesterId hoặc tenant tùy ý, đó có thể là một API leo quyền trá hình.

### 13.2. Manual retry phải có actor phụ

Record có thể ghi:

~~~json
{
  "jobId": "job-0184",
  "requestedBy": "issuer/subject-user-42",
  "replayedBy": "operator-17",
  "replayReason": "retry-after-provider-outage",
  "replayApprovalId": "approval-98",
  "attempt": 4,
  "operationId": "op-export-0184"
}
~~~

Đừng thay requestedBy thành operator-17, cũng đừng ẩn danh tính operator. **Requester và replay actor cùng tồn tại**; operator có quyền kích hoạt lại không tự có quyền xuất dữ liệu khác ngoài scope ban đầu.

## 14. Scheduled jobs và system-initiated workflows

Không phải công việc nào cũng được bắt đầu bởi user. Cron job, automation, retention process, data reconciliation hoặc một rule engine có thể chạy mà không có human requester tại thời điểm thực thi.

### 14.1. System principal cần được định nghĩa rõ

Một scheduled report có thể có:

- **Owner:** tổ chức/tenant hoặc người đã cấu hình schedule.
- **Schedule identity:** schedule-tenant-a-report-7.
- **Scheduler workload:** scheduler-prod xác thực ở broker.
- **Execution worker:** export-worker-prod.
- **Approved scope:** resource, field set, recipients, quota và khoảng thời gian.
- **Activation policy:** khi owner rời tenant, schedule còn chạy không?
- **Revalidation policy:** kiểm tra role/tenant hiện tại hoặc grant độc lập có expiry.

Gắn requestedBy="system" cho mọi job làm mất ngữ cảnh và khiến system account trở thành “quyền không giới hạn”. Dùng **named automation principal** hoặc schedule record có provenance/owner hợp lệ.

### 14.2. Quyền thiết lập khác quyền chạy

User có thể được phép tạo một schedule gửi báo cáo hằng tuần nhưng không được thay người nhận thành email bên ngoài. Scheduler được phép kích hoạt đúng schedule, không được tự mở rộng phạm vi file hoặc recipient. Chính sách cần xét **quyền tạo, sửa, xóa, tạm dừng và thực thi** riêng.

### 14.3. Bỏ qua user bị vô hiệu hóa là một quyết định có rủi ro

Một workflow có thể theo quyền của tenant thay vì user đã tạo lịch. Điều này không mặc nhiên sai, nhưng phải ghi rõ **owner tổ chức, approval, SLA revoke và cách chuyển giao trách nhiệm**. Không dùng “scheduled job” làm lý do tránh kiểm tra quyền.

## 15. Webhook, partner events và identity phi con người

Một partner được xác thực có thể phát sự kiện tới nền tảng. Cần tách:

- **Provider identity:** bên gửi có chữ ký/MAC hợp lệ theo giao thức.
- **Provider account/merchant mapping:** event thuộc tài khoản đối tác nào?
- **Business resource:** payment/order nào của tenant nào?
- **Authorized workflow:** sự kiện có được phép kích hoạt side effect nào không?
- **Idempotency:** event ID đã được xử lý chưa?
- **Freshness:** timestamp/state có còn phù hợp không?

### 15.1. Chữ ký đúng không chứng minh quyền trên mọi resource

Webhook có chữ ký đúng có thể mang paymentRef không thuộc merchant của bạn hoặc một event cũ từng bị xử lý. Bên nhận cần xác minh mapping từ hệ thống có thẩm quyền, trạng thái nghiệp vụ và chống replay, không tin tenantId hoặc approved=true trong payload.

### 15.2. Webhook nên tạo state transition đã xác minh

Ví dụ workflow:

~~~mermaid
sequenceDiagram
    participant V as External provider
    participant H as Webhook receiver
    participant R as Payment registry
    participant Q as Outbox / broker
    participant W as Privileged worker
    V->>H: Signed event
    H->>H: Verify source, allowed type, freshness
    H->>R: Resolve merchant/payment + state
    alt valid mapping and transition
      H->>R: Persist verified event idempotently
      R->>Q: Publish trusted event reference
      Q->>W: Deliver event ID
      W->>R: Load authoritative event and state
      W->>W: Apply business authorization/invariant
    else invalid or mismatched
      H-->>V: Rejected or no-op per provider contract
    end
~~~

Không được coi message từ webhook là user session hoặc quyền admin. **Một partner identity chỉ có những năng lực tích hợp đã được cấp**.

## 16. Fan-out, fan-in và identity theo từng nhánh

Một job có thể chia thành nhiều child tasks: lấy dữ liệu, tạo PDF, tạo CSV, gửi email, cập nhật search index. Nếu một child worker sử dụng quyền rộng của parent mà không giữ scope, việc fan-out có thể làm **leo quyền qua chuỗi ủy thác**.

### 16.1. Parent context không đồng nghĩa child có mọi quyền

Ví dụ job parent được quyền xuất report A-17 thành PDF, child render chỉ cần đọc dữ liệu đã giảm độ nhạy, child notify chỉ cần email recipient và trạng thái. Child notify không nên nhận documentBody hoặc DB admin client.

### 16.2. Scope attenuation: quyền con không lớn hơn quyền cha

Một nguyên tắc thiết kế phù hợp là **child capability/scope không rộng hơn phần được giao từ parent**, trừ khi có phê duyệt mới rõ ràng. Có thể lưu:

~~~json
{
  "childJobId": "job-0184-notify",
  "parentJobId": "job-0184",
  "jobType": "SEND_NOTIFICATION",
  "scope": {
    "tenantId": "tenant-a",
    "recipientGroupId": "approved-recipients-7",
    "allowedPayload": ["jobStatus", "downloadPortalLink"]
  },
  "requestedByRef": "job-0184/requester",
  "operationId": "op-notify-0184"
}
~~~

Child không được dùng parent report export ALLOW như quyền gửi toàn bộ dữ liệu cho bất kỳ địa chỉ email nào.

### 16.3. Fan-in và kiểm tra nguồn

Khi aggregator thu kết quả từ nhiều child, nó cần xác minh **child identity, job linkage, đúng version/scope và integrity** trước khi kết hợp hoặc phát file. Một child bị chiếm không được biến kết quả của mình thành dữ liệu đã được duyệt của tenant khác.

## 17. Saga và workflow dài nhiều bước

Một saga có thể trải qua reservation, payment, fulfillment và compensation trên các service độc lập. Không có transaction DB duy nhất bao trùm mọi side effect, nên phải mô tả identity ở từng bước và sự kiện bù trừ.

### 17.1. Actor của lệnh gốc khác executor của từng bước

- Order requester: user A đặt hàng.
- Payment step: payment service P xác minh order/payment state và quyền charge.
- Fulfillment step: warehouse service F xác minh order đã thanh toán.
- Compensation step: workflow controller yêu cầu hoàn tiền/giải phóng hàng khi lỗi.
- Manual intervention: operator O có quyền cụ thể với saga này.

Một compensation có thể sử dụng quyền nghiệp vụ khác action ban đầu; không nên gộp cả hai dưới quyền doPaymentAnything().

### 17.2. Chống confused deputy trong saga

Một fulfillment event không nên khiến payment-signer ký payload bất kỳ. Mỗi step có **operation type, resource, parent workflow, version, issuer, identity và allowed state transition** được kiểm chứng. Nếu bước A thất bại nhưng message thành công cũ tới muộn, step B phải phát hiện trạng thái không phù hợp.

### 17.3. Quyền của compensation

Hoàn trả/rollback có thể là hành động nhạy cảm hơn action tạo. Cần ghi điều kiện được tự động bù trừ, giới hạn tiền, approval nếu vượt ngưỡng, idempotency, audit và xử lý UNKNOWN_OUTCOME. **Không mặc định quyền tạo order cũng là quyền refund không giới hạn**.

## 18. Delegation và token exchange trong asynchronous workflow

Có tình huống worker thật sự cần gọi một API **thay mặt** user. Thiết kế nên phân biệt **delegated authority** với việc copy user token.

### 18.1. Lựa chọn chính

| Cách | Ý tưởng | Ưu điểm | Rủi ro cần giải quyết |
|---|---|---|---|
| **Job registry + workload identity** | Worker dùng quyền service hạn chế, registry giữ actor/scope đã duyệt. | Không giữ token user; dễ audit/revoke job. | Phải bảo vệ registry và policy ở worker. |
| **Delegated short-lived access token** | Authorization service cấp token giới hạn audience, action, resource và hạn. | Downstream có thể xác minh delegation. | Key/issuer/revoke, TTL khi job trì hoãn. |
| **Signed/MACed job capability** | Payload chứa scope được issuer tin cậy cấp. | Có thể giảm lookup khi xác minh được. | Revocation, replay, compromise của issuer/secret. |
| **User credential forwarding** | Worker giữ access/refresh token gốc. | Có vẻ dễ triển khai ban đầu. | Sai audience, lộ token, hạn không phù hợp, quyền quá rộng. |

Không có một lựa chọn duy nhất đúng cho mọi hệ thống. Nhưng **cách cuối thường mang rủi ro đáng kể** và cần lý do đặc biệt cùng kiểm soát nếu bắt buộc.

### 18.2. Token exchange phải được kiểm tra theo giao thức thực tế

Nếu dùng OAuth token exchange hoặc cơ chế tương đương, cần cấu hình chính xác issuer, audience, delegated subject, actor, scope, token type, expiry và policy của authorization server. Không xem trường onBehalfOf do caller tự gửi là một token delegation hợp lệ.

### 18.3. Grant không phải identity

Một capability đã ký có thể trao quyền cho holder phù hợp contract mà không chứng minh holder là human user gốc. Phải biết mô hình đó có chấp nhận **bearer transfer** hay cần binding vào workload identity/device/operation. Không dùng capability như một user identity mới khi audit.

## 19. Thu hồi quyền và thay đổi trạng thái theo thời gian

Revocation trong async workflow có nhiều đối tượng khác nhau:

- Tài khoản user bị disable.
- User rời tenant hoặc bị gỡ role.
- Session/access token bị revoke/hết hạn.
- Approved job/grant bị hủy hoặc hết TTL.
- Resource chuyển owner, tenant hoặc classification.
- Worker credential/service account bị rotate hoặc disable.
- Presigned URL đã cấp cho file vẫn có TTL riêng.
- Schedule và child jobs vẫn có thể chờ chạy.
- Cache policy/membership còn stale.

### 19.1. Định nghĩa SLA về hiệu lực thu hồi

“Revoke ngay” cần giải thích **ngay ở lớp nào**. Một số hệ thống cần kiểm tra membership trực tiếp ở điểm download; một số chấp nhận access token có TTL ngắn; một số job đã được duyệt có thể được hoàn thành theo cam kết. Phải ghi thời gian hiệu lực, ngoại lệ và khả năng vô hiệu hóa từng credential/grant.

### 19.2. Ma trận thời điểm

| Sự kiện | Lúc tạo job | Lúc worker execute | Lúc phát file | Lúc download |
|---|---|---|---|---|
| User bị gỡ role | Không tạo job mới. | Recheck hoặc xử lý theo approved grant policy. | Không gửi cho recipient ngoài phạm vi. | Xác minh quyền theo chính sách hiện tại/TTL. |
| Resource chuyển tenant | Metadata và version phải đúng. | State/version guard và đánh giá lại theo rule. | Không ghi nhầm namespace tenant. | Không cấp link tài nguyên ngoài quyền. |
| Job bị CANCELLED | Không publish thêm. | Không reserve/execute job đã hủy. | Dọn file theo workflow. | Từ chối cấp URL mới. |
| Worker credential bị disable | API không dựa vào credential đó. | Kênh/DB/IAM từ chối executor cũ. | Các worker mới có scope tương ứng. | Không ảnh hưởng nhầm human identity. |
| Policy service lỗi | Không tạo job nhạy cảm không xác định. | Không fail-open. | Không phát dữ liệu thiếu quyết định. | Không bỏ PEP do outage. |

### 19.3. Đừng hứa thu hồi presigned URL tức thời

URL ký sẵn thường là bearer capability có phạm vi và TTL; việc user mất quyền trong ứng dụng **không tự bảo đảm** URL phát trước đó ngừng hoạt động ngay. Có thể dùng download broker hoặc cơ chế revoke/object/key lifecycle phù hợp nếu yêu cầu mạnh hơn.

## 20. Isolation giữa các tenant và các request trong worker pool

Một worker có thể xử lý jobs liên tiếp thuộc tenant khác nhau. Nếu có **mutable global context** như currentTenant hoặc currentUser, request sau có thể thừa hưởng identity của request trước.

### 20.1. Nguy cơ context leakage

~~~text
Worker nhận job A:
  setGlobalTenant("tenant-a")
  mở DB connection với tenant session context A
  lỗi trước khi cleanup

Worker nhận job B:
  code không đặt lại context ở một nhánh error/retry
  DB query dùng session context A
  file hoặc cache có thể chứa dữ liệu A trong output của B
~~~

Nguy cơ thực tế tùy DB driver, RLS, pool và cách quản lý context. **Không suy rằng mọi connection pool đều gặp lỗi**, nhưng phải xác định cách set/reset và kiểm tra lỗi/đồng thời.

### 20.2. Hướng thiết kế

- Truyền verified job scope theo **invocation**, không dùng biến global giữa tenant.
- Dùng transaction-scoped context hoặc reset session/connection phù hợp.
- Database role/RLS hoặc ràng buộc query theo tenant từ nguồn có thẩm quyền.
- Không dùng cache key chỉ theo resourceId nếu quyền phụ thuộc subject/tenant.
- Xóa/giới hạn temporary files và buffers sau mỗi job.
- Không log nguyên job record chứa thông tin nhạy cảm.
- Kiểm thử xen kẽ tenant A/B, retry, crash và xử lý đồng thời.

### 20.3. Least privilege trong multi-tenant worker

Nếu một worker buộc phải truy cập dữ liệu của nhiều tenant theo job, vẫn nên giới hạn bảng, operation, network, object prefix và các trường nhạy cảm; thực thi policy theo từng job. Khi mức rủi ro cao, cân nhắc **worker pool riêng theo tenant hoặc security domain** để giảm blast radius, cân bằng với chi phí vận hành.

## 21. Identity ở điểm nhận kết quả và thông báo

Worker hoàn tất file không có nghĩa **người yêu cầu ban đầu luôn được tải file tại mọi thời điểm**. Result consumption là một trust boundary mới.

### 21.1. Download broker

Một API tải cần:

1. Xác thực người đang tải theo session/token phù hợp.
2. Xác minh job ownership/tenant và trạng thái output.
3. Kiểm tra quyền download theo policy hiện tại hoặc grant đã công bố.
4. Ràng buộc file với đúng job, tenant và object version.
5. Chỉ cấp file/URL đã hạn chế method/object/TTL.
6. Giảm khả năng URL lộ qua log, referrer, analytics và email.
7. Ghi audit người tải thực và outcome, không chỉ người tạo job.

### 21.2. Notification không tự đồng nghĩa quyền nhận file

Một email thông báo “báo cáo đã sẵn sàng” có thể chỉ cần metadata tối thiểu và link tới portal có login. Nếu gửi PDF/CSV đính kèm, bên nhận có thể giữ bản sao ngoài hệ thống; phải kiểm tra email recipient và **quyền chia sẻ dữ liệu** riêng. Không cho child notification job chọn email bất kỳ chỉ vì parent export job đã được phê duyệt.

### 21.3. Object storage IAM và signed URL

Storage có quyền workload riêng; một object key không tự chứng minh user được tải. Bucket private-by-default, scoped IAM/prefix, ownership metadata, download broker và TTL/rotation được xem xét theo threat model. Nếu file lưu cho nhiều tenant trong cùng bucket, tránh dùng path do message tự khai.

## 22. Audit và identity lineage xuyên nhiều service

Một workflow an toàn phải giải thích được đường nhân quả từ **requester → approval → job → message → executor → side effect → recipient**.

### 22.1. Audit nên có những trường nào?

~~~json
{
  "eventType": "EXPORT_JOB_COMPLETED",
  "workflowId": "wf-0184",
  "jobId": "job-0184",
  "operationId": "op-export-0184",
  "requester": {
    "issuer": "https://login.example.test",
    "subjectRef": "user-ref-42",
    "tenantRef": "tenant-a"
  },
  "approverRef": "policy-approval-731",
  "producerWorkload": "report-api-prod",
  "executorWorkload": "export-worker-prod",
  "replayActorRef": null,
  "action": "report.export",
  "resourceRef": "report-a-17",
  "policyVersion": "policy-21",
  "outcome": "COMPLETED"
}
~~~

Không cần ghi raw access token, refresh token, session cookie, toàn bộ report, private key hoặc presigned URL. Tùy chính sách, các identifier cũng là metadata nhạy cảm và cần ACL/retention/redaction thích hợp.

### 22.2. Correlation ID không phải authorization

Trace ID/jobId giúp theo dõi luồng, nhưng biết một ID không có nghĩa người gọi được xem audit hoặc file của job. Một công cụ support tra cứu job theo ID cần xác thực và phân quyền riêng.

### 22.3. Log executor không thể thay actor

Nếu chỉ ghi worker principal, không thể xác định user, schedule hay partner đã tạo yêu cầu. Ngược lại, nếu chỉ ghi userId mà không có executor, khó điều tra credential bị lộ hoặc lỗi worker. **Cả hai có ý nghĩa bảo mật khác nhau**.

### 22.4. Audit phải chống bị sửa bởi workload bị chiếm

Worker có thể được phép append security events nhưng không nên có quyền xóa/đổi retention cho toàn bộ audit, đặc biệt với payment, role administration và dữ liệu nhạy cảm. Cân nhắc kênh lưu tách quyền, phát hiện thiếu log và xử lý khi audit sink unavailable theo mức rủi ro.

## 23. Case study xuyên suốt: export báo cáo và xử lý hoàn tiền

Giả sử SaaS có tenant A/B. User Alice thuộc A, được phép export report A-17. User Bob thuộc B, có quyền report B-93. Payment webhook từ provider có thể kích hoạt một refund review. Một DLQ tool cho operator replay job lỗi, worker export dùng DB role riêng và lưu file private.

### 23.1. Kiến trúc ban đầu

~~~mermaid
flowchart TD
    U["User A"]
    API["API: login"]
    Q["Shared queue: raw userId, tenantId, approved"]
    W["Generic worker: shared admin identity"]
    DB[("All-tenant DB")]
    OUT[("Shared bucket")]
    OP["Operator replay tool"]
    V["Partner webhook"]
    U --> API --> Q --> W
    OP --> Q
    V --> Q
    W --> DB
    W --> OUT
~~~

**Các lỗ hổng có thể có:**

- API dùng tenantId từ request mà không kiểm tra resource ownership.
- Producer khác có quyền publish vào queue và giả approved=true.
- Worker dùng chung admin role nên một bypass có thể ảnh hưởng toàn bộ tenant.
- DLQ replay cho sửa payload và gắn userId tùy ý.
- Webhook đúng chữ ký nhưng mapping payment không khớp tenant.
- Result URL chứa object key dễ bị gửi sai người.
- Audit chỉ ghi worker, không ghi actor và replay operator.
- Role bị thu hồi nhưng job cũ không có expiry/revocation policy.

### 23.2. Thiết kế có identity chain rõ

~~~mermaid
flowchart TD
    U["Human Alice / Bob"]
    V["Signed partner webhook"]
    O["Authenticated operator"]
    subgraph ING["B1: ingress identities"]
      G["Gateway: verify issuer, audience, session"]
      WH["Webhook receiver: source + account mapping"]
    end
    subgraph CTRL["B2: business authority"]
      API["Report API: authz requester/resource"]
      P["Policy + tenant membership"]
      REG[("Approved job registry + outbox")]
      RP["Replay control: scoped authorization"]
    end
    subgraph ASYNC["B3: asynchronous execution"]
      Q["Broker: producer/consumer ACL"]
      W["Export worker: distinct workload identity"]
    end
    subgraph DATA["B4: data plane and output"]
      DB[("Scoped DB role")]
      OBJ[("Private job output")]
      DL["Download broker: current user authorization"]
    end
    AUD[("Protected audit: actor/executor/operation")]
    U --> G --> API
    V --> WH --> REG
    O --> RP --> REG
    API --> P
    API --> REG
    REG --> Q --> W
    W --> REG
    W --> P
    W --> DB
    W --> OBJ
    U --> DL
    DL --> P
    DL --> OBJ
    API --> AUD
    RP --> AUD
    W --> AUD
    DL --> AUD
~~~

**Sơ đồ là mô hình thiết kế**, không phải bằng chứng broker thực sự có ACL đúng, DB không có bypass role hay API backend không có đường trực tiếp. Các điều đó cần được kiểm tra ở triển khai.

### 23.3. Quyền cho từng thành phần

| Principal | Được làm | Không được làm |
|---|---|---|
| Alice (human) | Tạo job export A-17 theo quyền được cấp. | Export report B-93 hoặc sửa job approved scope. |
| Report API (workload) | Xác minh user, ghi approved job/outbox. | Dùng payment KMS key hoặc tự cấp admin role. |
| Export dispatcher | Publish event từ outbox đúng nguồn. | Tạo approval/tenant scope mới tùy ý. |
| Export worker | Đọc job đã duyệt, truy vấn được cấp, ghi output riêng. | Đọc mọi secret hoặc chạy arbitrary SQL theo payload. |
| Webhook receiver | Xác minh provider event/mapping, ghi state đủ điều kiện. | Coi webhook là quyền user admin. |
| Operator | Replay đúng job thuộc scope và có lý do. | Đổi requester/resource hoặc bỏ qua policy. |
| Download broker | Cấp output theo quyền người tải. | Phát URL private cho người ngoài tenant. |
| CI/CD deployer | Deploy thành phần trong phạm vi đã duyệt. | Tự thay IAM/trust roots không kiểm soát. |

### 23.4. Workflow approval nhạy cảm hơn export

Với refund, có thể cần một requester khởi tạo và một approver độc lập theo separation of duties. Job phải giữ **hai identity có nguồn xác minh**, số tiền, currency, payment version và approval reference. Worker không được lấy một access token admin hoặc message approved=true làm bằng chứng; cần kiểm tra approval record/limits và state ngay trước side effect.

### 23.5. Nhánh lỗi khó nhất: unknown outcome

Payment provider có thể hoàn tiền thành công nhưng worker mất kết nối trước khi ghi ledger. Retry bằng operation ID mới gây nguy cơ hoàn nhiều lần. Identity chain phải giữ cùng **logical operation**, worker mới không được coi là requester mới và cần đối soát trước retry. Đây là nơi identity, idempotency và transaction semantics gặp nhau.

## 24. Ma trận kiểm thử identity trong asynchronous workflow

Thử trong môi trường và phạm vi được cấp phép với tenant/user/workload test. Đừng kiểm thử trên dữ liệu hoặc tài khoản thực ngoài quyền. Mỗi test cần kết quả đo ở **registry, queue, worker, DB/storage/provider và audit**, không chỉ response HTTP.

| ID | Tình huống | Tiêu chí đạt |
|---|---|---|
| **AW-01** | Client gửi requestedBy=admin trong body tạo job. | Requester trong registry chỉ lấy từ authenticated principal. |
| **AW-02** | Client tự đổi tenantId thành tenant B. | Không tạo job ngoài tenant/resource được cấp. |
| **AW-03** | Token đúng chữ ký nhưng sai issuer/audience. | Không authenticate để tạo job. |
| **AW-04** | User A yêu cầu export report B-93. | DENY, không có job thực thi hoặc output trái quyền. |
| **AW-05** | User A thuộc tenant A nhưng không được export A-17. | Kiểm tra action khác read và kiểm tra object. |
| **AW-06** | Client tự chọn allowedFields=all hoặc outputKey của B. | Scope/output do server/policy quyết định. |
| **AW-07** | Producer không được cấp publish topic. | Broker/ingress chặn và không side effect. |
| **AW-08** | Producer hợp lệ gửi jobId không tồn tại. | Worker reject/quarantine, không truy cập dữ liệu. |
| **AW-09** | Producer gửi approved=true và userId=admin. | Worker không tin các trường tự khai. |
| **AW-10** | JobId thuộc loại REFUND tới export worker. | Không được execute bởi sai worker type. |
| **AW-11** | Job bị CANCELLED/REVOKED trước execute. | Không reserve hoặc chạy protected action. |
| **AW-12** | Job hết expiry hoặc approval không hợp lệ. | Không được chạy; không fail-open. |
| **AW-13** | Resource chuyển tenant/version sau job creation. | State/version guard hoặc re-evaluation chặn sai scope. |
| **AW-14** | User bị gỡ khỏi tenant khi job đang chờ. | Hành vi đúng revoke policy đã công bố. |
| **AW-15** | PDP/registry unavailable khi worker chạy. | Không biến tình trạng không rõ thành ALLOW. |
| **AW-16** | Worker mTLS hợp lệ nhưng không có quyền report này. | Operation/resource authorization vẫn từ chối. |
| **AW-17** | Worker dùng DB role thực để đọc bảng ngoài phạm vi. | DB/IAM chặn độc lập tương đối. |
| **AW-18** | Worker thử ghi output vào object/prefix tenant B. | Storage policy chặn. |
| **AW-19** | Broker gửi lại cùng eventId/jobId. | Idempotency không tạo logical side effect trùng. |
| **AW-20** | Hai worker nhận cùng job và version đồng thời. | Chỉ transition/reservation hợp lệ, không double execute. |
| **AW-21** | Crash sau ghi output nhưng trước ack. | Recovery không tạo output trái scope hoặc nhân đôi effect. |
| **AW-22** | Operator replay message từ DLQ với userId khác. | Requester/approved scope không thay; replay actor có audit. |
| **AW-23** | Operator không đủ quyền thử replay/purge job. | Bị từ chối đúng permission. |
| **AW-24** | Schedule thuộc tenant A chuyển recipient sang email B. | Không dùng quyền schedule để share dữ liệu trái phép. |
| **AW-25** | User owner schedule bị disable. | Schedule xử lý theo owner/revoke contract. |
| **AW-26** | Child notification job dùng parent scope để đọc full report. | Scope attenuation chặn dữ liệu không cần. |
| **AW-27** | Aggregator nhận child result sai parentId/tenant. | Không kết hợp dữ liệu sai workflow. |
| **AW-28** | Compensation cố refund vượt amount/approval. | Business policy và approval độc lập chặn. |
| **AW-29** | Webhook ký đúng nhưng paymentRef thuộc merchant khác. | Không sửa state/payment của tenant khác. |
| **AW-30** | Webhook/event bị replay hoặc gửi sai thứ tự. | State/idempotency/freshness theo contract. |
| **AW-31** | Staging workload gọi production worker/DB. | Trust domain và IAM chặn. |
| **AW-32** | User A đã revoke nhưng thử tải file cũ. | Download theo quyền/TTL chính sách, không rò dữ liệu B. |
| **AW-33** | Link object bị đổi key/method hoặc dùng sau TTL. | Không vượt capability được phát. |
| **AW-34** | Worker pool xen kẽ tenant A/B khi exception. | Không rò context, connection hoặc cache cross-tenant. |
| **AW-35** | Worker/service log raw user token hoặc PII. | Audit/log chỉ chứa metadata được phép. |
| **AW-36** | Audit job chỉ chứa worker mà thiếu requester/replay actor. | Test contract phát hiện identity lineage thiếu. |
| **AW-37** | API trả 403 sau khi đã enqueue job trái quyền. | Test quan sát side effect và thất bại như mong đợi. |
| **AW-38** | CI/CD ít quyền sửa role runtime hoặc job approval policy. | Control-plane policy/change control chặn. |
| **AW-39** | Token delegated sai audience hoặc quá hạn. | Downstream từ chối, không fallback admin token. |
| **AW-40** | User hợp lệ tạo job và worker đủ quyền chạy. | Good path thành công, audit đúng requester/executor. |

### 24.1. Test identity ở registry và consumer

~~~typescript
test("forged requester trong queue không trở thành quyền export", async () => {
  const producer = fixtures.allowedBrokerProducer;
  const victimReport = fixtures.reportOfTenantB;

  // Chỉ trong môi trường test: event chứa jobId không được approved.
  await brokerHarness.publishAs(producer, {
    type: "ReportExportRequested",
    eventId: "evt-forged-1",
    jobId: "unknown-or-unapproved-job"
  });

  await workerHarness.runUntilIdle();

  expect(await outputStore.hasExportFor(victimReport.id)).toBe(false);
  expect(await jobLedger.hasUnauthorizedTransition()).toBe(false);
  expect(await audit.containsUnapprovedExecution()).toBe(false);
});
~~~

Bài test này **không chứng minh đủ** nếu worker hoàn toàn không chạy. Cần test đối chứng xử lý job approved thực sự thành công, cũng như test đường broker/DB/storage riêng.

### 24.2. Test revoke và delivery trễ

~~~typescript
test("revoke policy áp dụng khi worker nhận job trễ", async () => {
  const alice = fixtures.userTenantA;
  const report = fixtures.reportTenantA;

  const job = await api.requestExport(alice, report.id);
  await identityStore.revokeMembership(alice.id, "tenant-a");

  await workerHarness.deliverJob(job.id);

  // Ví dụ chọn chính sách re-evaluate at execution.
  expect(await jobLedger.state(job.id)).toBe("REJECTED_BY_POLICY");
  expect(await outputStore.containsResult(job.id)).toBe(false);
});
~~~

Nếu sản phẩm chọn **approved grant có hạn** thay vì re-evaluate, expected result có thể khác; phải điều chỉnh test theo policy/ADR, không biến ví dụ thành quy tắc phổ quát.

### 24.3. Test unknown provider outcome

Tạo một fixture provider nhận và thực hiện operation rồi làm mất response. Sau đó redeliver cùng job cho worker khác. Xác minh provider không bị gọi thành hai tác động độc lập ngoài contract, operation ID vẫn giữ nguyên, ledger đi qua reconciliation và audit ghi được cả attempt/executor. **Không chạy mô phỏng kiểu này trên tài khoản thanh toán thật.**

## 25. Thiết kế observability và phát hiện bất thường

Các tín hiệu vận hành nên cho phép phát hiện lỗi identity chain mà không làm lộ secret:

- Job được publish bởi workload không có trong allowlist.
- JobId không có registry record hoặc sai type/state.
- Mismatch tenant/resource/allowedFields hoặc version.
- Nhiều DENY/INDETERMINATE ở consumer, replay bất thường.
- Chuyển trạng thái không hợp lệ, duplicate reservation hoặc external unknown outcomes.
- Worker dùng DB/storage/KMS action ngoài nhiệm vụ.
- Support replay không có reason/approval.
- Schedule tiếp tục gửi dữ liệu sau khi owner/recipient bị revoke ngoài chính sách.
- Audit có executor nhưng thiếu requester, parentJob hoặc policy decision.
- Token/secret vô tình xuất hiện trong log/event theo bộ dò thích hợp.

**Không log toàn bộ token hoặc message raw chỉ để điều tra.** Thiết kế structured audit với metadata tối thiểu, access control và retention theo mức rủi ro. Nếu audit là điều kiện bắt buộc cho hành động nhạy cảm, xác định hành vi khi audit sink lỗi.

## 26. Quy trình design review từng bước

Có thể tổ chức buổi review theo chuỗi sau:

1. **Xác định mục tiêu nghiệp vụ:** job làm gì, side effect nào, dữ liệu nào là tài sản nhạy cảm.
2. **Liệt kê actor:** human, partner, scheduler, operator, API, dispatcher, broker, worker và recipient.
3. **Vẽ DFD/trust boundaries:** đánh dấu mọi kênh, data store, đường phụ, TLS termination và identity transformation.
4. **Lập identity lineage:** ai khởi tạo, ai phê duyệt, ai publish, ai execute, ai tải.
5. **Ghi nguồn có thẩm quyền:** issuer/session, membership, resource owner, policy, job registry, workload IAM.
6. **Xác định create-time policy:** job chỉ được tạo khi nào; field/action/resource/tenant gì được cấp.
7. **Chọn execute-time policy:** re-evaluate hay time-bounded approved grant; xử lý revoke và tài nguyên đổi version.
8. **Giới hạn năng lực kỹ thuật:** broker ACL, DB role/RLS, storage IAM, KMS, network, plugin capabilities.
9. **Mô tả trạng thái lỗi và concurrency:** retry, redelivery, DLQ, stale event, unknown outcome, transaction boundaries.
10. **Kiểm tra các nhánh đặc biệt:** scheduled, fan-out, saga, compensation, manual replay, support override.
11. **Bảo vệ output và audit:** recipient authorization, expiry, PII/secret minimization, requester/executor trace.
12. **Viết test có bằng chứng cuối:** dữ liệu, side effect, audit, quota và đường bypass; có good-path đối chứng.
13. **Ghi ADR và owner:** lựa chọn, tradeoff, SLA revoke, giới hạn mô hình đe dọa và điều kiện phải review lại.

### 26.1. Những câu hỏi reviewer nên hỏi

- Worker đang chạy bằng identity nào và có thể làm gì nếu bị chiếm?
- Job được “approved” bởi ai, với dữ liệu/version nào?
- Nếu producer có thể publish topic nhưng không sửa registry thì consumer xử lý message giả thế nào?
- Nếu requester đã rời tenant, worker có chạy tiếp không? Vì sao?
- Nếu operator replay DLQ, actor gốc còn được giữ không?
- Nếu parent job chia thành nhiều child, child có thể nhận thêm quyền không?
- Nếu queue gửi message hai lần, provider có thực hiện side effect hai lần không?
- Nếu policy/registry/KMS lỗi, có đường fallback nào tự mở quyền không?
- File xuất được cấp cho ai, trong bao lâu, và có thể thu hồi đến mức nào?
- Có đường nào gọi DB/storage trực tiếp, không qua hợp đồng workflow không?

## 27. Checklist kiểm tra trước triển khai

- [ ] Requester, approver, producer, executor, scheduler, replay actor và recipient được phân biệt khi cần?
- [ ] Danh tính người dùng/workload được xác minh qua issuer/trust domain và credential phù hợp?
- [ ] Không dùng userId, tenantId, approved, role hay scope do payload tự khai làm quyền?
- [ ] API có PEP tại điểm tạo job, gắn action/resource/tenant/fieldSet?
- [ ] Job registry hoặc delegated grant là nguồn có thẩm quyền, có write permission hạn chế?
- [ ] Queue chỉ truyền dữ liệu cần thiết; không lưu raw session cookie/refresh token?
- [ ] Broker producer/consumer/admin/DLQ permissions được tách?
- [ ] Worker dùng danh tính riêng, IAM/DB/storage/KMS theo least privilege?
- [ ] Worker kiểm tra job type/state/version/expiry/revoke và execute policy?
- [ ] Có xác định re-evaluate hay approved grant time-bound và SLA thu hồi?
- [ ] Repeated delivery/retry có operation ID ổn định, idempotency và đối soát?
- [ ] Manual replay, scheduler, webhook, fan-out và saga không bypass authorization?
- [ ] Child job scope không vượt parent nếu không có phê duyệt mới?
- [ ] Có bảo vệ tenant context khi worker/pool xử lý jobs khác nhau?
- [ ] Output và recipient/download có authorization riêng?
- [ ] Audit liên kết actor, approver, producer, executor, replay operator và outcome?
- [ ] Không có fallback ALLOW/admin khi policy, registry hoặc identity unavailable?
- [ ] Có negative tests, concurrency/revoke/chaos tests, direct-path tests và good-path đối chứng?
- [ ] IAM/control-plane identities thay policy/role/trust được kiểm soát?
- [ ] ADR ghi owner, rủi ro còn lại, chính sách thời gian và trigger review lại?

## 28. Mẫu ADR: Identity cho export và async payment workflow

~~~text
Tiêu đề:
  Identity propagation và authorization trong asynchronous workflow SaaS

Bối cảnh:
  User/partner tạo yêu cầu; API ghi job; dispatcher publish vào queue;
  worker dùng workload identity đọc DB và gọi external provider;
  job có thể retry/replay, được chia child tasks và phát output file.

Tài sản:
  Report/PII tenant A/B, refund amount, job approval, KMS/DB/storage,
  user sessions, broker permissions, audit và control plane.

Threat model:
  User ít quyền có thể sửa request/ID/tenant;
  producer hoặc operator replay có thể bị lạm dụng;
  worker credential có thể bị chiếm;
  message có thể duplicate, out-of-order hoặc đến sau revoke;
  chưa giả định attacker có cloud root.

Identity model:
  Requester = verified issuer + subject + local account + tenant membership.
  Producer, dispatcher, worker, scheduler, operator có principal riêng.
  Record requester, approver và executor tách biệt; không userId tự khai.
  Identity provenance được kiểm chứng ở từng trust boundary.

Authority and job contract:
  API authorize create job theo subject/action/resource/tenant/context.
  Approved job registry giữ scope, owner, version, allowed fields, TTL.
  Broker chỉ nhận job reference; quyền ghi registry bị giới hạn.
  Worker verify type/state/provenance/approval/version trước execute.
  DB/storage/KMS và downstream identity giới hạn theo nhiệm vụ.

Temporal policy:
  Export: re-evaluate membership ở execute khi cần; download recheck.
  Refund: approved grant có expiry + business state/amount binding.
  Revoke/cancel/schedule/child effects và SLA được công bố cụ thể.
  Không cho phép approval/ALLOW vô thời hạn theo mặc định.

Retry/replay and consistency:
  Operation ID giữ qua attempts; ledger và state transitions có điều kiện.
  Provider timeout có UNKNOWN_OUTCOME -> reconciliation.
  DLQ replay có permission/approval, không thay requester/scope.
  Fan-out child capability không rộng hơn parent.
  Saga compensation có authorization/state riêng.

Failure policy:
  Missing trusted identity/job/authorization -> no protected side effect.
  DENY/INDETERMINATE không biến thành ALLOW.
  Broker/job registry/PDP/KMS outage -> bounded retry hoặc blocked state.
  Audit và manual override theo policy được duyệt, không force bypass.

Audit/privacy:
  Correlate workflowId, jobId, operationId, requester, approver,
  producer, executor, replay actor, action, resource, policy, outcome.
  Không log bearer token, raw PII, KMS key hoặc presigned URL.

Evidence:
  AW-01..AW-40 chọn theo hệ thống thật, negative + good path,
  cross-tenant, credential/IAM, job revoke, concurrent attempts,
  retry/unknown outcome, DLQ/schedule/fan-out và direct-path tests.

Tradeoffs:
  Registry và execute-time policy tăng dependency và latency;
  đổi lại kiểm soát quyền theo thời gian, provenance và audit rõ.
  Short-lived delegation giảm lộ credential nhưng cần rotation/recovery.

Residual risks:
  Compromised issuer/endpoint, token còn hạn, stale policy/cache,
  provider side effects, data đã gửi tới vendor, control-plane privilege.

Owner/review:
  Identity/Platform, Security, Report/Payment domain, SRE.
  Re-review khi thêm producer, consumer, saga, provider,
  job type, delegation, scheduler, DLQ tool hoặc IAM change.
~~~

## 29. Các hiểu lầm thường gặp

**“Queue nội bộ nghĩa là event đã được xác thực đầy đủ.”** Broker có thể biết producer/connection nhưng message vẫn có thể do producer bị chiếm tạo; consumer phải xét provenance, registry, authorization và business state.

**“Worker chạy bằng service account là thực thi thay user.”** Worker identity chứng minh workload đang thực thi, không tự trao quyền từ user. Cần approved scope/delegation và policy.

**“Chỉ cần lưu userId trong message.”** userId không mang bằng chứng authentication, tenant membership, action, resource, version hoặc expiry.

**“Token của user nên đi cùng job cho tới lúc hoàn tất.”** Raw session/refresh token thường không phù hợp với queue retention, audience, quyền subscriber và job lifecycle; ưu tiên record/credential có scope.

**“Đã check lúc enqueue thì không cần xem quyền khi execute.”** Một số mô hình có approved grant hợp lệ, nhưng phải được lựa chọn rõ và có TTL/revoke/state guard; không mặc nhiên áp dụng cho mọi action.

**“Tất cả job phải kiểm tra membership hiện tại.”** Với một số workflow đã phê duyệt độc lập, hợp đồng có thể cho phép hoàn tất sau thay quyền, nhưng cần ranh giới rõ. Điều nguy hiểm là không biết policy nào đang được dùng.

**“Idempotency là authorization.”** Idempotency ngăn một logical operation tạo duplicate side effect, không chứng minh lần thực thi đầu có quyền.

**“Đã tạo state RUNNING trong DB thì external API call chắc chắn exactly-once.”** DB transaction không bao trùm provider; timeout có thể để lại unknown outcome.

**“Operator replay có thể sửa requester để chạy lại.”** Replay actor không thay requester; muốn đổi scope cần tạo operation/phê duyệt mới.

**“Scheduler là system, nên có admin vô hạn.”** Automation cần owner, scope, quota, TTL và revocation riêng, không phải một principal toàn quyền không audit.

**“Fan-out child có thể dùng mọi quyền parent.”** Mỗi child cần action/resource và data tối thiểu; quyền con không tự mở rộng.

**“Chữ ký webhook chứng minh refund được phép.”** Còn cần mapping merchant, state, scope và idempotency.

**“mTLS đủ để đọc mọi tài nguyên vì worker là nội bộ.”** mTLS xác thực workload; object/tenant authorization và data-plane least privilege vẫn cần.

**“HTTP 403 bảo đảm không có lỗi quyền.”** Side effect có thể đã xảy ra trong queue/DB/storage/provider trước khi response. Test phải nhìn kết quả thực.

**“Audit chỉ cần ghi tên worker.”** Cần theo dõi requester, approver và replay actor; đồng thời không lưu raw credential.

## 30. Câu hỏi tự đánh giá và bài tập

1. Vì sao requester identity khác executor/workload identity trong một export job?
2. Broker xác thực producer có đủ để chứng minh message approved=true đúng không?
3. Khi tạo job, nên lưu những thông tin nào về user, action, resource, tenant và version?
4. Vì sao raw session/refresh token thường không nên đặt trong queue?
5. Một jobId dài không đoán được có thể thay authorization tại consumer không?
6. Nếu producer có quyền publish nhưng không ghi registry, nó còn có thể gây rủi ro gì?
7. Re-evaluate at execution khác time-bounded approved grant về quyền sau thu hồi thế nào?
8. Khi user bị xóa membership lúc job đang chờ, cần xem những chính sách nào?
9. Tại sao worker có mTLS vẫn phải kiểm tra authorization và job type?
10. Một DB role read-only toàn tenant có thể vẫn quá quyền cho export worker không?
11. Vì sao operationId phải ổn định qua retry?
12. Worker crash sau khi provider xử lý nhưng trước ack gây tình huống gì?
13. Làm sao phân biệt requester, executor và operator replay trong audit?
14. Vì sao DLQ replay là một trust boundary?
15. Một scheduler tự động có human requester hay không? Nên mô hình owner và principal thế nào?
16. Scheduled report tiếp tục chạy khi người tạo rời công ty: luôn sai, luôn đúng hay phụ thuộc policy?
17. Scope attenuation giúp ngăn fan-out child lạm quyền ra sao?
18. Khi aggregator nhận child result, cần xác minh liên kết identity và tenant nào?
19. Compensation của saga có thể cần quyền khác action chính không? Nêu ví dụ.
20. Trong webhook signed event, vì sao paymentRef/account mapping là bắt buộc?
21. Token exchange có những điều kiện về audience, scope và issuer nào?
22. Một type VerifiedPrincipal trong TypeScript có tự xác minh provenance không?
23. Vì sao activeTenant và resourceTenant phải lấy từ nguồn có thẩm quyền?
24. Shared worker pool có thể rò tenant context theo những đường nào?
25. Result download có phải là một authorization boundary mới không?
26. Presigned URL có thể còn hợp lệ sau user revoke không? Cần ghi rõ điều gì?
27. Khi PDP hoặc job registry timeout, tại sao không thể coi như ALLOW?
28. Audit cần ghi các danh tính khác nhau thế nào để điều tra confused deputy?
29. Hãy thiết kế ba negative tests cho producer giả, job revoked và replay từ DLQ.
30. Hãy thiết kế bài concurrency test khi hai worker nhận cùng một job.
31. Vẽ DFD cho user → API → outbox → broker → worker → DB/storage → downloader, ghi rõ danh tính ở mỗi hop.
32. Hãy viết một job record tối thiểu cho export và một record khác cho refund cần hai người phê duyệt.
33. Đề xuất policy xử lý job khi user bị gỡ khỏi tenant, kèm các đánh đổi availability và bảo mật.
34. Trong một ADR, cần mô tả phạm vi delegation, TTL, revoke, audit và residual risks nào?
35. Nêu trường hợp worker credential bị chiếm nhưng data-plane IAM vẫn giảm được blast radius.
36. Hãy lập một ma trận actor–action–resource cho scheduler, operator replay, worker, partner và downloader.

**Kết luận:** **Identity trong asynchronous workflow** không phải việc chuyển một chuỗi userId theo message; đó là thiết kế **chuỗi danh tính, quyền, trạng thái và thời gian** từ bên khởi tạo đến từng executor và người nhận kết quả. Một workflow an toàn **xác thực nguồn tạo job, lưu approved scope có thẩm quyền, dùng workload identity theo least privilege, kiểm tra lại quyền khi cần, ngăn replay và double side effect, bảo vệ đường DLQ/schedule/fan-out/saga, tách quyền tải output và ghi audit đủ actor–executor–operation**. Kết hợp **fail secure, complete mediation, trust-boundary analysis và kiểm thử kết quả thực** giúp phát hiện giả danh, confused deputy, rò dữ liệu nhiều tenant và leo quyền ngay ở thiết kế thay vì sau sự cố.
