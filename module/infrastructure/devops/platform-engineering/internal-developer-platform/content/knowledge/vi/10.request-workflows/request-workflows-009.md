# Truy vết người yêu cầu, người phê duyệt và hệ thống thực thi

Trong **Internal Developer Platform (IDP)**, một hành động tự phục vụ có thể đi qua nhiều thành phần: lập trình viên gửi yêu cầu trên portal, self-service API xác thực và kiểm tra chính sách, chủ ngân sách phê duyệt, workflow engine xếp lịch, worker dùng danh tính máy để tạo tài nguyên cloud rồi service catalog ghi nhận kết quả. Khi database xuất hiện ngoài dự kiến hoặc quyền truy cập bị cấu hình sai, câu hỏi quan trọng không chỉ là “job nào đã chạy?” mà là:

**Ai đã yêu cầu? Ai đã cho phép? Chính sách nào áp dụng? Hệ thống nào thực sự thay đổi tài nguyên? Những bằng chứng nào nối các quyết định đó thành một chuỗi đáng tin?**

Truy vết đầu cuối (*end-to-end traceability*) là khả năng trả lời các câu hỏi ấy mà không phải phỏng đoán từ những dòng log rời rạc. Với IDP vận hành như **một sản phẩm nội bộ**, truy vết vừa bảo vệ tổ chức trước thao tác vượt quyền, vừa giúp lập trình viên tự kiểm tra tiến độ, giải quyết lỗi và biết ai chịu trách nhiệm ở từng bước trong **lộ trình chuẩn (golden path)**.

Bài học thuộc chương **Quy trình yêu cầu** tập trung vào ba chủ thể: **người yêu cầu (requester)**, **người phê duyệt (approver)** và **hệ thống thực thi (executor)**. Ví dụ xuyên suốt là cấp PostgreSQL cho dịch vụ `billing-api`. Mã định danh, API, schema và chính sách minh họa trong bài **không phải cấu hình chạy trực tiếp** của một sản phẩm cụ thể.

## 1. Truy vết là hợp đồng nghiệp vụ, không chỉ là ghi log

Một thao tác được truy vết tốt cần trả lời sáu câu hỏi:

| Câu hỏi | Bằng chứng cần có | Nếu thiếu sẽ xảy ra gì? |
|---|---|---|
| **Ai yêu cầu?** | Danh tính đã xác thực, tenant, service, vai trò và thời điểm | Không biết ai chịu trách nhiệm cho ý định |
| **Yêu cầu điều gì?** | Action/version, đầu vào đã chuẩn hóa, digest, target | Không tái dựng được nội dung đã được xem xét |
| **Ai phê duyệt?** | Người/nhóm duyệt có thẩm quyền, quyết định, phạm vi, thời hạn | Không chứng minh quyết định ngoại lệ hoặc chi phí |
| **Tại sao được phép?** | Phiên bản chính sách, kết quả quyền/guardrail và mã lý do | Không biết request đã đi qua điều kiện nào |
| **Hệ thống nào thực thi?** | Job/step, workload identity, cloud principal, provider operation ID | Không xác định được tác nhân kỹ thuật gây thay đổi |
| **Đã thay đổi gì và kết quả ra sao?** | Resource ID, postconditions, trạng thái, cleanup và timestamp | Không đối soát được hạ tầng thực và catalog |

Điều quan trọng là **ghi nhận một chuỗi nhân quả có thể kiểm chứng**:

> Request hợp lệ → quyết định chính sách → phê duyệt thích hợp (nếu có) → cấp quyền thực thi → thao tác hạ tầng → xác minh kết quả → cập nhật catalog và audit.

Truy vết không đồng nghĩa cấp quyền cho mọi người đọc tất cả thông tin. Một lập trình viên có thể xem trạng thái request của dịch vụ mình quản lý, trong khi log chi tiết, thông tin bảo mật và lịch sử quyền nhạy cảm chỉ dành cho nhóm được phân quyền.

### 1.1. Phân biệt bốn nguồn bằng chứng

| Thành phần | Trả lời tốt nhất câu hỏi | Không thay thế được |
|---|---|---|
| **Audit trail** | Ai làm gì, với thẩm quyền nào, khi nào, trên đối tượng nào? | Metrics hoặc log debug không được bảo vệ |
| **Request/job state** | Yêu cầu đang chờ, chạy, thành công, thất bại hay bị hủy? | Lịch sử quyết định và thay đổi đầy đủ |
| **Distributed trace/log** | Lời gọi kỹ thuật nào chậm/lỗi, các service tương tác ra sao? | Danh tính và phê duyệt có giá trị nghiệp vụ |
| **Service catalog/resource inventory** | Tài nguyên hiện thuộc ai, ở đâu, liên hệ yêu cầu nào? | Những sự kiện lịch sử đã diễn ra |

Một distributed trace có thể hết retention sau vài ngày, trong khi audit phải tồn tại lâu hơn theo chính sách quản trị. Ngược lại, audit không cần chứa mọi span và stack trace. **Thiết kế liên kết chúng bằng định danh chung, không trộn tất cả vào một kho log không kiểm soát.**

## 2. Ba vai trò cốt lõi và những vai trò liên quan

### 2.1. Người yêu cầu (*requester*)

Requester là người hoặc workload đã được hệ thống xác thực khi tạo request, không phải chuỗi `requestedBy` do client tùy ý gửi.

Ví dụ nhân viên dùng portal để cấp database cho `billing-api`:

- Identity Provider xác thực `actorId` và tenant.
- Backend đọc quan hệ ownership của service từ **service catalog**.
- Authorization kiểm tra `actor` có quyền gọi `database.create` trên môi trường `staging` hay không.
- API lưu actor, target và digest của nội dung đã chuẩn hóa vào request record.

Nếu request bắt nguồn từ CI/CD, requester có thể là một **workload identity** như workflow/repository đã được xác minh. Có thể lưu thêm người đã kích hoạt pipeline khi nguồn dữ liệu đáng tin cậy hỗ trợ, nhưng không thay workload identity bằng một tên người không được xác thực.

### 2.2. Người phê duyệt (*approver*)

Approver là chủ thể đưa ra quyết định cho một **lý do cần phê duyệt xác định**: chi phí, dữ liệu, ngoại lệ vận hành hoặc quyền truy cập. Ví dụ `service-budget-owner` có thể duyệt chi phí vượt ngưỡng, nhưng không mặc nhiên được duyệt việc truy cập dữ liệu nhạy cảm.

Một bản ghi duyệt nên có:

- Approver identity đã xác thực, vai trò và phạm vi quyền tại thời điểm duyệt.
- `approvalId`, `requestId` và `requestDigest` bất biến được phê duyệt.
- Lý do, kết quả `APPROVED` hoặc `DENIED`, timestamp và hạn hiệu lực.
- Policy version, rule cần duyệt và bằng chứng/nhận xét khi quy trình yêu cầu.
- Quy tắc **không tự phê duyệt (separation of duties)** nếu loại rủi ro cần độc lập.

**Phê duyệt không cấp quyền vĩnh viễn.** Nếu requester bị thu hồi quyền, service đổi owner hoặc guardrail mới có hiệu lực trước lúc job chạy, IDP phải đánh giá lại các điều kiện thích hợp.

### 2.3. Hệ thống thực thi (*executor*)

Executor có thể gồm nhiều lớp:

