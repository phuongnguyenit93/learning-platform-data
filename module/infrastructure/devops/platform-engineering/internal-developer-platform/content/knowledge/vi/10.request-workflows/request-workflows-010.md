# Giữ phê duyệt và thông tin nhạy cảm nhất quán giữa portal, CLI và API

Một **Internal Developer Platform (IDP)** thường cho phép lập trình viên khởi tạo dịch vụ, cấp tài nguyên và triển khai qua nhiều kênh: **developer portal**, **CLI** và **self-service API**. Ba kênh phục vụ những cách làm việc khác nhau nhưng đều có thể khởi động cùng hành động, chẳng hạn “Cấp PostgreSQL cho `billing-api` ở `staging`”.

Một lỗi thiết kế nguy hiểm là portal hiển thị “Cần phê duyệt ngân sách”, CLI cho chạy ngay vì không kiểm tra điều kiện này, còn API trả toàn bộ lý do phê duyệt hoặc chuỗi kết nối chứa mật khẩu cho bất kỳ ai biết mã yêu cầu. Trải nghiệm trở nên mâu thuẫn, chính sách bị vượt qua và thông tin nhạy cảm bị phát tán qua giao diện, terminal, automation hoặc log.

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, IDP được xây dựng như **một sản phẩm nội bộ**: service catalog xác định chủ sở hữu, template/golden path chuẩn hóa thao tác, self-service API thực hiện kiểm soát tập trung, còn workflow engine triển khai và ghi kết quả. Chương **Quy trình yêu cầu** cần một nguyên tắc nền tảng: **quyết định phê duyệt, trạng thái yêu cầu và quyền tiếp cận thông tin phải nhất quán bất kể người dùng chọn portal, CLI hay API**.

Bài viết giải thích mô hình dữ liệu và ranh giới tin cậy, hợp đồng API, cách hiển thị theo vai trò, bảo vệ secrets, xử lý trạng thái thay đổi đồng thời, thử nghiệm liên kênh và cách đo chất lượng. Các tên API, mã lỗi, YAML và lệnh CLI dưới đây là **ví dụ thiết kế**, không phải giao diện chính thức của một sản phẩm IDP cụ thể.

## 1. “Nhất quán giữa các kênh” thực sự có nghĩa gì?

**Nhất quán nghiệp vụ không có nghĩa mọi người đều nhìn thấy cùng một payload.** Requester, approver và platform operator có quyền đọc khác nhau. Điều phải giống nhau là **sự thật nghiệp vụ**: yêu cầu nào đang chờ, nội dung nào được xét duyệt, ai được phép duyệt, lúc nào được phát hành job và kết quả cuối là gì.

| Bất biến cần giữ | Điều được phép khác giữa các kênh |
|---|---|
| Cùng action, input hiệu lực và người gửi thì áp dụng cùng quy tắc admission | Portal dùng form, CLI dùng lệnh, API dùng JSON |
| `PENDING_APPROVAL` không phát hành executable job cấp tài nguyên | Cách hiển thị biểu tượng, bảng, trạng thái văn bản |
| Approval chỉ hợp lệ cho đúng request/digest, role, phạm vi và thời hạn | Portal có nút Approve, CLI có lệnh approve, API có endpoint |
| Quyết định từ chối/duyệt/hết hạn được lưu và truy vấn từ cùng nguồn thẩm quyền | Thông báo ngắn hay trường JSON chi tiết theo quyền |
| Không kênh nào được nhận secret trái quyền | Người được phép có thể nhận tham chiếu; người khác chỉ thấy metadata được lọc |
| Một request và job giữ định danh xuyên retry | Portal deep link, CLI hiển thị ID, API trả `Location` |
| State transition chịu cùng luật cạnh tranh và idempotency | Polling, SSE hay webhook có thể khác độ trễ |

Nhất quán có thể được hiểu theo ba lớp:

1. **Nhất quán quyết định:** mọi lệnh thay đổi trạng thái đều đi qua cùng backend authorization, policy và approval rules.
2. **Nhất quán dữ liệu:** một request record và approval evidence có nguồn thẩm quyền, phiên bản và lịch sử; các màn hình không tự tạo “trạng thái thật” riêng.
3. **Nhất quán hiển thị có phân quyền:** nội dung công khai cho từng actor được lọc theo một chính sách dùng chung; không rò rỉ chỉ vì một client bỏ qua phần ẩn field.

Một số view hoặc notification có thể cập nhật **gần đúng thời gian thực (eventual consistency)**. API cần công bố độ trễ có thể có, đồng thời bảo đảm **lệnh Approve/Execute chỉ quyết định trên trạng thái mới nhất được kiểm tra tại server**, không dựa vào snapshot cũ của portal.

## 2. Ba kênh, một hợp đồng phía server

Portal, CLI và hệ thống tự động hóa là **các client không được tin tưởng mặc định**. Chúng có thể bị sửa payload, dùng phiên bản cũ, gọi endpoint trực tiếp hoặc gửi yêu cầu đồng thời.

| Kênh | Điểm mạnh | Rủi ro đặc trưng | Trách nhiệm đúng |
|---|---|---|---|
| **Portal** | Form hướng dẫn, trạng thái trực quan, nút duyệt và giải thích | Ẩn field chỉ ở frontend; cache trạng thái cũ; XSS; giả định người duyệt còn quyền | Render dữ liệu đã lọc, hỗ trợ preflight, không tự làm authorization |
| **CLI** | Tương tác nhanh và viết script trên máy lập trình viên | Shell history, terminal recording, lộ token trong cờ dòng lệnh, retry với key mới | Gọi API cùng contract, quản lý token an toàn, xuất kết quả đã redacted |
| **API/SDK** | Tích hợp CI/CD và automation quy mô lớn | Payload tùy ý, bypass UI, service token quá quyền, log response nhạy cảm | Xác thực workload, dùng schema/decision chung, chỉ đọc trường được phép |
| **Notification/webhook** | Thông báo thay đổi và tích hợp công cụ ngoài | Link bị chuyển tiếp, payload tới sai người, callback lặp | Chỉ gửi metadata tối thiểu; người xem phải xác thực lại khi mở |

Kiến trúc không nên có ba bản cài đặt riêng:

~~~text
Portal policy check A
CLI policy check B
API policy check C
~~~

Thay vào đó, nên là:

~~~text
Portal ─┐
CLI    ─┼─> Self-service API / BFF
SDK/CI ─┘      │
               ├─ Authentication + Authorization
               ├─ Action schema + normalization
               ├─ Policy/approval decision
               ├─ Request/approval state store
               ├─ Field-level projection + audit
               └─ Orchestrator / worker / service catalog
~~~

**Backend-for-Frontend (BFF)** có thể giúp portal quản lý session và biểu diễn, nhưng không được biến thành đường đi có thể bỏ qua kiểm tra mà CLI/API phải tuân theo. Cả BFF và API gateway đều phải dẫn đến cùng thẩm quyền ra quyết định.

## 3. Ai cần thấy gì: vai trò và phân loại dữ liệu

Một yêu cầu tự phục vụ chứa nhiều loại dữ liệu. Không nên chỉ đặt nhãn “sensitive” cho toàn bộ request rồi hoặc trả tất cả hoặc chặn tất cả.

### 3.1. Phân loại theo mức nhạy cảm và mục đích sử dụng

