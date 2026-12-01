# Kiểm tra quyền và chính sách trước khi tạo công việc

Trong **Internal Developer Platform (IDP)**, một yêu cầu tự phục vụ thường kích hoạt một **công việc (job/workflow execution)** có khả năng tạo repository, cấp database, thay đổi quyền hoặc triển khai ứng dụng. Công việc đó có thể chạy bằng danh tính kỹ thuật của nền tảng, vốn có quyền hạ tầng rộng hơn người gửi yêu cầu. Vì vậy, hệ thống phải **kiểm tra quyền và chính sách trước khi tạo công việc có thể thực thi**.

Trong chương **Quy trình yêu cầu**, bước kiểm tra này là điểm nối giữa **service catalog** (chủ sở hữu, phạm vi dịch vụ), **template** (cấu hình chuẩn), **self-service API** (tiếp nhận yêu cầu), **policy/guardrail** (điều kiện được phép) và hệ thống điều phối. Mục tiêu là để lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua **golden path** mà vẫn bảo đảm danh tính, chi phí, bảo mật và khả năng truy vết.

Bài viết làm rõ thứ tự kiểm tra, cách phân biệt request với executable job, mẫu API và chính sách, xử lý phê duyệt, lỗi cạnh tranh và những ca kiểm thử cần có. Các ví dụ là **thiết kế minh họa**, không phải cấu hình chính thức cho một công cụ IDP.

## 1. Vì sao cần cổng kiểm tra trước khi tạo job?

Giả sử portal có nút “Cấp PostgreSQL”. Người dùng chọn `serviceId=billing-api` và môi trường `staging`. Nếu API đưa payload vào queue trước khi xác định ai có quyền gọi và cấu hình nào được phép, worker có thể:

- Cấp database cho một dịch vụ mà người gửi không sở hữu.
- Chạy trong production dù người gửi chỉ được quyền thao tác ở dev.
- Tạo database public khi chính sách yêu cầu private.
- Tạo nhiều tài nguyên trùng sau khi client retry.
- Dùng quá quota hoặc để tài nguyên không gắn owner.

Một **admission gate** quyết định liệu một yêu cầu có đủ điều kiện trở thành công việc hay chưa. Điểm kiểm tra này phải nằm ở hệ thống phía server, trên đường đi chung của portal, CLI và API.

**Ba đối tượng cần phân biệt:**

| Đối tượng | Ý nghĩa | Khi nào được tạo? |
|---|---|---|
| **Request record** | Nội dung yêu cầu, người gửi, trạng thái và lý do | Có thể có khi yêu cầu chờ phê duyệt |
| **Approval record** | Bằng chứng người có thẩm quyền chấp thuận một nội dung cụ thể | Khi chính sách yêu cầu người duyệt |
| **Executable job** | Công việc mà worker có thể nhận và gây thay đổi tài nguyên thật | Chỉ sau khi admission và mọi approval cần thiết đã hợp lệ |

Với `PENDING_APPROVAL`, có thể lưu request và gửi thông báo phê duyệt, nhưng **không tạo job cấp phát**. Nếu cần workflow xử lý thông báo, workflow này phải được tách khỏi quyền thay đổi hạ tầng.

## 2. Phân biệt các loại kiểm tra

“Kiểm tra quyền và chính sách” không phải một phép so sánh duy nhất.

| Lớp | Câu hỏi | Nguồn dữ liệu | Tình huống minh họa |
|---|---|---|---|
| **Authentication** | Ai đang gửi yêu cầu? | IdP, token/session, workload identity | Token của nhân viên hoặc pipeline còn hợp lệ |
| **Authorization** | Người đó được làm gì trên tài nguyên nào? | IAM, RBAC/ABAC, service catalog | Có quyền tạo DB cho `billing-api` trên dev |
| **Input validation** | Payload có đúng hợp đồng không? | Schema/version của action | `plan` thuộc `small` hoặc `medium` |
| **Precondition** | Trạng thái hiện tại cho phép thực hiện không? | Inventory, quota, trạng thái dịch vụ | Chưa trùng tên và còn quota |
| **Policy/guardrail** | Cấu hình có tuân thủ giới hạn tổ chức không? | Policy engine, baseline bảo mật/chi phí | Database phải private |
| **Approval** | Trường hợp cần phán đoán đã được người có thẩm quyền duyệt chưa? | Approval service và bằng chứng | Budget owner duyệt gói lớn |