| Lớp | Danh tính hoặc mã cần lưu | Ý nghĩa |
|---|---|---|
| **Orchestrator** | Workflow run ID, service identity | Điều phối các bước và trạng thái |
| **Worker** | Workload identity, pod/job identity, phiên bản worker | Tiến trình nhận và thực thi công việc |
| **Cloud/Kubernetes principal** | Cloud role/service account thực sự gọi provider | Chủ thể kỹ thuật được provider nhìn thấy |
| **Provider operation** | Request ID/operation ID của cloud API, resource ARN/UID nếu có | Liên kết thao tác API tới tài nguyên thật |
| **Service catalog updater** | Danh tính service ghi catalog | Ai cập nhật metadata sau khi cấp phát |

Một request được tạo bởi lập trình viên **không có nghĩa cloud audit log sẽ ghi principal của lập trình viên**. Cloud có thể chỉ thấy service account của IDP. Vì vậy, cần lưu **cả requester lẫn executor**, kèm chuỗi ủy quyền đã được xác minh. Không viết audit là “người dùng đã gọi cloud API” nếu thực tế đó là worker dùng danh tính kỹ thuật.

### 2.4. Chủ sở hữu khác với người thực thi

Ngoài ba vai trò chính còn có **service owner**, **resource owner**, **policy owner**, **data owner** và **platform operator**. Ví dụ một platform operator can thiệp để cleanup tài nguyên không mặc nhiên trở thành requester ban đầu; sự kiện can thiệp phải lưu **actor mới**, lý do, quyền và liên hệ tới request gốc.

## 3. Thiết kế bộ định danh liên kết từ đầu tới cuối

Một lỗi phổ biến là chỉ có một trường `jobId`, nhưng một request chờ duyệt chưa có job, một job có nhiều attempt, và một request có thể tạo nhiều tài nguyên.

| Định danh | Áp dụng cho | Quy tắc sử dụng |
|---|---|---|
| **`requestId`** | Ý định self-service | Ổn định suốt vòng đời; người dùng dùng để tra cứu |
| **`approvalId`** | Một quyết định/phần chứng cứ duyệt | Gắn đúng request/digest/role, không tái sử dụng mù quáng |
| **`jobId`** | Một executable job | Chỉ xuất hiện khi request đủ điều kiện chạy |
| **`workflowRunId`** | Một execution của engine | Có thể thay giữa các lần khôi phục theo thiết kế |
| **`stepId`, `attemptId`** | Một bước và lần thử cụ thể | Hỗ trợ retry, compensation và xác định điểm lỗi |
| **`eventId`** | Một event nghiệp vụ/audit | Dùng dedup khi broker phát lại |
| **`resourceId` / `providerOperationId`** | Tài nguyên hoặc tác vụ provider | Đối soát trạng thái hạ tầng thực |
| **`requestDigest`** | Nội dung yêu cầu được chuẩn hóa | Ràng buộc phê duyệt với đúng nội dung |
| **`correlationId`** | Nhóm lời gọi/sự kiện liên quan | Tìm log xuyên hệ thống |
| **`traceId` và `spanId`** | Distributed trace | Phân tích đường đi và độ trễ, không thay thế audit |
| **`idempotencyKey`** | Một ý định tạo request từ client | Gửi lại cùng ý định phải trở về cùng request |

### 3.1. Định danh gắn với vòng đời nào?

~~~text
requestId = req_9101
  |-- requester: principal từ IdP
  |-- requestDigest + policyDecision
  |-- approvalId = appr_9101
  |     |-- approver: budget-owner có quyền tại lúc duyệt
  |-- jobId = job_9101
  |     |-- workflowRunId = run_5521
  |     |-- stepId = provision-db
  |     |     |-- attemptId = attempt_2
  |     |     |-- cloudOperationId = op_cloud_8101
  |     |-- stepId = register-catalog
  |-- resourceId = pg_billing_staging_01
  |-- eventId: các lần chuyển trạng thái và kết quả
  |-- correlationId/traceId: các lời gọi kỹ thuật
~~~

Không cần dùng cùng một ID làm khóa cho tất cả. Điều quan trọng là **mối liên kết được lưu bền vững** và có thể truy vấn hai chiều trong phạm vi quyền: từ request tìm job, từ job tìm provider operation, từ resource trong catalog tìm request gốc.

### 3.2. Không dùng ID thay cho bảo mật

`requestId`, `jobId` và `traceId` có thể xuất hiện trong URL, ảnh chụp màn hình hoặc ticket hỗ trợ. Dù ID là UUID khó đoán, **mỗi lần GET vẫn phải xác thực và phân quyền theo object/tenant**. Không chèn token, mật khẩu, email cá nhân hoặc secret vào định danh.

`correlationId` là dữ liệu liên kết, **không phải bằng chứng người gọi có quyền**. Một header do client gửi có thể được chấp nhận làm gợi ý tra cứu nhưng phải được kiểm tra định dạng/độ dài, gắn thêm ID đáng tin do server phát hành và không được dùng để giả mạo danh tính.

## 4. Luồng truy vết từ yêu cầu tới tài nguyên

~~~mermaid
flowchart TD
    A["Portal / CLI / CI gửi request"] --> B["Self-service API xác thực actor"]
    B --> C["Đối chiếu IAM + service catalog"]
    C --> D["Policy engine: allow / approval / deny"]
    D -->|Deny| E["Audit DENIED + reason code"]
    D -->|Approval required| F["Lưu request PENDING_APPROVAL"]
    F --> G["Approval service xác thực approver"]
    G -->|Rejected/expired| H["Audit quyết định + terminal state"]
    G -->|Approved| I["Ghi approvalId + digest + timestamp"]
    I --> J["Kiểm tra lại quyền, quota, policy và evidence"]
    D -->|Auto allow| J
    J -->|Không đạt| E
    J -->|Đạt| K["Ghi job + outbox + provenance"]
    K --> L["Worker dùng workload identity"]
    L --> M["Cloud/Kubernetes audit ghi principal và operation"]
    M --> N["Xác minh postconditions"]
    N --> O["Resource trong catalog + request result"]
    O --> P["Audit SUCCEEDED/FAILED + link IDs"]
~~~

Đường đi này nêu rõ **người cho phép không nhất thiết là người gọi provider**, và **người thực thi không được tự quyết định vượt chính sách**. Trường hợp không cần phê duyệt vẫn phải có bằng chứng policy `ALLOW_AUTO`, actor và danh tính worker.

### 4.1. Mốc nào cần ghi audit?

| Mốc | Event minh họa | Điều cần giữ |
|---|---|---|
| Request được tiếp nhận | `REQUEST_ACCEPTED` | Request ID, actor, action, target, digest |
| Quyền/chính sách được đánh giá | `POLICY_EVALUATED` | Kết quả, reason codes, policy version |
| Yêu cầu chuyển sang chờ duyệt | `APPROVAL_REQUESTED` | Rule, role người duyệt, hạn |
| Người duyệt quyết định | `APPROVAL_GRANTED` / `APPROVAL_DENIED` | Approval ID, approver, phạm vi, digest |
| Điều kiện được đánh giá lại | `ADMISSION_REVALIDATED` | Điều kiện thay đổi, decision mới |
| Job được phát hành | `JOB_QUEUED` | Job ID, danh tính cấp phép, outbox/event ID |
| Worker bắt đầu bước | `STEP_STARTED` | Step ID, worker identity, operation token |
| Provider xác nhận thay đổi | `RESOURCE_CREATED` hoặc loại khác | Provider operation ID, resource ref, trạng thái xác minh |
| Job thành công/thất bại/hủy | `REQUEST_SUCCEEDED` / `REQUEST_FAILED` / `REQUEST_CANCELLED` | Postconditions, lỗi, cleanup |
| Operator can thiệp | `MANUAL_REMEDIATION_PERFORMED` | Actor mới, quyền, lý do, tài nguyên bị tác động |