| Nhóm thông tin | Ví dụ | Nguyên tắc xử lý |
|---|---|---|
| **Trạng thái nghiệp vụ** | `requestId`, `status`, `actionId`, `submittedAt` | Có thể cho các actor liên quan xem sau authorization |
| **Thông số kỹ thuật thông thường** | Môi trường, resource plan, template version, TTL | Trả trong phạm vi service/tenant phù hợp |
| **Lý do phê duyệt và ngân sách** | Dự toán chi phí, nhãn phân loại dữ liệu, lý do ngoại lệ | Chỉ hiện người có mục đích và thẩm quyền phù hợp |
| **Danh tính người tham gia** | Requester, approver, nhóm quản lý, nhận xét cá nhân | Cần lọc theo role, dữ liệu tối thiểu và chính sách riêng tư |
| **Thông tin kết nối nội bộ** | Private endpoint, project/account ID, internal host | Không coi mặc nhiên là public; phân quyền theo object và mức nhạy cảm |
| **Credentials/secrets** | Password, token, khóa riêng, chuỗi kết nối có mật khẩu | **Không lưu/hiển thị trong request state, approval payload, log hay notification** |
| **Dữ liệu vận hành và bảo mật** | Stack trace, cloud principal, audit về quyền, metadata sự cố | Chỉ nhóm hỗ trợ/điều tra được phép xem phần cần thiết |

**Redaction khác với omission.** Một field không được phép lộ thường nên **bị loại khỏi response** hoặc thay bằng một biểu diễn trạng thái không tiết lộ giá trị. Dấu `****` có thể làm lộ sự tồn tại hoặc độ dài nếu sử dụng không nhất quán; sản phẩm cần chọn hành vi an toàn, dễ hiểu và công bố hợp đồng.

### 3.2. Ma trận quyền xem minh họa

Giả sử `billing-api` là dịch vụ nội bộ. Bảng sau minh họa **quyền có thể thiết kế**, không áp đặt cho mọi tổ chức:

| Dữ liệu/Thao tác | Requester còn quyền trên service | Budget approver đúng phạm vi | Platform operator được ủy quyền | Người ngoài phạm vi |
|---|---|---|---|---|
| Trạng thái, request ID, action | Xem | Xem nếu tham gia phê duyệt | Xem theo nhiệm vụ | Không |
| Cấu hình đã chuẩn hóa, môi trường | Xem phần được phép | Xem phần cần để duyệt | Xem phần cần để hỗ trợ | Không |
| Dự toán chi phí/lý do cần duyệt | Xem theo policy | Xem phần phục vụ quyết định | Xem nếu có nhiệm vụ | Không |
| Nhận xét chi tiết của người duyệt | Có thể chỉ xem bản rút gọn | Xem nếu có quyền theo policy | Xem nếu có nhiệm vụ | Không |
| Mã lỗi/tiến độ kỹ thuật | Xem thông tin hành động được | Chỉ phần liên quan | Xem log được phân quyền | Không |
| Giá trị secret/token | **Không qua request endpoint** | **Không qua approval endpoint** | **Không qua audit/GET chung** | Không |
| Gửi quyết định phê duyệt | Không, trừ khi actor cũng có thẩm quyền hợp lệ và policy cho phép | Có, sau kiểm tra role và tách nhiệm vụ | Chỉ khi có quyền duyệt tương ứng | Không |
| Tải audit đầy đủ | Không mặc định | Không mặc định | Chỉ theo vai trò điều tra riêng | Không |

Tách ba quyền khác nhau: **được tạo request**, **được xem request**, **được duyệt request**. Người từng tạo request có thể mất quyền với service; người quản lý mới có thể được xem thông tin cần thiết. API cần xét chính sách hiện tại theo đối tượng, không coi `requestedBy == currentUser` là luật duy nhất cho mọi trường hợp.

### 3.3. Field-level authorization là chính sách của backend

Sai lầm điển hình:

~~~text
API trả đầy đủ: password, privateEndpoint, approvalNotes
Portal chỉ ẩn password bằng CSS
CLI / curl vẫn đọc được toàn bộ JSON
~~~

Thiết kế đúng: backend tạo **projection theo actor và mục đích** trước khi serialize response. Chẳng hạn requester được xem tiến độ, approver được xem `approvalSummary` và chi phí cần duyệt, operator được xem mã tham chiếu cloud để điều tra, nhưng không ai nhận password qua endpoint lịch sử request.

Không dùng trường `role=approver` do client gửi để chọn projection. Actor, role, tenant và quan hệ với service phải được lấy từ **nguồn đáng tin**.

## 4. Dữ liệu yêu cầu chuẩn: cùng ý định bất kể nhập bằng cách nào

Portal có thể tự điền default, CLI có thể không truyền field và API client có thể dùng JSON theo thứ tự khác. Nếu backend không chuẩn hóa, ba kênh có thể hiển thị/duyệt những nội dung khác nhau.

Ví dụ action tạo PostgreSQL có thông số hiệu lực:

| Trường | Giá trị | Nguồn |
|---|---|---|
| `actionId` | `database.postgresql.provision` | Registry của nền tảng |
| `actionVersion` | `2` | Phiên bản contract đã công bố |
| `serviceId` | `billing-api` | Người dùng chọn; backend đối chiếu catalog |
| `environment` | `staging` | Schema và policy |
| `plan` | `medium` | Đầu vào, được chuẩn hóa |
| `networkMode` | `private` | Mặc định do action/policy quy định |
| `ownerTeam` | `payments-team` | Lấy từ service catalog, không tin client |
| `estimatedCost` | Giá trị backend tính | Cost service, không tin client |
| `requestDigest` | Hash của ý định đã chuẩn hóa | Server tính và lưu |

### 4.1. Bất biến khi chuẩn hóa

1. **Schema có phiên bản:** action version được pin, validation giống nhau với portal/CLI/API.
2. **Giá trị mặc định do server định nghĩa:** portal có thể hiển thị `private` sớm, nhưng backend vẫn áp dụng và xác minh cùng default.
3. **Canonical representation:** chuẩn hóa kiểu, default, tên, định danh và các trường ảnh hưởng kết quả trước khi tính digest.
4. **Metadata được làm giàu:** owner, policy, quota, chi phí được lấy từ các service đáng tin; không thay kết quả bằng dữ liệu client tự khai.
5. **Nội dung sau khi duyệt không được sửa âm thầm:** nếu cấu hình hiệu lực đổi, cần đánh giá lại hoặc tạo phiên bản yêu cầu/duyệt mới.

Không đưa các trường không ảnh hưởng ý định như thời gian request, correlation ID hay thứ tự khóa JSON vào fingerprint theo cách gây xung đột giả. Ngược lại, nếu `plan` hoặc `environment` đổi thì **phải nhận diện đó là ý định khác**.

### 4.2. Các secret được nhập vào hành động như thế nào?

Một số workflow cần quyền truy cập đến registry hay hệ thống quản lý cấu hình. Không cho người dùng nhập password trực tiếp vào một form rồi tự động đính kèm vào `approval.reason` hoặc job payload. Ưu tiên:

- **Secret reference** có phạm vi, ví dụ `credentialRef`, được phân quyền và resolve bởi worker đúng lúc cần.
- Nếu buộc phải thu thập bí mật mới, dùng luồng lưu vào secret manager được bảo vệ riêng, giảm tối đa thời gian secret đi qua portal/BFF; request chỉ lưu **tham chiếu**.
- Không coi masked string `******` là giá trị thực để gửi lại khi user chỉnh form; cần mô hình rõ “giữ secret hiện có / thay secret”.
- Không cho approver xem secret để quyết định. Họ cần **metadata liên quan rủi ro**, không phải nội dung credential.

## 5. Một nguồn thẩm quyền cho phê duyệt và trạng thái

Phê duyệt phải được quản lý ở phía server như một **quyết định trên yêu cầu xác định**, không như một cờ cục bộ trên giao diện.

~~~mermaid
flowchart TD
    A["Portal / CLI / SDK"] --> B["Authenticated self-service API"]
    B --> C["Normalize input + version action"]
    C --> D["IAM + service catalog + policy + quota"]
    D -->|DENY| X["Reject + audit reason"]
    D -->|REQUIRE_APPROVAL| E["Save request PENDING_APPROVAL"]
    E --> F["Approval service: approver authentication/authorization"]
    F -->|Deny / expire| G["Terminal state + audit"]
    F -->|Approve| H["Record decision bound to request digest"]
    H --> I["Revalidate current IAM/policy/quota/approval"]
    D -->|ALLOW_AUTO| I
    I -->|Invalid / extra approvals| J["Block, reject or require reapproval"]
    I -->|Admitted| K["Durably store job + outbox"]
    K --> L["Trusted worker identity + provider"]
    L --> M["Postconditions + catalog + audit"]
    E -.-> N["GET request with role-aware projection"]
    K -.-> N
    M -.-> N
    N --> O["Portal view / CLI output / API JSON"]
    P["Secret manager"] -.->|authorized references only| L
