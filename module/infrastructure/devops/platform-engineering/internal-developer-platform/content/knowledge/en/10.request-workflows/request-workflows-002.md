# Phân biệt thao tác được phép tự động với thao tác cần phê duyệt

Trong **Internal Developer Platform (IDP)**, một người phát triển có thể tự tạo dịch vụ, cấp cơ sở dữ liệu, dựng môi trường thử nghiệm hoặc triển khai ứng dụng bằng portal, CLI hay self-service API. Tuy nhiên, không phải yêu cầu nào cũng có cùng rủi ro: cấp một namespace thử nghiệm theo quota khác với thay đổi quyền truy cập dữ liệu nhạy cảm hoặc mở kết nối mạng tới hệ thống production. Nếu mọi yêu cầu đều cần con người duyệt, nền tảng sẽ tái tạo hàng đợi ticket; nếu mọi yêu cầu đều tự động vô điều kiện, nền tảng có thể vượt giới hạn chi phí, bảo mật và vận hành.

Chương **Quy trình yêu cầu** giải quyết bài toán này bằng một nguyên tắc: **quyết định có cần phê duyệt dựa trên người yêu cầu, hành động, tài nguyên, môi trường và tác động cụ thể**, được thực thi nhất quán qua chính sách. Nhiệm vụ của đội nền tảng là thiết kế các **lộ trình chuẩn (golden paths)** có thể tự động hóa cho trường hợp thường gặp và chỉ đưa con người vào quy trình khi cần một quyết định mà chính sách chưa thể tự đưa ra một cách an toàn.

## 1. Ba kết quả quyết định: tự động, phê duyệt, từ chối

Cần tách **quyết định có được thực hiện hay không** khỏi **cách thực hiện**:

| Quyết định | Ý nghĩa | Ví dụ |
|---|---|---|
| **`ALLOW_AUTO` — Được thực hiện tự động** | Người yêu cầu có quyền, đầu vào hợp lệ, chính sách và giới hạn được đáp ứng; workflow có thể bắt đầu mà không cần một lượt duyệt riêng | Thành viên nhóm tạo cơ sở dữ liệu `small` trong `dev`, còn quota và có thời hạn dọn dẹp |
| **`REQUIRE_APPROVAL` — Chờ phê duyệt** | Hành động có thể được phép nếu người có thẩm quyền chấp thuận một yêu cầu cụ thể; chưa được chạy các bước tạo thay đổi có rủi ro | Mở rộng tài nguyên `staging` vượt ngưỡng chi phí tự động đã định |
| **`DENY` — Từ chối** | Vi phạm điều kiện bắt buộc hoặc người gọi không có quyền; một lượt phê duyệt thông thường không được bỏ qua rào chắn này | Yêu cầu mở public database khi chính sách cấm, hoặc người gọi không có quyền với dịch vụ |

**Điểm then chốt:** “cần phê duyệt” **không có nghĩa thực hiện thủ công**. Sau khi được duyệt, IDP vẫn nên chạy workflow tự động theo cùng template, guardrail và cơ chế audit. Tương tự, “không cần phê duyệt” **không có nghĩa bỏ kiểm tra**: các ràng buộc bảo mật, quota và chuẩn vận hành vẫn bắt buộc.

Phê duyệt chỉ có ý nghĩa khi người duyệt có thêm trách nhiệm, ngữ cảnh hoặc thẩm quyền để cân nhắc rủi ro. Việc bắt người quản lý bấm “Approve” cho mọi tác vụ rủi ro thấp thường làm tăng thời gian chờ mà không tăng chất lượng kiểm soát.

## 2. Quyền thực hiện, chính sách bảo vệ và phê duyệt là ba lớp khác nhau

Một yêu cầu self-service thường đi qua các lớp sau:

1. **Xác thực (authentication):** xác định người hoặc workload gọi API.
2. **Phân quyền (authorization):** kiểm tra người gọi có quyền yêu cầu thao tác đối với service, project, môi trường hay tài nguyên không. Có thể dùng RBAC (vai trò) kết hợp ABAC (thuộc tính).
3. **Xác thực đầu vào và tiền điều kiện (validation/preconditions):** kiểm tra trường nhập, trạng thái tài nguyên, quota, phụ thuộc, tính duy nhất của tên và các điều kiện thực tế.
4. **Chính sách bảo vệ (guardrail/policy):** đánh giá cấu hình, dữ liệu, môi trường, chi phí và các điều kiện rủi ro. Chính sách quyết định tự động, chờ duyệt hoặc từ chối.
5. **Phê duyệt theo trường hợp (approval), nếu cần:** người duyệt có quyền đánh giá đúng nội dung yêu cầu.
6. **Thực thi có kiểm soát (execution):** chạy workflow, xác minh kết quả, ghi audit và cập nhật service catalog.

Ví dụ, người dùng không có quyền với `billing-api` không thể “xin sếp duyệt” để vượt qua việc thiếu quyền sở hữu, trừ khi tồn tại một **quy trình cấp quyền riêng** được thiết kế và kiểm soát. Ngược lại, người có quyền với dịch vụ vẫn có thể cần phê duyệt khi tạo tài nguyên lớn trong môi trường nhạy cảm.

