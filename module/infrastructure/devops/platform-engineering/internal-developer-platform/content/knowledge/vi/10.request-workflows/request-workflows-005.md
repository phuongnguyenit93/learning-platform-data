# Thiết kế trạng thái chờ duyệt, đang chạy, thành công, thất bại và bị hủy

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Những thao tác này thường gồm nhiều bước và có thể kéo dài từ vài giây đến nhiều phút. Người dùng cần biết yêu cầu đang chờ ai, hệ thống đang thực hiện bước nào, kết quả đã được xác nhận chưa và điều gì xảy ra khi có lỗi hoặc khi họ muốn hủy.

Một quy trình yêu cầu (request workflow) cần có mô hình trạng thái rõ ràng, được lưu bền vững và có quy tắc chuyển trạng thái nhất quán. Bài này tập trung vào năm trạng thái chính: **chờ duyệt** (`WAITING_APPROVAL`), **đang chạy** (`RUNNING`), **thành công** (`SUCCEEDED`), **thất bại** (`FAILED`) và **bị hủy** (`CANCELLED`). Trạng thái mô tả tiến trình của yêu cầu; nó cần được liên kết với từng lần thực thi, các bước workflow và trạng thái tài nguyên thực tế.

## 1. Vì sao workflow cần trạng thái tường minh?

Một yêu cầu tạo dịch vụ mới có thể phải kiểm tra quyền, render template, tạo repository, cấp namespace, cấu hình pipeline và đăng ký metadata vào service catalog. Nếu API giữ kết nối mở trong toàn bộ quá trình, client có thể timeout trong khi một số tài nguyên đã được tạo. Nếu chỉ trả về “đã nhận yêu cầu”, người dùng không biết khi nào cần phê duyệt, khi nào có thể sử dụng kết quả hoặc cần làm gì khi workflow gặp lỗi.

Mô hình trạng thái tường minh giúp:

- Hiển thị tiến độ và hành động tiếp theo cho người dùng.
- Tách bước tiếp nhận request khỏi quá trình thực thi dài.
- Kiểm soát điểm cần phê duyệt và lưu lại ai đã quyết định.
- Phân biệt lỗi tạm thời có thể retry với lỗi không thể tự phục hồi.
- Xử lý yêu cầu hủy mà không để lại tài nguyên ở trạng thái không rõ ràng.
- Khôi phục workflow sau khi worker hoặc hệ thống điều phối khởi động lại.
- Tạo audit trail để điều tra và đo chất lượng self-service.

Trạng thái không chỉ là nhãn hiển thị trong portal. Nó là một phần của hợp đồng giữa API, bộ điều phối, worker, provider và giao diện người dùng. Mọi thành phần cần hiểu cùng một ý nghĩa và không được tự ý chuyển trạng thái ngoài quy tắc đã định.

## 2. Năm trạng thái chính

| Trạng thái | Ý nghĩa | Điều người dùng cần biết |
|---|---|---|
| `WAITING_APPROVAL` | Yêu cầu hợp lệ về cấu trúc nhưng cần người có thẩm quyền phê duyệt trước khi thực thi hoặc tiếp tục | Ai cần duyệt, nội dung nào được duyệt và hạn chót |
| `RUNNING` | Workflow đã được phép chạy và đang thực hiện một hoặc nhiều bước | Đang ở bước nào, tiến độ, lần thử và có thể hủy hay không |
| `SUCCEEDED` | Các bước bắt buộc đã hoàn tất và kết quả đã được xác minh theo điều kiện thành công | Tài nguyên nào đã sẵn sàng và cách sử dụng |
| `FAILED` | Workflow không thể hoàn tất theo chính sách retry hoặc gặp lỗi không thể tự phục hồi | Bước lỗi, nguyên nhân, tác động một phần và cách khắc phục |
| `CANCELLED` | Yêu cầu đã được hủy và các hoạt động có thể tiếp tục đã dừng hoặc được xử lý theo quy tắc hủy | Ai hủy, lý do và tài nguyên nào đã được giữ lại hoặc thu hồi |

Trạng thái `WAITING_APPROVAL` thường xuất hiện trước khi cấp tài nguyên có rủi ro cao, chẳng hạn triển khai production, tạo tài nguyên vượt quota hoặc thay đổi cấu hình ảnh hưởng nhiều dịch vụ. `RUNNING` bắt đầu sau khi các điều kiện cần thiết đã được đáp ứng. Ba trạng thái còn lại thường là kết quả cuối của một lần thực thi.