~~~

Trong hệ thống thật, có thể có BFF, policy engine hoặc read model riêng, nhưng **không được có ba nguồn quyết định** dành cho portal, CLI và API.

### 5.1. Bản ghi request cần đủ thông tin để đối chiếu

Một request nên liên kết tối thiểu:

- `requestId` ổn định và `idempotencyKey` trong scope hợp lệ.
- Actor đã xác thực, tenant, service và action/version.
- Canonical request digest; metadata có nguồn và phiên bản khi cần.
- `status`, `statusVersion`, thời gian tạo/cập nhật và deadline.
- `policyVersion`, kết quả admission, rule và reason code.
- Approval records hoặc references cùng điều kiện cần đạt.
- `jobId` chỉ khi đã đủ điều kiện tạo executable job.
- Result/resource refs, lỗi, cleanup và audit/correlation IDs.

### 5.2. Phân biệt admission với approval

Một yêu cầu có thể thỏa quyền cơ bản nhưng cần người duyệt vì chi phí hoặc dữ liệu. Điều đó không cho phép tạo job cấp phát ngay.

| Kết quả đánh giá | Request state | Executable job? |
|---|---|---|
| `ALLOW_AUTO` và các điều kiện bắt buộc đạt | `QUEUED` | Có, sau khi lưu bền vững |
| `REQUIRE_APPROVAL` | `PENDING_APPROVAL` | **Không** |
| `DENY` | `REJECTED` hoặc lỗi tiếp nhận theo contract | Không |
| `INDETERMINATE` (IAM/policy lỗi tạm thời) | Chưa được cấp phép | Không |

Một lần Approve chỉ hoàn thành **một điều kiện**. Trước khi chuyển `PENDING_APPROVAL → QUEUED`, nền tảng phải kiểm tra lại approver, quyền người gửi, policy, quota, target và thời hạn. Không có kênh nào được gửi `approved=true` để bỏ qua bước đó.

### 5.3. Hợp đồng chính sách và projection minh họa

Một cách tránh sai khác giữa các client là công bố **cùng mô hình action, approval và phân loại trường** cho các lớp backend liên quan. Đoạn YAML sau chỉ mô tả ý tưởng, **không phải schema thực thi** của một policy engine cụ thể:

~~~yaml
action:
  id: database.postgresql.provision
  version: 2
  normalization: server-owned
  admission:
    authorization: database.create
    resourceScope: service-and-environment
    policyEngine: central
    approvalRules:
      - reasonCode: STAGING_COST_APPROVAL
        when: "environment == staging && plan == medium"
        approverRole: service-budget-owner
        forbidSelfApproval: true
        bindTo: [requestId, canonicalDigest, approvalScope]
    revalidateBeforeJob:
      - requesterAuthorization
      - serviceOwnership
      - currentGuardrails
      - approvalEvidence
      - quotaAndTarget
      - requestDeadline

requestProjection:
  requester:
    allow: [requestId, status, safeInputs, approvalSummary, resultRef]
  approver:
    allow: [requestId, status, requestDigest, costEstimate, policyReason]
  platformOperator:
    allow: [requestId, status, jobRef, auditRefs, diagnosticSummary]
  otherTenant:
    allow: []

secrets:
  neverReturnFromRequestAPI: [password, accessToken, privateKey]
  workerResolution: authorized-secret-manager-reference
  forbidIn: [approvalPayload, auditLogs, notifications, traceAttributes]
~~~

Các danh sách `allow` chỉ là **phạm vi trường ứng viên**: backend vẫn phải kiểm tra tenant, object, mục đích và thẩm quyền của actor trước mỗi response. Không được hiểu rằng mọi platform operator đều xem được mọi diagnostic hoặc rằng chỉ cần gắn role là đã vượt object-level authorization.

## 6. Bằng chứng phê duyệt gắn với nội dung bất biến

Giả sử budget owner đã duyệt PostgreSQL `medium` ở `staging`, nhưng sau đó requester sửa thành `large` hoặc đổi target sang production. Nếu approval chỉ ghi `requestId` và cờ boolean, nó có thể bị dùng sai cho nội dung chưa từng được xem.

Một approval record đáng tin nên có:

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| `approvalId` | `appr_1010` | Định danh quyết định riêng |
| `requestId` | `req_1010` | Liên hệ ý định gốc |
| `requestDigest` | `sha256:...` | Nội dung đã được duyệt |
| `decision` | `APPROVED` hoặc `DENIED` | Kết quả |
| `approverPrincipal` | `idp-user-205` | Danh tính đã xác thực |
| `approverRole`, `approvalScope` | `budget-owner`, `service/billing-api` | Thẩm quyền tương ứng loại rủi ro |
| `ruleId`, `policyVersion` | `STAGING_COST_APPROVAL`, `p-2026-12` | Tại sao phải duyệt |
| `decidedAt`, `expiresAt` | Thời điểm UTC | Chống dùng quyết định quá hạn |
| `commentRef` hoặc nhận xét đã lọc | Tham chiếu/metadata | Giải thích quyết định khi cần |
| `actorAuthContext` (nếu cần) | Tham chiếu sự kiện xác thực | Hỗ trợ kiểm toán mức assurance |

### 6.1. Luật phê duyệt áp dụng cho mọi kênh

- Người duyệt phải **được xác thực** và có role/scope phù hợp ở thời điểm quyết định.
- Với loại rủi ro yêu cầu tách nhiệm vụ, **không tự phê duyệt**, kể cả qua CLI hoặc token automation.
- Không cho phép approve request đã `REJECTED`, `CANCELLED`, `EXPIRED`, `SUCCEEDED` hoặc payload đã đổi ngoài contract.
- Approval phải được ràng buộc vào **request digest do server xác minh**; hash từ client chỉ là giá trị cần đối chiếu.
- Nếu nhiều bên duyệt, lưu từng bằng chứng riêng theo vai trò, không thay bằng `approved=true` chung.
- Nếu quyền/ownership hoặc policy thay đổi trong thời gian chờ, đánh giá lại; có thể `REAPPROVAL_REQUIRED`, `REJECTED` hoặc chặn tạm khi nguồn phụ thuộc lỗi.
- Callback và thao tác approve có thể lặp; chỉ một quyết định có hiệu lực theo luật trạng thái và idempotency.

### 6.2. Điều gì hiển thị trong màn hình duyệt?

Approver cần đủ dữ liệu để quyết định, nhưng **không cần giá trị bí mật**:

~~~text
Action: Cấp PostgreSQL
Service: billing-api
Environment: staging
Plan: medium
Network: private
Estimated monthly cost: do backend tính, có nguồn/thời điểm
Request reason: thông tin nghiệp vụ đã lọc
Policy reason: STAGING_COST_APPROVAL
Deadline: 2026-12-02T09:00:00Z
Canonical request version / digest: hiển thị để đối chiếu
Sensitive credentials: KHÔNG HIỂN THỊ
~~~

Nếu có tài liệu đính kèm nhạy cảm, dùng tham chiếu và quyền đọc riêng. **Email hay chat phê duyệt chỉ nên gửi tóm tắt tối thiểu và link yêu cầu người xem xác thực**, không đính kèm toàn bộ payload hoặc token để “bấm một lần” mà không kiểm tra quyền.

## 7. Hợp đồng API chung cho ba kênh

Một thiết kế phổ biến là tất cả client sử dụng các endpoint tương đương:

| Hành động | Endpoint minh họa | Điều kiện bắt buộc |
|---|---|---|
| Gửi yêu cầu | `POST /v1/actions/{actionId}/requests` | Xác thực, chuẩn hóa, authorization, policy, idempotency |
| Xem trạng thái | `GET /v1/requests/{requestId}` | Quyền đọc theo object và projection |
| Xem lịch sử | `GET /v1/requests/{requestId}/events` | Lọc event/field theo vai trò |
| Xem nội dung cần duyệt | `GET /v1/requests/{requestId}/approval-context` | Quyền duyệt hoặc mục đích xem phù hợp |
| Phê duyệt/từ chối | `POST /v1/requests/{requestId}/decisions` | Quyền duyệt, status/version, deadline, digest |
| Hủy yêu cầu | `POST /v1/requests/{requestId}/cancel` | Quyền hủy, state guard, theo dõi cleanup |
| Lấy metadata tài nguyên | `GET /catalog/resources/{resourceId}` | Phân quyền theo resource |
| Truy cập credential | API của secret manager/luồng chuyên biệt | **Phân quyền riêng**, không suy ra từ quyền xem request |

Đường dẫn mang tính minh họa; một hệ thống có thể dùng API gateway, GraphQL hoặc service khác. Quan trọng nhất là **hợp đồng nghiệp vụ và quyền giống nhau**, không phải tất cả client dùng cùng URL nội bộ.

### 7.1. Tạo yêu cầu bằng API

~~~http
POST /v1/actions/database.postgresql.provision/requests
Authorization: Bearer <access-token>
Idempotency-Key: 1cd2485b-7254-47dc-b44b-8a680adbc19d
Content-Type: application/json

{
  "serviceId": "billing-api",
  "environment": "staging",
  "resourceName": "billing-report-db",
  "plan": "medium",
  "networkMode": "private",
  "credentialRef": "secret://billing-api/staging/db-bootstrap"
}
~~~

Backend xác thực actor, đối chiếu `serviceId` với catalog, xác thực secret reference theo quyền/namespace và quyết định chính sách. Không chấp nhận `ownerTeam`, `budgetApproved` hay `isAdmin` tùy ý trong body làm bằng chứng.

Khi cần duyệt, phản hồi:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_1010
Content-Type: application/json
Cache-Control: no-store

{
  "requestId": "req_1010",
  "status": "PENDING_APPROVAL",
  "statusVersion": 3,
  "jobId": null,
  "statusUrl": "/v1/requests/req_1010",
  "approval": {
    "reasonCode": "STAGING_COST_APPROVAL",
    "requiredRole": "service-budget-owner",
    "expiresAt": "2026-12-02T09:00:00Z"
  }
}
~~~

Vì chưa được duyệt, **chưa tạo executable job cấp phát**. Đây là trạng thái giống nhau trên portal, CLI và SDK dù cách trình bày khác.

### 7.2. Truy vấn trạng thái theo quyền

~~~http
GET /v1/requests/req_1010
Authorization: Bearer <access-token>
Accept: application/json
~~~

Nếu requester có quyền xem, API có thể trả:

~~~json
{
  "requestId": "req_1010",
  "status": "PENDING_APPROVAL",
  "statusVersion": 3,
  "actionId": "database.postgresql.provision",
  "serviceId": "billing-api",
  "inputs": {
    "environment": "staging",
    "resourceName": "billing-report-db",
    "plan": "medium",
    "networkMode": "private"
  },
  "approval": {
    "status": "PENDING",
    "reasonCode": "STAGING_COST_APPROVAL",
    "requiredRole": "service-budget-owner",
    "expiresAt": "2026-12-02T09:00:00Z"
  },
  "jobId": null,
  "links": {
    "self": "/v1/requests/req_1010"
  }
}
~~~

Không trả `credentialRef` trong projection nếu người xem không cần biết định danh secret. Nếu cần cho requester biết một secret reference đã được liên kết, có thể trả `credentialConfigured=true` hoặc loại credential mà không để lộ path nhạy cảm. **Không có một trường mặc định “hidden” của frontend để bảo vệ dữ liệu đã được gửi về client.**

### 7.3. Người duyệt xem context đã được lọc

~~~http
GET /v1/requests/req_1010/approval-context
Authorization: Bearer <approver-access-token>
~~~

~~~json
{
  "requestId": "req_1010",
  "requestDigest": "sha256:illustrative-digest",
  "status": "PENDING_APPROVAL",
  "statusVersion": 3,
  "decisionContext": {
    "serviceId": "billing-api",
    "environment": "staging",
    "plan": "medium",
    "networkMode": "private",
    "estimatedMonthlyCost": {
      "amount": 180,
      "currency": "USD",
      "estimateVersion": "est-1010"
    },
    "reasonCode": "STAGING_COST_APPROVAL"
  },
  "approval": {
    "requiredRole": "service-budget-owner",
    "expiresAt": "2026-12-02T09:00:00Z"
  }
}
~~~

Chi phí ở đây hoàn toàn **giả định để giải thích schema**, không phải giá dịch vụ cloud thực tế. Hệ thống thật phải dùng thông tin có nguồn và thời điểm, vì chi phí có thể thay đổi trong khi chờ.

### 7.4. Gửi quyết định cùng phiên bản đã xem

~~~http
POST /v1/requests/req_1010/decisions
Authorization: Bearer <approver-access-token>
Idempotency-Key: 78bc524d-5e3f-426b-9894-4b2d59ba83a5
Content-Type: application/json

{
  "decision": "APPROVE",
  "expectedStatusVersion": 3,
  "requestDigest": "sha256:illustrative-digest",
  "comment": "Phù hợp ngân sách staging hiện tại."
}
~~~

Server kiểm tra `expectedStatusVersion` theo **optimistic concurrency**, kiểm tra request digest của nội dung thật, quyền approver, thời hạn và luật tách nhiệm vụ. Client không được tự quyết định vì đã nhìn thấy nút Approve.

Nếu quyết định được ghi thành công:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_1010
Content-Type: application/json

{
  "requestId": "req_1010",
  "approvalId": "appr_1010",
  "status": "REVALIDATING",
  "statusVersion": 4,
  "message": "Đã ghi nhận quyết định; đang kiểm tra lại điều kiện trước thực thi."
}
~~~

**Approve không đồng nghĩa job lập tức chạy.** Nếu IAM, quota, policy hoặc chủ sở hữu đã đổi, yêu cầu vẫn có thể bị chặn, từ chối hoặc yêu cầu duyệt lại.

Một hệ thống chọn dùng `If-Match`/ETag thay cho `expectedStatusVersion` trong JSON cũng hợp lý. Khi phiên bản không khớp, có thể trả `409 Conflict` hoặc `412 Precondition Failed` tùy hợp đồng; client phải **tải lại trạng thái rồi quyết định**, không tự retry bằng cách bỏ guard.

### 7.5. API không tiết lộ request ngoài quyền

Một actor thuộc tenant khác gọi cùng endpoint phải bị từ chối bằng `403` hoặc `404` theo chính sách che giấu sự tồn tại. Không trả nội dung đầy đủ rồi hy vọng CLI/portal tự che. Các lỗi policy phụ thuộc tạm thời như `POLICY_UNAVAILABLE` không nên bị trình bày thành `NOT_AUTHORIZED` vĩnh viễn.

## 8. Xử lý thông tin nhạy cảm xuyên vòng đời request

Một IDP tốt hạn chế **đường đi của secret**, không chỉ mã hóa cột trong database.

### 8.1. Ngay lúc nhập liệu

- Portal không thu thập credential thô nếu có thể dùng secret reference hoặc federated identity.
- Với dữ liệu nhạy cảm cần nhập, kiểm soát DOM, autofill, telemetry frontend, lỗi validation và các tiện ích thu thập session.
- CLI tránh `--password mysecret` vì shell history, process list và bản ghi terminal; ưu tiên tham chiếu secret hoặc cơ chế nhận nhập liệu bảo vệ riêng.
- API/SDK không đặt secret ở URL/query string; áp dụng TLS, giới hạn log request body, kiểm soát size và schema.
- Mọi kênh đều nhận thông báo rằng phần nhạy cảm sẽ không xuất hiện lại trong lịch sử/phê duyệt.

