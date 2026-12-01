# Thiết kế trạng thái chờ duyệt, đang chạy, thành công, thất bại và bị hủy

Một lập trình viên gửi yêu cầu “Cấp PostgreSQL cho dịch vụ” trên **Internal Developer Platform (IDP)**. Giao diện hiển thị “Đã tiếp nhận”, nhưng tài nguyên thực tế chưa tồn tại. Yêu cầu có thể còn đợi chủ ngân sách duyệt, nằm trong hàng đợi worker, đang chạy một bước cấu hình, thất bại khi cập nhật service catalog hoặc bị người dùng hủy giữa chừng. Nếu tất cả trường hợp này chỉ hiển thị “Pending” hoặc “Done”, người sử dụng không biết nên chờ, sửa yêu cầu hay báo đội nền tảng; đội vận hành cũng khó phục hồi khi xảy ra lỗi.

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, IDP được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai theo **lộ trình chuẩn (golden path)**. Service catalog, template, self-service API và chính sách bảo vệ tạo nên đầu vào đáng tin; **mô hình trạng thái** mô tả điều gì đang diễn ra sau khi gửi yêu cầu, ai được phép tác động và kết quả nào đã thực sự được kiểm chứng.

Chủ đề của chương **Quy trình yêu cầu** là thiết kế một **máy trạng thái (state machine)** rõ ràng cho yêu cầu tự phục vụ, đặc biệt là các trạng thái **chờ duyệt, đang chạy, thành công, thất bại và bị hủy**. Bài viết sử dụng hành động “Cấp PostgreSQL” làm ví dụ xuyên suốt. Tên trạng thái và API trong các ví dụ chỉ là **đề xuất thiết kế**, không phải chuẩn bắt buộc cho mọi sản phẩm IDP.

## 1. Vì sao yêu cầu tự phục vụ cần máy trạng thái?

Một yêu cầu có thể đi qua nhiều hệ thống: portal, API gateway, service catalog, IAM/policy engine, approval service, orchestrator, worker và cloud provider. Các hệ thống không kết thúc công việc tại cùng thời điểm.

Máy trạng thái giúp thiết lập **hợp đồng giữa người dùng, nền tảng và đội vận hành**:

| Câu hỏi | Máy trạng thái phải trả lời |
|---|---|
| Yêu cầu đã đến hệ thống chưa? | Có mã `requestId` và trạng thái tiếp nhận rõ ràng |
| Yêu cầu có cần người duyệt không? | `PENDING_APPROVAL`, lý do, vai trò người duyệt, thời hạn |
| Công việc đã bắt đầu chưa? | `QUEUED` khác `RUNNING` |
| Lúc nào được báo thành công? | Chỉ sau khi **điều kiện sau thực thi (postconditions)** đã đạt |
| Lỗi nằm ở đâu? | `FAILED` kèm bước lỗi, loại lỗi, khả năng retry và tình trạng tài nguyên |
| Bấm hủy có dừng ngay được không? | `CANCEL_REQUESTED` hoặc `CANCELLING` cho biết tiến trình hủy |
| Có thể thử lại không? | Chính sách retry theo bước, số lần thử, khóa idempotency |
| Làm sao truy vết? | Lịch sử chuyển trạng thái, actor, phiên bản và correlation ID |

**Một request được tiếp nhận chưa có nghĩa tài nguyên đã tạo thành công.** Ví dụ, HTTP `202 Accepted` chỉ nói rằng máy chủ đã chấp nhận yêu cầu để xử lý hoặc đưa vào quy trình chờ; trạng thái sau đó phải được truy vấn hoặc thông báo riêng.

## 2. Phân biệt trạng thái yêu cầu, công việc và tài nguyên

Có ba vòng đời liên quan nhưng không đồng nhất:

1. **Request:** ý định nghiệp vụ của người dùng, quyền/phê duyệt, tiến độ và kết quả của toàn bộ hành động.
2. **Job/workflow:** phần thực thi tự động gồm nhiều bước, có thể bắt đầu muộn hoặc chạy lại một số bước.
3. **Resource:** tài nguyên thực tế trong Kubernetes/cloud, có trạng thái riêng như đang tạo, sẵn sàng, suy giảm hoặc bị xóa.

| Ví dụ | Request | Job | Resource |
|---|---|---|---|
| Người dùng vừa gửi yêu cầu cần duyệt | `PENDING_APPROVAL` | Chưa có executable job | Chưa có |
| Yêu cầu đã đủ quyền, chờ worker | `QUEUED` | `QUEUED` | Chưa có |
| Cloud tạo DB, chưa kiểm tra kết nối | `RUNNING` | `RUNNING` | `PROVISIONING` |
| DB đã sẵn sàng nhưng đăng ký catalog lỗi | `RUNNING` hoặc cuối cùng `FAILED` | Bước catalog lỗi | Database có thể đã tồn tại |
| Hệ thống đã kiểm chứng đầy đủ | `SUCCEEDED` | Hoàn tất các bước | `READY` tại thời điểm xác minh |
| Người dùng yêu cầu hủy khi DB đang tạo | `CANCEL_REQUESTED` | Đang xử lý dừng/bù trừ | Có thể `PROVISIONING` hoặc `DELETING` |

Nếu gộp cả ba vào một trường `status`, một lỗi ghi catalog có thể khiến giao diện hiển thị “Database chưa tạo” dù tài nguyên đã phát sinh chi phí. **Request status cho biết kết quả nghiệp vụ; resource status mô tả trạng thái hạ tầng tại thời điểm quan sát.**

Trong thiết kế chi tiết, có thể lưu `request.status`, `job.status`, `resource.lifecycleStatus` và `cleanupStatus` riêng, rồi tạo một **trạng thái tóm tắt** dễ hiểu cho người dùng.

## 3. Bộ trạng thái đề xuất

Năm trạng thái trọng tâm không đủ để mô tả mọi giai đoạn thực tế. Có thể bổ sung một số trạng thái nhằm tránh hiểu nhầm khi request chưa được phép chạy hoặc đang hủy.

