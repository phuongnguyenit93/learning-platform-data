# Quản lý thời hạn yêu cầu và thay đổi điều kiện trong lúc chờ

Trong **Internal Developer Platform (IDP)**, lập trình viên có thể yêu cầu tạo dịch vụ, cấp tài nguyên hoặc triển khai ứng dụng qua service catalog, template và self-service API. Một số yêu cầu được chạy ngay theo **lộ trình chuẩn (golden path)**, nhưng nhiều yêu cầu phải chờ phê duyệt, chờ worker rảnh hoặc đợi hạ tầng sẵn sàng. Trong thời gian đó, quyền truy cập, quota, ngân sách, chính sách bảo mật hoặc chính tài nguyên đích có thể thay đổi.

Hãy xét yêu cầu “Cấp PostgreSQL gói `medium` cho `billing-api` trên `staging`”: lúc 09:00, người gửi có quyền, quota còn đủ và chủ ngân sách được thông báo. Đến 09:45, service đã chuyển sang nhóm sở hữu khác. Lúc 09:55, người duyệt nhấn **Approve**. Nếu IDP dùng kết quả kiểm tra lúc 09:00 để cấp tài nguyên lúc 10:05, nó có thể thực thi một thao tác **không còn được phép**. Ngược lại, nếu yêu cầu hết hạn nhưng giao diện vẫn ghi “Đang chờ”, người dùng sẽ không biết có cần gửi yêu cầu mới hay không.

Bài học thuộc chương **Quy trình yêu cầu** giải thích cách thiết kế **thời hạn**, **điều kiện còn hiệu lực** và **quy tắc đánh giá lại** cho một yêu cầu tự phục vụ. Mục tiêu là giúp IDP hoạt động như **một sản phẩm nội bộ**: người dùng hiểu khi nào cần hành động, đội nền tảng bảo vệ được hạ tầng, còn hệ thống luôn có kết quả minh bạch và truy vết được.

## 1. Hai câu hỏi phải được giải quyết cùng nhau

Mọi yêu cầu đang chờ cần trả lời được:

1. **Yêu cầu còn hiệu lực về thời gian không?** Cửa sổ chờ phê duyệt, hạn bắt đầu công việc, thời hạn giữ chỗ quota và ngưỡng chờ đã kết thúc hay chưa?
2. **Các điều kiện để thực thi còn đúng không?** Người gửi còn quyền, service còn tồn tại, chính sách hiện hành cho phép, ngân sách/quota còn đủ và cấu hình đích còn phù hợp không?

Một câu trả lời chỉ dựa trên thời gian là chưa đủ. Yêu cầu có thể **chưa hết hạn nhưng đã mất quyền**; ngược lại, nó có thể **vẫn đúng policy nhưng đã quá thời gian được phép bắt đầu**.

| Tình huống lúc kiểm tra lại | Thời hạn | Điều kiện hiện hành | Hành động hợp lý |
|---|---|---|---|
| Vừa được duyệt, mọi thứ còn hợp lệ | Còn hạn | Đạt | Tiếp tục qua admission gate |
| Chưa được duyệt, đã quá hạn duyệt | Hết hạn | Có thể vẫn đạt | Đóng yêu cầu chờ duyệt, ghi `EXPIRED` |
| Được duyệt nhưng owner của service đã đổi | Còn hạn | Quyền không còn đạt | Dừng, từ chối hoặc yêu cầu thiết lập quyền mới |
| Được duyệt nhưng quota bị dùng hết | Còn hạn | Tiền điều kiện cấp phát không đạt | Giữ ở trạng thái chờ xử lý/retry có giới hạn hoặc báo lỗi theo hợp đồng |
| Chính sách thay đổi và cần thêm người duyệt | Còn hạn | Chưa đủ bằng chứng phê duyệt | Chuyển sang quy trình **duyệt lại** |
| Đủ quyền nhưng đã quá hạn bắt đầu | Hết hạn bắt đầu | Đạt | Không phát hành công việc mới |
| Công việc đã chạy trước hạn, sau đó vượt thời gian dự kiến | Hạn bắt đầu đã qua | Cần đánh giá thực trạng | Áp dụng **execution deadline** riêng, không tự kết luận yêu cầu chưa từng được chạy |

**Nguyên tắc:** thời hạn là một **điều kiện thực thi có thể kiểm chứng**; nó không chỉ là nhãn thời gian trên giao diện.

## 2. Phân biệt các loại thời hạn

Nhiều lỗi thiết kế bắt đầu từ việc chỉ lưu một trường `expiresAt` nhưng không nói rõ nó làm hết hạn **điều gì**.

| Loại thời hạn | Ý nghĩa | Hết hạn thì làm gì? |
|---|---|---|
| **Hạn phê duyệt** (`approvalDueAt`) | Mốc cuối cùng người có thẩm quyền được chấp thuận/từ chối theo quy trình hiện tại | Đóng vòng chờ; không nhận approval quá hạn |
| **Hạn bắt đầu** (`startBefore`) | Mốc cuối cùng một job mới được phép bắt đầu tác động | Không cho job chưa bắt đầu tiếp tục cấp phát |
| **Hạn hoàn tất** (`finishBefore`) | Mốc mục tiêu hoặc giới hạn bắt buộc để hoàn tất workflow | Kiểm tra tiến độ/tác động, áp dụng timeout/recovery được công bố |
| **Thời hạn giữ chỗ** (`reservationExpiresAt`) | Thời gian quota/target reservation còn được nắm giữ | Gia hạn có kiểm soát hoặc giải phóng; không giả định quota vẫn còn |
| **Thời hạn bằng chứng phê duyệt** (`approvalValidUntil`) | Khi nào một quyết định duyệt đã ghi nhận còn được dùng để thực thi | Phê duyệt lại nếu cần tiếp tục sau mốc này |
| **Thời hạn kiểm tra quyền/policy** (`decisionValidUntil`) | Giới hạn độ mới của kết quả admission đã đánh giá | Tải lại nguồn đáng tin và đánh giá lại |
| **Thời hạn tồn tại của tài nguyên** (`resourceExpiresAt`) | Khi nào database/namespace/preview environment hết TTL | Quy trình thu hồi tài nguyên riêng, theo quyền và chính sách lưu dữ liệu |
| **Thời hạn tra cứu/idempotency** | Khi nào client còn tra cứu request hoặc retry bằng cùng khóa | Áp dụng retention/khóa theo hợp đồng API |

**Không đồng nhất các hạn này.** Ví dụ, yêu cầu preview có thể phải **bắt đầu trong 15 phút**, nhưng môi trường được tạo thành công thì được **giữ 48 giờ**. Nếu dùng cùng `expiresAt` cho cả request và resource, người viết workflow rất dễ thu hồi preview ngay khi vừa cấp xong.