### 8.2. Trong khi xét duyệt

Approver nhìn thấy **tác động nghiệp vụ và rủi ro**, không phải giá trị secret. Ví dụ “sử dụng credential được quản lý tại một namespace đã xác minh” đủ để quyết định; việc in token cho approver là không cần thiết.

Không chép toàn bộ form vào email/phần nhận xét approval. Nếu người dùng viết secret vào trường `reason`, hệ thống cần có validation, hạn chế lộ trong log/notification và quy trình xử lý nội dung nhạy cảm; đừng trông chờ hoàn toàn vào regex redaction để phát hiện mọi secret.

### 8.3. Trong workflow/worker

- Job record chứa **tham chiếu và phạm vi sử dụng**, không chứa credential plaintext.
- Worker xác minh danh tính, action/target và quyền truy cập secret riêng.
- Chỉ resolve secret khi cần, với **quyền tối thiểu**, và không ghi ra stdout/stderr, trace, message queue hoặc artifact build.
- Secret có thể cần rotation/revocation khi job bị hủy hoặc thất bại; quy trình này được audit mà không ghi giá trị.
- Không mặc định tài khoản platform operator được quyền **xem** secret chỉ vì được quyền **chạy/khắc phục** workflow.

### 8.4. Khi trả kết quả và gửi thông báo

Kết quả `SUCCEEDED` nên trả `resourceId`, catalog URL và metadata có quyền xem. Credential cần một luồng riêng:

~~~json
{
  "requestId": "req_1010",
  "status": "SUCCEEDED",
  "result": {
    "resourceId": "pg_billing_staging_01",
    "catalogUrl": "/catalog/resources/pg_billing_staging_01",
    "credentialAvailable": true
  }
}
~~~

Nếu sản phẩm dùng `credentialRef` trong kết quả, phải xác định trường đó có nhạy cảm không và ai được phép xem. **Tham chiếu không phải quyền truy cập**; secret manager vẫn phải xác thực và phân quyền ở thời điểm người dùng/worker truy xuất.

## 9. Portal: tiện dùng nhưng không tạo đường vòng bảo mật

Portal là cách nhiều lập trình viên khám phá golden path. Nó nên giúp người dùng hiểu lý do cần duyệt và kết quả, nhưng không là nguồn quyết định cuối cùng.

### 9.1. Trước khi gửi

Một form chuẩn nên được sinh từ **action schema cùng phiên bản** mà CLI/API dùng. Các trường read-only và default chỉ giúp giảm lỗi; backend vẫn kiểm tra. Nếu có `preflight` để báo quota, quyền hoặc yêu cầu approval, cần ghi rõ đây là **dự đoán trước khi gửi**, có thể thay đổi khi request thực được nhận.

Ví dụ portal hiển thị:

~~~text
Dịch vụ: billing-api
Môi trường: staging
Gói: medium
Kết nối: private
Cần duyệt: service-budget-owner
Lý do: vượt ngưỡng tự động
Credential: đã chọn tham chiếu được quản lý (không hiển thị giá trị)
[Kiểm tra] [Gửi yêu cầu]
~~~

### 9.2. Sau khi gửi

Portal nhận `requestId` và trạng thái từ API, sau đó hiển thị timeline:

~~~text
req_1010
09:00  PENDING_APPROVAL — chờ chủ ngân sách
09:05  APPROVAL_GRANTED — quyết định được ghi nhận
09:05  REVALIDATING — kiểm tra lại policy/quota
09:06  QUEUED — đã cấp quyền thực thi
09:07  RUNNING — cấu hình database
09:11  SUCCEEDED — xem resource trong catalog
~~~

Tên người duyệt, chi phí hay reason text chỉ hiển thị nếu actor được phép. Portal không tự suy từ “đã bấm Approve” rằng đã `QUEUED`. Sau khi refresh, trang phải lấy trạng thái từ API, không tin state cũ trong browser.

### 9.3. Bảo vệ giao diện và phiên đăng nhập

- BFF/session dùng cookie an toàn và cơ chế chống **CSRF** thích hợp cho các hành động thay đổi trạng thái.
- Chống **XSS** và injection khi render comments, template metadata và tên tài nguyên do người dùng nhập.
- Không lưu access token, secret hoặc payload nhạy cảm vào `localStorage`, URL, analytics hay crash report.
- Kiểm soát cache, browser history, clipboard và file export; một thao tác “Copy JSON” phải dùng **projection đã lọc**.
- Khi quyền actor thay đổi, refresh authorization; không tiếp tục hiển thị nút hoặc nội dung nhạy cảm dựa trên cache vai trò cũ. Server vẫn là lớp chặn bắt buộc.
- Mọi link duyệt mở màn hình phải **xác thực lại người duyệt và kiểm tra quyền hiện tại**.

## 10. CLI: cùng chính sách, nhưng an toàn trong terminal

CLI thường được dùng từ laptop, script hoặc CI job. Một lệnh tạo request có thể viết:

~~~text
$ idp db request create \
    --service billing-api \
    --environment staging \
    --plan medium \
    --credential-ref secret://billing-api/staging/db-bootstrap

Accepted: req_1010
Status: PENDING_APPROVAL
Required role: service-budget-owner
Track: https://idp.example.internal/requests/req_1010

$ idp request get req_1010
Status: PENDING_APPROVAL
Deadline: 2026-12-02T09:00:00Z
Job: not started

$ idp request get req_1010 --output json
{ "requestId": "req_1010", "status": "PENDING_APPROVAL", "...": "role-filtered fields" }
~~~

Các lệnh là **giả định**, không phải một CLI đã được xác nhận tồn tại. CLI cần dùng cùng API/SDK, không tự bỏ qua admission hoặc gọi worker trực tiếp.

### 10.1. Auth và token

- Dùng flow đăng nhập phù hợp cho môi trường tương tác, workload identity cho CI/CD, token có audience và scope đúng.
- Không yêu cầu người dùng truyền access token bằng cờ dòng lệnh, vì có thể lộ qua process list/history.
- Không tự in token ra màn hình khi chạy `--debug` hoặc khi HTTP request thất bại.
- Credential cache của CLI (nếu có) cần lưu trong cơ chế bảo vệ phù hợp với hệ điều hành, thời hạn và chính sách công ty.
- Script dùng token automation vẫn cần phân quyền theo action/service/môi trường; không coi mọi CI là platform admin.

### 10.2. Exit code và trạng thái

Tránh lẫn “CLI đã gửi thành công” với “job thành công”:

| Lệnh | Thành công của lệnh | Không được suy ra |
|---|---|---|
| `idp request create` | API tiếp nhận, có request ID | Resource đã sẵn sàng |
| `idp request get` | Truy vấn và parse status được | Job không thể đã `FAILED` |
| `idp request wait` | Theo dõi đến terminal theo contract | Timeout của client nghĩa là job thất bại |
| `idp request approve` | Quyết định được API ghi nhận | Job đã vượt revalidation và chạy |
| `idp request cancel` | Yêu cầu hủy được tiếp nhận | Cleanup đã hoàn tất |

CLI `wait` nên trả exit code theo kết quả terminal và có mã riêng cho timeout phía client; đồng thời luôn in lại `requestId` để người dùng tiếp tục tra cứu. Khi output JSON phục vụ automation, field names và trạng thái phải ổn định theo contract; **không cho `--verbose` tự thêm secret hoặc toàn bộ audit**.

### 10.3. Tránh secret lộ qua script

Không dùng cờ `--password` hay `--token` với giá trị thô khi có phương án tham chiếu. Nếu cần truyền payload từ file hoặc stdin, vẫn phải kiểm tra quyền file, CI log, redirection và xử lý xóa an toàn; stdin **không tự động biến dữ liệu thành bảo mật**. Lịch sử lệnh, pipeline artifact và hệ thống giám sát terminal có thể giữ bản sao lâu hơn mong đợi.

## 11. API và automation: không có ưu tiên ngầm