| Trạng thái request | Ý nghĩa chính xác | Người dùng nên thấy |
|---|---|---|
| `RECEIVED` | API đã ghi nhận yêu cầu ban đầu, chưa hoàn tất đánh giá | “Đã nhận yêu cầu” |
| `VALIDATING` | Đang kiểm tra schema, quyền, policy, catalog, quota | “Đang kiểm tra điều kiện” |
| **`PENDING_APPROVAL`** | Hợp lệ để xin phê duyệt, chưa đủ điều kiện phát hành job cấp phát | “Đang chờ phê duyệt” kèm lý do và hạn |
| `QUEUED` | Đã đủ quyền/duyệt, job được ghi nhận để xử lý | “Đang chờ hệ thống thực hiện” |
| **`RUNNING`** | Worker đã nhận công việc và đang xử lý các bước | “Đang thực hiện” và bước hiện tại |
| **`SUCCEEDED`** | Toàn bộ postconditions bắt buộc được kiểm chứng | “Hoàn tất” và liên kết tài nguyên |
| **`FAILED`** | Không thể hoàn tất yêu cầu sau chính sách retry/phục hồi | “Thất bại” kèm lỗi và trạng thái cleanup |
| `CANCEL_REQUESTED` | Hệ thống đã nhận yêu cầu hủy, chưa xác nhận dừng | “Đã yêu cầu hủy” |
| `CANCELLING` | Worker đang dừng các bước có thể dừng và xử lý tác động dở dang | “Đang hủy và dọn dẹp” |
| **`CANCELLED`** | Quá trình hủy đã đạt tiêu chí kết thúc được công bố | “Đã hủy” và tác động còn lại nếu có |
| `REJECTED` | Không đạt quyền/chính sách hoặc người duyệt từ chối | “Không được chấp thuận” kèm lý do |
| `EXPIRED` | Hết hạn chờ duyệt hoặc yêu cầu không còn hiệu lực | “Đã hết hạn” |

Các sản phẩm có thể dùng tên khác như `AWAITING_APPROVAL`, `IN_PROGRESS` hay `COMPLETED`. Quan trọng hơn tên gọi là **định nghĩa, điều kiện vào/ra, chuyển trạng thái hợp lệ và hệ quả của mỗi trạng thái**.

### 3.1. Phân nhóm trạng thái

- **Trung gian:** `RECEIVED`, `VALIDATING`, `PENDING_APPROVAL`, `QUEUED`, `RUNNING`, `CANCEL_REQUESTED` và `CANCELLING`.
- **Kết thúc (terminal):** `SUCCEEDED`, `FAILED`, `CANCELLED`, `REJECTED` và `EXPIRED` theo hợp đồng ví dụ này.

Một yêu cầu ở trạng thái kết thúc **không tự quay lại `RUNNING`** vì một callback đến muộn hay queue phát lại message. Muốn khởi chạy tiếp có thể dùng **attempt/recovery workflow** được kiểm soát, hoặc tạo yêu cầu mới gắn với yêu cầu cũ. Nếu sản phẩm cho phép `FAILED → RETRYING` trong cùng request, phải định nghĩa lại ngữ nghĩa terminal, phiên bản attempt và cách thống kê để không gây nhầm lẫn.

## 4. Sơ đồ máy trạng thái chuẩn

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Sai quyền / hard guardrail
    VALIDATING --> PENDING_APPROVAL: Cần người duyệt
    VALIDATING --> QUEUED: Được phép tự động

    PENDING_APPROVAL --> QUEUED: Được duyệt + đánh giá lại đạt
    PENDING_APPROVAL --> REJECTED: Duyệt từ chối
    PENDING_APPROVAL --> EXPIRED: Quá hạn
    PENDING_APPROVAL --> CANCELLED: Hủy trước thực thi

    QUEUED --> RUNNING: Worker claim job
    QUEUED --> CANCELLED: Hủy trước khi bắt đầu

    RUNNING --> SUCCEEDED: Postconditions đạt
    RUNNING --> FAILED: Hết khả năng retry / phục hồi
    RUNNING --> CANCEL_REQUESTED: Người có quyền yêu cầu hủy
    CANCEL_REQUESTED --> CANCELLING: Worker xác nhận tiến trình hủy
    CANCEL_REQUESTED --> SUCCEEDED: Hoàn tất trước khi có thể dừng
    CANCELLING --> CANCELLED: Đạt tiêu chí hủy / cleanup
    CANCELLING --> FAILED: Không thể hoàn tất cleanup theo chính sách

    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
~~~

Đường từ `CANCEL_REQUESTED` đến `SUCCEEDED` là **trường hợp chạy đua**: tài nguyên đã hoàn tất và postconditions được xác minh trước khi việc hủy có hiệu lực. Không được trả `CANCELLED` chỉ vì người dùng bấm nút hủy.

Sơ đồ này mô tả một workflow tương đối đơn giản. Khi có approval nhiều cấp, job con song song hoặc bước bù trừ dài, có thể bổ sung **substate** và **step status**, nhưng vẫn giữ tập trạng thái request dễ hiểu cho người dùng.

### 4.1. Bảng chuyển trạng thái

| Từ trạng thái | Sự kiện | Điều kiện bảo vệ (guard) | Sang trạng thái |
|---|---|---|---|
| `RECEIVED` | `StartValidation` | Request đã được lưu bền vững | `VALIDATING` |
| `VALIDATING` | `AdmissionDenied` | Lý do xác định, không được cấp phát | `REJECTED` |
| `VALIDATING` | `ApprovalRequired` | Đủ điều kiện xin duyệt, chưa tạo executable job | `PENDING_APPROVAL` |
| `VALIDATING` | `AdmissionAllowed` | IAM, policy, quota/điều kiện đạt | `QUEUED` |
| `PENDING_APPROVAL` | `ApprovalGranted` | Đúng approver, approval còn hạn, request không đổi, recheck đạt | `QUEUED` |
| `PENDING_APPROVAL` | `ApprovalDenied` | Người có quyền từ chối | `REJECTED` |
| `PENDING_APPROVAL` | `ApprovalTimeout` | Hạn thực sự đã hết và chưa có quyết định hợp lệ | `EXPIRED` |
| `PENDING_APPROVAL` | `CancelAccepted` | Người gọi có quyền hủy | `CANCELLED` |
| `QUEUED` | `JobClaimed` | Worker hợp lệ sở hữu lease/claim | `RUNNING` |
| `QUEUED` | `CancelAccepted` | Chưa có worker bắt đầu gây tác động | `CANCELLED` |
| `RUNNING` | `PostconditionsVerified` | Đầy đủ bằng chứng kiểm chứng | `SUCCEEDED` |
| `RUNNING` | `RetriesExhausted` | Không thể hoàn thành, ghi trạng thái tác động dở dang | `FAILED` |
| `RUNNING` | `CancelRequested` | Yêu cầu hủy được ủy quyền | `CANCEL_REQUESTED` |
| `CANCEL_REQUESTED` | `CancellationStarted` | Worker nhận tín hiệu dừng | `CANCELLING` |
| `CANCEL_REQUESTED` | `AlreadyCompleted` | Kết quả hoàn tất thắng trong thứ tự ghi nhất quán | `SUCCEEDED` |
| `CANCELLING` | `CleanupVerified` | Đã đạt tiêu chí hủy, biết rõ tác động còn lại | `CANCELLED` |
| `CANCELLING` | `CleanupFailed` | Không thể dọn dẹp theo giới hạn đã công bố | `FAILED` với `cleanupStatus` cụ thể |