### 2.1. SLO cảnh báo khác với deadline bắt buộc

Một request ở `QUEUED` hơn 5 phút có thể vi phạm SLO vận hành nhưng **chưa chắc phải hết hạn**. Cần tách:

- **Ngưỡng cảnh báo:** ví dụ `queueWarningAfter=5m`. Vượt ngưỡng thì thông báo/cảnh báo và điều tra.
- **Giới hạn bắt buộc:** ví dụ `startBefore=10:15Z`. Nếu chưa được claim hợp lệ trước thời điểm này, hệ thống không cho bắt đầu job.
- **Thời gian khắc phục:** nếu job đã tạo tài nguyên một phần, cần đủ thời gian để dọn dẹp; hết hạn không có nghĩa có thể xóa trạng thái khỏi hệ thống.

Hãy viết rõ deadline áp dụng cho **lúc gửi**, **lúc duyệt**, **lúc bắt đầu** hay **lúc hoàn thành**. “Yêu cầu hết hạn sau 1 giờ” là mô tả chưa đủ để triển khai.

## 3. Định nghĩa thời gian nhất quán

Một hợp đồng thời hạn nên xác định cụ thể:

1. **Mốc gốc:** `submittedAt`, `approvalRequestedAt`, `approvedAt` hoặc `startedAt`.
2. **Thời lượng:** ví dụ 60 phút kể từ khi vào `PENDING_APPROVAL`.
3. **Mốc tuyệt đối:** `approvalDueAt` tính bởi server và lưu dạng timestamp kèm múi giờ.
4. **Quy tắc biên:** khi `now >= approvalDueAt`, approval được coi là quá hạn.
5. **Đồng hồ có thẩm quyền:** dùng thời gian phía server/kho trạng thái cho quyết định, không lấy thời gian browser.
6. **Múi giờ hiển thị:** lưu và trao đổi thời gian dạng UTC ISO 8601; portal chuyển sang múi giờ người dùng.

Ví dụ:

~~~yaml
# Thời gian minh họa, theo UTC.
submittedAt: "2026-12-01T09:00:00Z"
approvalRequestedAt: "2026-12-01T09:00:30Z"
approvalDueAt: "2026-12-01T10:00:30Z"
startBefore: "2026-12-01T10:15:00Z"
finishBefore: "2026-12-01T10:45:00Z"
resourceTtlHoursAfterReady: 48
~~~

Trong ví dụ, nếu người duyệt nhấn Approve lúc **10:00:30Z hoặc sau đó** thì quyết định đến quá hạn theo quy tắc trên. Nếu approval đã được server ghi nhận hợp lệ trước thời điểm này, workflow tiếp theo vẫn phải đáp ứng `startBefore` và mọi ràng buộc khác.

**Không dựa vào đồng hồ thiết bị người duyệt** để quyết định sát mốc. Chênh lệch đồng hồ, độ trễ mạng và các callback đến sai thứ tự có thể tạo hai kết quả khác nhau. Thời gian quyết định phải được xác định ở phía lưu trạng thái khi áp dụng một chuyển trạng thái có điều kiện.

### 3.1. Duration và deadline không hoàn toàn giống nhau

Trong ứng dụng, **duration** thường dùng đồng hồ đơn điệu để đo một khoảng chờ hoặc timeout cục bộ; **deadline** đã lưu bền vững là mốc thời gian tuyệt đối để nhiều process cùng kiểm tra sau restart. Không nên lưu một đồng hồ đơn điệu cục bộ của process làm deadline chia sẻ.

Cần đồng bộ giờ máy chủ, bảo vệ thao tác nhạy cảm với chênh lệch đồng hồ và có một nguồn quyết định nhất quán, thường là kho trạng thái. Với transaction database kéo dài, chọn hàm thời gian mang ngữ nghĩa đúng: ở PostgreSQL, `now()` là **thời điểm bắt đầu transaction**, trong khi `statement_timestamp()` lấy thời điểm bắt đầu statement. Mốc nào được dùng cần thống nhất trong giao dịch và chính sách cạnh tranh.

## 4. Máy trạng thái cho yêu cầu đang chờ

Bộ trạng thái của một action có thể gồm:

| Trạng thái | Định nghĩa | Có được phát hành executable job? |
|---|---|---|
| `PENDING_APPROVAL` | Đang đợi quyết định của người duyệt trước `approvalDueAt` | Không |
| `REVALIDATING` | Đã có sự kiện/đủ điều kiện tiếp tục và đang kiểm tra lại context | Chưa |
| `REAPPROVAL_REQUIRED` | Bằng chứng duyệt hiện có không đủ cho policy/ngữ cảnh mới | Chưa |
| `QUEUED` | Đủ điều kiện admission, đã lưu ý định thực thi | Có thể được worker nhận nếu hạn bắt đầu còn hiệu lực |
| `RUNNING` | Worker đã claim hợp lệ và đang chạy | Đã chạy; kiểm tra timeout/guardrail khi cần |
| `EXPIRED` | Hết hạn yêu cầu trước khi được phép bắt đầu | Không |
| `REJECTED` | Quyền/chính sách không cho phép hoặc người duyệt từ chối | Không |
| `FAILED` | Không hoàn thành workflow theo hợp đồng, có thông tin lỗi/tác động dở dang | Không tạo job mới bằng cách retry vô điều kiện |
| `SUCCEEDED` | Các postcondition bắt buộc đã được chứng minh | Không |
| `CANCELLED` | Đã đạt tiêu chí kết thúc hủy | Không |

`REVALIDATING` và `REAPPROVAL_REQUIRED` là **trạng thái đề xuất**. Một số nền tảng giữ trạng thái chính `PENDING_APPROVAL` và lưu thêm `approvalStatus`/`blockedReason`. Chọn mô hình nào cũng được nếu API có định nghĩa rõ, có phép chuyển hợp lệ và người dùng hiểu kết quả.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL
    PENDING_APPROVAL --> REVALIDATING: Approval hợp lệ trước hạn
    PENDING_APPROVAL --> EXPIRED: Quá approvalDueAt
    PENDING_APPROVAL --> REJECTED: Người duyệt từ chối
    PENDING_APPROVAL --> CANCELLED: Hủy hợp lệ

    REVALIDATING --> QUEUED: Quyền, policy, quota, deadline đạt
    REVALIDATING --> REAPPROVAL_REQUIRED: Policy mới cần thêm bằng chứng duyệt
    REVALIDATING --> REJECTED: Mất quyền / hard guardrail bị vi phạm
    REVALIDATING --> EXPIRED: Quá startBefore
    REVALIDATING --> REVALIDATING: Nguồn phụ thuộc tạm lỗi, có retry

    REAPPROVAL_REQUIRED --> REVALIDATING: Có phê duyệt mới, còn hạn
    REAPPROVAL_REQUIRED --> EXPIRED: Quá hạn được cấp
    REAPPROVAL_REQUIRED --> CANCELLED: Hủy hợp lệ

    QUEUED --> RUNNING: Worker claim trước startBefore + guard đạt
    QUEUED --> EXPIRED: Không kịp bắt đầu
    RUNNING --> SUCCEEDED: Postconditions đạt
    RUNNING --> FAILED: Lỗi hoặc timeout sau đối soát
    RUNNING --> CANCELLED: Hủy và cleanup được xác minh

    SUCCEEDED --> [*]
    FAILED --> [*]
    EXPIRED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