**Có quyền không đồng nghĩa được chọn mọi cấu hình.** Một người có quyền tạo DB trong dev vẫn có thể bị cấm tạo DB public. Ngược lại, một payload tuân thủ tất cả điều kiện bảo mật vẫn không hợp lệ nếu người gửi không có quyền với dịch vụ.

### 2.1. Phân quyền phải có đối tượng và ngữ cảnh

Một chính sách quyền đủ chặt thường có bốn phần:

- **Subject:** người hoặc workload đã xác thực, nhóm, vai trò, tenant.
- **Action:** hành động như `database.create`, `deployment.promote`, `namespace.delete`.
- **Resource:** service/project, môi trường, cluster hoặc tài nguyên đích.
- **Context:** loại dữ liệu, thời điểm, mức độ quan trọng, yêu cầu hiện tại.

Ví dụ: “Thành viên được ủy quyền của `billing-api` được tạo database gói chuẩn ở `dev`, nhưng không được thay đổi quyền IAM production”. Một role toàn cục `developer` không chứng minh người dùng có quyền trên mọi service.

**Không tin** các trường do client tự khai như `isAdmin`, `ownerTeam`, `approved`, `estimatedCost`, `quotaRemaining`. Các thuộc tính này phải lấy từ nguồn được quản trị.

### 2.2. Chính sách cần trả quyết định rõ ràng

| Quyết định | Ý nghĩa | Hành động của API |
|---|---|---|
| `ALLOW_AUTO` | Đủ quyền, đầu vào và guardrail hợp lệ, không cần duyệt riêng | Tiếp tục kiểm tra cạnh tranh, ghi job |
| `REQUIRE_APPROVAL` | Được phép xin duyệt nhưng chưa đủ bằng chứng để thực thi | Ghi request đang chờ, chưa tạo executable job |
| `DENY` | Thiếu quyền hoặc vi phạm điều kiện bắt buộc | Từ chối, ghi reason code và audit thích hợp |
| `INDETERMINATE` / lỗi đánh giá | Thiếu dữ liệu đáng tin hoặc nguồn chính sách lỗi | Không phát hành job; trả lỗi/trạng thái có thể thử lại |

Quy tắc ưu tiên là **`DENY` thắng `REQUIRE_APPROVAL`, và chỉ `ALLOW_AUTO` mới đi thẳng đến cấp phép job**. Không dùng phê duyệt như một cách bỏ qua hard guardrail. Ngoại lệ bảo mật, nếu được tổ chức cho phép, phải có quy trình riêng, phạm vi và thời hạn riêng.

## 3. Trình tự xử lý tại cổng tiếp nhận

~~~mermaid
flowchart TD
    A["Portal / CLI / API: gửi request"] --> B["Xác thực danh tính"]
    B -->|Không hợp lệ| E1["401: từ chối"]
    B -->|Hợp lệ| C["Chuẩn hóa payload và kiểm tra schema"]
    C -->|Sai input| E2["400 / 422: lỗi đầu vào"]
    C -->|Hợp lệ| D["Lấy ownership, IAM, quota, policy từ nguồn tin cậy"]
    D -->|Nguồn lỗi| E3["503: chưa thể quyết định"]
    D -->|Đủ dữ liệu| F["Authorize action + resource + context"]
    F -->|Thiếu quyền| E4["403: từ chối"]
    F -->|Có quyền| G["Đánh giá hard guardrail và điều kiện phê duyệt"]
    G -->|DENY| E5["403 / 422: từ chối theo chính sách"]
    G -->|REQUIRE_APPROVAL| H["Lưu request PENDING_APPROVAL"]
    H --> I["Chờ duyệt và kiểm tra lại"]
    I -->|Không còn hợp lệ| E6["Từ chối, hết hạn hoặc yêu cầu duyệt lại"]
    I -->|Đủ điều kiện| J["Admission cấp phép thực thi"]
    G -->|ALLOW_AUTO| J
    J --> K["Idempotency, quota reservation, uniqueness"]
    K -->|Không đạt| E7["409 / 429 hoặc lỗi phù hợp"]
    K -->|Đạt| L["Ghi job bền vững + outbox event"]
    L --> M["Worker chạy template"]
    M --> N["Xác minh postconditions, cập nhật catalog/audit"]
~~~