Guard là điều kiện **phải được server kiểm tra khi thực hiện chuyển trạng thái**, không chỉ là thông điệp hiển thị. Ví dụ, callback `ApprovalGranted` không được đưa request sang `QUEUED` nếu quyền người gửi đã bị thu hồi trong thời gian chờ.

## 5. Chi tiết trạng thái chờ phê duyệt

### 5.1. Khi nào vào `PENDING_APPROVAL`?

Yêu cầu đã qua các điều kiện tối thiểu: danh tính, schema, quyền cơ bản và hard guardrail. Chính sách cho phép **xem xét phê duyệt** nhưng cần thẩm quyền bổ sung cho cấu hình cụ thể.

Ví dụ, cấp PostgreSQL `small` trong `dev` có thể đi thẳng `QUEUED`; cấp `medium` trong `staging` vượt ngưỡng ngân sách tự động có thể vào `PENDING_APPROVAL`. Yêu cầu tạo DB public khi chính sách cấm phải vào `REJECTED`, không được biến thành “chờ ai đó duyệt để vượt cấm”.

Một request chờ duyệt nên chứa:

| Trường | Ví dụ | Công dụng |
|---|---|---|
| `requestId` và `actionId` | `req_5005`, `database.postgresql.provision` | Xác định yêu cầu |
| `requestDigest` | Hash nội dung chuẩn hóa | Phê duyệt đúng cấu hình đã xem |
| `policyVersion` | `policy-2026-12` | Tái dựng lý do yêu cầu duyệt |
| `approvalReasonCodes` | `STAGING_COST_THRESHOLD` | Giải thích vì sao chờ |
| `requiredApproverRoles` | `service-budget-owner` | Định tuyến đúng người |
| `approvalDeadline` | Dấu thời gian ISO 8601 có múi giờ | Xử lý hạn |
| `approvalStatus` | `PENDING`, `APPROVED`, `DENIED`, `EXPIRED` | Theo dõi quyết định độc lập |
| `requestedBy` và `serviceId` | Danh tính từ IdP/catalog | Audit và phân quyền |

Không cho người gửi tự cung cấp `approved=true` trong API để bỏ qua trạng thái chờ. Người duyệt phải được xác thực và có quyền với **loại rủi ro** đang xin xét duyệt: ngân sách, truy cập dữ liệu, thay đổi production hoặc ngoại lệ vận hành.

### 5.2. Duyệt có điều kiện và hạn hiệu lực

Một approval hợp lệ cần gắn với request cụ thể và có thể có **nhiều chữ ký/phê duyệt**. Định nghĩa rõ yêu cầu một trong số approver hay tất cả vai trò khác nhau cùng duyệt. Với thay đổi nhạy cảm có thể cấm **self-approval**.

Trước khi chuyển `PENDING_APPROVAL → QUEUED`, hệ thống nên:

1. Kiểm tra request còn `PENDING_APPROVAL`, chưa bị hủy hoặc hết hạn.
2. Xác thực approver và quyền duyệt, kiểm tra tách nhiệm vụ.
3. Kiểm tra approval khớp request ID/digest, action, target và thời hạn.
4. Kiểm tra lại quyền người yêu cầu, policy hiện hành, quota và các tiền điều kiện quan trọng.
5. Lưu quyết định duyệt, chuyển trạng thái và phát event tiếp tục một cách nhất quán.

Nếu chính sách thay đổi khi đang chờ, có thể yêu cầu **duyệt lại**. Nếu nguồn IAM/policy tạm thời lỗi, nên giữ trạng thái chưa được chạy và báo một trạng thái phụ như `approvalBlockedReason=POLICY_UNAVAILABLE` thay vì tự cho phép thực thi.

### 5.3. Từ chối, hết hạn và hủy khi chờ

- **Từ chối:** `REJECTED` cùng lý do có thể công bố; không tạo job.
- **Hết hạn:** `EXPIRED` sau deadline; callback duyệt đến muộn không thể tự tái kích hoạt.
- **Người dùng hủy:** `CANCELLED` khi chưa có tác động hạ tầng. Có thể hủy tác vụ thông báo/approval riêng mà không phải chạy cleanup cấp phát.

Một yêu cầu chờ duyệt quá hạn không nên tự chuyển thành được phép chạy. Nếu người dùng vẫn cần tài nguyên, họ có thể gửi request mới hoặc dùng luồng gia hạn/duyệt lại đã được thiết kế.

## 6. Chi tiết `QUEUED` và `RUNNING`

`QUEUED` nghĩa là quyết định admission cho phép thực thi và hệ thống đã ghi bền vững yêu cầu/job hoặc ý định phát hành job. Nó **không khẳng định worker đã bắt đầu**. Có thể giữ thêm `queuedAt`, queue position (nếu có thể tính tin cậy) và lý do chờ như hạn mức worker.

`RUNNING` bắt đầu khi worker **claim** job một cách hợp lệ. Worker thực hiện các bước theo template:

~~~text
1. Xác nhận admission, quyền/guardrail động cần kiểm tra lại
2. Giữ chỗ quota và tên tài nguyên nếu chưa giữ trong admission
3. Gọi cloud API tạo database
4. Chờ trạng thái database thực tế READY
5. Áp dụng network policy, IAM và backup chuẩn
6. Đăng ký resource vào service catalog
7. Kiểm chứng postconditions và hoàn tất request
~~~