~~~

Sơ đồ rút gọn **quy trình hủy trong khi chạy**: thực tế thường cần `CANCEL_REQUESTED`/`CANCELLING` trước khi `CANCELLED`. Không được chuyển `RUNNING → CANCELLED` ngay khi nhận nút bấm nếu worker/provider chưa dừng và cleanup chưa được chứng minh.

### 4.1. Thời hạn quyết định trạng thái nào?

- **Hết `approvalDueAt`** khi còn `PENDING_APPROVAL`: có thể chuyển `EXPIRED`.
- **Hết `startBefore`** khi `QUEUED` hoặc chưa đủ điều kiện khởi động: từ chối claim mới, xử lý `EXPIRED` và giải phóng reservation theo quy tắc.
- **Hết `finishBefore`** khi `RUNNING`: kích hoạt cơ chế kiểm tra, dừng/retry/cleanup; không tùy tiện đổi thành `EXPIRED` như thể chưa từng tác động hạ tầng.
- **Đã `SUCCEEDED`**: không đổi ngược thành `EXPIRED` chỉ vì deadline của request qua đi; resource có lifecycle/TTL riêng.

Một hệ thống có thể đặt tên terminal `TIMED_OUT` thay cho `FAILED` với mã lỗi timeout. Phải công bố ý nghĩa cụ thể và trạng thái cleanup, không làm mất lịch sử tác động.

## 5. Những điều kiện có thể thay đổi khi chờ

Một quyết định admission đưa ra lúc 09:00 thường dựa vào **ảnh chụp ngữ cảnh (snapshot)** tại thời điểm đó. Snapshot hữu ích cho audit nhưng không tự cho phép thực thi ở 10:00.

| Điều kiện thay đổi | Nguồn đáng tin | Khi thay đổi, điều gì cần làm? |
|---|---|---|
| **Người yêu cầu bị thu hồi quyền** | IAM/IdP và quan hệ sở hữu trong service catalog | Dừng trước cấp phát; yêu cầu đúng người có quyền gửi lại/được cấp quyền |
| **Service chuyển owner hoặc tenant** | Service catalog có quản lý phiên bản | Đánh giá lại người gửi, người duyệt và phạm vi tài nguyên |
| **Policy được cập nhật** | Policy engine/version đã công bố | Áp dụng quy tắc chuyển phiên bản; hard guardrail hiện hành phải đạt |
| **Quota đã bị sử dụng hoặc reservation hết hạn** | Quota/reservation service | Giữ chỗ lại atomically hoặc báo không đủ quota |
| **Dự toán giá hoặc ngân sách thay đổi** | Cost/budget service | Tính lại mức độ phê duyệt cần thiết |
| **Tài nguyên đích đã tồn tại** | Provider API, inventory và catalog | Kiểm tra ownership/config, chặn trùng hoặc reconcile |
| **Template/golden path đổi phiên bản** | Template registry | Xác định template được pin có còn được phép thực thi không |
| **Phân loại dữ liệu tăng độ nhạy cảm** | Metadata có chủ sở hữu, data governance | Thực thi guardrail mới, có thể cấm hoặc cần duyệt mới |
| **Môi trường bị khóa khi sự cố** | Trạng thái vận hành/môi trường | Tạm chặn hoặc từ chối việc triển khai mới |
| **Người duyệt mất thẩm quyền** | IAM/approval service | Không dùng bằng chứng không còn đáp ứng chính sách |

Không nên làm mọi thay đổi nhỏ đều yêu cầu duyệt lại. Cần phân loại **thay đổi nào ảnh hưởng quyền và rủi ro**, **thay đổi nào chỉ cần recheck kỹ thuật**, và **thay đổi nào hoàn toàn không ảnh hưởng request**.

### 5.1. Ba nhóm quyết định khi đánh giá lại

**Tiếp tục (`CONTINUE`).** Request chưa hết hạn, người yêu cầu còn quyền, policy hiện hành cho phép, approvals còn đủ và các tiền điều kiện đã đạt. Hệ thống có thể tiếp tục chuẩn bị job.

**Yêu cầu duyệt lại (`REAPPROVAL_REQUIRED`).** Nội dung yêu cầu vẫn có thể hợp lệ nhưng yêu cầu thêm quyết định có thẩm quyền: ví dụ ngân sách tăng vượt ngưỡng, người chịu trách nhiệm dữ liệu thay đổi hoặc policy thêm một nhóm approver. Không tự động suy diễn approval cũ bao trùm rủi ro mới.

**Dừng hoặc từ chối (`DENY`/`EXPIRED`).** Người gọi không còn quyền, hard guardrail bị vi phạm, request đã quá hạn hoặc target không được phép. Một approval trước đó **không vượt qua** kiểm tra quyền/chính sách mới.

Ngoài ba nhóm trên còn có **lỗi tạm thời chưa thể đánh giá (`INDETERMINATE`)**, ví dụ IAM service không phản hồi. Trường hợp này không tự động `CONTINUE` và cũng không nên trả `DENY` vĩnh viễn; có thể chờ retry đến một deadline phù hợp.

## 6. Dữ liệu nào cần đóng băng, dữ liệu nào phải kiểm tra lại?

Một thiết kế tốt tách **ý định bất biến** khỏi **ngữ cảnh động**.

| Loại thông tin | Cách quản lý | Ví dụ |
|---|---|---|
| **Ý định đã gửi** | Lưu bất biến, chuẩn hóa và tính digest | `serviceId`, `environment`, `plan`, `resourceName` |
| **Action/template version** | Lưu phiên bản mà request đã chọn; kiểm tra còn được phép chạy | `postgresql-standard-v3` |
| **Bằng chứng duyệt** | Gắn với request digest, phạm vi, người duyệt, deadline và policy liên quan | Duyệt gói `medium` cho `staging` |
| **Quyền/ownership** | Đọc lại từ IAM/catalog trước thực thi | Người gửi còn quản lý `billing-api` không |
| **Quota và giá** | Tính lại/giữ chỗ tại nguồn sở hữu trạng thái | Còn 4 GiB RAM, chi phí hiện tại |
| **Guardrail bảo mật** | Áp dụng policy hiệu lực theo quy định tổ chức | Database phải private |
| **Trạng thái target** | Đối chiếu inventory/provider và reservation | Tên DB đã được request khác dùng chưa |