Một hệ thống thực tế có thể bổ sung các trạng thái như `SUBMITTED`, `QUEUED`, `REJECTED`, `CANCELLING` hoặc `EXPIRED`. Nếu bổ sung, cần mô tả rõ quan hệ với năm trạng thái chính. Ví dụ, từ chối phê duyệt là quyết định không chấp thuận, không phải người yêu cầu chủ động hủy; có thể biểu diễn bằng `REJECTED` riêng hoặc một kết quả quyết định riêng thay vì gán nhầm cho `CANCELLED`.

## 3. Sơ đồ chuyển trạng thái

Sơ đồ dưới đây mô tả một luồng phổ biến. Request được tiếp nhận và kiểm tra trước khi vào `WAITING_APPROVAL` hoặc `RUNNING`. Sau khi phê duyệt, workflow bắt đầu chạy. Kết quả cuối là thành công, thất bại hoặc bị hủy.

```mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> WaitingApproval: cần phê duyệt
    Submitted --> Running: tự động được phép
    WaitingApproval --> Running: được phê duyệt
    WaitingApproval --> Cancelled: người yêu cầu hủy
    WaitingApproval --> Rejected: người duyệt từ chối
    Running --> Succeeded: xác minh hoàn tất
    Running --> Failed: lỗi không thể tiếp tục
    Running --> Cancelled: dừng và xử lý hủy hoàn tất
    Failed --> Running: retry / resume được cho phép
    Succeeded --> [*]
    Cancelled --> [*]
    Rejected --> [*]
```

`Submitted` và `Rejected` trong sơ đồ là trạng thái bổ sung để mô tả đầy đủ điểm vào và quyết định từ chối. Nếu hệ thống chỉ công bố năm trạng thái chính, có thể lưu trạng thái tiếp nhận trong metadata riêng và lưu kết quả từ chối trong trường decision. Dù chọn mô hình nào, ý nghĩa cần nhất quán trong API và tài liệu.

### Quy tắc chuyển trạng thái

| Trạng thái hiện tại | Sự kiện | Trạng thái tiếp theo | Điều kiện |
|---|---|---|---|
| Đã tiếp nhận | `approval_required` | `WAITING_APPROVAL` | Có policy yêu cầu duyệt và người duyệt hợp lệ |
| Đã tiếp nhận | `auto_approved` | `RUNNING` | Quyền và policy cho phép thực thi ngay |
| `WAITING_APPROVAL` | `approved` | `RUNNING` | Người duyệt có quyền; nội dung được duyệt còn hiệu lực |
| `WAITING_APPROVAL` | `rejected` | `REJECTED` hoặc decision bị từ chối | Lưu người duyệt, lý do và thời điểm |
| `WAITING_APPROVAL` | `cancel_requested` | `CANCELLED` | Chưa bắt đầu side effect hoặc đã xác nhận dừng an toàn |
| `RUNNING` | `step_completed` | `RUNNING` | Còn bước bắt buộc chưa hoàn tất |
| `RUNNING` | `all_postconditions_met` | `SUCCEEDED` | Tất cả điều kiện hoàn tất đã được xác minh |
| `RUNNING` | `non_recoverable_error` | `FAILED` | Không còn retry hoặc cần can thiệp của con người |
| `RUNNING` | `cancel_requested` | Đang xử lý hủy, sau đó `CANCELLED` | Worker đã nhận lệnh và thực hiện quy tắc dừng/bù trừ |
| `FAILED` | `retry_requested` | `RUNNING` | Chính sách cho phép retry và điều kiện đầu vào còn hợp lệ |

Không phải sự kiện nào cũng được phép ở mọi trạng thái. Ví dụ, một job đã `SUCCEEDED` không nên chuyển ngược về `RUNNING` chỉ vì client gửi lại lệnh tạo. Request trùng cần được xử lý bằng idempotency và trả lại kết quả hiện có.

## 4. Chờ duyệt (`WAITING_APPROVAL`)

`WAITING_APPROVAL` cho biết yêu cầu đang dừng tại một checkpoint cần quyết định của người hoặc hệ thống có thẩm quyền. Trạng thái này giúp tổ chức kiểm soát những hành động cần xem xét mà vẫn cho người yêu cầu theo dõi tiến độ.