Một backend đáng tin phải coi request từ CLI, curl, SDK, CI và portal đều cần policy giống nhau. Tuy nhiên **danh tính của caller** có thể khác: một workload được ủy quyền thực hiện một số action tự động, nhưng không được nhân danh người duyệt nếu chưa có cơ chế ủy quyền riêng.

### 11.1. Phân biệt requester người thật với CI workload

| Tình huống | Actor cần ghi | Điều cần xác minh |
|---|---|---|
| Lập trình viên bấm portal | Principal người dùng từ IdP | Service owner, action, môi trường |
| Lập trình viên dùng CLI | Principal người dùng từ IdP | Quyền tương tự nếu cùng principal/context |
| GitHub/GitLab pipeline gọi API | Workload identity đã được xác minh | Repository, ref, service, môi trường, scopes |
| Operator hành động thay team khác | Người thao tác thật + delegation context | Quyền đại diện, phạm vi, thời hạn |
| Workflow engine tạo resource | Workload identity/role của worker | Job đã được admission và target hợp lệ |

Một webhook từ hệ thống chat thông báo Approve **không tự động chứng minh** rằng người nhấn link có thẩm quyền. Hãy đưa người duyệt tới kênh xác thực hoặc dùng một giao thức callback có chứng thực danh tính, phạm vi và chống replay tương đương.

### 11.2. Request trực tiếp không được bypass UI

Một người dùng có thể gửi JSON có `approved=true`, `skipPolicy=true` hoặc `userRole=admin`. Backend phải bỏ qua hoặc từ chối trường không có trong schema; không dùng chúng để chọn đường thực thi. Mọi action có tác động cần đi qua **admission gate và state machine** chung.

Khi policy engine tạm thời không khả dụng, API phải **fail closed** với việc tạo executable job: báo lỗi `POLICY_UNAVAILABLE`/trạng thái chờ đánh giá hợp lý, không tự chuyển thành `ALLOW_AUTO` chỉ vì CLI cần chạy script không gián đoạn.

## 12. Cạnh tranh, thời hạn và idempotency xuyên các kênh

Một request có thể được portal hiển thị, trong lúc approver dùng CLI duyệt và một API integration gửi lệnh hủy. Nếu mỗi kênh cập nhật trạng thái theo bản copy riêng, dữ liệu sẽ mâu thuẫn.

### 12.1. Cùng request: giữ `requestId` và `statusVersion`

Giả sử portal đang xem `statusVersion=7`. Một approver dùng CLI gửi Approve và API ghi `statusVersion=8`. Ngay sau đó portal gửi quyết định khác với version 7; backend phải **từ chối xung đột hoặc yêu cầu nạp lại**.

Ví dụ SQL rút gọn:

~~~sql
UPDATE self_service_requests
SET status = 'REVALIDATING',
    status_version = status_version + 1,
    updated_at = NOW()
WHERE request_id = :request_id
  AND status = 'PENDING_APPROVAL'
  AND status_version = :expected_status_version
  AND approval_due_at > statement_timestamp();
~~~

Đây chỉ là **một phần** của thao tác phê duyệt. Trong triển khai thật cần kiểm tra approver, request digest, thời hạn, quyền và lưu approval evidence trong ranh giới nhất quán tương ứng. Ứng dụng phải kiểm tra số dòng cập nhật; nếu bằng 0, tải trạng thái mới và giải thích lỗi, **không xóa guard để thử lại bằng mọi giá**.

### 12.2. Cùng ý định: dùng idempotency key

Nếu portal gửi request thành công nhưng mất HTTP response, retry cùng `Idempotency-Key` và fingerprint phải trả **cùng request ID**, không tạo hai luồng approval. Nếu CLI được người dùng dùng để kiểm tra thay vì gửi lại, tốt nhất là cung cấp `idp request get` với ID cũ.

| Trường hợp | Kết quả nên có |
|---|---|
| Cùng key, cùng actor/scope, cùng payload chuẩn hóa | Cùng request ID và trạng thái hiện tại |
| Cùng key nhưng đổi `plan`/target | `409 IDEMPOTENCY_KEY_REUSED` |
| Khác key nhưng cùng logical target | Ràng buộc unique target/reservation hoặc reconciliation, không tạo trùng |
| Callback approve lặp | Một bằng chứng/quyết định có hiệu lực theo rule |
| Lệnh cancel lặp | Một tiến trình cancel/cleanup theo state machine |
| Event queue đến trễ | Không đưa trạng thái terminal quay lại running |

Nếu nhiều client cố gắng “tiếp tục cùng request”, chúng cần sử dụng **cùng ID** và trạng thái, chứ không độc lập tạo ba request mới chỉ vì UI khác.

### 12.3. Xử lý duyệt đến muộn và thay đổi policy

Tất cả kênh phải tuân cùng deadline. Nếu portal vẫn hiển thị nút Approve sau `approvalDueAt` vì cache cũ, backend vẫn phải từ chối. Nếu service đổi owner hoặc policy thêm approver mới, server có thể yêu cầu duyệt lại; không dựa vào kết quả `preflight` cũ.

Một approval gắn với digest/version cũ không được dùng để cho chạy payload khác. Phân biệt **policy snapshot để audit** với **chính sách hiện hành tại điểm thực thi**.

## 13. Cache, sự kiện và độ trễ hiển thị

Portal có thể polling, CLI dùng `GET`, còn notification nhận message bất đồng bộ. Chúng có thể quan sát các mốc khác nhau trong vài giây. Điều này không nhất thiết là lỗi, nhưng cần hợp đồng rõ.

### 13.1. Một nguồn ghi, nhiều cách đọc

- **Request state store** là nguồn thẩm quyền cho chuyển trạng thái.
- **Read model/index** có thể được dựng để tìm kiếm nhanh; nếu cập nhật trễ, cần nêu độ trễ/`lastUpdatedAt` và không dùng nó làm nguồn phê duyệt cuối.
- **Outbox/event bus** truyền thay đổi sau commit, consumer phải xử lý event lặp hoặc sai thứ tự.
- **Portal/CLI** chỉ thực thi quyết định trên phiên bản mới được backend xác minh; dữ liệu client là bản hiển thị.
- **Audit store** có thể độc lập retention, nhưng các event quan trọng phải có liên kết bền vững tới request và decision.

### 13.2. Dùng phiên bản để tránh giao diện “đi lùi”

~~~text
Event 1: req_1010 RUNNING, statusVersion=10
Event 2: req_1010 SUCCEEDED, statusVersion=13

Nếu SSE/WebSocket nhận event 2 rồi mới nhận event 1:
  client bỏ qua event version 10,
  hoặc tải lại GET snapshot hiện tại.
~~~

Nếu một API trả view có thể chậm hơn thời điểm người dùng vừa Approve, nên trả **response sau commit** chứa request/status version mới hoặc cung cấp cơ chế đọc nhất quán phù hợp để client không tưởng quyết định chưa được lưu. Không tự đưa `SUCCEEDED` xuống `RUNNING` vì một event cũ.

### 13.3. Cache dữ liệu nhạy cảm

- Với response chứa metadata nội bộ hoặc thông tin phê duyệt nhạy cảm, `Cache-Control: no-store` là mặc định an toàn dễ hiểu.
- Nếu dùng ETag/conditional GET với `private, no-cache` cho dữ liệu ít nhạy hơn, server vẫn kiểm tra authorization **trước khi trả `304 Not Modified`**.
- Không để CDN/shared cache lưu biểu diễn một người rồi trả cho người khác chỉ vì cùng `requestId`.
- Projection theo người xem cần ETag/cache key phù hợp; cùng request ID không có nghĩa representation giống nhau cho mọi role.
- SSE/webhook push nên mang ID và status tối thiểu; khi người dùng cần nội dung chi tiết, mở link đã xác thực để lấy projection mới.

**Không lưu secret trong browser cache để cải thiện tốc độ tải trang.** Việc tách metadata được phép lưu khỏi credential có vòng đời riêng là một quyết định kiến trúc quan trọng.