Nếu người dùng muốn đổi `plan=medium` thành `plan=large` trong lúc chờ, nên coi đây là **thay đổi ý định**, cần request phiên bản mới/digest mới, kiểm tra policy lại và vô hiệu approval không còn khớp. Không chỉ sửa trực tiếp payload của request đã được duyệt.

### 6.1. Khi chính sách đổi phiên bản

Không có một quy tắc chuyển policy chung cho mọi IDP; cần quyết định rõ:

1. **Hard guardrail mới:** phải áp dụng để chặn các tác động mới chưa thực hiện nếu theo quy tắc tổ chức.
2. **Yêu cầu phê duyệt mới:** có thể chuyển `REAPPROVAL_REQUIRED` nếu request vẫn được phép xét duyệt.
3. **Thay đổi không ảnh hưởng:** giữ approval hiện có nếu đã xác minh nó bao phủ đầy đủ điều kiện cần thiết.
4. **Template bị thu hồi:** không chạy phiên bản template không còn được chấp thuận; chuyển sang template mới chỉ sau khi kiểm tra tính tương thích và phạm vi được duyệt.
5. **Công việc đã bắt đầu:** không mặc định có thể rollback. Xác định điểm kiểm tra động và quy trình xử lý an toàn khi policy đổi trong lúc thực thi.

Lưu `evaluatedPolicyVersion`, `evaluatedAt`, mã lý do và ảnh chụp thuộc tính tối thiểu đã dùng để quyết định; nhưng **không dùng snapshot đó làm quyền thực thi vĩnh viễn**.

## 7. Đánh giá lại tại những ranh giới nào?

Ba điểm kiểm tra phù hợp cho một workflow thường gặp:

~~~text
T0. Preflight (người dùng mở form)
    -> Thông tin tham khảo, có thể cũ trước khi nhấn gửi.

T1. Admission (API ghi nhận request)
    -> Xác thực, phân quyền, schema, policy.
    -> Có thể chuyển PENDING_APPROVAL, chưa tạo job cấp phát.

T2. Approval được ghi nhận và request sắp được đưa vào queue
    -> Kiểm tra deadline, approval, IAM, owner, policy hiện hành.
    -> Reserve quota/target atomically; tạo executable job nếu đủ.

T3. Worker sắp thực hiện tác động nhạy cảm
    -> Kiểm tra startBefore, job/admission còn hợp lệ,
       reservation và những điều kiện động bắt buộc.

T4. Job chạy nhiều bước
    -> Tại checkpoint quan trọng, kiểm tra các rào chắn liên quan
       và xử lý timeout/cancel/cleanup theo hợp đồng.

T5. Sau cấp phát
    -> Xác minh postconditions, lưu kết quả và catalog.
~~~

Lần kiểm tra ở T2/T3 **không thay thế cơ chế chống cạnh tranh**. Hai yêu cầu có thể cùng đọc thấy quota còn 4 GiB nhưng tổng mỗi yêu cầu cần 3 GiB. Cần reservation/cập nhật nguyên tử, unique constraint và bước bù trừ thay vì chỉ SELECT rồi suy ra “còn quota”.

### 7.1. Giữ quota lâu hay giữ ngay trước thực thi?

Có hai chiến lược cần cân nhắc:

- **Giữ chỗ từ lúc nhận request:** giảm nguy cơ thiếu quota sau khi chờ, nhưng có thể giữ tài nguyên suốt thời gian phê duyệt, làm tắc nhu cầu khác. Cần lease/TTL, quota riêng và cleanup rõ ràng.
- **Giữ chỗ sau khi duyệt:** tránh chiếm quota khi chưa có quyết định, nhưng yêu cầu có thể mất quota trong thời gian chờ và không còn thực thi được.

Với những tác vụ chờ duyệt lâu, **giữ chỗ ngay sát trước thực thi** thường giảm lãng phí hơn. Nếu người dùng cần bảo đảm quota được giữ, phải công bố thời gian, điều kiện gia hạn và cách xử lý khi reservation hết hạn. Không hứa “sẽ có tài nguyên” nếu chưa có cơ chế giữ chỗ đáng tin.

## 8. Race condition: người duyệt nhấn Approve đúng lúc hết hạn

Giả sử hai tiến trình chạy đồng thời:

~~~text
09:59:59.900  Approval API kiểm tra req_701 đang PENDING_APPROVAL.
10:00:00.000  approvalDueAt đến hạn.
10:00:00.050  Deadline worker cập nhật request thành EXPIRED.
10:00:00.100  Approval API định cập nhật request thành REVALIDATING.
~~~

Nếu cả hai chỉ đọc rồi cập nhật không có điều kiện, request có thể “sống lại” từ `EXPIRED`. Cần **một nguồn lưu trạng thái có cập nhật nguyên tử**, áp dụng guard cùng với kiểm tra thời gian.

### 8.1. Cập nhật có điều kiện

Ví dụ trong PostgreSQL (rút gọn):

~~~sql
-- Chỉ ghi nhận approval nếu request còn đang chờ và chưa tới deadline.
UPDATE self_service_requests
SET status = 'REVALIDATING',
    status_version = status_version + 1,
    updated_at = statement_timestamp()
WHERE request_id = :request_id
  AND status = 'PENDING_APPROVAL'
  AND approval_due_at > statement_timestamp()
  AND status_version = :expected_version;
~~~

Ứng dụng phải kiểm tra **số dòng được cập nhật**. Nếu bằng 0, đọc lại trạng thái, xác định vì sao điều kiện không đạt rồi trả kết quả phù hợp; không ghi đè `EXPIRED` bằng một `UPDATE` không có guard.

Deadline worker cũng cần ràng buộc:

~~~sql
UPDATE self_service_requests
SET status = 'EXPIRED',
    status_version = status_version + 1,
    updated_at = statement_timestamp()
WHERE request_id = :request_id
  AND status = 'PENDING_APPROVAL'
  AND approval_due_at <= statement_timestamp();
~~~

Trong triển khai thực, cần xác thực approver, tính hợp lệ của approval và trạng thái request trong cùng **ranh giới nhất quán** với phép ghi. Nếu trạng thái và approval evidence nằm ở hai dịch vụ độc lập, phải có giao thức xử lý sự kiện/idempotency và đối soát phù hợp; không coi hai lệnh SQL minh họa là một giao dịch xuyên dịch vụ.

### 8.2. Deadline worker có thể chạy muộn

Một cron/scheduler quét mỗi phút có thể chỉ đánh dấu `EXPIRED` lúc 10:01 cho yêu cầu có `approvalDueAt=10:00`. Điều này không có nghĩa approval gửi lúc 10:00:30 được hợp lệ. **Mốc hết hạn có hiệu lực tại deadline**, không phụ thuộc thời điểm tác vụ dọn trạng thái chạy.