### Khi nào cần phê duyệt?

Một số trường hợp thường cần approval:

- Triển khai hoặc thay đổi tài nguyên production.
- Cấp quyền truy cập rộng hoặc thay đổi network boundary.
- Tạo tài nguyên vượt quota hoặc có chi phí cao.
- Thay đổi database, retention hoặc cấu hình ảnh hưởng dữ liệu quan trọng.
- Thực hiện thao tác có phạm vi tác động lớn hoặc khó phục hồi.
- Áp dụng ngoại lệ khỏi golden path hoặc policy thông thường.

Không nên yêu cầu approval cho mọi thao tác. Phê duyệt quá nhiều làm tăng thời gian chờ và khiến người duyệt bỏ qua yêu cầu. Policy nên phân loại rủi ro, tự động cho phép các trường hợp phù hợp và chỉ yêu cầu con người quyết định ở những điểm thực sự cần thiết.

### Nội dung approval cần được ràng buộc

Người duyệt phải biết chính xác mình đang duyệt điều gì. Một approval record nên gắn với:

- Request ID và phiên bản nội dung yêu cầu.
- Người hoặc workload khởi tạo.
- Tài nguyên, môi trường và hành động dự kiến.
- Tham số hoặc execution plan đã được xem trước.
- Kết quả kiểm tra policy và quota liên quan.
- Người hoặc vai trò có quyền duyệt.
- Thời điểm gửi, hạn chót và trạng thái quyết định.
- Lý do phê duyệt hoặc từ chối.

Nếu người yêu cầu thay đổi tham số quan trọng sau khi được duyệt, approval cũ không nên tự động áp dụng cho nội dung mới. Hệ thống cần tạo revision mới và yêu cầu đánh giá lại. Điều này tránh tình trạng người duyệt xác nhận một cấu hình nhưng workflow lại chạy cấu hình khác.

### Xử lý hết hạn và từ chối

Approval cần có thời hạn hoặc quy tắc nhắc nhở. Khi hết hạn, workflow có thể chuyển sang `EXPIRED`, hoặc giữ `WAITING_APPROVAL` với condition `approval_expired` cho đến khi chính sách quyết định kết thúc. Không nên để yêu cầu chờ vô thời hạn mà không có owner và cơ chế escalation.

Từ chối cần được ghi riêng với hủy. Khi approver từ chối, request kết thúc theo quyết định governance; khi người yêu cầu hủy, họ chủ động rút yêu cầu. Hai sự kiện có actor và ý nghĩa khác nhau, nên audit record cần phân biệt rõ.

### Ví dụ approval record

```json
{
  "requestId": "req-8f31",
  "revision": 3,
  "status": "WAITING_APPROVAL",
  "requestedBy": "user-184",
  "approval": {
    "requiredRole": "production-approver",
    "assignedTo": "team-platform-ops",
    "submittedAt": "2026-12-01T09:00:00Z",
    "expiresAt": "2026-12-01T17:00:00Z",
    "decision": null
  }
}
```

Ví dụ chỉ minh họa cấu trúc. Thực tế có thể có nhiều approver, quy tắc quorum hoặc approval theo tuần tự. Nếu nhiều người cùng có quyền duyệt, hệ thống cần định nghĩa rõ “một người duyệt là đủ” hay “cần đủ các vai trò”.

## 5. Đang chạy (`RUNNING`)

`RUNNING` cho biết workflow đã vượt qua các checkpoint cần thiết và đang thực hiện. Đây là trạng thái có thể kéo dài và cần cập nhật tiến độ, heartbeat, bước hiện tại và thông tin retry.

### Theo dõi tiến độ theo bước

Một workflow tạo dịch vụ có thể gồm:

1. Render repository từ template.
2. Tạo repository và thiết lập quyền team.
3. Cấp namespace development.
4. Cấu hình pipeline và registry.
5. Kiểm tra health và readiness.
6. Đăng ký metadata vào service catalog.

Thay vì chỉ hiển thị “Đang chạy”, giao diện có thể cho biết bước hiện tại, những bước đã hoàn tất và bước tiếp theo. Nếu không thể tính phần trăm tiến độ đáng tin cậy, nên hiển thị danh sách bước và trạng thái thay vì một con số phần trăm gây hiểu nhầm.