Nếu đội nền tảng áp dụng **policy as code**, logic đánh giá có thể dùng chung cho portal, CLI, pipeline và API. Không đặt quy tắc thật chỉ ở form frontend, vì người gọi API có thể bỏ qua form.

## 3. Những tiêu chí dùng để phân loại thao tác

Phân loại theo **mức tác động của yêu cầu cụ thể**, thay vì dán nhãn cố định cho tên thao tác. Cùng một hành động “Tạo PostgreSQL” có thể tự động trong `dev`, chờ duyệt trong `staging`, hoặc bị từ chối nếu cấu hình production trái chính sách.

| Yếu tố | Dấu hiệu phù hợp với tự động | Dấu hiệu cần phê duyệt hoặc từ chối |
|---|---|---|
| **Danh tính, vai trò, quyền sở hữu** | Người gọi được ủy quyền cho dịch vụ và môi trường | Quyền chưa rõ, quyền thay đổi nhạy cảm, yêu cầu vượt phạm vi được giao |
| **Môi trường và phạm vi ảnh hưởng** | Sandbox hoặc môi trường giới hạn, cô lập tốt | Production, tài nguyên chia sẻ nhiều nhóm, có thể ảnh hưởng dịch vụ quan trọng |
| **Dữ liệu** | Dữ liệu thử nghiệm, không nhạy cảm, có chính sách xử lý rõ | Dữ liệu cá nhân/nhạy cảm, thay đổi vùng lưu trữ hoặc quyền đọc/ghi |
| **Chi phí và quota** | Gói chuẩn, nằm trong ngân sách/quota đã duyệt trước | Vượt quota, tăng chi phí đáng kể hoặc tạo cam kết tài nguyên dài hạn |
| **Bề mặt tấn công** | Network/private endpoint và quyền tối thiểu theo template | Public exposure, mở cổng mới, mở rộng IAM, thay đổi secret/quyền truy cập |
| **Khả năng đảo ngược** | Dễ thu hồi, TTL rõ, có quy trình cleanup | Xóa dữ liệu, migration không thể đảo ngược, thay đổi có nguy cơ mất dịch vụ |
| **Mức độ chuẩn hóa** | Template đã kiểm thử, input có giới hạn, lộ trình chuẩn | Cấu hình ngoài chuẩn, yêu cầu ngoại lệ bảo mật hoặc vận hành |
| **Độ tin cậy của kiểm tra** | Chính sách có thể tự xác minh từ nguồn dữ liệu đáng tin cậy | Cần đánh giá mục đích kinh doanh, tác động tổ chức hoặc ngoại lệ đặc biệt |

Không nhất thiết mỗi yếu tố “rủi ro cao” đều dẫn tới phê duyệt. Ví dụ, triển khai production qua pipeline với test, chữ ký artifact, kiểm tra rollout, chính sách phân quyền và cơ chế rollback đầy đủ có thể được **cho phép tự động** theo quy tắc đã được phê chuẩn trước. Ngược lại, một thao tác trong `dev` vẫn có thể **bị từ chối** nếu làm lộ dữ liệu production.

### 3.1. Ma trận thao tác tham khảo

Các kết quả bên dưới là **ví dụ để thiết kế policy**, không phải quy tắc mặc định bắt buộc cho mọi tổ chức.

| Thao tác và điều kiện | Quyết định minh họa | Lý do |
|---|---|---|
| Tạo service bằng template chuẩn, đúng nhóm sở hữu, repository private | `ALLOW_AUTO` | Đã chuẩn hóa tên, quyền và cấu hình mặc định |
| Cấp namespace `dev` trong quota, có owner và TTL | `ALLOW_AUTO` | Giới hạn tác động và có thể dọn dẹp |
| Tạo DB `dev` gói `small`, truy cập private | `ALLOW_AUTO` | Đáp ứng điều kiện sẵn được duyệt |
| Cấp DB `staging` vượt ngưỡng chi phí chuẩn | `REQUIRE_APPROVAL` | Cần người phụ trách ngân sách xác nhận chi phí |
| Triển khai production bằng pipeline tuân thủ đủ điều kiện release | `ALLOW_AUTO` *nếu chính sách tổ chức cho phép* | Guardrail kiểm tra tự động và có chiến lược phục hồi |
| Triển khai production ngoài khung thay đổi được phép hoặc bỏ qua kiểm soát bắt buộc | `REQUIRE_APPROVAL` hoặc `DENY` | Tùy việc đó là ngoại lệ được cho phép hay vi phạm cấm tuyệt đối |
| Thay đổi quyền truy cập dữ liệu nhạy cảm | `REQUIRE_APPROVAL` hoặc `DENY` | Cần chủ dữ liệu và bảo mật xem xét; một số quyền bị cấm |
| Mở database ra Internet dù baseline cấm public access | `DENY` | Không thuộc hành động hợp lệ của golden path |
| Xóa tài nguyên dùng chung có nguy cơ mất dữ liệu | `REQUIRE_APPROVAL` hoặc `DENY` | Cần đánh giá tác động và chính sách lưu giữ |
| Người ngoài nhóm cố triển khai dịch vụ không thuộc quyền quản lý | `DENY` | Thiếu phân quyền cơ bản |