Cổng xử lý approval và worker claim phải tự kiểm tra deadline. Scheduler chỉ hỗ trợ **làm sạch trạng thái, phát thông báo và giải phóng tài nguyên**, không phải cơ chế duy nhất bảo vệ thời hạn.

### 8.3. Event trùng và đến sai thứ tự

Cùng một callback `ApprovalGranted` có thể được gửi lại. Event `ApprovalExpired` có thể đến sau khi request đã `QUEUED`. Hệ thống cần:

- Event ID và idempotent consumer để tránh ghi approval/cấp phát hai lần.
- Phiên bản trạng thái/optimistic concurrency hoặc cơ chế tương đương.
- Phép chuyển hợp lệ: không để `EXPIRED` quay lại `QUEUED` chỉ vì callback muộn.
- Lịch sử chuyển trạng thái có actor, reason code và timestamp đáng tin.
- Outbox hoặc cơ chế tương đương khi ghi request và phát sự kiện sang broker.

## 9. Mẫu hợp đồng thời hạn cho một hành động self-service

Giả sử yêu cầu **“Cấp PostgreSQL cho `billing-api` ở `staging`”** có approval của người chịu trách nhiệm ngân sách.

~~~yaml
# Pseudoconfiguration: giải thích hợp đồng, không phải schema công cụ cụ thể.
action:
  id: database.postgresql.provision
  version: 2
  template: postgresql-standard-v3
  execution: asynchronous

request:
  allowStartWithinMinutes: 75
  approval:
    requiredWhen: "environment == staging && plan == medium"
    dueWithinMinutes: 60
    approverRole: service-budget-owner
    forbidSelfApproval: true
    bindToRequestDigest: true
  execution:
    finishWithinMinutesFromSubmission: 105
    timeoutsRequireReconciliation: true

admission:
  check:
    - authenticatedCaller
    - serviceOwnership
    - hardGuardrails
    - currentPolicy
    - quotaAndTarget
    - requestDeadline
    - approvalEvidence
  onChangedOwnership: deny
  onPolicyNowRequiresMoreApproval: requireReapproval
  onHardGuardrailViolation: deny
  onQuotaTemporarilyUnavailable: retryUntilStartDeadline
  onIndeterminatePolicy: blockAndRetryWithinDeadline

worker:
  claimOnlyBeforeStartDeadline: true
  recheckDynamicGuardsBeforeSideEffects: true
  resourceIdentityStableAcrossRetries: true
  cleanupOnTimeoutOrCancellation: controlled

resource:
  ttlHoursAfterReady: 48

audit:
  record:
    - requestId
    - requestDigest
    - approvalDueAt
    - startBefore
    - evaluatedPolicyVersion
    - lastValidatedAt
    - decisionAndReason
    - approvalEvidenceId
    - jobId
    - correlationId
~~~

Mô hình trên phân biệt **60 phút để duyệt**, **75 phút để khởi chạy**, **105 phút để hoàn tất** (tính từ lúc tiếp nhận), và **48 giờ giữ tài nguyên sau khi sẵn sàng**. Giá trị chỉ minh họa; trong thực tế phải dựa vào SLO, mức rủi ro và năng lực vận hành.

Nếu kéo dài hạn phê duyệt thêm 30 phút, cần xem `startBefore` và `finishBefore` còn hợp lý không. Không tự thay đổi tất cả deadline vì một trường thời gian được chỉnh.

## 10. Thiết kế self-service API thể hiện deadline rõ ràng

Khi tạo yêu cầu, API nên trả **mã theo dõi** và các thời hạn người dùng cần biết.

~~~http
POST /v1/actions/database.postgresql.provision/requests
Authorization: Bearer <access-token>
Idempotency-Key: 0f317bfc-2897-4eac-9c56-45b688e12210
Content-Type: application/json

{
  "serviceId": "billing-api",
  "environment": "staging",
  "resourceName": "billing-report-db",
  "plan": "medium"
}
~~~

Phản hồi giả định:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_701
Content-Type: application/json
Cache-Control: no-store

{
  "requestId": "req_701",
  "status": "PENDING_APPROVAL",
  "statusUrl": "/v1/requests/req_701",
  "submittedAt": "2026-12-01T09:00:00Z",
  "deadlines": {
    "approvalDueAt": "2026-12-01T10:00:00Z",
    "startBefore": "2026-12-01T10:15:00Z",
    "finishBefore": "2026-12-01T10:45:00Z"
  },
  "approval": {
    "reasonCode": "STAGING_COST_APPROVAL",
    "approverRole": "service-budget-owner"
  }
}
~~~

`202 Accepted` chỉ xác nhận request được tiếp nhận, **chưa có nghĩa công việc cấp tài nguyên đã bắt đầu**. Người dùng dùng `GET /v1/requests/req_701` để xem trạng thái. Quyền truy vấn phải dựa trên danh tính/ownership hiện tại, không chỉ dựa vào việc biết mã.

### 10.1. Khi điều kiện đã thay đổi

Nếu chủ sở hữu `billing-api` đổi trong lúc chờ, kết quả có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "requestId": "req_701",
  "status": "REJECTED",
  "reason": {
    "code": "OWNERSHIP_CHANGED",
    "message": "Quyền yêu cầu tài nguyên cho dịch vụ đã thay đổi.",
    "nextAction": "Kiểm tra chủ sở hữu hiện tại và tạo yêu cầu phù hợp."
  },
  "decision": {
    "lastValidatedAt": "2026-12-01T09:55:00Z",
    "policyVersion": "policy-12"
  },
  "isTerminal": true
}
~~~

Một request đã `REJECTED` có thể vẫn tra cứu được để hiểu nguyên nhân, nhưng GET `200` không có nghĩa thao tác nền thành công. HTTP `200` ở đây chỉ xác nhận **truy vấn trạng thái thành công**.

### 10.2. Khi cần duyệt lại

Nếu policy mới yêu cầu thêm xác nhận của chủ dữ liệu:

~~~json
{
  "requestId": "req_702",
  "status": "REAPPROVAL_REQUIRED",
  "reason": {
    "code": "ADDITIONAL_DATA_APPROVAL_REQUIRED",
    "message": "Chính sách hiện hành yêu cầu thêm phê duyệt cho cấu hình này."
  },
  "approval": {
    "requiredRoles": ["service-budget-owner", "data-owner"],
    "receivedRoles": ["service-budget-owner"],
    "newDueAt": "2026-12-01T10:30:00Z"
  },
  "jobId": null
}
~~~