## 14. Audit: chứng minh quyết định mà không phát tán dữ liệu

Nhất quán giữa các kênh cần khả năng điều tra: ai gửi từ kênh nào, ai quyết định, policy gì được áp dụng, worker nào chạy. Nhưng không vì audit mà ghi đầy đủ secret.

Một audit event minh họa:

~~~json
{
  "eventId": "evt_1010_04",
  "eventType": "APPROVAL_GRANTED",
  "schemaVersion": 1,
  "requestId": "req_1010",
  "approvalId": "appr_1010",
  "actor": {
    "principalId": "idp-user-205",
    "identitySource": "corporate-idp",
    "channel": "cli"
  },
  "action": {
    "actionId": "database.postgresql.provision",
    "serviceId": "billing-api",
    "requestDigest": "sha256:illustrative-digest"
  },
  "decision": {
    "value": "APPROVED",
    "policyVersion": "p-2026-12",
    "ruleId": "STAGING_COST_APPROVAL"
  },
  "occurredAt": "2026-12-01T09:05:00Z",
  "correlationId": "corr_1010"
}
~~~

**`channel=cli` chỉ mô tả đường đi**, không làm thay đổi thẩm quyền hay biến actor thành người khác. Sau approval, job phải ghi actor requester, approval evidence và executor workload identity tách biệt. Cloud audit có thể chỉ thấy worker service account; IDP cần liên kết provider operation/resource tới request gốc.

### 14.1. Những gì nên và không nên ghi

| Nên ghi | Không nên ghi trực tiếp |
|---|---|
| Request ID, action/version, service/tenant, actor đã xác thực | Raw bearer token, cookie, refresh token |
| Policy decision/version, reason code | Secret value, private key, password |
| Approval ID, role/scope, thời gian, request digest | Toàn bộ approval comment chưa lọc nếu chứa dữ liệu nhạy cảm |
| Job/step/attempt, worker identity, provider operation ref | Full HTTP body/header chưa được lọc |
| Resource ID, postconditions, cleanup status | Credential hoặc connection string chứa secret |
| Status/version, event ID, correlation ID | Nội dung không cần thiết của tài liệu/ticket riêng tư |

Để điều tra, có thể giữ tài liệu nhạy cảm ở kho có bảo vệ, tham chiếu từ audit event; không sao chép sang nhiều log. Quyền xem và export audit phải được kiểm soát, có retention, cảnh báo và cơ chế chống sửa khi cần.

### 14.2. Kênh có thể biết danh tính khác nhưng audit vẫn phải trung thực

Nếu operator thay requester thực hiện thao tác khắc phục, audit phải lưu **operator là actor của thao tác mới**, liên hệ request gốc và phạm vi ủy quyền. Không sửa `requestedBy` thành operator hoặc ghi rằng requester trực tiếp gọi cloud khi worker thực thi.

## 15. Lỗi hay gặp khi phối hợp nhiều client

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Portal yêu cầu duyệt, CLI tự bỏ qua | Bypass chính sách | Một admission/policy engine phía server |
| Ẩn secret bằng CSS nhưng API trả nguyên giá trị | CLI/curl nhìn thấy secret | Field-level projection ở backend |
| API trả một object giống nhau cho mọi role | Rò rỉ comment, cost, metadata nhạy cảm | Authorization cho object + field |
| Lưu `approved=true` trong local state rồi phát job | Không có bằng chứng duyệt hợp lệ | Approval record bất biến, server kiểm chứng |
| Approval chỉ gắn request ID, không gắn digest | Payload đổi sau duyệt | Bind với canonical request/version |
| Bấm Approve từ email không xác thực lại | Link bị chuyển tiếp gây duyệt sai người | Xác thực, scope và chống replay |
| CLI truyền token/secret qua tham số | Lộ process list/history/log | Workload identity hoặc secret reference |
| API automation mặc định quyền admin | CI có thể vượt quyền service | Token scope và action/resource authorization |
| Một người dùng thấy dữ liệu cũ khi event đến muộn | Portal hiển thị sai trạng thái | `statusVersion`, snapshot và event ordering |
| Cùng request nhưng mỗi client tự tính default khác | Duyệt sai cấu hình hiệu lực | Normalize và version schema tại backend |
| Cùng key, payload khác vẫn sửa request cũ | Approval bị dùng cho ý định khác | Fingerprint và `409` |
| Approval quá hạn vẫn queue vì cache UI | Thực thi ngoài thời gian được phép | Deadline guard ở server/worker |
| Cache chia sẻ theo request ID | Tenant A thấy dữ liệu tenant B | No-store/private, projection-aware authorization |
| Full request body xuất hiện trong tracing | Phát tán bí mật sang telemetry | Attribute allowlist và redaction phù hợp |
| GET request dùng để tiếp tục workflow | Polling gây side effect | GET chỉ đọc; command riêng |
| Thấy “Approve succeeded” là báo tài nguyên đã tạo | Sai trạng thái | Phân biệt decision, revalidation, queued, running, succeeded |

## 16. Bộ kiểm thử nhất quán và bảo mật liên kênh

Chỉ thử luồng portal bằng tay là chưa đủ. Phải kiểm tra cùng action với **các actor, các kênh, các thời điểm** và các nội dung nhạy cảm khác nhau.

### 16.1. Ma trận kiểm thử quan trọng

| Ca kiểm thử | Portal | CLI | API/SDK | Kết quả bắt buộc |
|---|---|---|---|---|
| Cùng actor tạo `dev/small` hợp lệ | Gửi form | Chạy create | POST cùng schema | Cùng quyết định auto nếu ngữ cảnh tương đương |
| `staging/medium` vượt ngưỡng tự động | Hiện chờ duyệt | In `PENDING_APPROVAL` | `202 + jobId=null` | **Không** tạo executable job |
| Actor không có quyền với service | Không cho tạo | Lệnh bị từ chối | 403/404 theo contract | Không kênh nào bypass |
| Người ngoài tenant GET request ID | Không xem được trang | Không get được | API từ chối | Không lộ thông tin |
| Requester xem approval context | Bản tóm tắt phù hợp | JSON đã lọc | Projection requester | Không lộ notes/secret ngoài quyền |
| Approver đúng role xem context | Form đã lọc | Lệnh show approval | GET approval context | Đủ metadata để duyệt, không có secret |
| Người không có quyền POST quyết định | Nút ẩn | Lệnh bị từ chối | 403 | Backend chặn dù gọi trực tiếp |
| Self-approval khi policy cấm | Bị chặn | Bị chặn | Bị chặn | Một luật separation of duties |
| Payload đổi sau khi approval đã ghi | Form cảnh báo | API/CLI báo xung đột | Digest mismatch | Không dùng approval cũ |
| Approval hết hạn nhưng trang chưa refresh | Có thể thấy nút cũ | Duyệt bị từ chối | Server trả lỗi | Không enqueue |
| Approve cùng lúc từ portal và CLI | Một phép chuyển có hiệu lực | Trạng thái mới được đọc lại | CAS/version | Không phát hai job |
| Requester gửi POST retry cùng key | Trở về mã cũ | Trở về mã cũ | Cùng request ID | Không tạo request/approval mới |
| Worker nhận event trùng | Không ảnh hưởng hiển thị cuối | Cùng trạng thái | Job idempotent | Không tạo tài nguyên trùng |
| Debug/verbose đang bật | Không lộ trong browser console | Không lộ trong stdout | Không lộ response/log | Không lộ secret |
| GET từ CDN/cache | Không lẫn tenant | Không lẫn role | Authorization trước 304 | Không lộ projection |
| Policy engine tạm thời lỗi | Thông báo tạm thời | Mã lỗi có thể thử lại | Không auto-allow | Không phát job |
| Secret manager từ chối quyền | Hiển thị lỗi an toàn | Không in secret | Worker xử lý có audit | Không bypass bằng quyền khác |
| Request chuyển `SUCCEEDED` | Link catalog phù hợp | Kết quả có ID | JSON result lọc | Secret truy cập qua cơ chế riêng |
| Bị mất quyền trong lúc chờ | Portal refresh quyền | CLI nhận 403 hoặc status lọc | Revalidation chặn | Không chạy từ approval cũ |