Sự khác nhau giữa cột “chờ duyệt” và “từ chối” rất quan trọng: **phê duyệt được sử dụng cho ngoại lệ *được chính sách cho phép xem xét***; các hành động vi phạm ràng buộc bắt buộc phải bị chặn. Nếu một ngoại lệ đặc biệt thực sự cần thực hiện, đó là **quy trình ngoại lệ được quản trị riêng**, có quyền hạn, thời hạn và bằng chứng, không phải nút “duyệt cho qua” trên request thường.

## 4. Thiết kế chính sách theo thứ tự ưu tiên rõ ràng

Một thiết kế có thể chia quy tắc thành hai nhóm:

- **Ràng buộc bắt buộc (hard guardrail):** ví dụ không public database, không triển khai artifact không xác thực, không tự cấp quyền owner production cho bản thân, không dùng dữ liệu nhạy cảm trong môi trường thử nghiệm trái chính sách. Vi phạm dẫn tới `DENY`.
- **Ngưỡng có thể xét duyệt (approval threshold):** ví dụ cấp tài nguyên vượt mức chi phí tự động, tạo kết nối ngoại lệ đã được chính sách cho phép xét duyệt, hoặc thay đổi ngoài lịch vận hành cần xác nhận nghiệp vụ. Thỏa ngưỡng dẫn tới `REQUIRE_APPROVAL`.

Dưới đây là thứ tự đánh giá có thể áp dụng:

1. Nếu **không xác thực được**, **không có quyền**, đầu vào không hợp lệ hoặc vi phạm hard guardrail: **từ chối**.
2. Nếu các kiểm tra bắt buộc đều đạt nhưng có điều kiện thuộc nhóm yêu cầu quyết định của người có thẩm quyền: **chờ phê duyệt**.
3. Nếu tất cả điều kiện đều đạt và không có trigger phê duyệt: **cho phép tự động**.

Quy tắc ưu tiên thường được mô tả **`DENY > REQUIRE_APPROVAL > ALLOW_AUTO`**. Nếu nhiều rule cùng khớp, một rule cấm phải thắng. Nếu policy engine thiếu dữ liệu quan trọng hoặc không đánh giá được điều kiện, cần trả về trạng thái lỗi/chưa quyết định theo thiết kế **fail closed**, không tự động coi là cho phép.

### 4.1. Định nghĩa các quyết định trước khi thực thi

Giả sử IDP cung cấp hành động “Cấp PostgreSQL” với giới hạn minh họa:

- `dev`: gói `small` và `medium` được phép tự động khi đủ quota.
- `staging`: `small` tự động; `medium` cần owner ngân sách phê duyệt nếu dự toán chi phí vượt **1.000.000 VND/tháng**.
- Tất cả môi trường: truy cập phải ở mạng private; mọi tài nguyên phải có owner từ catalog và chính sách backup/TTL phù hợp.
- `production`: không mở quyền tạo database qua **hành động này**; sử dụng một golden path production khác với các kiểm soát tương ứng.

Lưu ý: mức tiền và phân loại ở trên chỉ là giả định học tập. Trong thực tế, phải được chủ ngân sách, bảo mật và vận hành thống nhất, công bố phiên bản và cập nhật theo chi phí thực tế.

Một bản mô tả policy khai báo có thể như sau:

~~~yaml
# Đặc tả minh họa, không phải schema của một công cụ cụ thể.
action: database.postgresql.create
policyVersion: 3
scope:
  environments: [dev, staging]

hardDenies:
  - when: "caller.cannotManage(serviceId)"
    code: SERVICE_NOT_AUTHORIZED
  - when: "database.publicAccess == true"
    code: PUBLIC_DATABASE_FORBIDDEN
  - when: "environment == production"
    code: USE_PRODUCTION_GOLDEN_PATH
  - when: "requestedResources > availableQuota"
    code: QUOTA_EXCEEDED

approvalRules:
  - when: >
      environment == staging &&
      plan == medium &&
      estimatedMonthlyCostVnd > 1000000
    approverRole: service-budget-owner
    code: COST_APPROVAL
    approvalTtlHours: 24
    forbidSelfApproval: true

autoAllow:
  when: >
    authenticated &&
    authorized &&
    validInput &&
    allHardGuardrailsPassed &&
    noApprovalRuleMatched
~~~

Đặc tả trên minh họa **nguyên tắc**, chưa xác định cú pháp policy engine thực tế, nguồn giá và cơ chế xác thực các biến. Để triển khai, phải ánh xạ mỗi điều kiện tới nguồn dữ liệu đáng tin cậy và kiểm tra đầu vào với schema rõ ràng.

### 4.2. Nguồn dữ liệu cho quyết định

Độ đúng của policy phụ thuộc thông tin đầu vào:

| Thuộc tính | Nguồn phù hợp | Không nên tin |
|---|---|---|
| `caller.identity`, `caller.roles` | Identity Provider, IAM, token đã xác thực | Chuỗi role do người dùng tự nhập |
| `serviceId`, `service.owner` | Service catalog, nguồn ownership có quản lý | Trường `owner` tùy ý trong request |
| `environment`, `criticality` | Catalog và cấu hình môi trường được quản trị | Nhãn môi trường tự khai không được kiểm tra |
| `quota`, `budget`, `estimatedCost` | Dịch vụ quota và nguồn dự toán chi phí đáng tin cậy | Giá trị “ước tính chi phí” do client gửi |
| `dataClassification` | Metadata phân loại dữ liệu đã được chủ dữ liệu xác nhận | Mặc định “không nhạy cảm” khi chưa rõ |
| `templateVersion`, `artifactDigest` | Registry/template hoặc artifact có xác minh | Tag không cố định hoặc nội dung build chưa xác thực |

Chính sách cần biết **ai sở hữu dữ liệu**, không chỉ ai là thành viên nhóm triển khai. Một người có quyền vận hành ứng dụng chưa chắc được phép cấp quyền truy cập dữ liệu nhạy cảm.

## 5. Quy trình quyết định trong self-service API

~~~mermaid
flowchart TD
    A["Portal / CLI / API: gửi yêu cầu"] --> B["Xác thực + chuẩn hóa đầu vào"]
    B --> C{"Có quyền và hợp lệ?"}
    C -->|Không| Z["DENIED: lý do + hướng dẫn"]
    C -->|Có| D["Lấy ngữ cảnh: catalog, quota, IAM, chi phí, policy"]
    D --> E{"Có hard guardrail bị vi phạm?"}
    E -->|Có| Z
    E -->|Không| F{"Có trigger cần phê duyệt?"}
    F -->|Không| H["ALLOW_AUTO"]
    F -->|Có| G["PENDING_APPROVAL"]
    G -->|Từ chối / hết hạn| I["REJECTED hoặc EXPIRED"]
    G -->|Duyệt| J["Kiểm tra lại quyền, dữ liệu và policy"]
    J -->|Không còn hợp lệ| Z
    J -->|Hợp lệ| H
    H --> K["Workflow thực thi theo template"]
    K -->|Đạt postconditions| L["SUCCEEDED + catalog + audit"]
    K -->|Lỗi / dở dang| M["FAILED + khắc phục/cleanup + audit"]
~~~

Nền tảng nên có **cùng một điểm đánh giá chính sách phía server** cho mọi kênh. Service catalog cung cấp ownership và metadata; template định nghĩa tài nguyên theo chuẩn; orchestration engine xử lý workflow; policy engine ra quyết định; approval service quản lý người duyệt và thời hạn; event/audit store lưu lại lịch sử. Các thành phần có thể được tích hợp theo nhiều công nghệ khác nhau, nhưng trách nhiệm cần rõ ràng.

**Tại sao phải đánh giá lại sau khi duyệt?** Một request có thể chờ vài giờ. Trong khoảng đó, người yêu cầu bị rút quyền, quota đã hết, tài nguyên bị đổi trạng thái hoặc phiên bản policy thay đổi. Approval cũ không được biến thành “vé trắng” vượt qua điều kiện mới. Hệ thống phải xác định quy tắc xử lý thay đổi policy: đánh giá lại, yêu cầu duyệt lại hoặc từ chối với lý do rõ ràng.

### 5.1. Một thuật toán minh họa

~~~text
decide(request, trustedContext, policy):
    validateSchema(request)
    authenticate(trustedContext.caller)

    if not authorized(trustedContext.caller, request.serviceId, request.action):
        return DENY("NOT_AUTHORIZED")

    if anyHardGuardrailFails(request, trustedContext, policy):
        return DENY("GUARDRAIL_FAILED")

    approvals = matchingApprovalRules(request, trustedContext, policy)
    if approvals is not empty:
        return REQUIRE_APPROVAL(approvals)

    return ALLOW_AUTO

onApprovalGranted(requestId, approver, approvalEvidence):
    request = loadImmutableRequest(requestId)

    verifyApproverRights(approver, request, approvalEvidence)
    verifyNotSelfApproval(approver, request)
    verifyApprovalMatchesRequestDigestAndPolicy(request, approvalEvidence)
    verifyApprovalNotExpired(approvalEvidence)

    decision = decide(request, loadFreshTrustedContext(), currentPolicy)
    if decision is DENY:
        stopAndExplain()
    else if decision is REQUIRE_APPROVAL:
        verifyCurrentRequiredApprovalsPresent()
        executeIdempotentlyOnlyIfAllChecksPass()
    else:
        executeIdempotently()
~~~

Ở đây `decide` vẫn có thể trả `REQUIRE_APPROVAL` sau khi người duyệt đã chấp thuận. Hàm xử lý phê duyệt **so khớp đầy đủ các bằng chứng duyệt còn hiệu lực** với tập điều kiện yêu cầu ở thời điểm chạy. Không dùng một cờ boolean `approved: true` do client truyền để quyết định.