Thứ tự cụ thể có thể tối ưu theo hệ thống, nhưng invariant quan trọng là: **không được tạo executable job hay phát message khiến worker cấp phát trước khi yêu cầu được chấp thuận đầy đủ**. Form frontend có thể chạy preflight để báo sớm, nhưng backend vẫn phải kiểm tra lại toàn bộ vì CLI và request trực tiếp có thể bỏ qua form.

### 3.1. Bước 1 — Xác thực người hoặc workload gọi

Máy chủ xác minh token/session, issuer, audience, thời hạn, tenant và phạm vi cần thiết. Với CI/CD, cần xác định workload tương ứng repository/service nào và được triển khai đến môi trường nào. Không cho mọi tài khoản tự động hóa dùng quyền quản trị mặc định.

Nếu không xác thực được, trả lỗi phù hợp và không tạo job. Ghi dấu vết an ninh ở mức thích hợp nhưng không lưu access token vào log.

### 3.2. Bước 2 — Chuẩn hóa đầu vào

Một hợp đồng action có phiên bản nên mô tả:

| Trường | Ràng buộc minh họa | Mục đích |
|---|---|---|
| `serviceId` | Bắt buộc, ID tồn tại trong catalog và thuộc phạm vi được phép | Xác định đối tượng |
| `environment` | Thuộc danh sách môi trường hỗ trợ cho action | Tránh nhầm cluster |
| `resourceName` | Định dạng hợp lệ, duy nhất trong phạm vi | Tránh trùng tên |
| `plan` | `small` hoặc `medium`, mặc định an toàn | Chuẩn hóa cấu hình |
| `networkMode` | `private` theo baseline | Hạn chế bề mặt tấn công |
| `retentionDays` | Số nguyên trong giới hạn cho phép | Dọn dẹp tài nguyên |
| `idempotencyKey` | Định dạng/độ dài hợp lệ, có phạm vi lưu khóa | Chống tạo trùng khi retry |

Validation kiểm tra kiểu, thiếu trường, tập giá trị, ràng buộc liên trường và phiên bản schema. Nhưng giá trị đúng cú pháp như `environment=production` có thể vẫn bị **authorization hoặc policy** từ chối với một action chỉ cho `dev/staging`.

### 3.3. Bước 3 — Nạp ngữ cảnh đáng tin

- **Service catalog:** service có tồn tại, còn hoạt động, owner/team, độ quan trọng, môi trường hỗ trợ.
- **IAM/IdP:** nhóm và quyền thực tế của actor đối với resource đã chọn.
- **Policy engine:** version, hard guardrail, ngưỡng phê duyệt.
- **Quota/budget:** hạn mức, lượng sử dụng, reservation, dự toán chi phí có nguồn đáng tin.
- **Template registry:** golden path và các phiên bản đã được duyệt.

Nếu một nguồn dữ liệu thiết yếu không khả dụng, **không mặc định thành được phép**. Hệ thống cần phân biệt lỗi tạm thời `POLICY_UNAVAILABLE` với lỗi xác định `NOT_AUTHORIZED`. Cache quyền/policy phải có giới hạn độ mới, cơ chế vô hiệu hóa hoặc kiểm tra lại khi quyền bị thu hồi.

### 3.4. Bước 4 — Phân quyền theo action, service và môi trường

Một truy vấn quyền minh họa:

~~~text
canPerform(
  actor    = verifiedPrincipal,
  action   = "database.create",
  resource = "service/billing-api",
  context  = {
    tenant: verifiedTenant,
    environment: "staging",
    plan: "medium"
  }
)
~~~

Máy chủ lấy `verifiedTenant` từ danh tính đáng tin; không dùng `tenantId` trong request làm bằng chứng rằng actor thuộc tenant đó. Tương tự, `serviceId` là **đối tượng cần xét quyền**, không phải chứng cứ có quyền.

Khi actor không có quyền, không nên trả toàn bộ thông tin nhạy cảm về resource. Tùy chính sách bảo mật, hệ thống có thể che giấu sự tồn tại của service. Audit nội bộ vẫn phải ghi được lý do thật và có quyền truy cập phù hợp.

### 3.5. Bước 5 — Đánh giá chính sách và tiền điều kiện

Ví dụ với hành động tạo PostgreSQL:

| Kiểm tra | Kết quả minh họa |
|---|---|
| Owner hợp lệ, `dev/small`, private, quota đủ | `ALLOW_AUTO` |
| Owner hợp lệ, `staging/medium`, vượt ngưỡng chi phí tự động nhưng được phép xin duyệt | `REQUIRE_APPROVAL` |
| Cấu hình database public bị policy cấm | `DENY` |
| Người gửi không được quản lý service | `DENY` |
| Production chưa được hỗ trợ trong action này | `DENY` và gợi ý golden path production |
| Policy service không phản hồi | `INDETERMINATE`, dừng phát hành job |

Dùng ngưỡng phê duyệt chỉ cho loại rủi ro đã được phép xét duyệt, chẳng hạn chi phí hoặc thay đổi được quy trình chấp nhận. Điều kiện không thể ngoại lệ bằng approval phải được chặn.

## 4. Khai báo chính sách kiểm tra trước khi tạo job

Một bản đặc tả khái niệm có thể được mô tả như sau.

~~~yaml
# Ví dụ mang tính giải thích, không phải schema thực thi của công cụ cụ thể.
action:
  id: database.postgresql.provision
  version: 1
  executionMode: asynchronous
  ownerTeam: platform-engineering

input:
  required: [serviceId, environment, resourceName]
  environment:
    enum: [dev, staging]
  plan:
    enum: [small, medium]
    default: small
  networkMode:
    enum: [private]
    default: private

admission:
  requireAuthentication: true
  authorization:
    action: database.create
    target: "service/{serviceId}"
    scopedBy: [tenant, environment]
  hardDenies:
    - when: "caller.canManage(serviceId, environment) == false"
      code: NOT_AUTHORIZED
    - when: "networkMode != private"
      code: NETWORK_MODE_FORBIDDEN
    - when: "quotaAvailable < requestedQuota"
      code: QUOTA_INSUFFICIENT
  requireApproval:
    - when: "environment == staging && plan == medium"
      code: STAGING_MEDIUM_APPROVAL
      approverRole: service-budget-owner
      noSelfApproval: true
      expiresAfterHours: 24
  autoAllowWhen: "allChecksPass && noApprovalRequired"

job:
  allowedOnlyAfter: admission-authorized
  enqueue: transactional-outbox
  idempotencyScope: "tenant+actor+action+idempotencyKey"
  template: postgresql-standard-v1

audit:
  fields:
    - requestId
    - actor
    - actionId
    - target
    - requestDigest
    - policyVersion
    - admissionDecision
    - reasonCodes
    - approvalEvidenceId
    - jobId
~~~

Các giá trị `caller.canManage` và `quotaAvailable` là **biến khái niệm**. Trong triển khai thật, phải ánh xạ chúng tới dữ liệu IAM, catalog và quota đáng tin. Không cho client cung cấp trực tiếp những giá trị đó hoặc tự xác nhận `approved=true`.

## 5. Khi nào tạo request, khi nào tạo executable job?

Nhiều API hoạt động bất đồng bộ, nên **nhận yêu cầu** và **tạo tài nguyên** là hai mốc khác nhau.

### 5.1. Yêu cầu được phép tự động

~~~http
POST /v1/actions/database.postgresql.provision/requests
Authorization: Bearer <access-token>
Idempotency-Key: billing-dev-db-001
Content-Type: application/json

{
  "serviceId": "billing-api",
  "environment": "dev",
  "resourceName": "billing-report-db",
  "plan": "small",
  "networkMode": "private"
}
~~~

Sau khi API đã xác thực, phân quyền, đánh giá policy, giữ quota theo quy tắc và ghi job bền vững, có thể phản hồi:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_3001
Content-Type: application/json

{
  "requestId": "req_3001",
  "status": "QUEUED",
  "jobId": "job_8741",
  "admission": {
    "decision": "ALLOW_AUTO",
    "policyVersion": "2026.12"
  }
}
~~~

`202 Accepted` xác nhận đã tiếp nhận để xử lý, **không bảo đảm PostgreSQL đã sẵn sàng**. Chỉ chuyển `SUCCEEDED` khi postconditions đã đạt: database sẵn sàng, owner và network policy đúng, catalog đã cập nhật và tham chiếu credential an toàn.

### 5.2. Yêu cầu cần phê duyệt

Với `staging/medium`, có thể trả:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_3002
Content-Type: application/json