### Heartbeat và phát hiện job bị treo

Worker nên cập nhật heartbeat hoặc `lastProgressAt` theo chu kỳ phù hợp. Bộ điều phối có thể phát hiện job không có tiến triển vượt ngưỡng và đánh dấu cần kiểm tra. Một heartbeat mới không nhất thiết chứng minh provider đang hoạt động; nó chỉ cho biết worker còn sống hoặc còn gửi tín hiệu. Vì vậy, cần kết hợp heartbeat với timeout của từng bước và quan sát trạng thái provider.

### Retry trong khi đang chạy

Lỗi tạm thời như timeout mạng hoặc rate limit có thể được retry. Lỗi cấu hình không hợp lệ, thiếu quyền hoặc policy deny thường không nên retry tự động vì nguyên nhân không tự biến mất.

Một chính sách retry nên xác định:

- Nhóm lỗi được phép retry.
- Số lần thử tối đa.
- Khoảng chờ tăng dần (exponential backoff) và jitter.
- Timeout cho từng bước và cho toàn workflow.
- Điều kiện dừng retry và cách báo lỗi cuối cùng.
- Cách bảo đảm thao tác lặp lại không tạo tài nguyên trùng.

Retry một bước không nhất thiết làm toàn bộ request quay lại từ đầu. Workflow có thể tiếp tục từ checkpoint gần nhất nếu trạng thái trước đó đã được lưu và các bước có tính idempotent. Nếu cần chạy lại một bước có side effect, worker phải kiểm tra kết quả lần trước trước khi gửi lệnh mới.

## 6. Thành công (`SUCCEEDED`)

`SUCCEEDED` chỉ nên được gán khi các điều kiện hoàn tất đã được xác minh. API của provider trả về `200 OK` hoặc chấp nhận lệnh tạo tài nguyên chưa đủ để kết luận workflow thành công nếu tài nguyên vẫn đang provisioning hoặc chưa đáp ứng readiness.

Điều kiện thành công phụ thuộc loại yêu cầu. Với workflow tạo dịch vụ, có thể cần:

- Repository tồn tại và quyền truy cập đúng team.
- Pipeline được tạo và kiểm tra cấu hình thành công.
- Namespace hoặc tài nguyên cần thiết đã tồn tại.
- Policy bắt buộc đã được áp dụng.
- Service metadata đã đăng ký trong catalog.
- Kết quả và liên kết cần thiết đã được lưu vào request.

Không phải workflow nào cũng cần mọi điều kiện trên. Mỗi loại request cần công bố postconditions riêng. Trạng thái `SUCCEEDED` nên có kết quả có thể sử dụng, ví dụ repository URL, resource reference, deployment URL hoặc liên kết tài liệu.

### Trạng thái cuối cần bất biến

Khi đã thành công, request nên giữ kết quả cuối để client gọi lại vẫn nhận được cùng request/job. Thay đổi tiếp theo của tài nguyên nên tạo request mới hoặc revision mới, không sửa lịch sử của request đã hoàn tất.

### Phân biệt thành công workflow với trạng thái vận hành lâu dài

Một request triển khai có thể `SUCCEEDED` vì deployment đã đạt readiness tại thời điểm xác minh. Sau đó service có thể gặp incident hoặc trở nên unhealthy. Điều đó không có nghĩa request triển khai trước đây phải đổi thành `FAILED`. Workflow state ghi nhận kết quả của thao tác; resource health và service SLO phản ánh tình trạng vận hành sau đó.

## 7. Thất bại (`FAILED`)

`FAILED` cho biết workflow không thể hoàn tất. Trạng thái này cần đi kèm lỗi có cấu trúc, bước xảy ra lỗi, mức độ tác động và cách khắc phục. Một thông báo chung như “Something went wrong” không đủ để người dùng hoặc nhóm vận hành hành động.

### Phân loại lỗi