**Không đồng nhất việc log một lệnh gọi với việc xác nhận side effect.** Sự kiện `STEP_STARTED` chỉ nói worker bắt đầu; `RESOURCE_CREATED` phải dựa trên thông tin provider đã xác minh. Timeout có thể xảy ra sau khi tài nguyên đã được tạo: khi chưa chắc chắn, ghi `OUTCOME_UNKNOWN` hoặc trạng thái đối soát, không tự ghi “không tạo”.

## 5. Ví dụ đầy đủ: một yêu cầu có phê duyệt

Giả sử một lập trình viên yêu cầu PostgreSQL `medium` cho `billing-api` tại `staging`. Golden path yêu cầu DB private, owner từ catalog, quota đủ và phê duyệt ngân sách nếu vượt ngưỡng tự động.

### 5.1. Gửi yêu cầu

~~~http
POST /v1/actions/database.postgresql.provision/requests
Authorization: Bearer <access-token>
Idempotency-Key: 8aef11f9-7005-44ef-a459-593043f764a0
Content-Type: application/json

{
  "serviceId": "billing-api",
  "environment": "staging",
  "resourceName": "billing-report-db",
  "plan": "medium",
  "networkMode": "private"
}
~~~

Phía server đọc actor từ token đã xác thực; nó **không nhận `requestedBy` tùy ý như bằng chứng danh tính**. Nếu request hợp lệ để xin duyệt, API có thể trả:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_9101
Content-Type: application/json
Cache-Control: no-store

{
  "requestId": "req_9101",
  "status": "PENDING_APPROVAL",
  "jobId": null,
  "policy": {
    "decision": "REQUIRE_APPROVAL",
    "policyVersion": "policy-2026-12",
    "reasonCode": "STAGING_COST_THRESHOLD"
  },
  "approval": {
    "requiredRole": "service-budget-owner",
    "expiresAt": "2026-12-02T09:00:00Z"
  },
  "statusUrl": "/v1/requests/req_9101"
}
~~~

`202 Accepted` nghĩa là request record được ghi nhận và có URL theo dõi, **chưa có executable job**. Khi người dùng gửi lại cùng `Idempotency-Key` và payload, hệ thống phải trả **cùng `requestId`**, không tạo hai luồng phê duyệt.

### 5.2. Người duyệt được xác thực

Approval service hiển thị nội dung đã chuẩn hóa, dự toán chi phí, service owner, lý do và thời hạn. Người duyệt gửi quyết định qua kênh đã xác thực:

~~~http
POST /v1/requests/req_9101/approvals
Authorization: Bearer <approver-access-token>
Content-Type: application/json

{
  "decision": "APPROVE",
  "reason": "Chi phí staging thuộc ngân sách đã được thống nhất",
  "requestDigest": "sha256:illustrative-digest"
}
~~~

Trong hệ thống thật, digest phải do server tạo/kiểm tra lại từ biểu diễn chuẩn hóa. **Không tin trường `requestDigest` do client cung cấp nếu không đối chiếu request gốc.** Người duyệt phải có vai trò đúng loại rủi ro, đúng phạm vi service/ngân sách, và không tự duyệt khi policy cấm.

Một bản ghi audit được tạo cho việc duyệt; IDP sau đó **kiểm tra lại quyền requester, policy, quota, thời hạn và approval evidence** trước khi queue job. Nếu service đã đổi owner khiến requester mất quyền, ghi `REVALIDATION_DENIED`; không cấp tài nguyên chỉ vì trước đó đã được duyệt.

### 5.3. Worker thực thi bằng danh tính máy

Sau admission thành công, IDP lưu job và outbox event. Worker có thể dùng cloud role được giới hạn cho hành động `database.postgresql.provision` trong môi trường `staging`. Provider audit log có thể ghi **cloud role của worker**, không phải danh tính requester.

Bản ghi job nội bộ nên có một provenance reference kiểu:

~~~json
{
  "requestId": "req_9101",
  "jobId": "job_9101",
  "actionId": "database.postgresql.provision",
  "actionVersion": 1,
  "requestDigest": "sha256:illustrative-digest",
  "admission": {
    "decision": "ALLOW_AFTER_APPROVAL",
    "policyVersion": "policy-2026-12",
    "evaluatedAt": "2026-12-01T09:06:00Z",
    "approvalEvidenceIds": ["appr_9101"]
  },
  "execution": {
    "workerIdentityRef": "workload://platform/staging/db-provisioner",
    "targetEnvironment": "staging",
    "operationId": "req_9101.create-db.v1"
  }
}
~~~

`ALLOW_AFTER_APPROVAL` ở đây là **nhãn trạng thái nội bộ minh họa**, không cần phải là một loại decision riêng của policy engine. Trong hệ thống đơn giản, policy engine có thể tiếp tục trả `REQUIRE_APPROVAL` và tầng admission kiểm tra tập approval hợp lệ trước khi cho chạy. Điều quan trọng là sự kiện job ghi rõ **vì sao workflow đủ điều kiện thực thi**.

### 5.4. Kết quả và resource attribution

Khi provider thực sự tạo PostgreSQL, worker lưu provider resource ref và operation ID. Bước cuối xác minh database sẵn sàng, network/owner đúng, secret được quản lý an toàn và bản ghi catalog tồn tại.

~~~json
{
  "requestId": "req_9101",
  "status": "SUCCEEDED",
  "jobId": "job_9101",
  "result": {
    "resourceId": "pg_billing_staging_01",
    "catalogUrl": "/catalog/resources/pg_billing_staging_01",
    "providerOperationId": "op_cloud_8101",
    "credentialRef": "secret://billing-api/staging/report-db"
  },
  "finishedAt": "2026-12-01T09:12:00Z"
}
~~~

Credential chỉ được trả bằng **tham chiếu đã phân quyền**, không đưa mật khẩu vào audit/API result. Người dùng tra cứu theo `requestId`; người vận hành có quyền có thể từ resource trong catalog truy về job, approval và request gốc.

## 6. Schema sự kiện audit: lưu một sự kiện có thể giải thích

Mỗi event có thể dùng một **envelope chung** để các hệ thống tạo sự kiện nhất quán:

~~~json
{
  "eventId": "evt_9101_008",
  "eventType": "APPROVAL_GRANTED",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T09:05:30Z",
  "recordedAt": "2026-12-01T09:05:31Z",
  "requestId": "req_9101",
  "jobId": null,
  "serviceId": "billing-api",
  "tenantId": "team-staging",
  "actor": {
    "kind": "human",
    "principalId": "idp-user-204",
    "identityProvider": "corporate-idp",
    "authnMethodRef": "oidc-session"
  },
  "actingAs": {
    "role": "service-budget-owner",
    "scope": "service/billing-api"
  },
  "decision": {
    "value": "APPROVE",
    "reasonCode": "STAGING_COST_THRESHOLD",
    "policyVersion": "policy-2026-12",
    "requestDigest": "sha256:illustrative-digest"
  },
  "approvalId": "appr_9101",
  "correlationId": "corr_9101",
  "traceId": "a1e0f136da05446abb3816257d4425b9"
}
~~~