Deadline mới phải được cấp **bởi một quyết định có thẩm quyền theo policy**, không phải tự sinh vì request chờ lâu. Nếu `newDueAt` vượt `startBefore`, hệ thống phải xử lý đồng thời việc gia hạn hoặc giải thích rằng yêu cầu sẽ hết hạn khởi chạy dù còn chờ duyệt.

### 10.3. Có nên cho phép gia hạn?

Có thể cung cấp một action `POST /v1/requests/{requestId}/extend` cho trường hợp được phép, nhưng cần kiểm tra:

- Người nào được quyền xin gia hạn hoặc phê duyệt gia hạn?
- Gia hạn được phép khi đang `PENDING_APPROVAL`, `REAPPROVAL_REQUIRED` hay `QUEUED`?
- Có giới hạn tối đa, số lần gia hạn hoặc ngân sách giữ chỗ không?
- Quyền, policy, quota và approval evidence có phải đánh giá lại không?
- Có cho gia hạn request đã `EXPIRED` không, hay phải tạo request mới?

**Không mặc định cho phép gia hạn từ `EXPIRED`**. Nếu sản phẩm hỗ trợ mở lại, đó phải là một phép chuyển có điều kiện và audit riêng, không phải sửa trực tiếp `expiresAt` để che giấu lịch sử.

## 11. Worker phải xử lý deadline ở điểm bắt đầu và khi đang chạy

### 11.1. Claim job trước `startBefore`

Khi worker lấy job từ queue, nó phải kiểm tra:

1. Job thuộc một request đã vượt admission và approvals cần thiết.
2. Trạng thái cho phép claim; request chưa bị hủy hoặc hết hạn.
3. `now < startBefore` theo nguồn thời gian có thẩm quyền.
4. Quyền, policy, quota reservation và target vẫn hợp lệ theo mức cần thiết.
5. Claim/lease được ghi atomically để hai worker không cùng lấy một job gây tác động.

Nếu deadline đã qua, worker **không cấp tài nguyên chỉ vì có message còn nằm trong queue**. Nó ghi lý do, cập nhật request theo state machine và giải phóng reservation khi an toàn.

### 11.2. Đang chạy mà vượt `finishBefore`

Không thể tự kết luận không có tài nguyên chỉ vì đồng hồ đã vượt deadline:

~~~text
10:14:50 Worker bắt đầu tạo database hợp lệ trước startBefore.
10:15:00 startBefore đã qua; job vẫn RUNNING.
10:45:00 finishBefore tới hạn.
10:45:02 Cloud API chưa trả response, có thể đã tạo database.
~~~

Cơ chế timeout nên:

1. Ghi nhận deadline đã vượt và dừng phát sinh **bước mới không an toàn**.
2. Truy vấn provider/workflow theo resource ID hoặc idempotency token ổn định.
3. Xác định có thể tiếp tục chờ, retry, yêu cầu hủy hay chuyển sang phục hồi.
4. Ghi trạng thái `FAILED`/`TIMED_OUT` hoặc trạng thái phục hồi theo hợp đồng, kèm `cleanupStatus`.
5. Không xóa tài nguyên có khả năng chứa dữ liệu chỉ bằng giả định rằng “request quá hạn”.

Nhiều hệ thống có **grace period cho cleanup** sau timeout; khoảng này là thời gian để xử lý tác động dở dang, **không phải gia hạn quyền thực hiện các bước cấp phát mới**.

### 11.3. Quyền thay đổi khi công việc đang chạy

Đối với workflow dài, việc thu hồi quyền ở giữa các bước cần chính sách rõ. Một cách tiếp cận là kiểm tra lại ở các **ranh giới có tác động nhạy cảm**: trước khi mở network, cấp secret, thay đổi IAM hoặc chuyển sang production. Nếu phát hiện hard guardrail mới, dừng bước kế tiếp và chuyển sang recovery theo tiêu chí an toàn.

Không phải mọi thay đổi về quyền đều có thể đảo ngược tác động đã xảy ra; điều đó cần được ghi trong **audit** và **cleanup/reconciliation**, không sửa lịch sử request thành “chưa từng chạy”.

## 12. Pseudocode quản lý thời hạn và điều kiện động

Mô hình sau minh họa cách kết hợp deadline với admission. Không phải mã có thể chạy trực tiếp.

~~~text
onApprovalReceived(requestId, approver, evidence):
    request = loadRequestForConditionalTransition(requestId)

    if request.status != PENDING_APPROVAL:
        return currentState(request)

    if serverNow() >= request.approvalDueAt:
        expireIfStillPending(requestId)
        return EXPIRED

    if not verifyApproverAndEvidence(approver, evidence, request.digest):
        return rejectApproval("INVALID_APPROVAL")

    recordApprovalOnce(evidence)
    transitionConditionally(request, REVALIDATING)
    scheduleRevalidation(requestId)

revalidateBeforeQueue(requestId):
    request = loadRequest(requestId)

    if request.isTerminal:
        return request.status
    if serverNow() >= request.startBefore:
        return expireIfNotStarted(requestId)

    context = loadCurrentIAMCatalogPolicyQuota(request)
    if context.unavailable:
        return blockAndRetryBeforeStartDeadline(requestId)

    if not authorizeRequest(request, context):
        return reject(requestId, "PERMISSION_REVOKED")
    if hardGuardrailFails(request, context):
        return reject(requestId, "CURRENT_POLICY_DENIED")

    approvals = evaluateRequiredApprovals(request, context)
    if not approvalsCoveredByCurrentEvidence(approvals, request):
        return markReapprovalRequired(requestId)

    reservation = reserveQuotaAndTargetAtomically(request, context)
    if reservation.failed:
        return handleNoQuotaOrTargetConflict(requestId)

    return saveExecutableJobAndOutboxConditionally(
        requestId, reservation, currentPolicyVersion
    )

workerClaim(jobId):
    job, request = loadJobAndRequest(jobId)
    if not canClaimAccordingToStateAndDeadline(request, serverNow()):
        return rejectClaimAndReconcile(jobId)

    verifyDynamicGuardsAndReservation(job, request)
    claimWithLeaseAndVersion(jobId)
    executeStepsIdempotentlyWithTimeoutAndReconciliation()
~~~

Pseudocode đơn giản hóa việc lưu approval và trạng thái ở một transaction, xử lý request concurrent, chính sách fallback và quota phân tán. Trong triển khai thật, mọi thao tác **đọc rồi ghi** phải được bảo vệ khỏi race bằng transaction, CAS/version, unique constraint hoặc cơ chế tương đương.

## 13. Truy vết và quan sát thời hạn

Cần có một lịch sử thay đổi có thể giải thích vì sao request đang chờ, được gia hạn, bị từ chối hoặc hết hạn.