Các tình huống cần quyết định riêng trong thiết kế thực tế gồm: dữ liệu chính sách thay đổi trong thời gian chờ, thiếu một trong nhiều lượt phê duyệt, approver bị mất quyền, phê duyệt hết hạn, request bị hủy, và hai người duyệt đồng thời. Việc thực thi phải dùng khóa/yêu cầu duy nhất phù hợp để tránh cấp tài nguyên trùng lặp.

## 6. Ví dụ hoàn chỉnh: cùng một hành động, ba cách xử lý

Xét hành động `database.postgresql.create` nhận đầu vào `serviceId`, `environment`, `plan`, `resourceName`, thời hạn lưu giữ và các cấu hình mạng chuẩn. Nền tảng dùng dữ liệu đáng tin từ catalog, IAM, quota và bảng giá để đánh giá.

| Yêu cầu | Ngữ cảnh | Quyết định | Trải nghiệm người dùng |
|---|---|---|---|
| **A:** Tạo `small` trên `dev` | Owner hợp lệ, tài nguyên private, quota đủ | `ALLOW_AUTO` | Nhận request ID và tiến độ; workflow cấp DB tự động |
| **B:** Tạo `medium` trên `staging`, chi phí dự toán cao hơn ngưỡng | Owner hợp lệ, quota đủ, cấu hình được phép nhưng cần xác nhận ngân sách | `REQUIRE_APPROVAL` | Thấy lý do, vai trò người duyệt, thời hạn; sau khi duyệt, hệ thống kiểm tra lại rồi tự chạy |
| **C:** Tạo DB public | Trái quy tắc mạng bắt buộc, dù các đầu vào khác hợp lệ | `DENY` | Nhận mã `PUBLIC_DATABASE_FORBIDDEN` và cách chọn private endpoint |
| **D:** Tạo DB trên `production` bằng action chỉ hỗ trợ `dev/staging` | Không thuộc phạm vi hành động | `DENY` | Gợi ý golden path production được công bố |
| **E:** Tạo `small` trên `dev` cho service không thuộc quyền | IAM/catalog xác nhận không có quyền | `DENY` | Thông báo thiếu quyền theo nguyên tắc không lộ thông tin nhạy cảm |

Với yêu cầu B, request thường được lưu trước khi thông báo cho người duyệt. API bất đồng bộ có thể phản hồi:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_2081
Content-Type: application/json

{
  "requestId": "req_2081",
  "actionId": "database.postgresql.create",
  "status": "PENDING_APPROVAL",
  "decision": {
    "type": "REQUIRE_APPROVAL",
    "policyVersion": 3,
    "reasonCode": "COST_APPROVAL",
    "approverRole": "service-budget-owner",
    "expiresAt": "2026-12-03T09:00:00Z"
  }
}
~~~

Tất cả ID, số hiệu policy và thời gian trong ví dụ là giả định. `202 Accepted` chỉ cho biết request được tiếp nhận, **chưa chứng minh tài nguyên đã được tạo**.

Ví dụ người duyệt thao tác tại một API riêng, yêu cầu được xác thực với vai trò phù hợp:

~~~http
POST /v1/requests/req_2081/approvals
Authorization: Bearer <approver-access-token>
Content-Type: application/json

{
  "decision": "APPROVE",
  "reason": "Phù hợp ngân sách staging đã được thống nhất",
  "requestDigest": "sha256:example-digest"
}
~~~

`requestDigest` minh họa cách gắn phê duyệt với **nội dung bất biến của yêu cầu**. Trong hệ thống thật, digest phải do server tạo hoặc xác thực lại từ biểu diễn chuẩn hóa, không tin giá trị client tự khai. Approval record cần gắn với request ID, phiên bản, policy, approver, thời gian và phạm vi cho phép.

Sau duyệt, server kiểm tra lại quyền, quota, policy, tính còn hiệu lực của approval và idempotency, rồi mới chạy công việc. Khi hoàn tất thành công:

~~~json
{
  "requestId": "req_2081",
  "status": "SUCCEEDED",
  "result": {
    "resourceId": "pg_staging_204",
    "serviceId": "billing-api",
    "environment": "staging",
    "catalogUrl": "/catalog/resources/pg_staging_204",
    "credentialRef": "secret://billing-api/staging/postgresql"
  }
}
~~~

Chỉ công bố `SUCCEEDED` khi các **postcondition** đã đạt: DB sẵn sàng, owner đúng, policy mạng/quyền được áp dụng, metadata có trong catalog và có tham chiếu credential an toàn. Không đưa mật khẩu thực vào API response hoặc log.

## 7. Thiết kế bước phê duyệt có ý nghĩa

Một cơ chế duyệt cần trả lời được **ai quyết định, duyệt cái gì, trong bao lâu và căn cứ nào**.

### 7.1. Chọn người duyệt theo tính chất rủi ro

| Lý do cần quyết định | Vai trò có thể phù hợp | Bằng chứng họ cần |
|---|---|---|
| Tăng chi phí vượt ngưỡng | Budget owner / quản lý tài nguyên | Dự toán chi phí, thời hạn, phương án khác |
| Thay đổi quyền đọc dữ liệu nhạy cảm | Data owner và/hoặc Security | Mục đích truy cập, đối tượng dữ liệu, thời hạn |
| Thay đổi quy trình vận hành production có ngoại lệ | Service owner / người chịu trách nhiệm vận hành | Phạm vi thay đổi, kết quả kiểm thử, phương án rollback |
| Tăng quyền truy cập hạ tầng | Chủ tài nguyên và nhóm an ninh theo chính sách | Phạm vi quyền, nguyên tắc quyền tối thiểu, ngày hết hạn |