Một job có thể đang `RUNNING` nhưng bước hiện tại ở `WAITING_PROVIDER` hoặc `RETRYING_STEP`. Các trạng thái này nên là **chi tiết của step/attempt**, tránh làm nổ số lượng trạng thái request hiển thị công khai.

| Thông tin tiến độ | Ví dụ | Lợi ích |
|---|---|---|
| `currentStep` | `configure-network` | Người dùng biết đang làm gì |
| `attempt` | `2` | Vận hành biết đang retry |
| `startedAt`, `updatedAt` | Dấu thời gian UTC | Tính thời gian xử lý |
| `nextRetryAt` | Chỉ có khi lỗi tạm thời | Giải thích vì sao đang đợi |
| `providerResourceRef` | ID hoặc tham chiếu có quyền xem | Đối soát tài nguyên |
| `correlationId` | `trace_1035` | Gắn log/trace với request |

**Không tự chuyển `RUNNING → FAILED` chỉ vì HTTP call đầu tiên bị timeout.** API bên ngoài có thể đã tạo tài nguyên nhưng mất phản hồi. Worker cần retry an toàn bằng định danh ổn định, kiểm tra provider, và chỉ đưa request vào trạng thái thất bại sau khi đã xác định tình trạng theo chính sách.

## 7. Thành công phải gắn với điều kiện sau thực thi

`SUCCEEDED` là một **cam kết có thể kiểm chứng**, không đơn thuần là “script exit code = 0”.

Với hành động cấp PostgreSQL, một tập postconditions có thể gồm:

1. Database được tạo đúng tenant, môi trường, gói cấu hình và đã sẵn sàng.
2. Quy tắc network, quyền truy cập, secret management và backup được áp dụng.
3. Resource được gắn `serviceId`, owner, nhãn quản trị, quota/cost allocation.
4. Có bản ghi tương ứng trong **service catalog** và đường dẫn để người dùng xem tài nguyên.
5. Tham chiếu kết nối/secret được tạo đúng phân quyền, không lộ mật khẩu trong response hoặc log.
6. Mọi bước bắt buộc có bằng chứng xác minh, và request có kết quả liên hệ được tới job.

Ví dụ, cloud trả “created” nhưng database chưa sẵn sàng thì request vẫn `RUNNING`. Nếu database đã sẵn sàng nhưng bước đăng ký catalog bắt buộc thất bại, chưa được báo `SUCCEEDED`; cần retry/đối soát và xác định liệu cuối cùng chuyển `FAILED` hay xử lý bù trừ theo hợp đồng.

### 7.1. Ví dụ kết quả thành công

~~~json
{
  "requestId": "req_5005",
  "status": "SUCCEEDED",
  "isTerminal": true,
  "result": {
    "resourceId": "pg_billing_report_dev",
    "catalogUrl": "/catalog/resources/pg_billing_report_dev",
    "environment": "dev",
    "connectionRef": "catalog://resources/pg_billing_report_dev",
    "credentialRef": "secret://billing-api/dev/report-db"
  },
  "finishedAt": "2026-12-01T09:10:00Z"
}
~~~

Đây là payload minh họa. `credentialRef` là **tham chiếu** tới hệ thống secret, không phải giá trị mật khẩu; việc mở kết nối còn phụ thuộc quyền hiện hành của người dùng.

## 8. Thất bại: nêu rõ lỗi, khả năng khôi phục và tác động còn lại

`FAILED` cần trả lời “điều gì không hoàn tất” và “có gì đã tồn tại”. Hai dạng thất bại khác nhau:

- **Không cấp được tài nguyên:** bước cloud create thất bại chắc chắn; có thể chưa có thay đổi nào.
- **Cấp phát một phần:** database đã tạo nhưng cấu hình mạng, backup hoặc catalog thất bại. Khi đó có tài nguyên thật, chi phí hoặc dữ liệu cần xử lý.

Vì vậy, `FAILED` không có nghĩa “đã hoàn tác toàn bộ”. Trạng thái cleanup cần được biểu diễn riêng.