{
  "requestId": "req_3002",
  "status": "PENDING_APPROVAL",
  "jobId": null,
  "admission": {
    "decision": "REQUIRE_APPROVAL",
    "reasonCode": "STAGING_MEDIUM_APPROVAL",
    "approverRole": "service-budget-owner"
  }
}
~~~

Yêu cầu được lưu nhưng **chưa có executable job**. Sau khi nhận approval, hệ thống phải đối chiếu người duyệt, request digest, phạm vi, thời hạn, policy và điều kiện còn hiệu lực trước khi tạo job. Nếu quyền người gửi bị rút trong thời gian chờ, approval trước đó không được dùng để vượt qua việc mất quyền.

### 5.3. Yêu cầu bị từ chối

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "error": {
    "code": "NETWORK_MODE_FORBIDDEN",
    "message": "Hành động này chỉ cho phép kết nối database private.",
    "correlationId": "corr_8192"
  }
}
~~~

Nếu `public` đã bị loại ngay ở tầng schema, API có thể trả `422` thay vì `403`. Mã HTTP là lựa chọn thiết kế cần nhất quán; điều kiện cốt lõi là **không phát sinh job cấp phát** khi yêu cầu bị từ chối.

| Tình huống | HTTP minh họa | Tạo executable job? |
|---|---|---|
| Không xác thực được | `401 Unauthorized` | Không |
| Không có quyền đối với service | `403 Forbidden` | Không |
| Input sai schema | `400 Bad Request` hoặc `422 Unprocessable Content` | Không |
| Vi phạm policy | `403` hoặc `422` theo hợp đồng | Không |
| Cùng idempotency key nhưng payload khác | `409 Conflict` | Không tạo job mới |
| Vượt rate limit | `429 Too Many Requests` | Không |
| Policy/IAM phụ thuộc lỗi tạm thời | `503 Service Unavailable` | Không |
| Đủ điều kiện, còn chờ phê duyệt | `202 Accepted` và `PENDING_APPROVAL` | Không |
| Đủ điều kiện chạy, job lưu thành công | `202 Accepted` và `QUEUED` | Có |

Không nên báo `403` khi policy engine tạm thời không khả dụng, vì người dùng sẽ hiểu nhầm thành thiếu quyền.

## 6. Chống race condition giữa kiểm tra và cấp phát

Một nguy cơ lớn là **time-of-check to time-of-use (TOCTOU)**: người dùng có quyền tại lúc gửi request, nhưng bị thu hồi trước khi worker thực thi; hoặc quota còn đủ tại lúc đọc nhưng đã được request khác sử dụng.

| Điểm kiểm tra | Nhiệm vụ | Giới hạn |
|---|---|---|
| **Preflight** trước khi gửi | Giúp form báo lỗi/ảnh hưởng sớm | Không phải phê chuẩn cuối |
| **Admission** trước khi tạo job | Quyết định quyền, policy, quota, approval, idempotency | Cần đồng bộ với bước ghi job |
| **Execution boundary** trước tác động nhạy cảm | Xem lại các điều kiện động và hiệu lực admission | Cần tránh worker thực thi bằng quyền không còn hợp lệ |

Chỉ “kiểm tra lại hai lần” không thể bảo đảm quota không vượt nếu hai request chạy đồng thời. Với tài nguyên dùng chung, cần **reservation, unique constraint, lock hoặc cập nhật nguyên tử** tại nguồn sở hữu trạng thái.

### 6.1. Idempotency: retry không tạo thêm tài nguyên

Client có thể retry vì timeout dù server đã ghi job. Một thiết kế tốt cần:

1. Nhận `Idempotency-Key` trong phạm vi rõ ràng, ví dụ tenant + actor + action.
2. Ràng buộc khóa với digest của payload chuẩn hóa.
3. Nếu cùng khóa và cùng payload, trả lại cùng request/job và trạng thái hiện có.
4. Nếu cùng khóa nhưng payload khác, trả xung đột.
5. Dùng unique constraint hoặc giao dịch để hai request đồng thời không cùng vượt qua bước tìm khóa.

**Thời hạn lưu khóa** phải được công bố. Idempotency ở API chưa đủ nếu worker hoặc provider cấp phát có thể xử lý event trùng; những bước gây tác động cũng cần cơ chế chống tạo trùng.

### 6.2. Ghi job và gửi queue an toàn

Tránh hai tình huống: đã ghi `QUEUED` nhưng chưa phát được message, hoặc đã phát message nhưng job chưa được lưu đúng.