Các ID là dữ liệu giả định. Trong thực tế, không phải event nào cũng có mọi trường; ví dụ `JOB_STARTED` có `executorPrincipal` và `stepId`, còn `APPROVAL_GRANTED` có `approvalId` và approver.

### 6.1. Những nhóm trường tối thiểu

| Nhóm | Trường minh họa | Vai trò |
|---|---|---|
| **Identity** | `actor.kind`, `actor.principalId`, issuer/source được tin cậy | Ai thực sự phát sinh sự kiện |
| **Context** | `tenantId`, `serviceId`, `environment`, target ref | Thao tác tác động tới đâu |
| **Action** | `actionId`, version, request digest | Nội dung nào được xử lý |
| **Decision** | decision, reason code, policy version | Tại sao được phép hoặc bị chặn |
| **Approval** | approver, approvalId, thời hạn, phạm vi, requestDigest | Ai chấp thuận nội dung nào |
| **Execution** | executor workload identity, job/step/operation ID | Danh tính nào thực sự làm thay đổi |
| **Outcome** | status, resource ref, verification/cleanup | Tác động và kết quả |
| **Lineage** | request ID, event ID, correlation/trace ID, parent event | Nối các sự kiện thành chuỗi |
| **Time** | occurredAt, recordedAt, version/sequence | Phân xử thứ tự, phát hiện độ trễ |

**`occurredAt` và `recordedAt` có thể khác nhau** khi event qua queue, retry hoặc hệ thống mất kết nối. Để phân xử chuyển trạng thái, nên dùng `statusVersion`/sequence tăng đơn điệu tại nguồn sở hữu trạng thái, không chỉ so sánh timestamp giữa những máy có thể lệch đồng hồ.

### 6.2. Event bất biến và cập nhật trạng thái

Audit trail nên lưu event theo mô hình **append-only** hoặc cơ chế tương đương có quản trị quyền, còn bảng request lưu snapshot hiện tại để GET nhanh. Một sự kiện đã ghi không bị sửa thành kết quả khác; nếu cần hiệu chỉnh, ghi event bổ sung có tham chiếu event gốc.

Ví dụ, worker đầu tiên ghi `PROVIDER_CALL_TIMED_OUT`. Sau khi đối soát phát hiện DB đã được tạo, ghi tiếp `RESOURCE_FOUND_BY_RECONCILIATION`. Không xóa log timeout để làm như thể nó chưa xảy ra; chuỗi sự kiện mới phản ánh đúng quá trình.

## 7. Mô hình lưu trữ dữ liệu minh họa

Một thiết kế dùng PostgreSQL có thể bao gồm request, approval, job, audit event và liên kết tài nguyên. Schema rút gọn:

~~~sql
CREATE TABLE self_service_requests (
    request_id         text PRIMARY KEY,
    tenant_id          text NOT NULL,
    requested_by       text NOT NULL,
    action_id          text NOT NULL,
    action_version     integer NOT NULL,
    service_id         text NOT NULL,
    request_digest     text NOT NULL,
    status             text NOT NULL,
    status_version     bigint NOT NULL DEFAULT 1,
    submitted_at       timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE request_approvals (
    approval_id        text PRIMARY KEY,
    request_id         text NOT NULL
                       REFERENCES self_service_requests(request_id),
    approver_id        text NOT NULL,
    approver_role      text NOT NULL,
    request_digest     text NOT NULL,
    policy_version     text NOT NULL,
    decision           text NOT NULL,
    reason_code        text,
    decided_at         timestamptz NOT NULL,
    valid_until        timestamptz
);

CREATE TABLE workflow_jobs (
    job_id             text PRIMARY KEY,
    request_id         text NOT NULL
                       REFERENCES self_service_requests(request_id),
    workflow_run_id    text,
    executor_identity  text,
    status             text NOT NULL,
    started_at         timestamptz,
    finished_at        timestamptz
);

CREATE TABLE resource_attributions (
    resource_ref       text PRIMARY KEY,
    request_id         text NOT NULL
                       REFERENCES self_service_requests(request_id),
    job_id             text REFERENCES workflow_jobs(job_id),
    provider_op_id     text,
    service_id         text NOT NULL,
    owner_ref          text NOT NULL,
    recorded_at        timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE audit_events (
    event_id           text PRIMARY KEY,
    request_id         text REFERENCES self_service_requests(request_id),
    job_id             text REFERENCES workflow_jobs(job_id),
    event_type         text NOT NULL,
    actor_principal    text NOT NULL,
    actor_kind         text NOT NULL,
    event_version      bigint,
    occurred_at        timestamptz NOT NULL,
    recorded_at        timestamptz NOT NULL DEFAULT now(),
    event_data         jsonb NOT NULL,
    UNIQUE (request_id, event_version)
);

CREATE INDEX idx_audit_request_time
  ON audit_events(request_id, recorded_at);
~~~

Đây là **schema học tập**, không phải schema production-ready. Cần quyết định rõ event nào không gắn request (nếu có), kiểu ID, quản lý dữ liệu nhạy cảm, các index, partition, retention, cơ chế chống ghi đè, row-level access và audit đối với chính việc đọc/sửa audit.

Nếu dùng `event_version` chung cho mọi event, unique constraint phải phản ánh đúng phạm vi tăng version; nhiều event kỹ thuật cùng một request có thể không được cấp cùng version. Một cách khác là dùng `eventId` duy nhất và `requestStatusVersion` riêng cho transition của request, để không ép mọi span/log có chung thứ tự toàn cục.

### 7.1. Lưu quyết định và outbox cùng một ranh giới nhất quán

Sau khi admission đạt, hệ thống nên lưu request/job và **outbox event** trong một database transaction. Publisher gửi event sau commit, worker kiểm tra job record đã được cấp phép rồi mới chạy. Sự kiện audit trọng yếu về quyết định và chuyển trạng thái nên được ghi trong cùng ranh giới nhất quán khi có thể.

Transactional outbox giúp tránh tình trạng “worker đã nhận job nhưng request chưa có” hoặc “request đã ghi QUEUED nhưng event chưa bao giờ được phát”. Broker có thể phát event lặp; consumer phải idempotent. Nếu audit sink bên ngoài không cùng transaction, cần cơ chế durable forwarding, retry, đối soát và giám sát khoảng trống.

### 7.2. Chuỗi provenance không bị mất khi worker retry

Một job có thể có nhiều attempt hoặc cloud operation. Khi worker restart, không tạo `requestId` mới; giữ stable `jobId`, `stepId` và provider operation token theo hợp đồng. Event mới mang `attemptId` khác nhưng vẫn trỏ về **cùng request gốc**.

Nếu provider đã tạo tài nguyên rồi worker mất phản hồi, đối soát theo token/ID, xác minh owner và ghi `RESOURCE_RECONCILED`. Không tự coi lần retry là một yêu cầu mới của người dùng.

## 8. Trust boundary: làm thế nào tin được bản ghi “ai đã làm”?

Truy vết chỉ có giá trị khi thông tin danh tính và quyết định đến từ **nguồn đáng tin**, không phải dữ liệu client tự khai.

### 8.1. Danh tính người dùng

- API xác thực access token/session, kiểm tra issuer, audience, expiry và phạm vi.
- `actorId` lấy từ kết quả xác thực phía server, không tin `requestedBy` trong JSON body.
- Vai trò và owner lấy từ IAM/service catalog có quản lý, không tin `isAdmin` hoặc `ownerTeam` người dùng gửi.
- Khi account bị thu hồi trong lúc chờ, admission phải kiểm tra lại trước khi phát job.
- Nếu có chức năng “thay mặt người khác”, lưu **người thao tác thực**, **người được đại diện**, **căn cứ ủy quyền**, giới hạn và thời hạn; không giả mạo actor gốc.

### 8.2. Danh tính người duyệt

- Approval endpoint bắt buộc xác thực và kiểm tra thẩm quyền với loại rủi ro, target và thời gian.
- Xác nhận approval tương ứng chính xác `requestId` và `requestDigest`; đổi payload thì phải xem xét duyệt lại.
- Quy tắc chống self-approval xét **danh tính thực** và quan hệ ủy quyền, không chỉ so sánh nhãn role.
- Lưu `approvalId` và bằng chứng hiệu lực; không nhận `approved=true` từ client hoặc từ một message broker không xác minh.
- Quyết định từ chối/hết hạn và approval trùng/đến muộn cũng cần lưu để điều tra.

### 8.3. Danh tính worker và cloud principal

- Worker dùng workload identity/service account với **quyền tối thiểu**, không dùng chung một root/admin token cho mọi action.
- Event từ queue phải được xác minh nguồn phát hoặc ánh xạ đến job record đáng tin; không nhận message bất kỳ làm lệnh cấp cloud.
- Một job cần ràng buộc `actionId`, target, môi trường, template/version và approval/admission.
- Cloud provider audit ghi principal thực sự; nền tảng cần lưu mapping từ principal/operation tới job và request.
- Nếu có credential theo yêu cầu hoặc role được assume, ghi metadata **vai trò đã được cấp** và thời hạn, không ghi giá trị credential.

Đây là cách tránh **confused deputy**: worker có đặc quyền hạ tầng chỉ thực thi một yêu cầu đã được IDP xác nhận, không tự cấp tài nguyên chỉ vì một client biết endpoint worker.

### 8.4. Truy vết không tự động bảo đảm “không thể chối bỏ”

Audit tốt hỗ trợ quy trách nhiệm, nhưng không thể khẳng định *non-repudiation* tuyệt đối chỉ vì có log. Nếu một tài khoản bị chiếm dụng, danh tính trong log có thể là tài khoản nạn nhân; nếu kho log bị sửa, bằng chứng không còn đáng tin. Mức độ bảo đảm phụ thuộc vào IdP, cơ chế xác thực mạnh, bảo vệ khóa, quyền ghi, thời gian, chống sửa, giám sát và quy trình điều tra.

Với hành động đặc biệt nhạy cảm, tổ chức có thể yêu cầu xác thực lại, phê duyệt nhiều bên, chữ ký phù hợp, hoặc kho audit có khả năng chống sửa; các yêu cầu này cần gắn với **mô hình đe dọa và nghĩa vụ quản trị**.

## 9. Truy vết phân tán: nối portal, API, queue, worker và provider

Một request có thể đi qua nhiều service, và job chạy sau vài giờ chờ duyệt. **Distributed tracing** giúp nối hoạt động kỹ thuật, nhưng phải thiết kế riêng với audit nghiệp vụ.

### 9.1. Trace context với workflow bất đồng bộ

Ví dụ:

~~~text
Portal / CLI
  |
  +-- HTTP POST /requests
       traceId = T1
       requestId = req_9101
       |
       +-- IAM + catalog + policy spans
       +-- request persisted
       +-- outbox event:
             requestId, jobId, causationEventId,
             trace context được chuẩn hóa khi phù hợp
             |
             +-- Worker nhận event sau thời gian chờ
                   traceId = T2 (hoặc linked trace)
                   jobId = job_9101
                   stepId = provision-db
                   |
                   +-- provider API / catalog update
                   +-- audit events and status update
~~~

Vì request có thể chờ lâu hơn thời hạn lưu trace, worker có thể bắt đầu **trace mới liên kết** tới event/request cũ thay vì cố duy trì một span chạy hàng giờ. Trong OpenTelemetry, có thể dùng **span links** với ngữ cảnh hợp lệ từ producer, đồng thời đặt các thuộc tính nghiệp vụ tối thiểu như `request.id`, `job.id` và `action.id`. Việc lan truyền context qua queue phải tuân chuẩn/cơ chế của hệ thống, không trộn nhãn bảo mật với trace context.

### 9.2. Những thuộc tính truy vết hữu ích

| Thuộc tính logic | Gắn vào đâu? | Điều kiện bảo mật |
|---|---|---|
| `request.id`, `job.id`, `step.id` | Span/log/event có liên quan | Không chứa secret/PII trong ID |
| `action.id`, `action.version` | Admission và worker | Dùng tên ổn định, có kiểm soát |
| `service.id`, `environment` | Span/log theo scope | Lọc khi xem ngoài phạm vi quyền |
| `policy.version`, `decision.reason` | Audit và log admission | Không phát lộ nội dung nhạy cảm |
| `provider.operation_id` | Worker/provider log | Không nhầm ID với token bí mật |
| `resource.ref` | Catalog/worker/audit | Có thể bị giới hạn quyền xem |
| `trace.id`, `correlation.id` | Hỗ trợ tìm lời gọi kỹ thuật | Không dùng thay authorization |

Không nên đưa toàn bộ request payload, access token hoặc response cloud chứa thông tin bí mật vào span attributes. Sampling trace có thể làm thiếu thông tin kỹ thuật; **audit trọng yếu không được phụ thuộc vào trace sampling**.

### 9.3. Header và context từ bên ngoài là dữ liệu không đáng tin

Một client có thể gửi `traceparent` hoặc `X-Correlation-ID` tùy ý. Backend có thể tiếp nhận cho mục đích trace theo cấu hình, nhưng:

- Kiểm tra format và giới hạn độ dài để tránh log injection hoặc làm phình telemetry.
- Không dùng trace/correlation header làm actor, owner, approval hoặc bằng chứng quyền.
- Tạo request ID server-side và đảm bảo liên kết với principal đã xác thực.
- Ở trust boundary, thiết lập lại hoặc kiểm soát sampling/baggage theo chính sách.
- Tránh cho dữ liệu nhạy cảm của tenant A được gắn thành context sang hệ thống tenant B.

## 10. Từ audit event tới lịch sử người dùng có thể xem

Truy vết không chỉ phục vụ người vận hành. Portal/CLI nên cung cấp lịch sử dễ hiểu của một request, trong giới hạn quyền.

### 10.1. API truy vấn request và lịch sử

~~~http
GET /v1/requests/req_9101
Authorization: Bearer <access-token>
Accept: application/json
~~~

Phản hồi khi đang chạy:

~~~json
{
  "requestId": "req_9101",
  "status": "RUNNING",
  "actionId": "database.postgresql.provision",
  "serviceId": "billing-api",
  "requestedByDisplay": "Thành viên được ủy quyền của nhóm billing-api",
  "approval": {
    "status": "APPROVED",
    "reasonCode": "STAGING_COST_THRESHOLD"
  },
  "job": {
    "jobId": "job_9101",
    "currentStep": "configure-access"
  },
  "links": {
    "history": "/v1/requests/req_9101/events",
    "self": "/v1/requests/req_9101"
  }
}
~~~

Có thể thiết kế endpoint:

~~~http
GET /v1/requests/req_9101/events?limit=20&cursor=opaque-cursor
Authorization: Bearer <access-token>
Accept: application/json
~~~

với kết quả rút gọn:

~~~json
{
  "requestId": "req_9101",
  "events": [
    {
      "eventId": "evt_001",
      "type": "REQUEST_ACCEPTED",
      "occurredAt": "2026-12-01T09:00:00Z",
      "message": "Đã nhận yêu cầu cấp PostgreSQL."
    },
    {
      "eventId": "evt_002",
      "type": "APPROVAL_GRANTED",
      "occurredAt": "2026-12-01T09:05:30Z",
      "message": "Yêu cầu ngân sách đã được phê duyệt."
    },
    {
      "eventId": "evt_003",
      "type": "JOB_STARTED",
      "occurredAt": "2026-12-01T09:06:10Z",
      "message": "Hệ thống nền tảng đã bắt đầu cấp tài nguyên."
    }
  ],
  "nextCursor": null
}
~~~

**History API không nhất thiết trả toàn bộ audit payload.** Tên người duyệt, role nhạy cảm, cloud principal, provider resource ID hoặc thông tin bảo mật có thể cần bị che giấu hay chỉ hiện trong giao diện operator. Các event được hiển thị cần có thứ tự nhất quán, phân trang ổn định và định nghĩa rõ nếu độ trễ ghi audit khiến lịch sử cập nhật sau state snapshot.

### 10.2. Quyền đọc cần kiểm tra theo object

Biết `requestId` không phải bằng chứng truy cập. API cần:

1. Xác thực người xem.
2. Kiểm tra tenant, service ownership và chính sách chia sẻ/audit hiện hành.
3. Lọc event theo cấp quyền: requester, service owner, approver, platform operator.
4. Ẩn thông tin không cần thiết như danh tính riêng tư của người duyệt nếu chính sách yêu cầu.
5. Ghi audit khi có truy cập vào dữ liệu nhạy cảm và áp dụng rate limit phù hợp.

Nếu người dùng từng có quyền tạo request nhưng sau đó mất quyền với service, quyền **xem lịch sử** là quyết định riêng, không mặc nhiên được giữ hay thu hồi trong mọi tổ chức. Phải quy định theo chính sách sản phẩm.

## 11. Bảo vệ và lưu trữ bằng chứng truy vết

Một audit trail có thể tồn tại lâu hơn log kỹ thuật, nên yêu cầu bảo vệ cũng khác.

### 11.1. Dữ liệu tối thiểu, không lưu bí mật

**Nên lưu:** định danh actor đã xác thực, action, target ref, policy version, reason code, digest đầu vào, approval/job/resource refs, trạng thái, timestamp và metadata được phép.

**Không nên lưu trực tiếp:** mật khẩu, API token, private key, secret value, credential trong chuỗi kết nối, dữ liệu cá nhân không liên quan, bản sao đầy đủ payload nhạy cảm hoặc nội dung ticket bí mật. Nếu cần nội dung chi tiết phục vụ kiểm toán, lưu ở nơi được phân quyền/mã hóa phù hợp và tham chiếu từ audit record.

### 11.2. Chống sửa và kiểm soát quyền

- Giới hạn quyền **append/read/export/admin** tách biệt; worker thông thường không có quyền sửa lịch sử audit cũ.
- Ghi event theo cơ chế append-only và lưu backup/retention theo chính sách.
- Đối với yêu cầu bảo đảm cao, có thể dùng lưu trữ chống sửa, hash chain hoặc chữ ký/anchor bên ngoài; kiểm tra cả bảo vệ khóa và khả năng phát hiện gap.
- Mỗi lần export hoặc can thiệp quản trị audit cũng nên có dấu vết riêng.
- Đồng bộ thời gian và ghi cả mốc sự kiện, mốc nhận, sequence/version để xử lý clock skew.
- Phân vùng dữ liệu theo tenant, giới hạn vai trò đọc và áp dụng mã hóa khi lưu/truyền.

**Hash chain một mình không bảo đảm lịch sử không thể bị xóa hoặc viết lại** nếu kẻ tấn công kiểm soát cả dữ liệu lẫn gốc tin cậy. Muốn phát hiện thay đổi có ý nghĩa phải quản lý anchor/khóa/kiểm chứng độc lập phù hợp.

### 11.3. Retention không nên đồng nhất

| Loại dữ liệu | Yêu cầu lưu | Khi hết hạn |
|---|---|---|
| Request + quyết định phê duyệt | Phù hợp vận hành, trách nhiệm và quy định nội bộ | Archive/xóa theo chính sách |
| Audit event trọng yếu | Đủ để điều tra và phục vụ nghĩa vụ quản trị | Lưu chống sửa hoặc archive có kiểm soát |
| Debug log và distributed trace | Theo SLO, chi phí và độ nhạy dữ liệu | Xóa/tổng hợp theo thời hạn telemetry |
| Resource attribution trong catalog | Trong suốt vòng đời tài nguyên | Retire theo quy trình, giữ liên kết lịch sử khi cần |
| Idempotency key lookup | Đủ lâu cho retry và workflow | Có thể hết hạn khác với request/audit |

Không được xóa một resource đang tồn tại chỉ vì trace hoặc request record hết retention. Catalog cần duy trì ownership và vòng đời tài nguyên độc lập.

## 12. Truy vết các trường hợp đặc biệt

### 12.1. Tự động hóa không cần người phê duyệt

Một action `namespace.create` trong dev có thể được `ALLOW_AUTO` theo golden path. Audit cần ghi:

- Requester đã xác thực, action, target và digest.
- Policy version và `ALLOW_AUTO` cùng điều kiện/quota đã kiểm tra.
- Job ID, worker identity, provider operation và resource ID.
- Postconditions và status cuối.

Không nên tạo một “approver giả” là Platform Team hoặc máy chủ để lấp chỗ trống. **Không có phê duyệt riêng** là một trạng thái hợp lệ khi chính sách đã cho phép tự động.

### 12.2. Nhiều người duyệt

Nếu hành động cần cả `budget-owner` và `data-owner`, lưu **hai approval records độc lập** cùng role, thời gian, điều kiện, request digest và nguồn xác thực. Admission chỉ tạo job khi tập bằng chứng yêu cầu còn hiệu lực.

Không gộp thành `approved=true` làm mất khả năng biết ai đã xác nhận phần nào. Nếu một approver bị mất quyền hoặc approval hết hạn, ghi trạng thái **thiếu bằng chứng/duyệt lại**, không dùng approval kia để thay thế.

### 12.3. Ủy quyền và “acting on behalf of”

Khi một operator được ủy quyền gửi request cho team khác, cần lưu:

| Trường | Ý nghĩa |
|---|---|
| `initiatingActor` | Người thực sự nhấn gửi |
| `representedPrincipal` | Chủ thể mà hành động đại diện |
| `delegationId` | Bằng chứng ủy quyền có quản lý |
| `delegationScope` | Action/resource/môi trường được phép |
| `delegationExpiresAt` | Khi nào ủy quyền không còn hợp lệ |
| `authorizedBy` | Ai hoặc chính sách nào cấp ủy quyền |

Một bản ghi audit trung thực nêu rõ **operator A acting on behalf of team B**, không ghi như thể team B tự gửi yêu cầu. Thông tin ủy quyền phải được xác minh tại thời điểm cần thực thi.

### 12.4. Hủy và thao tác bù

Người gửi hủy request có thể khác người vận hành thực hiện compensation. Audit phải ghi **người yêu cầu hủy**, trạng thái khi nhận lệnh, **worker/operator thực hiện bù**, tài nguyên tác động, lý do và kết quả cleanup.

Nếu cloud đã tạo database nhưng bước tiếp theo thất bại, cần ghi tài nguyên còn lại và quá trình đối soát. Không chỉnh lịch sử thành “job chưa tạo gì” chỉ vì trạng thái cuối `FAILED`.

### 12.5. Khôi phục khẩn cấp (*break-glass*)

Nếu tổ chức có quy trình khẩn cấp, audit cần lý do, người kích hoạt, thời hạn quyền tạm, đối tượng bị tác động, thông báo và rà soát sau sự kiện. Đây là **quy trình đặc biệt được quản lý**, không phải cách tiện lợi để bỏ qua phê duyệt thường ngày.

## 13. Từ log tới bằng chứng có thể điều tra

Một sự cố ví dụ: đội vận hành tìm thấy PostgreSQL ngoài dự kiến trong `staging`. Họ cần lần ngược:

1. **Từ provider:** lấy resource ID, tag/label và cloud principal tạo tài nguyên, thời điểm và provider operation ID.
2. **Từ IDP resource attribution:** tìm `jobId` và `requestId` được ghi khi cấp phát.
3. **Từ job/step ledger:** xác định workflow version, worker identity, attempt và bước đã gọi provider.
4. **Từ admission:** xác minh `policyVersion`, kết quả guardrail, quyền của requester khi request được chấp nhận và lúc thực thi.
5. **Từ approval:** nếu yêu cầu duyệt, kiểm tra đúng approver, role, thời hạn và request digest.
6. **Từ request:** đọc ý định gốc, service/tenant, thời gian, người gửi và thay đổi trạng thái.
7. **Từ catalog và provider hiện tại:** xác nhận owner và cấu hình có còn khớp, không kết luận chỉ từ dữ liệu lịch sử.
8. **Nếu có bất thường:** ghi sự kiện điều tra, tác động, người xử lý và quyết định cleanup theo policy.

Trường hợp provider resource **không có tag/request reference** không được tự suy diễn từ tên gần giống. Có thể phải đối chiếu các nguồn audit của cloud và workflow theo khoảng thời gian, principal và operation ID; kết luận cần ghi mức độ chắc chắn.

### 13.1. Kiểm tra đối chiếu định kỳ

Một job reconciliation có thể phát hiện:

- Resource trong provider nhưng không có bản ghi catalog/attribution.
- Request `SUCCEEDED` nhưng resource chưa sẵn sàng hoặc ownership sai.
- Approval `EXPIRED` nhưng job vẫn được enqueue.
- Provider operation có cloud principal không thuộc danh sách worker được phép.
- Job `FAILED`/`CANCELLED` nhưng resource còn tồn và cleanup chưa được xử lý.
- Event `JOB_STARTED` thiếu admission hoặc approval evidence bắt buộc.
- Audit sequence thiếu event hoặc event có timestamp/version bất thường.

Đối chiếu không nên tùy tiện xóa tài nguyên lạ: trước hết phân loại, cô lập khi thích hợp và chuyển đúng owner xem xét.

## 14. Thước đo vận hành và trải nghiệm nhà phát triển

Một nền tảng có audit log nhiều chưa chắc truy vết tốt. Cần đo **khả năng hoàn tất hành trình từ request tới kết quả**.

| Chỉ số | Điều cần biết |
|---|---|
| Tỷ lệ job có `requestId` hợp lệ | Worker có luôn liên kết đến ý định được cấp phép không? |
| Tỷ lệ resource có provenance tới request/job | Có tài nguyên “mồ côi” trong cloud/catalog không? |
| Tỷ lệ request cần duyệt có đầy đủ approval evidence | Có gap giữa chính sách và thực thi không? |
| Tỷ lệ event audit có actor/target/policy version | Bằng chứng có đủ để điều tra không? |
| Số lần job bị chặn do admission không hợp lệ | Guardrail bảo vệ worker hiệu quả đến đâu? |
| Độ trễ audit event phát sinh → có thể truy vấn | Lịch sử có cập nhật kịp phục vụ hỗ trợ không? |
| Tỷ lệ event trùng/đến sai thứ tự được xử lý an toàn | Pipeline audit có chịu được retry không? |
| Thời gian tìm từ resource → request → approver | Operator có điều tra được nhanh không? |
| Tỷ lệ request hoàn tất có link catalog hoạt động | Người dùng có sử dụng được kết quả không? |
| Tỷ lệ sự cố có đầy đủ chuỗi bằng chứng | Khả năng điều tra và quy trách nhiệm có cải thiện không? |

Với trải nghiệm lập trình viên, có thể hỏi: “Khi yêu cầu bị chậm hoặc thất bại, bạn có tìm được mã theo dõi, lý do, người cần phê duyệt và cách xử lý tiếp không?” Kết hợp phản hồi này với telemetry để cải thiện portal, CLI, thông báo và tài liệu golden path.

## 15. Những sai lầm thiết kế thường gặp

| Sai lầm | Rủi ro | Cách khắc phục |
|---|---|---|
| Chỉ lưu `requestedBy` từ JSON client | Giả mạo danh tính | Lấy actor từ IdP/token đã xác minh |
| Log “người dùng đã tạo cloud resource” dù worker dùng role riêng | Sai lệch trách nhiệm | Ghi requester và executor tách biệt |
| Dùng `jobId` thay cho `requestId` khi chờ duyệt | Mất dấu trước khi job tồn tại | Request ID bền vững xuyên vòng đời |
| Dùng `correlationId` để chứng minh thẩm quyền | Client có thể tự đặt ID | Phân quyền/approval dựa nguồn tin cậy |
| Ghi `approved=true` không có approver hoặc digest | Không biết ai duyệt nội dung nào | Approval record gắn request/version/role |
| Job được phát hành trước khi lưu quyết định | Worker chạy không có hồ sơ admission | Ghi request/decision/job/outbox nhất quán |
| Không liên kết cloud principal/provider operation | Không truy từ cloud về IDP | Resource attribution và provider audit |
| Chỉ dùng debug log làm audit | Log có thể thiếu, bị sampling hoặc hết hạn | Audit event riêng, bền vững và bảo vệ |
| Dùng timestamp để sắp thứ tự tuyệt đối giữa mọi host | Clock skew và sự kiện muộn | Version/sequence tại nguồn, occurred/recorded time |
| Cho mọi người xem audit đầy đủ | Rò rỉ dữ liệu nhạy cảm, thông tin cá nhân | Authorization theo object/role, lọc trường |
| Log nguyên token hoặc credential | Rò rỉ bí mật | Chỉ lưu ref/digest/metadata cần thiết |
| Xóa/sửa event lỗi sau khi reconciliation | Mất lịch sử thật | Append event bổ sung và link causation |
| Không lưu actor khi operator cleanup | Không biết ai thay đổi tài nguyên sau yêu cầu | Audit manual remediation riêng |
| Cho rằng hash chain tự bảo đảm không thể sửa | Tin sai mức độ bảo vệ | Quản lý anchor/khóa/kiểm chứng độc lập |
| Không có đối chiếu cloud–catalog–request | Tài nguyên mồ côi không bị phát hiện | Reconciliation định kỳ và cảnh báo |

## 16. Kiểm thử truy vết đầu cuối

Tiêu chí chấp nhận quan trọng: **mọi tài nguyên do IDP cấp phát đều truy được về request hợp lệ, quyết định quyền/chính sách, phê duyệt cần thiết (nếu có) và danh tính executor thực sự**.

| Kịch bản | Kết quả mong đợi | Cần xác minh |
|---|---|---|
| Người dùng tạo request từ portal | Actor trong audit lấy từ IdP | Không tin `requestedBy` client |
| CI gửi request bằng workload identity | Có identity CI/repository đã xác minh | Không gán nhầm người thật |
| Request cần approval | Có request ID, approval record, chưa có job trước duyệt | `jobId=null` trong chờ duyệt |
| Approver đúng vai trò duyệt | Lưu approver, role, digest, policy version | Bằng chứng trùng nội dung đã xem |
| Người không có quyền duyệt cố POST | Từ chối và ghi attempt an toàn | Không tạo approval hợp lệ |
| Requester tự duyệt khi policy cấm | Bị từ chối | Tách nhiệm vụ |
| Quyền requester bị thu hồi trong lúc chờ | Revalidation chặn job | Approval cũ không vượt authz |
| Cùng idempotency key/payload retry | Một request, một chuỗi approval/job | Không tạo provenance trùng |
| Queue gửi event hai lần | Dedup event/job | Không tạo hai resource |
| Worker crash sau cloud create | Resource được đối soát với request | Có provider operation và owner |
| Worker dùng cloud role sai phạm vi | Chặn/cảnh báo | Audit executor identity chính xác |
| Cloud trả timeout nhưng tạo tài nguyên | Event về trạng thái chưa chắc chắn rồi reconciliation | Không ghi kết luận sai |
| Người dùng tra cứu request ngoài tenant | Bị từ chối hoặc che giấu | Không lộ metadata |
| Trace bị sampling hoặc hết retention | Audit vẫn có bằng chứng trọng yếu | Không phụ thuộc trace |
| Approval hết hạn nhưng callback đến muộn | Không phát job | Audit ghi trạng thái đúng |
| Policy đổi version | Lưu phiên bản đã đánh giá và quyết định lại | Không dựa vô điều kiện vào snapshot cũ |
| Request bị hủy khi đang cấp phát | Lưu người hủy, executor cleanup, resource còn dư | Không đánh dấu sai thành “chưa từng tạo” |
| Operator thực hiện break-glass | Có actor, lý do, phạm vi, thời hạn | Có đường rà soát riêng |
| Đối chiếu thấy resource không có request | Gắn cờ và điều tra | Không tự gán owner theo tên |
| Audit pipeline mất kết nối | Event được buffer/outbox/retry, có cảnh báo | Không mất dấu âm thầm |
| Hai event cập nhật trạng thái đến sai thứ tự | Snapshot không lùi terminal state | Version/state guard đúng |

Kiểm thử tích hợp cần kiểm tra **request store, approval store, audit events, outbox, worker, provider audit và service catalog**. Một endpoint trả đúng `200 OK` không chứng minh toàn bộ chuỗi bằng chứng đã được lưu.

## 17. Checklist trước khi công bố self-service action

Với action mới như **“Tạo dịch vụ từ template”**, **“Cấp namespace”**, **“Tạo preview environment”** hay **“Triển khai staging”**, đội nền tảng cần trả lời:

1. Requester được xác thực từ nguồn nào? Có xác minh tenant, action và service ownership không?
2. Request ID được tạo/lưu khi nào, có giữ nguyên qua approval, retry và cleanup không?
3. Action/version, target, request digest và policy decision được lưu ở đâu?
4. Có yêu cầu phê duyệt không? Approver identity, role, thời hạn và digest được chứng minh thế nào?
5. Người duyệt có bị cấm tự duyệt hay giới hạn phạm vi không? Thay đổi quyền trong lúc chờ xử lý ra sao?
6. Executable job được tạo khi nào? Nó có admission/approval evidence và outbox event không?
7. Worker dùng workload identity nào, quyền tối thiểu ra sao, có mapping tới cloud principal không?
8. Mỗi provider operation và resource có liên kết ngược về job/request không?
9. Event audit có schema, actor, timestamp, sequence, reason code và kết quả rõ ràng không?
10. Trace/correlation ID có giúp debug mà không bị dùng sai làm chứng cứ quyền không?
11. Portal/CLI có cho người dùng xem lịch sử và kết quả theo đúng quyền không?
12. Audit log được bảo vệ, lọc dữ liệu nhạy cảm và lưu theo chính sách nào?
13. Reconciliation và alert có phát hiện resource, job hoặc approval thiếu provenance không?
14. Có kiểm thử event trùng, mất kết nối, callback muộn và can thiệp thủ công không?

### Bài tập thực hành: lần ngược một preview environment

Một preview environment cho pull request được tạo bằng template chuẩn: worker cấp namespace, deploy workload, tạo private endpoint và đăng ký catalog. Yêu cầu do CI kích hoạt và có thể cần chủ ngân sách duyệt khi vượt quota.

Hãy thiết kế **chuỗi bằng chứng** cho các tình huống:

- **A.** Preview được tạo tự động trong quota. Cần ghi identity CI/repository, policy `ALLOW_AUTO`, job/step và provider resource ID; **không bịa approver**.
- **B.** Preview vượt quota chuẩn và cần duyệt. Ghi hai bản ghi tách biệt: identity requester CI và approver budget owner; approval gắn đúng request digest.
- **C.** Worker tạo namespace thành công nhưng crash trước khi ghi catalog. Dùng provider operation/nhãn đáng tin để đối soát, ghi event phục hồi và cập nhật resource attribution.
- **D.** Operator dùng quyền khẩn cấp để thu hồi private endpoint của preview lỗi. Ghi operator là actor của thao tác mới, quyền khẩn cấp, lý do, target, request gốc và kết quả; không sửa lịch sử để cho rằng CI đã tự xóa endpoint.

Thiết kế tối thiểu các event `REQUEST_ACCEPTED`, `POLICY_EVALUATED`, `APPROVAL_GRANTED` (khi cần), `JOB_STARTED`, `RESOURCE_CREATED`, `REQUEST_SUCCEEDED` và `MANUAL_REMEDIATION_PERFORMED`. Chọn trường chung, mã liên kết, quyền xem audit, thời hạn lưu và một truy vấn “từ resource ID tìm lại ai đã yêu cầu, ai đã duyệt và worker nào thực thi”.

**Truy vết đáng tin là khả năng nối một ý định được xác thực với quyết định có thẩm quyền và tác động thực tế lên hạ tầng.** Khi IDP tách requester, approver và executor, giữ định danh nhất quán, bảo vệ audit và đối chiếu với provider/catalog, lập trình viên có thể tự theo dõi yêu cầu còn đội nền tảng có đủ bằng chứng để vận hành, kiểm toán và khắc phục sự cố.