| Trường dữ liệu | Ý nghĩa |
|---|---|
| `requestId`, `actionId`, `requestDigest` | Định danh một ý định đã chuẩn hóa |
| `submittedAt`, `approvalDueAt`, `startBefore`, `finishBefore` | Bộ mốc thời gian quyết định vòng đời |
| `status`, `statusVersion`, `lastTransitionAt` | Trạng thái hiện tại và thứ tự cập nhật |
| `evaluatedAt`, `evaluatedPolicyVersion` | Policy và thời điểm đã dùng để đánh giá |
| `ownerVersion` hoặc tham chiếu catalog | Bằng chứng về ownership khi quyết định |
| `approvalEvidenceId`, `approvedAt` | Phê duyệt gắn với ý định cụ thể |
| `reservationId`, `reservationExpiresAt` | Tình trạng giữ quota/target |
| `reasonCode`, `previousStatus`, `actor` | Giải thích chuyển trạng thái |
| `correlationId`, `jobId`, `cleanupStatus` | Hỗ trợ truy vết và xử lý tác động dở dang |

Không log giá trị secret, token hay payload nhạy cảm chưa được lọc. Audit cần bảo vệ quyền đọc và chống sửa lịch sử tùy tiện.

### 13.1. Chỉ số nên đo

| Chỉ số | Câu hỏi vận hành |
|---|---|
| Tỷ lệ request hết hạn theo loại deadline | Nút thắt ở chờ duyệt, queue hay thực thi? |
| p50/p95 thời gian `PENDING_APPROVAL` | Yêu cầu đang đợi ai và bao lâu? |
| Tỷ lệ `REAPPROVAL_REQUIRED` và mã lý do | Policy/ownership đổi thường xuyên đến đâu? |
| Số request bị từ chối do quyền thay đổi | Quy trình có kiểm tra lại IAM hiệu quả không? |
| Số reservation hết hạn hoặc bị giữ quá lâu | Có làm cạn quota giả tạo không? |
| Tỷ lệ worker claim bị chặn vì `startBefore` | Queue hoặc capacity có đáp ứng yêu cầu không? |
| Số job quá `finishBefore` nhưng còn tài nguyên dở dang | Có cần cải thiện recovery/cleanup không? |
| Độ trễ scheduler phát hiện hết hạn | Trạng thái hiển thị cập nhật chậm bao lâu? |
| Tỷ lệ callback approval đến muộn/trùng | Cần cải thiện thông báo hoặc logic sự kiện không? |
| Tỷ lệ gia hạn yêu cầu | Các deadline mặc định có hợp lý cho người dùng không? |

Đo **thời gian chờ phê duyệt** tách khỏi **thời gian queue** và **thời gian worker chạy**. Nếu một action thường xuyên hết hạn trước khi được duyệt, giải pháp có thể là điều chỉnh ngưỡng, cải thiện luồng phê duyệt hoặc tự động hóa các trường hợp rủi ro thấp theo policy đã được phê chuẩn trước; chỉ gia hạn hàng loạt có thể che giấu nút thắt.

## 14. Trải nghiệm người dùng: hiển thị cả thời hạn và nguyên nhân

Một portal/CLI tốt cần thể hiện **người dùng nên làm gì tiếp**, không chỉ hiển thị timestamp.

| Trạng thái/tình huống | Thông tin nên hiển thị |
|---|---|
| `PENDING_APPROVAL` | Người/nhóm có thẩm quyền duyệt, lý do, thời gian còn lại, quyền hủy |
| Còn 10 phút trước hạn duyệt | Nhắc đúng người duyệt, cho requester biết nguy cơ hết hạn |
| `REVALIDATING` | “Đang kiểm tra lại quyền, chính sách và quota” |
| `REAPPROVAL_REQUIRED` | Điều kiện nào đổi, cần thêm approver nào, hạn mới nếu có |
| `QUEUED` gần `startBefore` | Đã chờ bao lâu, nguy cơ quá hạn và cách theo dõi |
| `EXPIRED` | Hạn nào đã qua, có thể yêu cầu lại/gia hạn theo policy không |
| `RUNNING` vượt thời gian dự kiến | “Đang kiểm tra tiến độ/khắc phục”, tránh khẳng định đã thất bại |
| `FAILED` do timeout | Mã lỗi, tiến độ cleanup, tài nguyên có thể đã tạo, đường hỗ trợ |

Hiển thị thời gian địa phương nhưng trong API luôn giữ timestamp có múi giờ. Ví dụ: “Hạn phê duyệt: 17:00 ngày 01/12/2026 (GMT+7)” tương ứng `2026-12-01T10:00:00Z`. Đồng hồ đếm ngược của browser chỉ mang tính hiển thị; quyết định thật ở server.

Khi người dùng mở lại trang sau khi hết hạn, portal gọi `GET` để lấy snapshot mới. Không dựa vào giá trị đếm ngược cũ đã lưu trong trình duyệt.

## 15. Bộ kiểm thử thời gian và thay đổi điều kiện

| Tình huống | Kết quả mong đợi | Cần xác minh |
|---|---|---|
| Approve trước `approvalDueAt`, quyền/policy còn đạt | `REVALIDATING` rồi có thể `QUEUED` | Một job sau recheck |
| Approve đúng tại `approvalDueAt` | Quá hạn theo quy tắc `now >= deadline` | Không có job |
| Approve sau deadline nhưng scheduler chưa quét | Bị từ chối là quá hạn | Không hồi sinh yêu cầu |
| Scheduler expire và approval callback chạy đồng thời | Chỉ một phép chuyển hợp lệ thắng | `statusVersion` và audit đúng |
| Callback approval đến hai lần | Không tạo hai lần approval/job | Dedup theo event/request |
| Người gửi bị thu hồi quyền sau khi gửi | Không được chạy | Lý do `PERMISSION_REVOKED` |
| Service đổi owner, người duyệt cũ không còn phù hợp | Recheck và duyệt lại/từ chối theo policy | Không tái sử dụng approval sai phạm vi |
| Policy thêm hard guardrail | Từ chối thao tác mới vi phạm | Không cấp phát vì policy cũ |
| Policy thêm approver | `REAPPROVAL_REQUIRED` | Job chưa được phát hành |
| Quota hết trong lúc chờ | Không cấp vượt quota | Reservation/unique target an toàn |
| Reservation hết hạn trước worker claim | Gia hạn an toàn hoặc không claim | Không dùng reservation cũ |
| Worker claim trước `startBefore` | Có thể bắt đầu nếu guard còn đạt | Lưu thời điểm claim/lease |
| Worker claim tại hoặc sau `startBefore` | Không bắt đầu tác động mới | `EXPIRED`/lý do đúng |
| Job đã chạy trước `startBefore` nhưng vẫn chạy sau đó | Không tự `EXPIRED` do hạn bắt đầu | Áp dụng `finishBefore` riêng |
| Provider timeout sau khi đã tạo resource | Reconcile trước retry/fail | Không tạo DB trùng |
| `finishBefore` vượt hạn, cleanup còn chạy | Thông tin lỗi và cleanup rõ ràng | Không mất dấu tài nguyên |
| Gia hạn hợp lệ khi còn `PENDING_APPROVAL` | Lưu hạn mới và quyết định có thẩm quyền | Recheck IAM/policy, audit |
| Người không có quyền xin gia hạn | Từ chối | Deadline không bị đổi |
| Request `EXPIRED` được gửi cùng key lần nữa | Theo hợp đồng idempotency trả request cũ | Không vô tình tạo job mới |
| GET của request hết hạn | Trả trạng thái kết thúc và hướng xử lý | Không tiết lộ request ngoài quyền |