| Trường lỗi | Vai trò |
|---|---|
| `error.code` | Mã ổn định, ví dụ `CATALOG_REGISTRATION_FAILED` |
| `error.message` | Thông báo an toàn, có thể hành động |
| `error.step` | Bước gây lỗi, ví dụ `register-catalog` |
| `error.retryable` | Cho biết có thể retry theo cơ chế được hỗ trợ hay không |
| `error.correlationId` | Mã để hỗ trợ điều tra |
| `cleanupStatus` | `NOT_REQUIRED`, `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, `FAILED` |
| `affectedResources` | Tham chiếu tài nguyên còn tồn tại với quyền phù hợp |
| `resolution` | Thử lại bước, tiếp tục đối soát, liên hệ vận hành |

Ví dụ:

~~~json
{
  "requestId": "req_5006",
  "status": "FAILED",
  "isTerminal": true,
  "failedStep": "register-catalog",
  "error": {
    "code": "CATALOG_REGISTRATION_FAILED",
    "message": "Chưa thể đăng ký tài nguyên vào catalog.",
    "retryable": false,
    "correlationId": "corr_5006"
  },
  "cleanupStatus": "PENDING",
  "affectedResources": [
    {"resourceRef": "cloud://postgres/pg-billing-5006"}
  ],
  "nextAction": "Theo dõi xử lý dọn dẹp hoặc liên hệ đội nền tảng."
}
~~~

`retryable=false` trong ví dụ nói rằng **người dùng không được tự retry hành động tạo mới qua endpoint hiện tại**; đội vận hành vẫn có thể phục hồi bằng một recovery workflow riêng. Nếu cleanup chưa hoàn tất, yêu cầu dù `FAILED` vẫn phải có theo dõi hậu xử lý riêng để tránh tài nguyên mồ côi.

### 8.1. Retry khi nào?

- **Lỗi tạm thời:** timeout, provider trả 429/503, kết nối tới catalog gián đoạn. Có thể retry theo backoff, jitter và giới hạn lần thử.
- **Lỗi không thể tự khắc phục:** thiếu quyền, policy thay đổi, input không hợp lệ, cấu hình bị cấm. Không retry vô hạn.
- **Lỗi chưa rõ tác động:** cloud có thể đã cấp tài nguyên nhưng response thất lạc. Phải đối soát bằng ID/token ổn định trước khi gọi create lại.

Trong cùng job, các attempt có thể được lưu riêng; request vẫn `RUNNING` khi đang thử lại một bước theo hạn mức. Chỉ chuyển `FAILED` sau khi chiến lược phục hồi đã cạn hoặc không còn an toàn. Nếu sản phẩm cho phép người dùng khởi động lại một yêu cầu `FAILED`, cần có lệnh khôi phục rõ ràng, phân quyền và kiểm tra idempotency; **không tự biến lần POST lặp lại thành job mới**.

## 9. Bị hủy: hủy yêu cầu khác với xóa tài nguyên

**Hủy** là thao tác có điều kiện, không phải phép xóa tức thì.

| Thời điểm bấm hủy | Xử lý khuyến nghị | Kết quả có thể |
|---|---|---|
| `PENDING_APPROVAL` | Đóng vòng duyệt, vô hiệu callback còn chờ | `CANCELLED` |
| `QUEUED`, worker chưa claim | Đánh dấu/thu hồi quyền claim, giải phóng reservation phù hợp | `CANCELLED` |
| `RUNNING`, trước bước gây tác động | Yêu cầu dừng ở checkpoint an toàn | `CANCEL_REQUESTED → CANCELLING → CANCELLED` |
| `RUNNING`, đã tạo một phần tài nguyên | Dừng bước kế tiếp và chạy bù trừ nếu an toàn | `CANCELLING` rồi `CANCELLED` hoặc `FAILED` |
| `RUNNING`, tác vụ không hỗ trợ ngắt | Giữ `CANCEL_REQUESTED`, xác nhận kết quả thực tế | Có thể `SUCCEEDED` nếu hoàn tất trước hủy |
| `SUCCEEDED` | Không hủy một yêu cầu đã hoàn tất bằng cách đổi lịch sử | Trả xung đột; dùng action “Xóa/thu hồi tài nguyên” riêng |
| `FAILED` / `CANCELLED` | Không khởi chạy lại job từ callback hủy | Giữ trạng thái kết thúc, trả trạng thái hiện có |

### 9.1. Hai pha hủy

**Pha 1 — Tiếp nhận hủy:** người dùng có quyền gửi lệnh hủy; server lưu `CANCEL_REQUESTED` bằng một cập nhật có kiểm soát và thông báo cho worker. Response là “đã nhận yêu cầu hủy”, **không cam kết đã dừng**.

**Pha 2 — Xác minh dừng/bù trừ:** worker kiểm tra checkpoint, trạng thái provider và các tác động đã xảy ra; thu hồi những gì an toàn và được chính sách cho phép. Chỉ sau khi đạt tiêu chí hủy mới chuyển `CANCELLED`.

Một số tài nguyên chứa dữ liệu người dùng hoặc chia sẻ với hệ thống khác **không thể tự động xóa** khi hủy. Nếu policy yêu cầu giữ lại và xử lý thủ công, trạng thái cleanup và owner phải thể hiện điều đó; không khẳng định “đã dọn sạch” nếu chưa có bằng chứng.

### 9.2. Xử lý cuộc đua giữa hoàn tất và hủy

Giả sử worker vừa kiểm chứng `SUCCEEDED`, đúng lúc người dùng gửi `CancelRequest`. Nếu cả hai cùng ghi `status` mà không có điều kiện, kết quả phụ thuộc thứ tự mạng và có thể thành `CANCELLED` dù tài nguyên đang hoạt động.

Giải pháp là **chuyển trạng thái có điều kiện với version**:

- Nếu `RUNNING → SUCCEEDED` được commit trước, yêu cầu hủy sau đó phải nhận lỗi xung đột hoặc trạng thái đã hoàn tất.
- Nếu `RUNNING → CANCEL_REQUESTED` được commit trước, worker nhìn thấy tín hiệu hủy và thực hiện logic đã công bố; nếu công việc đã vượt điểm không thể hủy, trạng thái vẫn phải phản ánh kết quả thực tế thay vì tự ghi `CANCELLED`.
- Mỗi event/callback đến muộn chỉ được áp dụng nếu **trạng thái hiện tại cho phép chuyển trạng thái đó**.

## 10. Lưu và cập nhật trạng thái an toàn trong hệ thống phân tán

Một máy trạng thái bền vững nên được quản lý bởi **một thành phần sở hữu trạng thái** hoặc kho trạng thái có quy tắc cập nhật nguyên tử. Queue và worker gửi sự kiện/đề nghị thay đổi; chúng không tùy ý ghi đè `status`.

### 10.1. Dữ liệu tối thiểu

~~~yaml
# Ví dụ payload nội bộ, không phải schema một sản phẩm cụ thể.
request:
  id: req_5005
  actionId: database.postgresql.provision
  actionVersion: 1
  requestedBy: user-104
  serviceId: billing-api
  environment: dev
  status: RUNNING
  statusVersion: 7
  policyVersion: policy-2026-12
  requestDigest: sha256:example-only
  approval:
    required: false
    status: NOT_REQUIRED
  job:
    id: job_7005
    attempt: 2
    currentStep: configure-network
  cancellation:
    requested: false
  cleanup:
    status: NOT_REQUIRED
  timestamps:
    createdAt: "2026-12-01T09:00:00Z"
    startedAt: "2026-12-01T09:06:10Z"
    updatedAt: "2026-12-01T09:07:40Z"
~~~

Giữ `statusVersion` để hỗ trợ **optimistic concurrency control**. `requestDigest` ràng buộc yêu cầu và approval với nội dung đã chuẩn hóa. Job ID và tài nguyên provider ID cần ổn định qua retry; không tạo một request mới mỗi khi queue gửi lại event.

### 10.2. Chuyển trạng thái bằng điều kiện và phiên bản

Ví dụ SQL minh họa:

~~~sql
-- Worker cố chuyển RUNNING -> SUCCEEDED sau khi kiểm tra postconditions.
UPDATE self_service_requests
SET status = 'SUCCEEDED',
    status_version = status_version + 1,
    updated_at = NOW()
WHERE request_id = :request_id
  AND status = 'RUNNING'
  AND status_version = :expected_version;
~~~

Ứng dụng kiểm tra **số dòng được cập nhật**. Nếu bằng 0, có thể một yêu cầu hủy, lỗi hoặc tiến trình khác đã thay đổi trạng thái; worker phải nạp trạng thái mới và quyết định theo state machine. Không được ghi đè bằng một `UPDATE ... WHERE request_id = ...` không có điều kiện.

Một ví dụ nhận yêu cầu hủy:

~~~sql
UPDATE self_service_requests
SET status = 'CANCEL_REQUESTED',
    status_version = status_version + 1,
    updated_at = NOW()
WHERE request_id = :request_id
  AND status = 'RUNNING'
  AND status_version = :expected_version;
~~~

Đây chỉ là hai chuyển trạng thái; các trường hợp `PENDING_APPROVAL` và `QUEUED` có thể chuyển thẳng `CANCELLED` qua nhánh khác. Những đường ghi cần tuân cùng luật, lý do và quyền truy cập.

### 10.3. Ghi trạng thái và phát event

Nếu hệ thống lưu request ở database và gửi event sang broker:

1. Trong cùng transaction, ghi `request.status`, `statusVersion` và một bản ghi **transition/outbox event**.
2. Commit transaction, rồi outbox publisher đưa event ra broker.
3. Consumer sử dụng `eventId`/version để bỏ qua event trùng hoặc đến sai thứ tự.
4. Worker thực thi idempotent và dùng một nguồn trạng thái đáng tin trước bước có tác động.

Transactional outbox giảm khoảng trống giữa “đã cập nhật request” và “đã thông báo thay đổi”. Nó **không** tự đảm bảo exactly-once ở broker hoặc cloud API; consumer và các bước cấp phát vẫn cần cơ chế chống lặp riêng.

### 10.4. Lịch sử chuyển trạng thái

Cần lưu **ai, khi nào, từ đâu, vì sao**:

~~~json
{
  "eventId": "evt_9008",
  "requestId": "req_5005",
  "from": "PENDING_APPROVAL",
  "to": "QUEUED",
  "version": 4,
  "trigger": "APPROVAL_GRANTED",
  "actorType": "approval-service",
  "reasonCode": "BUDGET_APPROVED",
  "occurredAt": "2026-12-01T09:05:00Z",
  "correlationId": "corr_5005"
}
~~~

Có thể có lịch sử nhiều bản ghi và một snapshot trạng thái hiện tại. Log cần được bảo vệ khỏi sửa/xóa tùy tiện và **không chứa token, mật khẩu hoặc secret**.

## 11. Thiết kế self-service API cho trạng thái và hành động hủy

API nên cung cấp một URL truy vấn ổn định cho mỗi request, ví dụ:

~~~http
POST /v1/actions/database.postgresql.provision/requests
Authorization: Bearer <access-token>
Idempotency-Key: 9c5c3ef8-d469-49ca-b15e-a90e99c78736
Content-Type: application/json

{
  "serviceId": "billing-api",
  "environment": "staging",
  "resourceName": "billing-report-db",
  "plan": "medium"
}
~~~

Khi cần duyệt:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_5005
Content-Type: application/json

{
  "requestId": "req_5005",
  "status": "PENDING_APPROVAL",
  "statusUrl": "/v1/requests/req_5005",
  "approval": {
    "reasonCode": "STAGING_COST_THRESHOLD",
    "approverRole": "service-budget-owner",
    "deadline": "2026-12-02T09:00:00Z"
  }
}
~~~

Khi worker đang chạy, gọi `GET /v1/requests/req_5005`:

~~~json
{
  "requestId": "req_5005",
  "status": "RUNNING",
  "statusVersion": 7,
  "progress": {
    "currentStep": "configure-network",
    "completedSteps": 3,
    "totalSteps": 6,
    "attempt": 2
  },
  "startedAt": "2026-12-01T09:06:10Z",
  "updatedAt": "2026-12-01T09:07:40Z"
}
~~~

Nếu người dùng có quyền hủy:

~~~http
POST /v1/requests/req_5005/cancel
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "reason": "Không cần môi trường staging này nữa"
}
~~~

Phản hồi minh họa khi `RUNNING`:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "requestId": "req_5005",
  "status": "CANCEL_REQUESTED",
  "message": "Đã tiếp nhận yêu cầu hủy; công việc đang được kiểm tra để dừng an toàn."
}
~~~

Nếu request đã `SUCCEEDED` trước khi yêu cầu hủy được chấp nhận, API có thể trả `409 Conflict` và gợi ý hành động **“Thu hồi tài nguyên”** riêng. Nếu request đã `CANCEL_REQUESTED`, gửi lại lệnh hủy có thể trả cùng trạng thái, tránh tạo thêm tiến trình hủy.

### 11.1. Những trường cần hiển thị theo trạng thái

| Trạng thái | Dữ liệu quan trọng trên portal và CLI |
|---|---|
| `PENDING_APPROVAL` | Lý do, vai trò approver, hạn, tiến độ các bước duyệt, quyền hủy |
| `QUEUED` | Mã request/job, thời điểm vào hàng đợi, liên kết trạng thái |
| `RUNNING` | Bước hiện tại, thời điểm bắt đầu, số lần retry, khả năng hủy |
| `SUCCEEDED` | Tài nguyên được tạo, owner, catalog URL, hướng dẫn sử dụng |
| `FAILED` | Mã lỗi, bước lỗi, có thể thử lại không, trạng thái cleanup, mã hỗ trợ |
| `CANCEL_REQUESTED` / `CANCELLING` | Đã nhận lệnh hủy, tiến độ dừng/dọn dẹp, tác động có thể còn |
| `CANCELLED` | Đã dừng theo tiêu chí công bố, cleanup và tài nguyên còn lại nếu có |

Portal có thể dùng polling với backoff hoặc server-sent events/webhook có xác thực để nhận thay đổi. Client phải chịu được event trùng hoặc đến không đúng thứ tự bằng `statusVersion` hay timestamp/sequence đáng tin. Tránh “lùi” giao diện từ `SUCCEEDED` về `RUNNING` khi một event cũ đến muộn.

## 12. Timeout, retry và yêu cầu bị kẹt

Máy trạng thái sẽ có giá trị hạn chế nếu các trạng thái trung gian có thể tồn tại mãi không có người chịu trách nhiệm. Cần phân biệt những loại timeout:

| Loại | Bắt đầu từ khi nào? | Khi hết hạn nên làm gì? |
|---|---|---|
| **Approval timeout** | Request vào `PENDING_APPROVAL` | `EXPIRED` hoặc chính sách leo thang đã công bố |
| **Queue timeout** | Request được đưa vào `QUEUED` | Cảnh báo, điều tra worker/capacity; không tự coi job đã fail nếu có thể đang chạy |
| **Step timeout** | Một bước trong `RUNNING` bắt đầu | Kiểm tra tác động thật, retry có kiểm soát hoặc phục hồi |
| **Workflow deadline** | Job bắt đầu hoặc request được tiếp nhận theo hợp đồng | Đánh dấu quá hạn, đi theo retry/cleanup/failed sau khi xác định trạng thái |
| **Cancellation timeout** | Yêu cầu hủy được tiếp nhận | Cảnh báo, escalated cleanup và diễn giải tài nguyên còn tồn tại |

Cần có **reconciler/watchdog** tìm request quá lâu không cập nhật, worker mất heartbeat, approval hết hạn và cleanup bị kẹt. Watchdog không nên tùy ý chuyển `RUNNING → FAILED` chỉ từ việc thiếu heartbeat nếu thao tác provider có thể vẫn diễn ra. Trước hết phải truy vấn workflow/provider hoặc đưa vào trạng thái kiểm tra cần phục hồi.

### 12.1. Retry và attempt không nên làm hỏng trạng thái request

Ví dụ worker thử bước `configure-network` lần 1 thất bại tạm thời, còn 2 lần retry. Request vẫn `RUNNING`; chi tiết bước thể hiện `RETRYING` và `attempt=2`. Nếu lần tiếp theo thành công, request vẫn có thể `SUCCEEDED`. Chỉ `FAILED` khi quá giới hạn hoặc không an toàn để tiếp tục.

Nếu một lần gửi lại HTTP với cùng `Idempotency-Key`, API phải trả lại **cùng request ID**; không tạo request và job mới. Tương tự, khi queue phát lại event, worker phải kiểm tra trạng thái/job ID hiện tại và **không kéo request terminal quay lại trạng thái đang chạy**.

## 13. Hợp đồng state machine dưới dạng cấu hình minh họa

~~~yaml
# Pseudoconfiguration để trao đổi thiết kế, không phải schema chạy trực tiếp.
workflow:
  actionId: database.postgresql.provision
  version: 1
  initialState: RECEIVED
  terminalStates:
    - SUCCEEDED
    - FAILED
    - CANCELLED
    - REJECTED
    - EXPIRED

  transitions:
    - from: VALIDATING
      event: AdmissionAllowed
      to: QUEUED
      guard: "authorized && policyAllow && quotaReserved"
    - from: VALIDATING
      event: ApprovalRequired
      to: PENDING_APPROVAL
      guard: "hardGuardrailsPass && approvalRuleMatched"
    - from: PENDING_APPROVAL
      event: ApprovalGranted
      to: QUEUED
      guard: "approvalValid && authorizationRechecked && policyRechecked"
    - from: QUEUED
      event: JobClaimed
      to: RUNNING
      guard: "trustedWorker && validLease"
    - from: RUNNING
      event: PostconditionsVerified
      to: SUCCEEDED
      guard: "allRequiredPostconditionsPass"
    - from: RUNNING
      event: RetriesExhausted
      to: FAILED
      guard: "failureCaptured && sideEffectsTracked"
    - from: RUNNING
      event: CancelRequested
      to: CANCEL_REQUESTED
      guard: "callerCanCancel"
    - from: CANCELLING
      event: CleanupVerified
      to: CANCELLED
      guard: "cancellationCriteriaMet"

  concurrency:
    statusVersionRequired: true
    outbox: true
    deduplicateEventId: true
  execution:
    idempotency: "requestId + stepId"
    cleanupTracking: required
    postconditionVerification: required
~~~

Đặc tả này chưa liệt kê mọi đường chuyển trong sơ đồ; khi triển khai, đội nền tảng cần có **bảng đầy đủ và kiểm thử tự động cho từng chuyển trạng thái**, đặc biệt là các trường hợp cạnh tranh.

## 14. Tiêu chí chấp nhận và bộ kiểm thử

| Tình huống | Kết quả mong đợi | Kiểm tra bổ sung |
|---|---|---|
| Tạo DB dev chuẩn, đủ quyền và quota | `VALIDATING → QUEUED → RUNNING → SUCCEEDED` | Postconditions và catalog đạt |
| Tạo DB staging cần ngân sách duyệt | `PENDING_APPROVAL` | Chưa có executable job |
| Duyệt hợp lệ, request còn hiệu lực | `PENDING_APPROVAL → QUEUED` | Recheck quyền/policy/quota đạt |
| Người duyệt từ chối | `REJECTED` | Không tạo tài nguyên |
| Approval hết hạn, callback đến sau | Giữ `EXPIRED` | Không khởi chạy do event muộn |
| Client gửi lại cùng Idempotency-Key | Trả cùng request | Không tạo job thứ hai |
| Worker nhận event `JobClaimed` trùng | Chỉ một claim hiệu lực | Version/lease không trùng lặp tác động |
| Provider chưa sẵn sàng nhưng create trả 200 | Vẫn `RUNNING` | Không công bố `SUCCEEDED` sớm |
| DB có nhưng catalog đăng ký thất bại | Retry/đối soát; có thể `FAILED` | Ghi affected resource và cleanup |
| Lỗi tạm thời rồi retry thành công | Cuối cùng `SUCCEEDED` | Request ID không đổi |
| Hủy request còn chờ duyệt | `CANCELLED` | Không tạo job cấp phát |
| Hủy request đã queue nhưng worker chưa nhận | `CANCELLED` nếu guard đạt | Không worker nào còn được claim |
| Hủy khi worker đang tạo DB | `CANCEL_REQUESTED → CANCELLING` | Có kiểm chứng bước dừng và cleanup |
| Hủy và hoàn tất xảy ra đồng thời | Chỉ một kết quả theo CAS/version | Không ghi đè terminal state |
| Dọn dẹp thất bại sau hủy | `FAILED` hoặc trạng thái ngoại lệ đã công bố | `cleanupStatus=FAILED`, alert và owner |
| Worker mất heartbeat nhưng provider còn chạy | Không báo lỗi sai ngay | Reconcile trước khi quyết định |
| Event cũ đến sau `SUCCEEDED` | Giữ `SUCCEEDED` | Version và transition guard chặn |
| Người không có quyền gọi API hủy | Từ chối | Không đổi request |
| Policy/IAM service lỗi khi đánh giá lại | Không enqueue job | Lỗi/blocked reason minh bạch |

Cần kiểm tra ở **ba tầng**: unit test luật chuyển trạng thái, integration test database/outbox/worker với event trùng và cạnh tranh, và end-to-end test trên tài nguyên thử nghiệm để đối chiếu postconditions. Một kiểm thử chỉ nhìn HTTP status không chứng minh công việc không bị phát hành trùng.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Dùng một trạng thái `PENDING` cho chờ duyệt và chờ worker | Người dùng không biết mình cần làm gì | Tách `PENDING_APPROVAL` và `QUEUED` |
| Xem `202 Accepted` là thành công | Báo sai trước khi tài nguyên sẵn sàng | Chỉ `SUCCEEDED` sau postconditions |
| Cho worker ghi đè `status` tự do | Event muộn đưa request lùi trạng thái | Version, guard và một nguồn trạng thái tin cậy |
| Chuyển sang `RUNNING` ngay sau gửi form | Che giấu thời gian duyệt và chờ queue | Gắn trạng thái với mốc thực tế |
| `FAILED` không có mô tả tác động dở dang | Rò rỉ tài nguyên, khó hỗ trợ | Ghi affected resources và cleanup |
| Bấm hủy trả ngay `CANCELLED` dù worker còn chạy | Người dùng tưởng đã dừng an toàn | Hai pha `CANCEL_REQUESTED/CANCELLING` |
| Hủy job đã thành công bằng cách sửa lịch sử | Resource tồn tại nhưng request báo hủy | Dùng hành động thu hồi riêng |
| Retry tạo request hoặc resource mới | Trùng tài nguyên và chi phí | Idempotency ở API và worker |
| Hết heartbeat thì tự chuyển thất bại | Provider có thể vẫn đang cấp phát | Reconcile trạng thái ngoài trước |
| Không ghi lịch sử approval/status | Không thể kiểm toán quyết định | Transition log có actor, time và policy version |
| Chỉ có trạng thái kỹ thuật trong portal | Trải nghiệm khó hiểu | Hiển thị thông báo, hướng xử lý theo từng trạng thái |

## 16. Đo lường trải nghiệm và vận hành nền tảng

Một IDP vận hành như sản phẩm cần biết **thời gian thực sự rơi vào trạng thái nào**, thay vì chỉ đo tổng thời gian hoàn tất.

| Chỉ số | Mục đích |
|---|---|
| Thời gian ở `PENDING_APPROVAL` (p50/p95) | Đo thời gian chờ con người và điểm nghẽn phê duyệt |
| Thời gian ở `QUEUED` (p50/p95) | Đo năng lực worker và năng lực nền tảng |
| Thời gian ở `RUNNING` (p50/p95) | Đo hiệu quả template/provider và từng bước |
| Tỷ lệ `SUCCEEDED` theo action/template version | Đánh giá chất lượng golden path |
| Tỷ lệ `FAILED` theo error code/step | Xác định lỗi cần sửa ưu tiên |
| Tỷ lệ `CANCEL_REQUESTED` đến `CANCELLED` và thời gian hủy | Đánh giá khả năng dừng và dọn dẹp |
| Số request `EXPIRED`/`REJECTED` | Phát hiện chính sách khó hiểu hoặc quá nhiều yêu cầu duyệt |
| Request ở trạng thái trung gian quá ngưỡng | Phát hiện workflow kẹt |
| Số cleanup `PENDING/FAILED` | Theo dõi tài nguyên có thể bị bỏ sót |
| Số event chuyển trạng thái bị từ chối vì version/guard | Quan sát cạnh tranh và callback đến muộn |

Cần công bố định nghĩa mẫu số của tỷ lệ thành công (ví dụ có tính request bị từ chối policy hay không), phân biệt thời gian chờ duyệt với thời gian hệ thống chạy và theo dõi phân bố p95 thay vì chỉ trung bình. Kết hợp telemetry với phản hồi của lập trình viên để giảm thao tác thủ công và cải thiện thông báo lỗi.

### Bài tập áp dụng: thiết kế vòng đời preview environment

IDP có hành động **“Tạo preview environment cho pull request”**. Preview dùng template chuẩn, quota giới hạn và TTL 48 giờ; cấu hình vượt quota tự động phải được owner có thẩm quyền duyệt.

Hãy xác định trạng thái và guard cho các tình huống:

1. Người dùng tạo preview với quota chuẩn: vào `QUEUED`, sau đó `RUNNING` và chỉ `SUCCEEDED` khi URL preview hoạt động và resource đã được gắn catalog/TTL.
2. Preview vượt ngưỡng tự động: `PENDING_APPROVAL`; không chạy executable job trước khi duyệt và đánh giá lại.
3. Người dùng hủy khi worker vừa tạo namespace nhưng chưa mở endpoint: `CANCEL_REQUESTED`, sau đó `CANCELLING`; dừng các bước kế tiếp và đối soát namespace trước khi xác nhận `CANCELLED`.
4. Worker trả thành công đúng lúc lệnh hủy đến: dùng `statusVersion` để giải quyết cuộc đua, không ghi đè `SUCCEEDED`/`CANCELLED` tùy tiện.
5. Preview tạo xong nhưng bước gắn TTL lỗi: chưa được báo `SUCCEEDED` nếu TTL là postcondition bắt buộc; cần retry/cleanup rồi mới xác định trạng thái cuối.

Hãy bổ sung timeout cho `PENDING_APPROVAL`, `QUEUED` và `RUNNING`; mô tả trường hợp mỗi timeout chỉ tạo cảnh báo và trường hợp nào cho phép chuyển `FAILED` hoặc `EXPIRED`. Sau đó thiết kế API `GET /v1/requests/{requestId}` với trường đủ để người dùng biết mình cần làm gì tiếp.

**Máy trạng thái tốt thể hiện sự thật của yêu cầu tại từng thời điểm.** Nó cho người dùng biết khi nào cần duyệt, khi nào hệ thống đang chạy, khi nào tài nguyên đã sử dụng được, khi nào lỗi cần phục hồi và khi nào hủy thực sự hoàn tất. Khi ràng buộc chuyển trạng thái, idempotency, postconditions và lịch sử kiểm toán được thực thi nhất quán, IDP có thể mở rộng self-service mà vẫn kiểm soát được cả trải nghiệm phát triển lẫn vận hành hạ tầng.