Không mặc định “quản lý trực tiếp” là người duyệt đúng cho mọi yêu cầu. Người duyệt phải có đủ **thẩm quyền và ngữ cảnh** để chịu trách nhiệm với loại rủi ro tương ứng. Khi cần nhiều phê duyệt, quy định rõ dùng cơ chế **tất cả phải duyệt** hay **một trong nhóm được duyệt**, và trường hợp nào yêu cầu hai nhóm độc lập.

### 7.2. Quy tắc chống phê duyệt hình thức

- **Không tự duyệt:** với thao tác rủi ro cao, người yêu cầu không được đồng thời là người phê duyệt, kể cả khi họ có nhiều vai trò. Cần tính đến ủy quyền và tài khoản dịch vụ.
- **Duyệt nội dung cụ thể:** lưu action ID, request ID, payload/digest, môi trường, rủi ro, phạm vi được cho phép và thời điểm. Nếu người yêu cầu đổi `plan` hoặc `environment`, approval trước đó phải bị vô hiệu nếu không còn phù hợp.
- **Thời hạn rõ ràng:** đặt hạn phê duyệt, cơ chế nhắc/chuyển cấp phù hợp, và kết quả khi quá hạn. Không biến yêu cầu quá hạn thành được tự động cho phép.
- **Lý do và bằng chứng:** người duyệt nhìn được thay đổi dự kiến, mức ảnh hưởng, chi phí, người sở hữu và các guardrail đã đạt; ghi lại quyết định cùng lý do khi cần.
- **Tính độc lập:** phân tách người yêu cầu, người duyệt và tài khoản thực thi ở mức phù hợp; không mở quyền trực tiếp cho approver chỉ để chạy tác vụ.
- **Chống sửa lịch sử:** bản ghi duyệt và audit nên được bảo vệ khỏi sửa/xóa tùy tiện, với chính sách lưu giữ rõ.
- **Giải thích kết quả:** khi từ chối hoặc hết hạn, ghi lý do hành động được và cách gửi yêu cầu mới nếu phù hợp.

Phê duyệt trước cho **một loại thao tác chuẩn** cũng có thể được thiết lập qua policy đã được lãnh đạo, bảo mật hoặc chủ ngân sách thông qua. Khi đó từng yêu cầu đáp ứng đủ điều kiện được xử lý tự động, không cần lặp lại vòng duyệt. Đây là một cách mở rộng self-service mà vẫn giữ trách nhiệm quản trị.

## 8. Trạng thái, timeout và kiểm tra lại trước khi thực thi

Đừng gộp trạng thái **đánh giá chính sách**, **chờ phê duyệt** và **thực thi** thành một chữ `pending`.

| Trạng thái minh họa | Ý nghĩa | Có được tạo tác động lên hạ tầng? |
|---|---|---|
| `VALIDATING` | Kiểm tra input, IAM, catalog, quota, policy | Chỉ kiểm tra/chuẩn bị an toàn, chưa cấp phát |
| `DENIED` | Vi phạm điều kiện bắt buộc | Không |
| `PENDING_APPROVAL` | Đang chờ các quyết định cần thiết | Không chạy tác vụ thay đổi rủi ro được xin duyệt |
| `APPROVAL_REJECTED` | Người duyệt từ chối | Không |
| `APPROVAL_EXPIRED` | Hết hạn chờ | Không |
| `QUEUED` | Đã đủ quyền và phê duyệt để đưa vào hàng đợi | Chưa nhất thiết |
| `RUNNING` | Đang thực thi | Có, theo workflow và quyền giới hạn |
| `SUCCEEDED` | Các điều kiện sau thực thi đã đạt | Đã hoàn tất |
| `FAILED` | Thực thi thất bại | Có thể đã tạo một phần; cần biết trạng thái cleanup |
| `CANCELLED` | Hủy theo chính sách vòng đời | Tùy thời điểm và khả năng hoàn tác |

Đây là bộ trạng thái gợi ý, không phải chuẩn bắt buộc của một sản phẩm. Đặc tả phải nêu rõ những chuyển trạng thái hợp lệ, khả năng hủy, quyền hủy và điều kiện phát sinh hoạt động bù trừ.

**Các trường hợp khó cần thiết kế trước:**

- **Quyền bị thu hồi trong khi chờ:** không thực thi chỉ vì approval còn hạn; kiểm tra lại authorization.
- **Quota biến động:** phải kiểm tra tại lúc cấp phát; nếu dùng quota reservation, xác định TTL và cơ chế hoàn trả.
- **Policy đổi phiên bản:** xác định thời điểm phải đánh giá lại và khi nào cần xin duyệt mới.
- **Approval đến trễ:** request đã `EXPIRED` hoặc `CANCELLED` không tự chuyển lại sang `RUNNING` vì một callback chậm.
- **Webhook/notification đến trùng:** dùng ID và điều kiện cập nhật nguyên tử để tránh xử lý duyệt hai lần.
- **Workflow lỗi sau khi được duyệt:** approval không bảo đảm thành công kỹ thuật. Ghi lỗi, retry an toàn và theo dõi phần đã cấp phát.