**Transactional outbox** là một lựa chọn: cùng một giao dịch cơ sở dữ liệu lưu job record và outbox event, sau commit mới phát sự kiện. Worker có thể nhận event lặp nên phải xử lý idempotent. Nếu quota ở dịch vụ độc lập, không thể tuyên bố có giao dịch nguyên tử xuyên hệ thống chỉ nhờ outbox; cần reservation/lease và cơ chế bù trừ khi ghi job thất bại.

### 6.3. Quyền và policy có thể thay đổi sau admission

Với request chờ phê duyệt hoặc job chờ trong queue lâu:

- Kiểm tra lại quyền của actor đối với service và môi trường.
- Xác minh phê duyệt khớp request bất biến, không hết hạn và đúng approver.
- Áp dụng quy tắc chuyển phiên bản policy đã được công bố.
- Kiểm tra lại quota, trạng thái tài nguyên và giới hạn quan trọng ngay trước khi cấp phát.
- Không cho callback duyệt đến trễ làm sống lại request đã hủy/hết hạn.

Với job đang chạy nhiều bước, cần xác định những **ranh giới nhạy cảm** phải tái kiểm tra và cách xử lý khi điều kiện thay đổi giữa chừng. Không tuyên bố có thể hoàn tác an toàn nếu tài nguyên đã được tạo một phần; phải ghi trạng thái cleanup cụ thể.

## 7. Worker phải xác minh ngữ cảnh admission

Admission gate hữu ích nhưng không nên là lớp phòng vệ duy nhất. Worker thường được cấp quyền thực thi trên cloud/cluster nên cần tránh trở thành **confused deputy**.

Một job an toàn thường mang:

- `requestId`, `jobId`, `actionId`, phiên bản action/template.
- Actor, tenant, service/resource và các thông số đã chuẩn hóa.
- `policyVersion`, kết quả admission, thời gian, mã lý do, approval reference/digest nếu có.
- Quota reservation ID, idempotency key hoặc định danh ổn định tương đương.
- Correlation ID cho API, worker log, trace và audit.

Worker phải xác nhận job đến từ **kênh đáng tin** và có record admission hợp lệ, không tin message tùy ý do bên ngoài gửi trực tiếp. Danh tính kỹ thuật của worker nên có **quyền tối thiểu và phạm vi hẹp** theo action/môi trường. Tránh để mọi workflow sử dụng một token quản trị chung cho toàn bộ hạ tầng.

Nếu cần secret, worker nhận **tham chiếu** và lấy secret bằng quyền phù hợp; không ghi giá trị bí mật trong job payload, queue, log hay API response.

## 8. Pseudocode admission gate

Pseudocode dưới đây mô tả trách nhiệm logic. Các hàm giao dịch, lưu request và quota reservation cần được hiện thực theo công nghệ cụ thể.

~~~text
submitRequest(httpRequest):
    actor = authenticate(httpRequest)
    if actor == null:
        return error(401, "UNAUTHENTICATED")

    input = validateAndNormalize(httpRequest.body)
    if input.invalid:
        return error(422, "INVALID_INPUT")

    existing = findByIdempotencyKey(
        actor.tenant, actor.id, input.actionId, httpRequest.idempotencyKey
    )
    if existing:
        if existing.requestDigest != digest(input):
            return error(409, "IDEMPOTENCY_KEY_REUSED")
        return existing.currentResponse

    context = loadTrustedContext(actor, input)
    if context.unavailable:
        return error(503, "ADMISSION_DEPENDENCY_UNAVAILABLE")

    if not authorize(actor, input.actionId, context.target, context):
        auditDecision("DENY", "NOT_AUTHORIZED")
        return error(403, "NOT_AUTHORIZED")

    decision = evaluatePolicy(input, context)
    if decision == DENY:
        auditDecision("DENY", decision.reason)
        return error(403, decision.reason)
    if decision == INDETERMINATE:
        return error(503, "POLICY_UNAVAILABLE")

    if decision == REQUIRE_APPROVAL:
        pending = savePendingRequestWithUniqueIdempotencyKey(
            actor, input, digest(input), decision
        )
        return accepted(pending, "PENDING_APPROVAL")

    reservation = reserveQuotaAndTargetSafely(input, context)
    if not reservation.success:
        return conflictOrQuotaError(reservation)

    job = saveJobAndOutboxAtomically(
        actor, input, context.policyVersion, reservation, digest(input)
    )
    return accepted(job.request, "QUEUED")