| Nhóm lỗi | Ví dụ | Cách xử lý thường gặp |
|---|---|---|
| Validation | Tên resource sai định dạng hoặc thiếu tham số | Trả lỗi ngay, yêu cầu sửa đầu vào |
| Authorization | Người gọi không có quyền trên team hoặc môi trường | Dừng workflow và hướng dẫn yêu cầu quyền |
| Policy | Vượt quota hoặc vi phạm guardrail | Từ chối hoặc yêu cầu approval/exception |
| Transient provider error | Timeout, rate limit hoặc lỗi mạng tạm thời | Retry có giới hạn và backoff |
| Permanent provider error | Loại tài nguyên không được hỗ trợ hoặc region không khả dụng | Dừng và yêu cầu đổi cấu hình hoặc provider |
| Workflow/internal error | Worker crash, dữ liệu trạng thái lỗi hoặc adapter bug | Khôi phục từ checkpoint, retry có kiểm soát hoặc chuyển vận hành xử lý |
| Postcondition failure | Tài nguyên tạo xong nhưng chưa đạt readiness | Tiếp tục chờ/reconcile trong ngưỡng; sau đó báo lỗi rõ ràng |

Lỗi validation, authorization và policy thường nên được phát hiện trước khi bắt đầu side effect. Nếu phát hiện ở bước thực thi do dữ liệu thay đổi, workflow cần dừng an toàn và ghi lý do.

### Thất bại một phần và hành động bù trừ

Workflow nhiều bước có thể tạo một số tài nguyên trước khi thất bại. Ví dụ, repository và namespace đã tạo nhưng cấu hình pipeline lỗi. Hệ thống cần quyết định giữ tài nguyên để người dùng tiếp tục sửa hay thu hồi chúng để tránh chi phí và rủi ro.

Đây là quyết định theo loại tài nguyên và policy:

- Tài nguyên có giá trị hoặc chứa dữ liệu có thể được giữ lại, gắn nhãn trạng thái chưa hoàn tất và hướng dẫn tiếp tục.
- Tài nguyên tạm thời hoặc phát sinh chi phí có thể được thu hồi bằng hành động bù trừ.
- Nếu không thể thu hồi an toàn, tạo cảnh báo và giao owner xử lý thủ công.

Không nên giả định rollback luôn có thể hoàn tác mọi side effect. Một repository đã tạo, một email đã gửi hoặc một migration dữ liệu đã chạy có thể không thể đảo ngược hoàn toàn. Workflow cần ghi rõ hành động nào đã hoàn tất và hành động bù trừ nào đã thực hiện.

### Cấu trúc lỗi có thể hành động

```json
{
  "status": "FAILED",
  "error": {
    "code": "PIPELINE_CONFIGURATION_FAILED",
    "stepId": "configure-pipeline",
    "category": "PROVIDER_PERMANENT",
    "retryable": false,
    "message": "Runner profile không được hỗ trợ cho môi trường đã chọn.",
    "remediation": "Chọn runner profile có trong danh sách hỗ trợ.",
    "correlationId": "corr-2d90"
  },
  "partialResults": {
    "repositoryCreated": true,
    "namespaceCreated": true,
    "pipelineCreated": false
  }
}
```

Không đưa secret, token hoặc dữ liệu nhạy cảm vào thông báo lỗi. Thông tin chi tiết cho operator có thể nằm trong log bảo vệ, còn giao diện chỉ hiển thị nội dung phù hợp với quyền của người dùng.

## 8. Bị hủy (`CANCELLED`)

`CANCELLED` thể hiện yêu cầu đã được rút hoặc dừng theo quyền hợp lệ. Hủy một workflow đang chạy phức tạp hơn hủy một request đang chờ duyệt, vì một số bước có thể đã tạo side effect.

### Hủy trước khi chạy

Nếu request đang `WAITING_APPROVAL` và chưa thực hiện side effect, người yêu cầu hoặc vai trò có quyền có thể hủy. Hệ thống ghi actor, thời điểm và lý do, giải phóng reservation nếu có và chuyển sang `CANCELLED`.

### Hủy trong khi chạy

Khi request đang `RUNNING`, thao tác hủy nên được xem là một yêu cầu điều khiển gửi tới workflow. Worker cần:

1. Nhận cancellation signal và ngừng khởi tạo bước mới.
2. Kiểm tra bước hiện tại có thể dừng an toàn hay phải đợi thao tác provider hoàn tất.
3. Thực hiện hành động bù trừ theo policy nếu cần.
4. Xác nhận tài nguyên nào đã được tạo, giữ lại hoặc thu hồi.
5. Ghi kết quả hủy và audit record.
6. Chỉ chuyển sang `CANCELLED` khi workflow đã dừng theo điều kiện đã định nghĩa.