## 9. Trải nghiệm lập trình viên: minh bạch trước khi bấm gửi

IDP là **sản phẩm nội bộ**. Người dùng cần hiểu ngay vì sao yêu cầu đi thẳng hay phải qua phê duyệt:

- **Trước khi gửi:** hiển thị quyền, điều kiện, môi trường, giới hạn gói chuẩn, dự toán chi phí, tác động, và “Yêu cầu này cần phê duyệt vì…” nếu có thể tính trước. Một nút xem trước quyết định (*preflight*) hữu ích, nhưng không thay cho kiểm tra thật khi gửi.
- **Khi chờ:** hiển thị mã request, ai hoặc vai trò nào đang xử lý, lý do, ngày hết hạn, trạng thái mới nhất và khả năng hủy. Có thể gửi thông báo qua kênh tổ chức đã chọn mà không lộ dữ liệu nhạy cảm.
- **Khi từ chối:** hiển thị mã lỗi ổn định và hướng giải quyết: chọn gói nhỏ hơn, bổ sung thông tin, đề nghị đúng owner hoặc đi theo lộ trình chuẩn khác.
- **Sau khi chạy:** cung cấp link tài nguyên, catalog, hướng dẫn sử dụng, chủ sở hữu, thời hạn và cách thu hồi; khi lỗi, cung cấp mã theo dõi và phương án hỗ trợ.

Ví dụ thông báo có thể hành động:

> “Cấu hình `medium` trên `staging` có dự toán chi phí vượt ngưỡng tự động. Yêu cầu đang chờ người chịu trách nhiệm ngân sách của dịch vụ phê duyệt đến 03/12/2026. Bạn có thể chọn gói `small` để gửi yêu cầu mới theo lộ trình tự động.”

Thông báo nên dùng thời gian phù hợp múi giờ người dùng và tránh đưa dữ liệu nội bộ vượt quyền truy cập vào màn hình thông báo. Không lộ cấu trúc IAM hoặc lý do bảo mật nhạy cảm cho người không đủ quyền.

## 10. Vận hành chính sách như một sản phẩm nền tảng

Chính sách thay đổi theo vòng đời dịch vụ, mô hình chi phí và yêu cầu bảo mật. Một nhóm nền tảng thường cần quản lý:

1. **Chủ sở hữu chính sách:** ai ban hành ngưỡng, ai được thay đổi, ai chịu trách nhiệm bảo mật và ngân sách.
2. **Phiên bản và kiểm thử:** policy có version, review và các ca kiểm thử cho kết quả `ALLOW_AUTO`, `REQUIRE_APPROVAL`, `DENY`; đánh giá ảnh hưởng trước khi triển khai.
3. **Tính nhất quán đa kênh:** cùng một request và ngữ cảnh phải có cùng quyết định qua portal, API, CLI hoặc pipeline.
4. **Audit đầy đủ:** lưu actor, action, object, input đã được lọc nhạy cảm, policy version, quyết định, lý do, approver, timestamp, kết quả thực thi và correlation ID.
5. **Quản lý ngoại lệ:** có chủ sở hữu, lý do, phạm vi nhỏ nhất, thời hạn hiệu lực, bằng chứng, phê duyệt đúng cấp và theo dõi thu hồi.
6. **Khả năng ứng phó khẩn cấp:** nếu tổ chức có cơ chế `break-glass`, phải là quy trình riêng với quyền hạn chặt, thời gian giới hạn, cảnh báo và kiểm tra hậu sự kiện. Không biến nó thành lựa chọn lách policy thường nhật.

Với mỗi hành động, đội nền tảng có thể đo:

| Chỉ số | Điều cần hiểu |
|---|---|
| Tỷ lệ `ALLOW_AUTO` theo loại action | Bao nhiêu nhu cầu thường gặp đã có golden path đủ an toàn |
| Tỷ lệ `REQUIRE_APPROVAL` và nguyên nhân | Nhóm nào đang bị dồn vào hàng đợi duyệt |
| Thời gian chờ phê duyệt p50/p95 | “Nút thắt” thật trong trải nghiệm lập trình viên |
| Tỷ lệ bị từ chối, hết hạn, gửi lại | Policy khó hiểu, ngưỡng quá chặt hay đầu vào thiếu rõ ràng |
| Tỷ lệ ngoại lệ và thay đổi chính sách | Có yêu cầu lặp lại nào nên chuẩn hóa để tự động hóa |
| Tỷ lệ lỗi sau khi đã phê duyệt | Vấn đề kỹ thuật của workflow, khác với quyết định chấp thuận |
| Tỷ lệ hành động không tuân thủ bị chặn | Mức hiệu quả của guardrail, cần kiểm tra cả báo động sai |