~~~

Để production-ready, hàm lưu request/job phải xử lý **race condition** giữa tìm khóa idempotency và chèn dữ liệu bằng unique constraint hoặc giao dịch tương ứng. Nếu reservation thành công mà ghi job thất bại, phải có cơ chế hoàn trả/bù trừ. Pseudocode cũng chưa thể hiện nhánh sau approval: tại đó cần **đánh giá lại toàn bộ điều kiện bắt buộc và bằng chứng phê duyệt** trước khi chạy tiếp.

## 9. Trải nghiệm lập trình viên khi bị từ chối

Một IDP là **sản phẩm nội bộ**. Admission cần đủ chặt nhưng phản hồi phải giúp người dùng tự xử lý.

**Trước khi gửi**, form có thể gọi API preflight để hiển thị quyền, cấu hình chuẩn, hạn mức còn dùng được và lý do cần phê duyệt. Preflight nên công bố rằng kết quả có thể thay đổi khi request được gửi thật.

**Khi từ chối**, trả mã lỗi ổn định và hướng giải quyết phù hợp. Ví dụ:

- `NOT_AUTHORIZED`: kiểm tra owner/quyền của dịch vụ hoặc sử dụng kênh yêu cầu quyền.
- `QUOTA_INSUFFICIENT`: chọn gói nhỏ hơn, đợi thu hồi hoặc theo đúng quy trình xin tăng quota nếu có.
- `NETWORK_MODE_FORBIDDEN`: chọn private endpoint theo template.
- `POLICY_UNAVAILABLE`: có thể thử lại sau; cung cấp correlation ID để báo đội nền tảng nếu lặp lại.

**Khi chờ duyệt**, hiển thị loại phê duyệt, vai trò người duyệt, trạng thái, thời hạn và khả năng hủy. Không đưa nội dung nhạy cảm hoặc chi tiết tài nguyên mà người xem không có quyền truy cập vào thông báo.

**Khi được phép chạy**, trả mã request và đường dẫn theo dõi; sau khi job hoàn thành, cung cấp tài nguyên trong service catalog, owner, cách sử dụng và điều kiện thu hồi.

## 10. Audit và đo lường chất lượng cổng kiểm tra

Cần ghi lại vì sao một công việc được phát hành hoặc bị chặn:

| Dữ liệu audit | Ví dụ | Tác dụng |
|---|---|---|
| Danh tính và đối tượng | Actor, tenant, service, môi trường | Xác định trách nhiệm |
| Nội dung được duyệt | Action/version, request digest, template | Biết chính xác cấu hình đã xét |
| Chính sách | Policy version, decision, reason codes | Tái dựng quyết định |
| Phê duyệt | Approval ID, approver, timestamp, thời hạn | Chứng minh thẩm quyền |
| Thực thi | Job ID, reservation ID, trạng thái, postconditions | Liên kết quyết định với tác động thật |
| Truy vết | Correlation ID, mốc thời gian | Điều tra sự cố và hỗ trợ |

Không log token, password, giá trị secret hay toàn bộ payload chưa lọc. Hạn chế quyền đọc audit và bảo vệ lịch sử thay đổi.

Các chỉ số giúp đội nền tảng cải thiện golden path gồm **thời gian admission p50/p95**, tỷ lệ `ALLOW_AUTO`/`REQUIRE_APPROVAL`/`DENY`, nguyên nhân bị chặn, tỷ lệ `INDETERMINATE`, số job bị ngăn tạo trùng, số lần tranh quota, thời gian chờ phê duyệt và số sự cố do quyền/policy thay đổi sau khi queue. Đánh giá số liệu cùng phản hồi người dùng để phân biệt một guardrail cần thiết với một rào cản trải nghiệm không chủ đích.

## 11. Kiểm thử những ranh giới quan trọng

Tiêu chí chấp nhận cốt lõi: **request chưa đủ điều kiện không được tạo executable job hay tác động hạ tầng**.