**Kết quả “cùng quyết định” giả định actor, target, action version và ngữ cảnh chính sách thực sự tương đương.** Một CI workload khác actor người thật có thể hợp pháp nhận quyết định khác vì quyền khác; đó không phải lỗi thiếu nhất quán.

### 16.2. Kiểm thử các ranh giới dữ liệu

1. **Contract test:** schema và version dùng chung, default từ server, field classification và error code ổn định.
2. **Authorization test:** object-level và field-level, cùng request nhiều role; không có đường đọc thô bỏ qua projection.
3. **Approval test:** đúng người, scope, digest, hạn, self-approval, multi-approver và chính sách đổi.
4. **Concurrency test:** hai lệnh approve/cancel đồng thời, optimistic concurrency, event trùng và callback muộn.
5. **Secret leakage test:** quét HTTP response, CLI stdout/stderr, portal analytics, notification, trace/log để phát hiện token hoặc payload bí mật giả lập.
6. **Integration test:** request store, approval store, outbox, worker và secret manager tuân cùng state machine.
7. **End-to-end test:** truy cập resource theo quyền, catalog cập nhật, audit liên kết requester–approver–executor.

Sử dụng **secret giả lập có chuỗi nhận diện riêng** trong môi trường test để xác minh nó không xuất hiện ở kênh không được phép. Không đưa credential thật vào test fixture, log hoặc screenshot báo cáo.

## 17. Đo chất lượng trải nghiệm và khả năng kiểm soát

IDP cần đo cả **developer experience** lẫn guardrail. Một số chỉ số hữu ích:

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Tỷ lệ request có cùng decision khi input/ngữ cảnh tương đương giữa client | Có client nào đang thực hiện luật riêng? |
| Tỷ lệ `PENDING_APPROVAL` và thời gian duyệt p50/p95 | Phê duyệt có tạo nút thắt? |
| Tỷ lệ approval bị từ chối do stale version/digest | Client có thường duyệt trên dữ liệu cũ? |
| Tỷ lệ job bị chặn do revalidation thất bại | Quyền/chính sách thay đổi được bắt đúng không? |
| Số lần truy cập field nhạy cảm bị từ chối | Projection và authorization có được sử dụng đúng? |
| Số sự cố secret xuất hiện trong log/notification/CLI | Dòng chảy dữ liệu nhạy cảm có rò rỉ? |
| Độ trễ commit trạng thái → portal/CLI/API thấy trạng thái mới | Khác biệt giữa kênh kéo dài bao lâu? |
| Số sự cố cache lẫn dữ liệu theo tenant/role | Phân quyền khi đọc có an toàn? |
| Tỷ lệ request bị gửi lại tạo trùng | Idempotency có hoạt động? |
| Số ticket “không biết ai cần duyệt / dữ liệu nào đã được duyệt” | Giao diện và audit có đủ giải thích không? |

Mỗi chỉ số cần được phân nhóm theo action/template version, môi trường và loại actor khi thích hợp, nhưng phải giới hạn metadata nhạy cảm và tránh biến telemetry thành kho dữ liệu riêng tư không kiểm soát. Số approval bị từ chối vì stale không nhất thiết xấu: có thể chứng tỏ guardrail đang hoạt động; cần phân tích nguyên nhân trải nghiệm trước khi tối ưu.

## 18. Checklist triển khai cho một golden path mới

Trước khi đưa action “Tạo dịch vụ”, “Cấp namespace”, “Cấp database” hoặc “Tạo preview environment” lên service catalog, đội Platform Engineering nên kiểm tra:

1. **Nguồn thẩm quyền:** Portal, CLI, API có dùng cùng backend admission, policy, approval và state machine không?
2. **Action contract:** Input schema/version, default, canonical digest, error codes và status có thống nhất không?
3. **Danh tính:** Human principal, CI workload, approver và executor được xác thực và ghi tách biệt ra sao?
4. **Phê duyệt:** Approval gắn request/digest, role, scope, thời hạn và policy nào; có chặn self-approval không?
5. **Dữ liệu nhạy cảm:** Field nào là credential, cost, private endpoint, nhận xét riêng tư hoặc log kỹ thuật?
6. **Projection:** Mỗi role được thấy trường nào trên portal, CLI, API và notification; lớp nào thực hiện lọc?
7. **Secrets:** Có dùng secret manager/reference và luồng truy xuất riêng, tránh lộ trong request/job/audit không?
8. **Idempotency:** Retry cùng key có trả lại request cũ; đổi payload có bị từ chối; target uniqueness có được bảo vệ?
9. **Cạnh tranh:** Approve, cancel và revalidation đồng thời có `statusVersion`/CAS và event dedup không?
10. **Độ trễ:** Cache, ETag, SSE, webhook và read model xử lý sự kiện cũ như thế nào?
11. **API của người dùng:** `GET` có phân quyền theo object và field, không gây side effect, có trạng thái/kết quả rõ?
12. **Audit và retention:** Ai làm gì, kênh nào, policy nào, worker nào; dữ liệu được bảo vệ và lưu bao lâu?
13. **Tests:** Có ma trận cross-channel, role, secret leakage, callback muộn, job retry và tình huống policy đổi không?
14. **DX:** Lỗi có mã và hướng xử lý; người dùng có biết phải duyệt ở đâu, khi nào job bắt đầu và kết quả nằm trong catalog không?

### Bài tập áp dụng: cùng một yêu cầu qua ba kênh

IDP có action **“Tạo preview environment cho pull request”**, dùng dữ liệu giả, network private và TTL 48 giờ. Nếu yêu cầu vượt quota tự động, cần phê duyệt từ chủ ngân sách. CI có thể tạo request, portal hiển thị và approver dùng CLI hoặc API để quyết định.

Hãy thiết kế một contract cho những tình huống:

- **A.** CI gửi request vượt ngưỡng, API trả `PENDING_APPROVAL` và `jobId=null`. Portal của service owner phải hiển thị cùng trạng thái nhưng chỉ có những trường người đó được xem.
- **B.** Approver mở portal và xem cấu hình, chi phí ước tính, policy reason, digest. CLI của cùng approver khi tải context phải nhận **cùng nội dung nghiệp vụ đã chuẩn hóa**, không có secret.
- **C.** Trong lúc approver đang xem, người yêu cầu đổi `plan` hoặc owner của repository thay đổi. Lệnh approve phải kiểm tra **phiên bản và tính hợp lệ hiện tại**, không chấp nhận digest/authorization cũ một cách mù quáng.
- **D.** Một API client thuộc tenant khác đoán được `requestId` và gọi `GET`. Phản hồi không tiết lộ trạng thái, comment, private endpoint hay credential.
- **E.** Job thành công; CLI xuất JSON để automation và portal hiển thị link catalog. Cả hai cùng trả **resource ID và trạng thái đã được xác minh**, còn secret phải được lấy qua luồng phân quyền riêng.

Hãy lập bảng **actor × action × field × channel**, viết API example cho `POST`, `GET` và `approve`, đưa ra ít nhất tám test liên kênh, và nêu cách xử lý khi notification đến trễ hơn `statusVersion` hiện tại.

**Giữ nhất quán không phải ép portal, CLI và API trả cùng một màn hình dữ liệu.** Đó là giữ **cùng sự thật nghiệp vụ, cùng kiểm soát phê duyệt và cùng chính sách bảo vệ thông tin**, trong khi biểu diễn được điều chỉnh an toàn theo danh tính và mục đích sử dụng. Khi IDP dùng một nguồn thẩm quyền, request digest bất biến, field-level authorization, quản lý secret đúng nơi và trạng thái có phiên bản, lập trình viên có thể chuyển giữa các kênh mà không mất ngữ cảnh hoặc làm suy yếu guardrail.