Các kiểm thử sát deadline cần **đồng hồ kiểm soát được trong môi trường test** hoặc cơ chế tiêm thời gian phù hợp, thay vì dùng sleep dài và hy vọng trùng đúng mili giây. Cần kiểm tra cả trạng thái DB, outbox/queue, reservation và tài nguyên thực, vì HTTP response có thể đúng trong khi worker vẫn chạy nhầm.

## 16. Những sai lầm thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng một `expiresAt` cho duyệt, thực thi và TTL tài nguyên | Có thể thu hồi sớm hoặc cho chạy quá hạn | Tách deadline theo đối tượng và sự kiện |
| Chỉ kiểm tra hạn ở giao diện | API/worker có thể chạy sau hạn | Kiểm tra trên server khi transition và claim |
| Dùng thời gian máy người dùng làm căn cứ | Lệch giờ và callback đến trễ gây kết quả sai | Quyết định theo đồng hồ có thẩm quyền |
| Chỉ dựa vào cron để xác định quá hạn | Có khoảng hở trước lần quét tiếp theo | Kiểm tra deadline ngay tại API/worker |
| Duyệt xong thì bỏ qua recheck IAM/policy | Quyền hoặc guardrail có thể đã đổi | Revalidate trước job và ở checkpoint quan trọng |
| Giữ quota suốt thời gian chờ không có lease | Khóa tài nguyên, tăng chi phí cơ hội | Reservation TTL, gia hạn và cleanup rõ |
| Thấy quota đủ rồi mới cấp phát mà không reserve atomically | Hai request tranh quota cuối | Reservation/cập nhật nguyên tử |
| Tự gia hạn request vì chưa có approver | Che giấu nút thắt và vượt policy | Gia hạn có quyền, giới hạn và audit |
| Hết deadline thì coi resource chắc chắn chưa tồn tại | Có thể bỏ sót tài nguyên đã tạo một phần | Reconcile và cleanup theo tác động thật |
| Template bị thu hồi nhưng job vẫn dùng snapshot cũ | Có thể thực thi cấu hình rủi ro | Kiểm tra phiên bản được phép trước chạy |
| Callback muộn ghi đè `EXPIRED` | Request hết hạn được khởi chạy lại | State guard/CAS/version, dedup event |
| Trả mọi lỗi nguồn chính sách thành `DENY` | Người dùng tưởng mất quyền vĩnh viễn | Tách `INDETERMINATE` và retry có giới hạn |

## 17. Checklist thiết kế trước khi đưa action vào service catalog

Với bất kỳ hành động tự phục vụ nào, hãy trả lời:

1. Các thời hạn áp dụng cho **chờ duyệt, bắt đầu, hoàn tất, reservation, resource TTL** là gì?
2. Mỗi deadline được tính từ mốc nào, do ai quyết định, có giới hạn gia hạn hay không?
3. Quy tắc tại đúng thời điểm deadline là `now < deadline` hay một quan hệ khác?
4. Policy/ownership/quota/template nào có thể thay đổi khi chờ và **nguồn dữ liệu đáng tin** là gì?
5. Approval gắn với request digest, approver, phạm vi và thời hạn nào?
6. Chính sách đổi phiên bản thì giữ approval cũ, xét lại hay từ chối trong những trường hợp nào?
7. Khi nào phải revalidate: trước queue, trước worker claim hay trước bước nhạy cảm?
8. Cơ chế giữ chỗ quota/target có nguyên tử, TTL và hoàn trả an toàn không?
9. Deadline scheduler chạy muộn, event trùng hoặc approver đến sát hạn được phân xử thế nào?
10. Job đang chạy quá thời gian thì có idempotency, reconciliation và cleanup ra sao?
11. API và portal có hiển thị lý do, deadline và **hành động tiếp theo** cho người dùng không?
12. Audit/metrics có chứng minh được quyết định và phát hiện request bị kẹt không?

### Bài tập thực hành: preview environment chờ phê duyệt

Đội nền tảng cung cấp hành động **“Tạo preview environment cho pull request”**. Template chuẩn dùng dữ liệu giả, mạng private và resource TTL 48 giờ. Preview vượt ngưỡng CPU được phép xin duyệt; hạn duyệt 30 phút, hạn bắt đầu 45 phút, hạn hoàn tất 60 phút tính từ lúc tiếp nhận.

Hãy phân tích bốn trường hợp:

- **A:** Request được duyệt sau 12 phút, quyền sở hữu và quota vẫn đạt. **Đánh giá lại, reserve target và queue công việc** nếu các điều kiện khác cũng đạt.
- **B:** Người duyệt nhấn Approve sau 31 phút. **Không chấp nhận approval quá hạn**, dù job chưa có.
- **C:** Request được duyệt sau 20 phút nhưng repository chuyển sang owner khác ở phút 18. **Kiểm tra lại quyền**, từ chối hoặc yêu cầu quy trình thẩm quyền phù hợp; không chạy từ snapshot cũ.
- **D:** Worker bắt đầu hợp lệ ở phút 40; tới phút 60 thao tác cloud chưa trả lời. **Kiểm tra provider và tác động thật**, không tự kết luận tài nguyên chưa được tạo; áp dụng timeout/cleanup theo chính sách.

Hãy mở rộng kịch bản với một policy cập nhật ở phút 15 yêu cầu phê duyệt từ nhóm Security cho preview dùng một loại dữ liệu cụ thể. Đề xuất `REAPPROVAL_REQUIRED`, xác định deadline mới nếu tổ chức cho phép, và viết bộ kiểm thử cho cuộc đua giữa approval callback và expiry scheduler.

**Yêu cầu chờ không giữ nguyên bối cảnh mãi mãi.** Khi IDP định nghĩa rõ deadline và **đánh giá lại các điều kiện động trước khi tạo công việc**, lập trình viên nhận được trạng thái dễ hiểu, còn đội nền tảng ngăn được thao tác đã mất quyền, vượt quota hoặc vi phạm chính sách mới. Mô hình này giúp self-service trở nên nhanh, nhất quán và có thể kiểm toán trong thực tế.