Trong thời gian xử lý, hệ thống có thể dùng cờ `cancelRequested` hoặc trạng thái trung gian `CANCELLING`. Không nên đánh dấu `CANCELLED` ngay khi người dùng bấm nút nếu worker vẫn đang tạo tài nguyên hoặc chưa xác định được kết quả lệnh provider.

### Hủy không phải lúc nào cũng đồng nghĩa với rollback

Một số thao tác không thể hủy sau khi provider đã chấp nhận hoặc side effect đã xảy ra. Ví dụ, một thao tác publish artifact có thể đã hoàn tất; một lần gửi thông báo không thể thu hồi. Giao diện cần nêu rõ giới hạn hủy và kết quả còn lại. Nếu không thể dừng hoặc bù trừ an toàn, hệ thống cần thông báo và có thể yêu cầu operator can thiệp thay vì báo hủy thành công sai thực tế.

### Tránh race condition giữa hủy và hoàn tất

Có thể xảy ra trường hợp người dùng gửi lệnh hủy cùng lúc worker hoàn tất bước cuối. Bộ điều phối cần dùng version/state transition có kiểm soát để chỉ một kết quả cuối được ghi nhận. Nếu điều kiện thành công đã được xác nhận trước khi cancellation có hiệu lực, request có thể là `SUCCEEDED`; nếu cancellation thắng và workflow đã dừng an toàn, request là `CANCELLED`. Cần ghi lại thứ tự sự kiện để giải thích kết quả.

## 9. Lưu trạng thái bền vững và bảo vệ chuyển tiếp

Workflow có thể bị gián đoạn do worker restart, mất mạng hoặc lỗi hệ thống điều phối. Trạng thái không nên chỉ nằm trong bộ nhớ tiến trình. Cần lưu request, trạng thái hiện tại, lịch sử sự kiện và kết quả từng bước vào kho bền vững.

Một record request/job có thể gồm:

```json
{
  "requestId": "req-8f31",
  "jobId": "job-51ac",
  "status": "RUNNING",
  "stateVersion": 7,
  "requestedBy": "user-184",
  "ownerTeam": "team-commerce",
  "operation": "service.create",
  "currentStep": "provision-namespace",
  "attempt": 2,
  "createdAt": "2026-12-01T09:00:00Z",
  "updatedAt": "2026-12-01T09:04:30Z",
  "lastProgressAt": "2026-12-01T09:04:25Z",
  "cancelRequested": false,
  "correlationId": "corr-2d90"
}
```

`stateVersion` có thể dùng để phát hiện cập nhật đồng thời. Worker chỉ được ghi chuyển trạng thái nếu version hiện tại vẫn đúng với version nó đã đọc; nếu không, phải tải lại state và xử lý sự kiện theo trạng thái mới. Điều này giúp tránh hai worker hoặc một worker và một lệnh hủy ghi đè lẫn nhau.

### Ghi trạng thái và phát sự kiện

Khi chuyển trạng thái, cần lưu thay đổi cùng thông tin sự kiện như actor, event type, timestamp, reason và state version. Nếu hệ thống phát event sang message broker, cần tránh trường hợp database đã cập nhật nhưng event không được gửi. Một cách tiếp cận là transactional outbox: ghi state transition và outbox event trong cùng transaction, sau đó publisher phát event và đánh dấu đã xử lý.

Consumer phải chịu được event lặp và xử lý theo định danh sự kiện hoặc version. Không nên giả định message broker chỉ gửi một lần hoặc sự kiện luôn đến đúng thứ tự.

### Idempotency cho thao tác tạo và retry

Client có thể gửi lại request khi mất kết nối mà không biết server đã nhận hay chưa. API nên hỗ trợ idempotency key theo principal và phạm vi thao tác. Nếu cùng một key được gửi lại với cùng payload, API trả về request/job đã tồn tại. Nếu payload khác, API cần từ chối hoặc yêu cầu key mới theo hợp đồng.

Các bước workflow cũng cần idempotent hoặc có cách kiểm tra kết quả trước khi chạy lại. Một job được retry không được tạo repository hoặc namespace trùng lặp chỉ vì worker không nhận được phản hồi lần trước.

## 10. API và giao diện theo dõi trạng thái

API nên tách thao tác tạo request khỏi truy vấn trạng thái. Ví dụ:

```http
POST /v1/services
Authorization: Bearer <access-token>
Idempotency-Key: create-orders-api-2026-001
Content-Type: application/json

{
  "name": "orders-api",
  "owner": "team-commerce",
  "templateRef": "api-service@2.1.0",
  "environment": "development"
}
```

Nếu request cần phê duyệt, API có thể trả `202 Accepted` cùng trạng thái và liên kết theo dõi:

```json
{
  "requestId": "req-8f31",
  "jobId": "job-51ac",
  "status": "WAITING_APPROVAL",
  "statusUrl": "/v1/requests/req-8f31",
  "nextAction": "approval_required"
}
```

Client truy vấn `statusUrl` hoặc nhận event/SSE/WebSocket nếu nền tảng hỗ trợ. API cần bảo vệ quyền đọc trạng thái để người dùng chỉ xem được request thuộc phạm vi của họ hoặc vai trò được ủy quyền.

### Thông tin nên hiển thị trên giao diện

| Trường | Mục đích |
|---|---|
| Trạng thái hiện tại | Cho biết request đang chờ, chạy hay đã kết thúc |
| Bước hiện tại | Giải thích workflow đang làm gì |
| Thời điểm cập nhật gần nhất | Giúp nhận biết tiến độ có đang thay đổi |
| Người/nhóm cần hành động | Hiển thị approver hoặc owner khi chờ duyệt |
| Lần thử và retry tiếp theo | Giúp hiểu workflow đang tự phục hồi |
| Kết quả từng bước | Cho biết phần nào đã hoàn tất hoặc còn thiếu |
| Lỗi và hướng khắc phục | Hỗ trợ người dùng xử lý lỗi |
| Hành động khả dụng | Hủy, retry, tiếp tục hoặc xem kết quả theo quyền |
| Liên kết kết quả | Repository, tài nguyên, deployment và tài liệu |

Giao diện nên dùng nhãn trạng thái và mô tả bằng văn bản, không chỉ dựa vào màu sắc. Trạng thái cần cập nhật nhất quán giữa portal, CLI và API. Nếu dữ liệu chưa được đồng bộ, cần hiển thị thời điểm cập nhật thay vì giả vờ rằng đó là trạng thái mới nhất.

## 11. Ví dụ vòng đời yêu cầu tạo dịch vụ

Giả sử lập trình viên yêu cầu tạo `orders-api` trong môi trường staging, nơi policy yêu cầu service owner phê duyệt.

1. API xác thực người gọi, kiểm tra schema, quyền và quota.
2. Request được lưu với trạng thái `WAITING_APPROVAL`; giao diện hiển thị team cần duyệt, template version và execution plan.
3. Service owner xem nội dung, kiểm tra phạm vi tác động và phê duyệt revision hiện tại.
4. Backend xác minh lại approval, quyền, policy và quota; request chuyển sang `RUNNING`.
5. Worker tạo repository, cấu hình pipeline và cấp namespace; mỗi bước cập nhật tiến độ và correlation ID.
6. Nếu một lỗi mạng tạm thời xảy ra, worker retry theo policy và ghi attempt mới.
7. Sau khi tài nguyên tồn tại, pipeline được cấu hình và metadata được đăng ký, workflow kiểm tra postconditions.
8. Nếu tất cả điều kiện đạt, request chuyển `SUCCEEDED` và trả repository URL cùng liên kết tài nguyên.

Nếu service owner từ chối ở bước 3, request kết thúc bằng quyết định `REJECTED` hoặc kết quả từ chối tương đương. Nếu người yêu cầu chủ động rút trước khi chạy, request chuyển `CANCELLED`. Nếu worker không thể cấu hình pipeline sau khi hết retry, request chuyển `FAILED` và cho biết repository/namespace nào đã được tạo để người dùng quyết định tiếp tục hoặc thu hồi.

## 12. Đo lường chất lượng workflow

Trạng thái cung cấp dữ liệu để đánh giá độ tin cậy và trải nghiệm self-service. Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Approval lead time | Thời gian từ lúc chờ duyệt đến khi có quyết định |
| Workflow duration | Thời gian từ lúc bắt đầu chạy đến khi kết thúc |
| End-to-end request time | Tổng thời gian từ lúc gửi yêu cầu đến kết quả cuối |
| Success rate | Tỷ lệ request hoàn tất thành công trong phạm vi đo |
| Failure rate by step | Tỷ lệ lỗi theo từng bước hoặc provider |
| Retry rate | Tỷ lệ job cần retry và số lần thử trung bình |
| Cancellation rate | Tỷ lệ request bị hủy, phân loại theo trạng thái và lý do |
| Stuck workflow count | Số job không có tiến triển vượt ngưỡng |
| Partial resource count | Số request thất bại/hủy còn tài nguyên chưa được xử lý |