Không chạy theo việc nâng tỷ lệ tự động bằng cách nới lỏng rào chắn quan trọng. Mục tiêu là **giảm số lượt duyệt không tạo thêm giá trị**, đồng thời giữ tỷ lệ sự cố, chi phí và vi phạm trong mức chấp nhận được. Cần nhìn dữ liệu vận hành cùng phản hồi của lập trình viên.

## 11. Kiểm thử ranh giới giữa tự động và phê duyệt

Bộ kiểm thử chính sách nên bao gồm các trường hợp cụ thể:

| Kiểm thử | Dự kiến |
|---|---|
| Owner hợp lệ, `dev/small`, private, đủ quota | `ALLOW_AUTO` |
| Owner hợp lệ, `staging/medium`, chi phí vượt ngưỡng, quota đủ | `REQUIRE_APPROVAL` |
| Không thuộc service owner nhưng có approval từ một người khác | `DENY` do thiếu quyền nền tảng |
| Owner hợp lệ, config public DB bị cấm | `DENY` dù người duyệt chấp thuận |
| Có hai approval rule khớp, mới đủ một approval | Vẫn chờ, không chạy |
| Người gửi tự duyệt yêu cầu nhạy cảm | Từ chối lượt duyệt nếu policy cấm self-approval |
| Sau khi duyệt, `plan` hoặc `environment` bị sửa | Approval không còn khớp; phải đánh giá và duyệt lại theo policy |
| Approval hết hạn trong lúc callback bị trì hoãn | Không tự ý chạy workflow |
| Đã duyệt nhưng quota hết trước lúc cấp phát | Không cấp vượt quota; báo lỗi/đánh giá lại theo quy định |
| Policy engine không sẵn sàng | Không mặc định cho phép; nêu trạng thái lỗi và hỗ trợ retry an toàn |
| Cùng request gửi lại qua CLI/API | Không cấp trùng tài nguyên; dùng idempotency và trạng thái bền vững |
| Workflow thất bại sau bước tạo DB | Báo failure/cleanup rõ ràng, không coi là thành công vì đã được duyệt |

Các ca trên nên chạy ở tầng **policy decision** và tích hợp với request workflow. Kiểm tra cả trường hợp dữ liệu thiếu, quyền thay đổi và thời điểm tương tranh vì đó là những nơi ranh giới phê duyệt dễ bị xử lý sai.

## 12. Checklist khi đưa một self-service action vào catalog

Trước khi công bố action cho lập trình viên, đội nền tảng cần trả lời được:

- Người dùng nào, dịch vụ nào, môi trường nào được phép gọi? Metadata quyền sở hữu lấy từ nguồn nào?
- Input nào bắt buộc, có schema/mặc định gì, template nào sẽ thực thi?
- Những điều kiện nào là **cấm tuyệt đối**? Những điều kiện nào là **ngoại lệ được phép phê duyệt**?
- Khi nào được chạy tự động? Các ngưỡng đó đã có owner và phê chuẩn chính sách chưa?
- Ai duyệt từng loại rủi ro; có tách người gửi/người duyệt; có thời hạn và quy tắc leo thang không?
- Approval được gắn với payload, phiên bản policy và phạm vi tác động như thế nào?
- Nền tảng kiểm tra lại quyền, quota, policy và các ràng buộc nào ngay trước khi thực thi?
- Workflow có idempotency, retry, timeout, hủy, xử lý cấp phát dở dang và postconditions rõ ràng không?
- Portal/CLI/API hiển thị cùng quyết định, tiến độ, lý do từ chối và đường dẫn kết quả không?
- Có thể truy vết người yêu cầu, người duyệt, quyết định và kết quả để điều tra và cải tiến không?

### Bài tập áp dụng

Bạn đang thiết kế hành động **“Tạo môi trường preview cho pull request”**. Preview chạy bằng template có giới hạn CPU/RAM, chỉ dùng dữ liệu giả, truy cập private, có TTL 48 giờ; nhưng một nhóm muốn thay đổi cấu hình để dùng bản sao dữ liệu production và giữ môi trường 30 ngày.

Hãy phân loại: (a) preview theo mẫu chuẩn với đủ quota, (b) preview yêu cầu thêm CPU/RAM vượt quota tự động nhưng vẫn trong ngoại lệ được xem xét, (c) preview dùng dữ liệu production thật khi chính sách cấm, (d) preview do người không có quyền với repository gửi. Kết quả hợp lý lần lượt là **`ALLOW_AUTO`, `REQUIRE_APPROVAL` (nếu policy cho xét duyệt tăng quota), `DENY`, `DENY`**. Sau đó hãy xác định approver cho trường hợp (b), thời hạn approval, và những điều kiện phải kiểm tra lại trước khi chạy.

Một IDP có self-service đáng tin cậy khi **đường đi thường gặp được tự động hóa trong giới hạn rõ ràng**, **rủi ro cần phán đoán được chuyển đúng người duyệt**, còn **vi phạm ràng buộc bắt buộc được chặn nhất quán**. Ranh giới này cần được mã hóa thành chính sách, thể hiện trong trải nghiệm người dùng và kiểm chứng bằng log, kiểm thử cùng số liệu vận hành.