| Tình huống | Mong đợi | Điều cần xác minh |
|---|---|---|
| Token không hợp lệ | `401` | Không có job/outbox cấp phát |
| Actor có role developer nhưng không có quyền với service | `403` | Không phát job, audit đúng đối tượng |
| Owner hợp lệ, `dev/small`, đủ quota | `ALLOW_AUTO` | Có đúng một job và record admission |
| `staging/medium` cần duyệt | `PENDING_APPROVAL` | Có request record nhưng job cấp phát chưa tồn tại |
| Duyệt bởi người không có thẩm quyền | Bác bỏ approval | Không tạo job |
| Approval hết hạn hoặc payload thay đổi | Từ chối/duyệt lại | Không dùng bằng chứng cũ để chạy |
| Quyền actor bị rút trong lúc chờ | Chặn khi kiểm tra lại | Không cấp vượt quyền còn hiệu lực |
| Cấu hình public database bị cấm | `DENY` | Không phát job kể cả có người muốn duyệt |
| Hai request cùng tên tài nguyên | Xử lý xung đột/trùng | Không có hai tài nguyên cùng định danh |
| Hai request tranh quota cuối cùng | Reservation nhất quán | Tổng quota cấp không vượt giới hạn |
| Cùng idempotency key và payload | Cùng request/job | Không queue trùng |
| Cùng key nhưng payload khác | `409` | Không tạo job khác |
| Policy engine mất kết nối | `503` | Không mặc định `ALLOW_AUTO` |
| Worker nhận event lặp | Thực thi idempotent | Không cấp tài nguyên trùng |
| Job đã enqueue nhưng tài nguyên/quyền thay đổi | Recheck tại boundary nhạy cảm | Không thực hiện hành động không còn hợp lệ |

Khi kiểm thử tích hợp, phải xác minh trạng thái **job store, outbox/queue và tài nguyên thật**, không chỉ mã HTTP. Một API trả `403` nhưng đã lỡ phát sự kiện cấp phát vẫn là lỗi bảo mật và vận hành.

## 12. Áp dụng cho các thao tác khác của IDP

Cùng cơ chế admission phục vụ nhiều golden path, nhưng từng hành động cần bộ điều kiện phù hợp:

- **Tạo service từ template:** phân quyền tạo repository/namespace, kiểm tra tên, chủ sở hữu, template và cấu hình mặc định.
- **Cấp namespace:** phân quyền service/project, quota CPU/RAM, giới hạn network và TTL.
- **Tạo preview environment:** quyền repository/PR, dữ liệu thử nghiệm, secret không thuộc production, tự thu hồi đúng hạn.
- **Triển khai ứng dụng:** quyền trên dịch vụ và môi trường, artifact tin cậy, chính sách release, điều kiện rollback/phê duyệt.
- **Cấp quyền hoặc secret:** đúng owner, nguyên tắc quyền tối thiểu, phân loại dữ liệu, thời hạn và audit chi tiết.

Service catalog cung cấp thông tin ownership; template và action schema giảm sai số; policy engine quyết định; workflow engine thực thi; audit và telemetry đo hiệu quả của nền tảng.

### Bài tập áp dụng

Hãy thiết kế admission cho hành động **“Tạo namespace preview”** với các điều kiện: actor thuộc nhóm sở hữu service, quota còn ít nhất 2 vCPU và 4 GiB RAM, TTL tối đa 7 ngày, chỉ dùng network private.

1. Owner hợp lệ, private, TTL 2 ngày, quota đủ: **`ALLOW_AUTO`**.
2. Owner hợp lệ nhưng muốn namespace public khi chính sách cấm: **`DENY`**.
3. Người không có quyền với service gửi payload hợp lệ: **`DENY`**.
4. Owner hợp lệ, các thông số đúng nhưng quota/policy service tạm thời không phản hồi: **dừng phát hành job, trả lỗi chưa thể xác định và hỗ trợ retry an toàn**.

Thêm tình huống request được chấp nhận lúc 09:00 nhưng quyền actor bị thu hồi trước khi worker chạy lúc 09:10. Hãy nêu điểm kiểm tra lại, dữ liệu phải xác minh, trạng thái request nếu bị chặn và cách cleanup reservation đã giữ.

Một IDP có self-service đáng tin cậy khi **quyền được xét theo đúng action và tài nguyên**, **chính sách dựa trên dữ liệu đáng tin**, và **chỉ công việc đã vượt admission gate mới được thực thi**. Thiết kế này cho phép lập trình viên dùng lộ trình chuẩn với ít chờ đợi, đồng thời giữ được guardrail, minh bạch và khả năng kiểm toán của nền tảng.