Không nên gộp approval time vào execution time khi so sánh hiệu năng worker, nhưng end-to-end time cần bao gồm thời gian chờ nếu muốn phản ánh trải nghiệm người dùng. Tỷ lệ hủy cũng không mặc nhiên là xấu: người dùng có thể hủy sau khi preview cho thấy chi phí hoặc phạm vi tác động không phù hợp.

Metric cần có định nghĩa mẫu số, cửa sổ thời gian và cách xử lý retry. Ví dụ, success rate có thể tính theo request cuối cùng thay vì từng attempt để một request retry nhiều lần không làm sai lệch số liệu.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng một trạng thái `PENDING` cho cả chờ duyệt và chờ worker | Người dùng không biết ai cần hành động | Tách `WAITING_APPROVAL` và trạng thái xếp hàng/thực thi |
| Chuyển `RUNNING` ngay khi API tiếp nhận | UI báo đang chạy dù chưa được duyệt hoặc chưa có worker | Chỉ chuyển khi workflow thực sự bắt đầu |
| Đánh dấu `SUCCEEDED` khi provider mới nhận lệnh | Người dùng sử dụng tài nguyên chưa sẵn sàng | Kiểm tra postconditions và readiness |
| Gộp từ chối với hủy | Mất ý nghĩa của actor và quyết định governance | Ghi `REJECTED` riêng hoặc decision outcome riêng |
| Retry mọi lỗi | Tốn tài nguyên và lặp lại lỗi vĩnh viễn | Phân loại lỗi, giới hạn retry và backoff |
| Đánh dấu `CANCELLED` ngay khi bấm nút | Side effect có thể vẫn tiếp tục phía provider | Dùng cancel signal, xử lý dừng/bù trừ rồi mới kết thúc |
| Không lưu trạng thái bền vững | Worker restart làm mất tiến độ | Persist state, event history và checkpoint |
| Không xử lý race giữa cancel và success | Hai kết quả cuối có thể ghi đè nhau | Versioned transition hoặc optimistic concurrency |
| Không ghi nhận tài nguyên tạo một phần | Dễ để lại tài nguyên mồ côi hoặc phát sinh chi phí | Lưu partial result và quy tắc cleanup |
| Cho phép xem trạng thái job không kiểm tra quyền | Lộ thông tin tài nguyên và lỗi nội bộ | Authorization trên request, result và log |

## Câu hỏi tự kiểm tra

1. Khi nào một request nên ở `WAITING_APPROVAL` và ai có quyền đưa ra quyết định?
2. Vì sao approval cần gắn với revision hoặc execution plan cụ thể?
3. Điều kiện nào chứng minh workflow thực sự `RUNNING` và đã có tiến triển?
4. Khi nào có thể đánh dấu `SUCCEEDED` thay vì chỉ ghi nhận provider đã nhận lệnh?
5. Những loại lỗi nào có thể retry và những lỗi nào cần dừng ngay?
6. Khi workflow thất bại một phần, hệ thống quyết định giữ hay thu hồi tài nguyên dựa trên yếu tố nào?
7. Vì sao `CANCELLED` chỉ nên được ghi sau khi hoạt động đã dừng theo quy tắc an toàn?
8. Làm thế nào để xử lý race giữa yêu cầu hủy và sự kiện hoàn tất?
9. State version, idempotency key và event history giúp khôi phục workflow ra sao?
10. Metric nào phân biệt thời gian chờ phê duyệt, thời gian thực thi và tổng thời gian người dùng chờ?

Một request workflow đáng tin cậy cần trạng thái có ý nghĩa, chuyển tiếp được kiểm soát và lịch sử có thể truy vết. Khi chờ duyệt, đang chạy, thành công, thất bại và bị hủy được phân biệt rõ, lập trình viên biết điều gì đang xảy ra, người vận hành có thể phục hồi sau lỗi và nhóm nền tảng có dữ liệu để cải thiện chất lượng self-service.
