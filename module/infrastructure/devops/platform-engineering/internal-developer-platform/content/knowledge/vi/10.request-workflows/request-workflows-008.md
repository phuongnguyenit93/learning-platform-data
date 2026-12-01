# Xác định khi nào có thể hủy và khi nào cần thao tác bù

Một lập trình viên dùng **Internal Developer Platform (IDP)** để cấp PostgreSQL cho một dịch vụ. Sau khi gửi yêu cầu, họ phát hiện chọn nhầm môi trường và bấm **Hủy**. Lúc đó job có thể còn ở hàng đợi, đang gọi cloud API, vừa tạo xong database, hoặc đã gắn cấu hình truy cập và đăng ký tài nguyên vào service catalog. Cùng một nút **Hủy** nhưng hành động đúng ở từng thời điểm rất khác nhau.

Nếu công việc chưa gây tác động, nền tảng có thể chặn nó bắt đầu. Nếu đã tạo tài nguyên, dừng worker không tự xóa những thay đổi đã thực hiện. Có trường hợp cần **thao tác bù (compensation)** để thu hồi quyền, xóa tài nguyên mới tạo hoặc hoàn trả quota; cũng có trường hợp không thể hoàn tác an toàn vì tài nguyên chứa dữ liệu hay đang phục vụ người khác.

Trong module **`DEVOPS_INTERNAL_DEVELOPER_PLATFORM`**, IDP là **sản phẩm nội bộ** cho phép lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai qua các **lộ trình chuẩn (golden paths)**. Chương **Quy trình yêu cầu** cần mô tả rõ lúc nào người dùng được hủy, khi nào nền tảng chỉ dừng bước tiếp theo, lúc nào phải bù các tác động đã xảy ra, và lúc nào phải chuyển sang xử lý có giám sát. Bài viết sử dụng ví dụ cấp PostgreSQL nhưng nguyên tắc áp dụng cho service catalog, template, self-service API, chính sách bảo vệ và nhiều workflow khác.

## 1. Ba khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Hủy yêu cầu (cancel request)** | Người có quyền yêu cầu không tiếp tục hoàn tất ý định đã gửi | Hủy yêu cầu đang chờ chủ ngân sách phê duyệt |
| **Dừng thực thi (stop execution)** | Ngừng khởi động bước mới, thử dừng bước đang chạy nếu kỹ thuật cho phép | Không chạy bước cấu hình network sau khi người dùng bấm Hủy |
| **Thao tác bù (compensate)** | Thực hiện một hành động mới nhằm giảm hoặc đảo ngược tác động của những bước đã thành công | Thu hồi quyền truy cập và xóa database do chính job vừa tạo |
| **Thu hồi tài nguyên (deprovision)** | Một yêu cầu mới để xóa/giải phóng tài nguyên đã được bàn giao và có vòng đời riêng | Xóa database `SUCCEEDED` theo quy trình quản lý dữ liệu |

**Hủy không đồng nghĩa hoàn tác.** Gửi tín hiệu dừng đến worker chỉ ngăn những bước mà worker còn có thể kiểm soát. Một request đã gọi cloud API có thể vẫn tạo tài nguyên dù worker bị dừng. Ngược lại, một thao tác bù như xóa database là **tác động mới**, có thể thất bại hoặc nguy hiểm, chứ không phải phép đảo ngược thời gian.

Trong phạm vi một database transaction, `ROLLBACK` có thể phục hồi các thay đổi chưa commit của **chính giao dịch đó**. Nhưng cấp hạ tầng thường đi qua cloud API, Kubernetes, IAM, secret manager và service catalog: các hệ thống này không chia sẻ một transaction nguyên tử. Vì vậy, workflow nhiều bước thường cần mô hình **Saga/compensating actions** hoặc quy trình phục hồi tiến về phía trước (*forward recovery*).

## 2. Xác định điểm quyết định theo trạng thái request

Một thiết kế tốt dựa trên **trạng thái đã ghi bền vững và tác động thực tế**, thay vì dựa vào nút nào đang được hiển thị ở portal.

| Trạng thái | Có thể nhận yêu cầu hủy? | Có cần bù? | Hành vi hợp lý |
|---|---|---|---|
| `PENDING_APPROVAL` | Thường có | Chưa có tác động cấp phát thì không | Đóng approval, vô hiệu callback, đánh dấu `CANCELLED` |
| `QUEUED`, worker chắc chắn chưa claim | Có | Có thể cần trả quota/target reservation | Cấm claim mới, giải phóng reservation và ghi `CANCELLED` |
| `RUNNING` trước bước có side effect | Có | Thường không, ngoài cleanup chuẩn bị | Đặt cờ dừng, thoát tại checkpoint an toàn |
| `RUNNING` với cloud API đang xử lý | Có thể tiếp nhận | Chưa xác định cho tới khi đối soát | Chuyển `CANCEL_REQUESTED`, xác minh kết quả provider |
| `RUNNING` đã tạo tài nguyên mới | Có thể tiếp nhận | Thường có, nếu thu hồi an toàn | Bù theo thứ tự và kiểm chứng kết quả |
| `RUNNING` đã thay đổi dữ liệu thật | Có thể bị hạn chế | Bù có thể không an toàn/không khả thi | Dừng bước mới, chuyển xử lý có thẩm quyền |
| `SUCCEEDED` | Thường không hủy request đã hoàn tất | Dùng workflow deprovision riêng | Không sửa lịch sử thành `CANCELLED` |
| `FAILED` | Không khởi động một lần hủy song song thiếu kiểm soát | Tùy side effect còn lại | Theo dõi cleanup/recovery riêng |
| `CANCEL_REQUESTED` / `CANCELLING` | Retry cùng ý định hủy là hợp lệ | Đang xác định/đang bù | Trả trạng thái hiện có, không khởi động cleanup trùng |
| `CANCELLED` | Đã kết thúc theo tiêu chí công bố | Không tự bù lần nữa | Giữ kết quả và bằng chứng; không nhận event cũ để khởi chạy lại |

Bảng chỉ là **hợp đồng tham khảo**. Với workflow có tác động quan trọng hoặc dữ liệu người dùng, tổ chức phải xác định quyền hủy, thời điểm không thể dừng, yêu cầu phê duyệt và trách nhiệm vận hành cụ thể.

### 2.1. Những điểm hủy an toàn (*safe cancellation points*)

Một workflow có thể chia thành các mốc:

- **Trước admission:** request còn đang kiểm tra input/quyền, chưa phát hành job. Client có thể bỏ thao tác; nếu đã lưu record thì cần chính sách hủy rõ.
- **Chờ phê duyệt:** chưa có job cấp phát; hủy thường chỉ vô hiệu hóa yêu cầu duyệt.
- **Đã queue, chưa chạy:** có thể ngăn worker claim bằng cập nhật trạng thái có điều kiện; reservation phải được giải phóng an toàn.
- **Giữa hai bước:** worker kiểm tra `cancellationRequested` trước khi bắt đầu bước tiếp theo.
- **Đang gọi provider:** chỉ hủy trực tiếp nếu API provider hỗ trợ và có thể xác minh kết quả. Nếu không, phải đợi/đối soát.
- **Sau một bước đã commit tác động:** phải xét phương án bù; không chỉ dừng tiến trình.
- **Sau khi bàn giao:** coi là tác vụ quản lý vòng đời hoặc thu hồi tài nguyên riêng.

Đừng định nghĩa “có thể hủy” chỉ bằng thời gian trôi qua. Hai job cùng chạy 30 giây có thể ở các điểm khác nhau: một job chưa có side effect, một job đã di chuyển dữ liệu và không thể hoàn tác.

## 3. Khi nào cần thao tác bù?

Thao tác bù cần được xem xét khi **một hoặc nhiều bước đã có side effect** mà kết quả cuối của yêu cầu không còn được tiếp tục: hủy, lỗi không thể phục hồi hoặc policy thay đổi khiến workflow phải dừng.

Một bước có thể có ba loại kết quả:

1. **Chưa thực hiện:** không có tác động, bỏ qua bù.
2. **Đã hoàn tất và bù được:** chạy một hành động mới để thu hồi tác động, với kiểm tra trước/sau và quyền thích hợp.
3. **Không chắc chắn / không bù an toàn:** đối soát hoặc chuyển xử lý thủ công; không mặc định đã thành công hay đã xóa sạch.

### 3.1. Ma trận quyết định cho bước có side effect

| Tác động đã xảy ra | Có bù tự động an toàn không? | Ví dụ cách xử lý |
|---|---|---|
| Giữ quota/target reservation chưa tiêu dùng | Thường có | Giải phóng đúng reservation ID |
| Tạo namespace trống do job sở hữu, có nhãn request | Có điều kiện | Xác minh owner/không có workload rồi xóa namespace |
| Tạo database mới, chưa có dữ liệu người dùng và chưa bàn giao | Có điều kiện | Thu hồi credential, kiểm tra thuộc request, xóa nếu policy cho phép |
| Cấp role IAM tạm thời cho service | Thường có | Thu hồi đúng grant do job tạo, không xóa các quyền có từ trước |
| Tạo một secret version mới | Có điều kiện | Vô hiệu hóa/revoke đúng version, không xóa secret dùng chung |
| Đăng ký tài nguyên mới vào catalog | Có điều kiện | Đánh dấu retired/xóa liên kết mới khi tài nguyên đã được xử lý |
| Gửi email/thông báo phê duyệt | Không thể “thu hồi việc đã đọc” | Gửi thông báo sửa đổi nếu cần, giữ audit |
| Migrate schema chứa dữ liệu thật | Thường không bảo đảm | Kế hoạch phục hồi dữ liệu/forward fix có giám sát |
| Ghi dữ liệu vào hệ thống bên ngoài không hỗ trợ đảo ngược | Không thể cam kết bù | Xử lý nghiệp vụ, đối soát và phê duyệt riêng |
| Triển khai production đã nhận lưu lượng | Rollback phiên bản có thể được, dữ liệu có thể không | Chuyển traffic/rollback có kiểm soát; đánh giá tác động dữ liệu |

**Không đồng nhất “bước có hàm undo” với “luôn có thể undo”.** Một database vừa tạo có thể đã được nhóm khác sử dụng; namespace có thể chứa workload; secret có thể đã được tiêu thụ; IAM grant có thể đã bị chỉnh bởi một quy trình khác. Trước khi bù phải kiểm tra **định danh, chủ sở hữu, phạm vi, trạng thái mới nhất và điều kiện an toàn**.

### 3.2. Bù ngược, phục hồi tiến và xử lý thủ công

**Compensation** phù hợp khi side effect có thể được đảo bằng hành động bù xác định và an toàn. Ví dụ thu hồi một quyền truy cập vừa cấp.

**Forward recovery** phù hợp khi giữ lại và hoàn tất bước còn thiếu an toàn hơn bù. Ví dụ đã cấp database đúng yêu cầu nhưng bước đăng ký catalog lỗi tạm thời: thử lại `register-catalog` có thể an toàn hơn xóa database rồi tạo lại.

**Manual remediation** phù hợp khi không thể xác định provider đã thực hiện gì, khi tài nguyên đã có dữ liệu hoặc khi tác động ảnh hưởng người dùng khác. Hệ thống cần ghi lại tài nguyên còn tồn tại, người chịu trách nhiệm, deadline xử lý và bằng chứng. Không tự động gọi thao tác xóa nguy hiểm chỉ để đạt một trạng thái đẹp trên dashboard.

## 4. Thiết kế máy trạng thái hủy và bù

Một nút “Hủy” không nên chuyển thẳng `RUNNING → CANCELLED`. Cần phân biệt **đã nhận yêu cầu hủy** với **đã dừng và xử lý tác động**.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL
    PENDING_APPROVAL --> CANCELLED: Cancel accepted, no executable job
    PENDING_APPROVAL --> QUEUED: Approved and revalidated

    QUEUED --> STOPPING: Cancel wins worker-claim race
    QUEUED --> RUNNING: Worker claims job

    RUNNING --> SUCCEEDED: Postconditions verified
    RUNNING --> FAILED: Failure needs recovery
    RUNNING --> CANCEL_REQUESTED: Authorized cancel request

    CANCEL_REQUESTED --> SUCCEEDED: Completion committed before stop
    CANCEL_REQUESTED --> STOPPING: Worker sees cancellation
    STOPPING --> CANCELLED: No side effects; reservations released
    STOPPING --> COMPENSATING: Side effects require undo
    STOPPING --> MANUAL_REMEDIATION: Cannot stop or safely compensate
    COMPENSATING --> CANCELLED: Required compensation verified
    COMPENSATING --> MANUAL_REMEDIATION: Compensation unsafe or failed

    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    MANUAL_REMEDIATION --> [*]
~~~

`MANUAL_REMEDIATION` là trạng thái minh họa cho một trường hợp cần can thiệp, có thể là trạng thái riêng hoặc `FAILED` đi kèm `cleanupStatus=NEEDS_ATTENTION`. **Đừng tự nhận đã hủy sạch** khi bước bù không hoàn tất. Đồng thời, thao tác cleanup có thể tiếp diễn sau khi kết thúc request theo một quy trình quản trị riêng; phải công bố rõ phạm vi cam kết của `CANCELLED`.

### 4.1. Bảng chuyển trạng thái có guard

| Chuyển trạng thái | Điều kiện bắt buộc | Hệ quả |
|---|---|---|
| `PENDING_APPROVAL → CANCELLED` | Request chưa được duyệt/phát job, actor có quyền hủy | Đóng approval, vô hiệu callback và giải phóng reservation liên quan |
| `QUEUED → STOPPING → CANCELLED` | Worker chưa claim; hủy thắng claim và reservation đã được thu hồi/kiểm chứng | Không có job mới được chạy; chỉ kết thúc sau cleanup |
| `RUNNING → CANCEL_REQUESTED` | Có quyền hủy, chưa terminal, request version hợp lệ | Ghi ý định hủy bền vững; không giả định worker đã dừng |
| `CANCEL_REQUESTED → STOPPING` | Worker xác nhận tín hiệu và đặt checkpoint | Dừng bước mới, xem tác động đã commit |
| `STOPPING → COMPENSATING` | Có side effect và tồn tại kế hoạch bù phù hợp | Chạy các bước bù được kiểm soát |
| `STOPPING → CANCELLED` | Chưa có side effect, cleanup chuẩn bị đã được xác minh | Hoàn tất hủy |
| `COMPENSATING → CANCELLED` | Mọi hậu điều kiện bù bắt buộc được kiểm chứng | Ghi kết quả bù và lịch sử |
| `COMPENSATING → MANUAL_REMEDIATION` | Bù không an toàn/không hoàn tất | Giữ trạng thái tác động, mở nhiệm vụ hỗ trợ |
| `CANCEL_REQUESTED → SUCCEEDED` | Thứ tự commit chứng minh hoàn tất trước khi hủy có hiệu lực | Báo kết quả thật; nếu muốn thu hồi dùng action mới |

Đội nền tảng phải kiểm thử những guard này ở **server và worker**. Chỉ ẩn nút Hủy trên portal không bảo vệ API khỏi lệnh hủy trực tiếp hoặc callback cũ.

## 5. Ví dụ xuyên suốt: cấp PostgreSQL qua golden path

Giả sử IDP thực hiện action `database.postgresql.provision` theo các bước sau:

| Thứ tự | Bước thực thi | Side effect | Thao tác bù dự kiến | Điều kiện an toàn |
|---|---|---|---|---|
| 1 | `reserve-quota` | Giữ quota/target | `release-reservation` | Đúng reservation ID; không còn job sử dụng |
| 2 | `create-database` | Tạo database | `delete-created-database` | Đúng resource ID, owner và request; chưa có dữ liệu cần giữ |
| 3 | `configure-access` | Cấp quyền truy cập | `revoke-job-grants` | Thu hồi **đúng grants được tạo bởi job** |
| 4 | `store-credential-reference` | Tạo secret version/metadata | `revoke-created-secret-version` | Version chưa bị thay/không dùng chung |
| 5 | `register-resource` | Thêm bản ghi vào catalog | `unregister-created-record` | Bản ghi do job tạo; không xóa metadata lịch sử cần audit |
| 6 | `verify-ready` | Kiểm tra database và liên kết | Không tạo side effect mới nếu chỉ đọc | Báo `SUCCEEDED` khi mọi postconditions đạt |

Thông thường, khi bù một chuỗi đã hoàn tất, cần chạy **theo thứ tự ngược các phụ thuộc**: hủy liên kết catalog thích hợp, thu hồi secret/quyền, xóa tài nguyên mới tạo nếu an toàn, rồi giải phóng reservation. Thứ tự không phải công thức cứng: ví dụ phải chặn kết nối mới trước khi xóa DB, và có thể cần giữ catalog record ở trạng thái `DECOMMISSIONING` để người vận hành còn tìm được tài nguyên trong khi cleanup.

### 5.1. Hủy khi chưa có side effect

~~~text
09:00 Client gửi request req_8001.
09:01 Request vào QUEUED, chưa được worker claim.
09:02 Người dùng gửi yêu cầu hủy.
09:02 Backend atomically chặn worker claim và ghi ý định hủy.
09:02 Worker/cleanup service giải phóng, xác minh quota reservation.
09:03 Backend ghi CANCELLED sau kiểm chứng; worker bỏ qua event cũ.
~~~

Không có database nào cần xóa. **Tác vụ thu hồi reservation** vẫn phải được thực hiện có idempotency; không để giữ quota mãi vì coi cleanup nhẹ là không quan trọng.

### 5.2. Hủy sau bước tạo database

~~~text
09:00 Job J1 bắt đầu.
09:01 Cloud nhận lệnh CreateDatabase với operation token T1.
09:02 Cloud tạo resource R1; worker ghi được resource ID.
09:03 Người dùng gửi Cancel.
09:03 API ghi CANCEL_REQUESTED; worker ngừng bước mới.
09:04 Worker kiểm tra trạng thái thực của R1 và policy xóa.
09:05 Worker thu hồi quyền/secret mới tạo nếu có, xóa R1 nếu an toàn.
09:06 Worker xác minh R1 đã bị thu hồi, quota đã được trả.
09:06 Request chuyển CANCELLED.
~~~

Nếu cloud tạo R1 nhưng worker mất phản hồi, hệ thống phải **tra cứu theo operation token/ID ổn định trước khi xóa hoặc quyết định không cần bù**. Không tự giả định “call timeout nên chưa có resource”.

### 5.3. Hủy khi database đã được bàn giao

Nếu request đã `SUCCEEDED` và database có thể đã nhận dữ liệu, một lệnh `cancel` không còn diễn đạt đúng ý định. Thay vào đó, IDP nên cung cấp **“Thu hồi PostgreSQL”** như một action riêng: kiểm tra owner, backup/retention, phụ thuộc, quyền truy cập và quy trình phê duyệt xóa. Đây là **deprovision**, không phải bù cho một request còn dang dở.

Một rollback schema hoặc rollback triển khai cũng không chắc đưa dữ liệu về trạng thái ban đầu. Trong trường hợp tác động dữ liệu thật, cần quy trình phục hồi và trách nhiệm nghiệp vụ riêng.

## 6. Saga: mô hình quản lý tác động nhiều bước

**Saga** chia workflow thành các giao dịch/bước độc lập; mỗi bước có kết quả được ghi nhận và có thể có thao tác bù tương ứng. Khi một bước thất bại hoặc có tín hiệu hủy, orchestrator quyết định **tiếp tục, retry, bù hoặc yêu cầu can thiệp**, tùy trạng thái thực tế.

~~~mermaid
flowchart TD
    A["Start: request đủ quyền và policy"] --> B["Reserve quota"]
    B --> C["Create database"]
    C --> D["Configure access and secret"]
    D --> E["Register catalog"]
    E --> F["Verify postconditions"]
    F -->|Pass| G["SUCCEEDED"]
    B -->|Failure or cancel| H["Release reservation"]
    C -->|Failure or cancel| I["Reconcile provider operation"]
    D -->|Failure or cancel| I
    E -->|Failure or cancel| I
    F -->|Failure| I
    I --> J{"Compensation safe?"}
    J -->|Yes| K["Revoke access/secret, retire catalog, delete owned DB"]
    K --> L{"Cleanup verified?"}
    L -->|Yes| H
    L -->|No| M["MANUAL_REMEDIATION + alert"]
    J -->|No / unknown| M
    H --> N["CANCELLED or FAILED with cleanup result"]
~~~

**Bù không được coi là bảo đảm nguyên tử.** Một bước bù cũng có thể bị timeout, thất bại hoặc được gọi lặp lại. Hệ thống cần ghi kết quả từng bước và đối soát tài nguyên thật.

### 6.1. Hợp đồng cho từng bước

Mỗi bước trong template nên xác định ít nhất:

| Thuộc tính | Ý nghĩa |
|---|---|
| `stepId` và `operationId` | Định danh ổn định xuyên retry |
| `forwardAction` | Tác động cần thực hiện |
| `preconditions` | Quyền, policy, trạng thái trước khi chạy |
| `sideEffectRecord` | Provider ID, owner, resource ref, phiên bản, dấu thời gian |
| `cancellableBefore` | Checkpoint cuối có thể dừng mà không cần bù |
| `compensatingAction` | Hành động bù nếu được hỗ trợ |
| `compensationPreconditions` | Điều kiện an toàn để bù (owner, không có dữ liệu, chưa bàn giao...) |
| `postconditions` | Dấu hiệu bước chính hoặc bù đã thành công |
| `retryPolicy` | Retry/backoff/jitter và giới hạn |
| `timeoutPolicy` | Khi nào phải đối soát, khi nào báo lỗi |
| `onUnsafeCompensation` | Giữ tài nguyên và chuyển xử lý có thẩm quyền |

Nếu không có `sideEffectRecord`, worker khó xác định chính xác tài nguyên do mình tạo, nhất là sau restart. Không được tìm tài nguyên chỉ theo tên do người dùng nhập rồi xóa, vì tên có thể bị trùng hoặc resource đã đổi owner.

### 6.2. Ví dụ hợp đồng YAML mang tính minh họa

~~~yaml
# Đặc tả khái niệm, không phải schema chạy trực tiếp của công cụ IDP.
action:
  id: database.postgresql.provision
  version: 1
  template: postgresql-standard-v1
  execution: asynchronous

cancelPolicy:
  authorizedRoles:
    - request-owner
    - service-owner
    - platform-operator
  allowWhen:
    - PENDING_APPROVAL
    - QUEUED
    - RUNNING
  terminalWhen:
    - SUCCEEDED
    - FAILED
    - CANCELLED
  receiptState: CANCEL_REQUESTED
  executionState: CANCELLING
  verifyCleanupBeforeCancelled: true
  onUnsafeCleanup: MANUAL_REMEDIATION

steps:
  - id: reserve-quota
    effect: quota-reservation
    compensate: release-own-reservation
    verify: reservation-released
  - id: create-database
    effect: create-resource
    operationToken: "stable-per-request-and-step"
    compensate: delete-own-new-database
    compensationGuards:
      - provider-identity-verified
      - resource-owned-by-request
      - not-handed-over
      - no-protected-user-data
    onGuardFailure: MANUAL_REMEDIATION
  - id: configure-access
    effect: create-job-scoped-grants
    compensate: revoke-only-created-grants
  - id: register-catalog
    effect: register-resource
    compensate: retire-job-created-record

observability:
  include:
    - requestId
    - jobId
    - stepId
    - operationId
    - sideEffectRef
    - compensationStatus
    - reasonCode
    - correlationId
~~~

Một triển khai thật phải chi tiết hóa cách đánh giá mỗi guard, nguồn dữ liệu đáng tin, cách xử lý thứ tự thao tác và cơ chế lưu trạng thái. Không cho client tự khai `safeToDelete=true` để vượt qua điều kiện bù.

## 7. Thiết kế API hủy: nhận lệnh không đồng nghĩa đã hoàn tất

Giả sử request `req_8001` đang `RUNNING`. Người dùng đã xác thực gửi:

~~~http
POST /v1/requests/req_8001/cancel
Authorization: Bearer <access-token>
Idempotency-Key: 3bb8cd13-d8f4-46ed-a99b-f587b3bc66b8
Content-Type: application/json

{
  "reason": "Đã chọn nhầm môi trường staging"
}
~~~

Backend kiểm tra quyền đối với **request và tài nguyên đích**, trạng thái hiện tại, quy tắc hủy và tính lũy đẳng. Nếu hợp lệ, response bất đồng bộ có thể là:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_8001
Content-Type: application/json

{
  "requestId": "req_8001",
  "status": "CANCEL_REQUESTED",
  "cancellation": {
    "status": "PENDING",
    "requestedAt": "2026-12-01T09:03:00Z"
  },
  "statusUrl": "/v1/requests/req_8001"
}
~~~

`202 Accepted` **chỉ xác nhận đã nhận yêu cầu hủy**. Portal/CLI tiếp tục truy vấn `GET /v1/requests/req_8001` để biết job dừng tới đâu, bước bù nào chạy và còn tài nguyên nào cần xử lý.

### 7.1. Ví dụ đang bù

~~~json
{
  "requestId": "req_8001",
  "status": "CANCELLING",
  "cancellation": {
    "status": "COMPENSATING",
    "currentStep": "delete-created-database",
    "completedSteps": ["revoke-access", "retire-catalog-record"],
    "updatedAt": "2026-12-01T09:05:00Z"
  },
  "cleanup": {
    "status": "IN_PROGRESS",
    "affectedResourceRefs": ["cloud://postgres/pg-8001"]
  }
}
~~~

### 7.2. Khi hủy thành công và kiểm chứng được

~~~json
{
  "requestId": "req_8001",
  "status": "CANCELLED",
  "isTerminal": true,
  "cancellation": {
    "status": "SUCCEEDED",
    "finishedAt": "2026-12-01T09:06:00Z"
  },
  "cleanup": {
    "status": "SUCCEEDED",
    "remainingResourceRefs": []
  }
}
~~~

Nếu cleanup còn tài nguyên chưa thể xóa, **không dùng payload như trên**. Trả trạng thái `MANUAL_REMEDIATION`/`FAILED` kèm `cleanup.status=NEEDS_ATTENTION`, tham chiếu tài nguyên bị ảnh hưởng và nhiệm vụ vận hành. Có thể dùng trạng thái `CANCELLED_WITH_RESIDUALS` nếu sản phẩm định nghĩa rõ, nhưng không được che giấu tác động còn lại.

### 7.3. Mã lỗi và phản hồi thường gặp

| Tình huống | HTTP tham khảo | Điều người dùng cần biết |
|---|---|---|
| Không có quyền hủy | `403 Forbidden` | Không thay đổi workflow |
| Request đã `SUCCEEDED` | `409 Conflict` | Dùng action deprovision riêng nếu muốn thu hồi |
| Request đã `CANCEL_REQUESTED` | `200` hoặc `202`, trả trạng thái hiện tại | Không tạo tiến trình hủy thứ hai |
| Request chưa bắt đầu và hủy ngay | `200` hoặc `202` theo contract | Có thể sớm thành `CANCELLED` |
| Không thể xác định trạng thái provider | `202` và trạng thái đang đối soát | Không khẳng định đã hủy xong |
| API hủy không khả dụng tạm thời | `503 Service Unavailable` | Retry cùng key, giữ request ID |
| Request ID không tồn tại/ngoài quyền xem | `404` hoặc `403` theo policy | Không rò rỉ dữ liệu service khác |

Hủy là một hành động **có side effect**, nên dùng POST hoặc endpoint theo hợp đồng có xác thực/quyền, không để `GET` bất ngờ dừng công việc. Client gửi lại cùng lệnh hủy phải được xử lý **lũy đẳng**.

## 8. Phân xử cuộc đua giữa hủy, hoàn tất và worker claim

Một lỗi phổ biến: người dùng bấm hủy đúng lúc worker đã hoàn thành, hai tiến trình cùng ghi trạng thái. Nếu backend chỉ cập nhật `status` theo `requestId`, trạng thái cuối có thể thành `CANCELLED` dù database thực tế vẫn hoạt động.

### 8.1. Sử dụng state guard và optimistic concurrency

Ví dụ SQL khi tiếp nhận hủy từ `RUNNING`:

~~~sql
UPDATE self_service_requests
SET status = 'CANCEL_REQUESTED',
    status_version = status_version + 1,
    updated_at = NOW()
WHERE request_id = :request_id
  AND status = 'RUNNING'
  AND status_version = :expected_version;
~~~

Worker muốn hoàn tất:

~~~sql
UPDATE self_service_requests
SET status = 'SUCCEEDED',
    status_version = status_version + 1,
    updated_at = NOW()
WHERE request_id = :request_id
  AND status = 'RUNNING'
  AND status_version = :expected_version;
~~~

Ứng dụng **kiểm tra số dòng thực sự được cập nhật**. Chỉ một cập nhật với cùng phiên bản có thể thắng. Nếu worker thấy status đã chuyển `CANCEL_REQUESTED`, nó phải kiểm tra trạng thái và quyết định dừng/đối soát; nếu request đã `SUCCEEDED` trước đó, lệnh hủy phải trả kết quả phù hợp, không tự sửa lịch sử.

Hủy khi `QUEUED` và worker `claim` cũng cần **cùng cơ chế phân xử**. Hệ thống không được vừa kết luận “hủy khi chưa chạy” vừa để worker bắt đầu cấp phát qua message cũ.

### 8.2. Event trùng, đến muộn và worker mất lease

- Event `CancelRequested` có thể đến **nhiều lần**; consumer kiểm tra `eventId`, status/version và cleanup state.
- Worker có thể mất lease nhưng cloud operation vẫn chạy; **mất lease không có nghĩa đã hủy provider call**.
- Một worker mới chỉ được tiếp tục compensation bằng **operation ID và side-effect ledger cũ**, không tạo bản sao tác động.
- Kết quả `ProvisionSucceeded` đến muộn phải được đối chiếu với trạng thái thực và thứ tự commit; không đẩy request `CANCELLED` trở lại `RUNNING`.
- Cần dùng outbox hoặc cơ chế tương đương để lưu chuyển trạng thái và ý định gửi sự kiện trong một ranh giới nhất quán.

## 9. Compensation cũng cần idempotency, retry và đối soát

Công việc bù thường được kích hoạt đúng lúc hệ thống đã lỗi hoặc mất kết nối. Vì vậy compensation phải được thiết kế **chịu lỗi tốt ít nhất tương đương forward workflow**.

### 9.1. Lưu vết tác động trước khi quên

Mỗi bước có side effect cần một record bền vững:

~~~yaml
# Ví dụ ghi nhận một bước đã tạo tài nguyên.
requestId: req_8001
jobId: job_9001
stepId: create-database
operationId: req_8001.create-database.v1
forwardStatus: SUCCEEDED
providerResourceRef: cloud://postgres/pg-8001
resourceOwner: billing-api
createdByRequestId: req_8001
compensation:
  action: delete-created-database
  status: PENDING
  attempt: 0
  lastErrorCode: null
~~~

Nếu worker crash **sau khi cloud tạo resource nhưng trước khi lưu kết quả**, hệ thống không thể coi `forwardStatus` còn trống là bằng chứng không có tài nguyên. Phải tìm theo **provider idempotency token, tag/identity đáng tin** rồi ghi nhận kết quả đối soát.

### 9.2. Quy tắc retry compensation

- Dùng **định danh ổn định** theo request/step/resource, không tạo operation mới mỗi lần retry.
- Chỉ retry tự động lỗi **tạm thời** như 429/503 hoặc mất mạng khi đã biết cách xác minh tác động.
- Áp dụng backoff, jitter, giới hạn số lần thử và deadline phục hồi.
- Trước thao tác xóa, xác nhận **đúng resource**, quyền sở hữu hiện tại, dữ liệu/đối tượng phụ thuộc và guardrail.
- Nếu provider trả “resource không tồn tại”, xác minh bằng cách phù hợp; khi đã chắc chắn mục tiêu bù đạt, coi bước bù là hoàn tất thay vì báo lỗi vô hạn.
- Nếu tác động không chắc chắn hoặc việc xóa có nguy cơ mất dữ liệu, chuyển `NEEDS_ATTENTION` với owner và bằng chứng, **không retry mù quáng**.

### 9.3. Compensation theo thứ tự ngược có điều kiện

Không nên xóa database trước khi ngăn client mới kết nối hoặc trước khi xác minh dữ liệu cần giữ. Một trình tự an toàn hơn có thể là:

1. Đánh dấu resource đang dọn dẹp trong catalog, không cho tạo phụ thuộc mới.
2. Ngăn truy cập mới, thu hồi **các quyền/secret do job cấp**.
3. Xác minh database mới tạo vẫn thuộc request và chưa có dữ liệu hoặc phụ thuộc được bảo vệ.
4. Xóa database nếu đủ điều kiện; kiểm chứng provider xác nhận thu hồi.
5. Cập nhật/retire catalog record theo policy, không xóa audit.
6. Hoàn trả quota/reservation, cập nhật cost/cleanup và trạng thái kết thúc.

Với tài nguyên có phụ thuộc phức tạp, **thứ tự phải xuất phát từ dependency graph và điều kiện an toàn**, không chỉ từ đảo ngược một danh sách bước kỹ thuật.

## 10. Khi nào không được bù tự động?

Phải tạm dừng và chuyển cho người có thẩm quyền khi không thể bảo đảm an toàn. Một số dấu hiệu:

| Dấu hiệu | Vì sao nguy hiểm? | Xử lý |
|---|---|---|
| Tài nguyên chứa dữ liệu người dùng | Xóa có thể gây mất dữ liệu | Giữ lại, xác định retention/backup và xin quyết định |
| Resource đã được bàn giao cho dịch vụ khác | Chủ sở hữu/phụ thuộc đã thay đổi | Kiểm tra catalog/IAM và phạm vi sử dụng |
| Provider không cho biết kết quả create | Có thể đã tạo tài nguyên nhưng chưa quan sát được | Đối soát theo operation ID, tránh create/delete mù |
| Secret đã dùng cho một hệ thống khác | Revoke có thể gây gián đoạn ngoài phạm vi request | Phân tích tác động, lập phương án thay thế |
| Migration dữ liệu không có cơ chế khôi phục | Rollback code không khôi phục dữ liệu | Kế hoạch phục hồi được chủ dữ liệu phê duyệt |
| Xóa đụng tài nguyên chia sẻ | Một hành động bù ảnh hưởng nhiều team | Chặn bù tự động và chuyển quản trị tài nguyên |
| Bằng chứng owner không đáng tin hoặc đã đổi | Có thể xóa tài nguyên không thuộc request | Không xóa; xác minh quyền/tài nguyên |
| Chính sách pháp lý/lưu giữ yêu cầu bảo toàn | Vi phạm chính sách dữ liệu | Giữ dữ liệu và xử lý theo quy trình có thẩm quyền |

**“Không bù tự động” không có nghĩa bỏ mặc.** Phải có mã request, trạng thái cleanup, người phụ trách, cảnh báo, hướng xử lý và thời gian mục tiêu. Nếu sản phẩm muốn cung cấp nút “Buộc xóa”, đó phải là một **hành động quản trị riêng**, không âm thầm bỏ qua guardrail của cancellation.

## 11. Ví dụ pseudocode cho orchestrator

~~~text
cancelRequest(requestId, authenticatedActor, idempotencyKey):
    request = authorizeCancelAndLoad(requestId, authenticatedActor)

    if request.status in [CANCELLED, CANCEL_REQUESTED, CANCELLING]:
        return currentCancellationResponse(request)

    if request.status in [SUCCEEDED, FAILED]:
        return conflict("USE_RESOURCE_LIFECYCLE_OR_RECOVERY_ACTION")

    if request.status == PENDING_APPROVAL:
        atomicallyCloseApprovalAndCancel(requestId, idempotencyKey)
        return currentCancellationResponse(requestId)

    if request.status == QUEUED:
        if markQueueCancellationBeforeClaimAtomically(requestId):
            scheduleReservationReleaseOnce(requestId)
            return currentCancellationResponse(requestId)
        # Worker có thể vừa claim: nạp lại trạng thái.

    if request.status == RUNNING:
        requestCancellationConditionally(requestId, idempotencyKey)
        signalWorkerForSafeCheckpoint(requestId)
        return accepted("CANCEL_REQUESTED")

workerAtCheckpoint(jobId):
    job = loadVerifiedJob(jobId)
    if not job.cancellationRequested:
        continueNextStep()

    stopStartingNewSideEffects()
    ledger = loadSideEffectLedger(job.requestId)

    for step in reverseDependencyOrder(ledger):
        outcome = reconcileForwardEffect(step)
        if outcome == NOT_APPLIED:
            continue
        if outcome == UNKNOWN:
            markNeedsAttention(step, "UNKNOWN_PROVIDER_OUTCOME")
            break
        if not compensationGuardsPass(step, currentTrustedContext()):
            markNeedsAttention(step, "COMPENSATION_UNSAFE")
            break
        compensateWithStableOperationId(step)
        verifyCompensationPostconditions(step)

    if allRequiredCleanupVerified(job.requestId):
        transitionConditionally(job.requestId, "CANCELLED")
    else:
        transitionToManualRemediationWithEvidence(job.requestId)
~~~

Pseudocode mô tả **logic**, không giải quyết sẵn giao dịch xuyên cloud/API. Với trạng thái `PENDING_APPROVAL` cũng phải đóng callback đúng cách; với `QUEUED` cần xử lý cuộc đua hủy/worker claim; với `RUNNING` cần đợi bước provider đang chạy ổn định hoặc xác minh kết quả trước khi bù. Hệ thống thật phải có quyền hạn, locking/CAS, unique constraint, retry, outbox, deadline và reconciliation cụ thể.

## 12. Đặt tiêu chí thành công cho việc hủy và thao tác bù

Không nên sử dụng tiêu chí “worker process đã dừng” để xác nhận `CANCELLED`. Cần **postconditions của cancellation**:

1. Không còn bước cấp phát mới được phép bắt đầu cho request đã hủy.
2. Mọi provider operation đã phát trước đó được ghi nhận hoặc đang có trạng thái đối soát rõ.
3. Các tài nguyên được tạo **chỉ bởi request** đã được thu hồi hoặc ghi rõ ngoại lệ không thể bù.
4. Quyền truy cập, secret và reservation do job tạo đã được xử lý theo kế hoạch.
5. Catalog không còn quảng bá tài nguyên chưa bàn giao như sẵn sàng cho người dùng.
6. Audit có người yêu cầu hủy, lý do, thời điểm, các bước bù, người thực thi và kết quả.
7. Trạng thái trả về cho người dùng phản ánh đúng phần đã xử lý và phần còn tồn đọng.

Nếu contract quy định `CANCELLED` nghĩa là **không còn side effect bắt buộc cần xử lý**, chỉ chuyển trạng thái này khi các kiểm chứng đó đạt. Nếu tổ chức chấp nhận một trạng thái cuối **còn dư tác động**, phải đặt tên/thể hiện rõ `remainingResources`, `cleanupStatus` và người chịu trách nhiệm.

### 12.1. Mẫu kết quả có tác động còn lại

~~~json
{
  "requestId": "req_8002",
  "status": "MANUAL_REMEDIATION",
  "cancellation": {
    "requested": true,
    "reasonCode": "COMPENSATION_UNSAFE"
  },
  "cleanup": {
    "status": "NEEDS_ATTENTION",
    "remainingResourceRefs": ["cloud://postgres/pg-8002"],
    "blockedStep": "delete-created-database",
    "reason": "Tài nguyên đã có dữ liệu cần được xem xét trước khi xóa."
  },
  "support": {
    "correlationId": "corr_8002",
    "ownerTeam": "platform-engineering"
  }
}
~~~

Thông tin nhạy cảm trong `remainingResourceRefs` phải được lọc theo quyền của người xem. `GET` nên trả trạng thái nghiệp vụ này với HTTP `200 OK` khi truy vấn thành công; không biến tình trạng cleanup thành lỗi HTTP của chính GET.

## 13. Quan sát, kiểm toán và vận hành cleanup

IDP cần theo dõi cả thời gian từ lúc bấm hủy tới lúc dừng, số bước bù và số tài nguyên còn dư.

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Tỷ lệ yêu cầu hủy theo action/template | Người dùng thường chọn nhầm ở đâu, form có gây hiểu lầm không? |
| Thời gian `CANCEL_REQUESTED → CANCELLED` p50/p95 | Hủy có mất quá lâu không? |
| Tỷ lệ hủy trước khi job chạy | Bao nhiêu yêu cầu dừng được mà chưa có side effect? |
| Tỷ lệ phải chạy compensation | Workflow tạo side effect sớm hay khó dừng ở checkpoint? |
| Tỷ lệ compensation thành công/thất bại theo step | Bước bù nào thiếu tin cậy? |
| Số request `NEEDS_ATTENTION`/quá deadline cleanup | Có tài nguyên mồ côi hoặc tồn đọng cần xử lý không? |
| Số tài nguyên còn tồn sau yêu cầu hủy | Bảo vệ quota/chi phí có hiệu quả không? |
| Số race giữa `SUCCEEDED` và `CANCEL_REQUESTED` | State guard và trải nghiệm nút hủy có rõ không? |
| Số retry/duplicate event được xử lý an toàn | Cơ chế lũy đẳng hoạt động thế nào? |
| Thời gian trung bình bù mỗi loại resource | Cần cải thiện thao tác/provider nào? |

Trong log/audit, lưu `requestId`, `jobId`, actor, action, policy/template version, transition, step ID, provider operation ID, resource ref, compensation status, timestamp và correlation ID. **Không log mật khẩu, token, khóa bí mật hoặc toàn bộ payload chưa được lọc**.

Nên có dashboard cho đội nền tảng xem request đang `CANCELLING` quá lâu, tài nguyên có `cleanupStatus=PENDING/FAILED`, compensation retry quá ngưỡng và các ngoại lệ cần con người. Cảnh báo phải đi kèm chủ sở hữu và đường truy cập sự kiện, không chỉ một dòng “cleanup failed”.

## 14. Thiết kế trải nghiệm người dùng cho hủy

**Trước khi hủy**, portal nên hiển thị tình trạng thực tế: “Chưa chạy”, “Đang cấp phát”, “Đã có tài nguyên”, “Không thể hủy bằng quy trình hiện tại”. Có thể hiển thị ảnh hưởng dự kiến như reservation sẽ được trả hoặc tài nguyên mới tạo sẽ được xem xét dọn dẹp.

**Ngay sau khi bấm Hủy**, nếu job đang chạy, phản hồi nên là:

> “Đã tiếp nhận yêu cầu hủy. Hệ thống đang kiểm tra các thay đổi đã thực hiện và sẽ dọn dẹp những tài nguyên có thể thu hồi an toàn. Bạn có thể theo dõi tiến độ bằng mã yêu cầu.”

**Khi bù đang chạy**, thể hiện bước hiện tại và lần cập nhật gần nhất. Khi kết thúc, phân biệt rõ “Đã hủy và thu hồi xong”, “Đã dừng nhưng còn tài nguyên cần xử lý”, và “Yêu cầu đã hoàn tất trước khi lệnh hủy có hiệu lực”. Không hiển thị nút “Đã hủy” khi chưa có bằng chứng.

**Với CLI/API**, hủy phải có response chứa `requestId`, trạng thái và status URL để automation poll; không bắt client gửi một yêu cầu cấp phát mới để biết tiến độ. Khi người dùng muốn xóa resource `SUCCEEDED`, gợi ý đúng **deprovision action** trong service catalog.

## 15. Kiểm thử ranh giới hủy và bù

| Trường hợp | Kết quả mong đợi | Điều cần xác minh |
|---|---|---|
| Hủy `PENDING_APPROVAL` | `CANCELLED` | Không có executable job, callback duyệt muộn bị bỏ |
| Hủy `QUEUED` trước worker claim | `CANCELLED` | Worker không tạo tài nguyên, reservation được trả |
| Hủy và worker claim cùng lúc | Chỉ một nhánh thắng guard | Không vừa báo hủy sạch vừa cấp resource |
| Hủy `RUNNING` trước side effect đầu | Dừng ở checkpoint, cleanup chuẩn bị | Không có tài nguyên mới |
| Hủy khi cloud create request đang in-flight | `CANCEL_REQUESTED` và reconcile | Không kết luận chưa có resource từ timeout |
| Cloud create thành công, callback thất lạc | Đối soát theo token/ID ổn định | Không tạo lại hoặc bỏ sót DB |
| Tài nguyên mới, trống, đúng owner | Bù nếu policy cho phép | Provider xác nhận xóa, quota đã trả |
| DB đã có dữ liệu cần bảo vệ | `MANUAL_REMEDIATION` | Không xóa tự động, có owner và cảnh báo |
| IAM grant được cấp bởi job | Thu hồi đúng grant | Quyền có từ trước không bị ảnh hưởng |
| Secret version dùng chung | Không xóa bừa | Xác minh version/phụ thuộc |
| Compensation API trả 503 | Retry có backoff | Không xóa/thu hồi nhiều đối tượng khác |
| Compensation worker crash giữa chừng | Resume từ side-effect ledger | Không chạy bù trùng |
| Người gửi không có quyền hủy | Từ chối | Request không đổi |
| `SUCCEEDED` và cancel xảy ra đồng thời | Kết quả theo CAS/version | Không ghi đè terminal state |
| Client gửi cancel hai lần cùng key | Cùng tiến trình hủy | Không có hai luồng cleanup cạnh tranh |
| Event cũ đến sau `CANCELLED` | Giữ terminal state | Không quay về `RUNNING` |
| Job `FAILED` nhưng còn DB | Cleanup/recovery riêng | Không coi là không có side effect |
| Bù catalog trước khi xóa DB bị kẹt | Catalog phản ánh trạng thái thực | Không mất dấu tài nguyên |
| Quota reservation release thất bại | Theo dõi `cleanupStatus` | Không tuyên bố giải phóng đã hoàn tất |
| Resource đã chuyển owner trong lúc chạy | Chặn xóa tự động | Không tác động nhầm tài nguyên khác |

Cần kiểm thử **cùng lúc ở API, request store, queue, worker, provider và catalog**. Các tình huống crash nên được tạo có kiểm soát tại các mốc: trước cloud call, sau cloud thành công nhưng trước khi lưu kết quả, trong compensation, và khi nhận event trùng. Đối chiếu tài nguyên thực chứ không chỉ mã HTTP.

## 16. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Bấm nút Hủy là ghi `CANCELLED` ngay | Worker/provider còn chạy và tài nguyên vẫn tồn tại | Phân biệt yêu cầu hủy, dừng, bù và xác minh |
| Chỉ gửi tín hiệu kill process | Tác động cloud đã commit không mất đi | Side-effect ledger và compensation |
| Hủy xong là xóa mọi tài nguyên theo tên | Có thể xóa nhầm dữ liệu/tài nguyên của nhóm khác | Xác minh provider ID, owner và điều kiện an toàn |
| Coi rollback database transaction là rollback cloud | Không có transaction chung | Saga, outbox, đối soát và bù |
| Chạy compensation mà không ghi trạng thái | Crash khiến không biết đã bù bước nào | Persistent compensation ledger |
| Retry xóa vô hạn khi provider timeout | Có thể tác động nhầm resource đã thay đổi | Idempotency, guard và reconciliation |
| Xóa DB sau khi đã bàn giao cho người dùng | Mất dữ liệu, vi phạm retention | Deprovision action với kiểm soát riêng |
| Coi `FAILED` là không có tài nguyên | Tài nguyên mồ côi và tăng chi phí | Ghi remainingResourceRefs và cleanupStatus |
| Không chặn callback muộn | Request hủy có thể được khởi chạy lại | State guard, version, dedup event |
| Bù bằng tài khoản quyền admin toàn hệ thống | Phạm vi tác động quá rộng | Quyền tối thiểu, giới hạn target, audit |
| Không có đường xử lý khi bù không an toàn | Request treo mãi hoặc tự động xóa bừa | Manual remediation có owner/SLO |
| Chỉ đo thời gian job thành công | Không thấy chi phí vận hành cleanup | Theo dõi cancel/compensation metrics |

## 17. Checklist trước khi công bố một action trong service catalog

Khi tạo template hoặc self-service API mới, đội nền tảng cần thống nhất:

1. Người nào có quyền hủy request ở từng trạng thái? Hủy có cần duyệt riêng không?
2. Các **checkpoint an toàn** nằm trước/sau bước nào? Có bước nào không thể ngắt?
3. Mỗi bước tạo side effect gì, ở hệ thống nào và lưu provider ID ra sao?
4. Có thao tác bù phù hợp cho từng side effect không? Guard an toàn gồm những gì?
5. Đã xác định **điểm bàn giao/commit nghiệp vụ** sau đó chỉ dùng deprovision chưa?
6. Khi provider timeout, worker đối soát trạng thái đã tạo bằng token/identity nào?
7. Bước bù có idempotency, retry, timeout và phục hồi sau crash không?
8. Quy tắc hủy/worker claim/hoàn tất có được phân xử bằng state guard/version không?
9. Nếu không thể xóa an toàn, trạng thái, người chịu trách nhiệm và phương án khắc phục là gì?
10. `CANCELLED` được chứng minh bằng postconditions nào? Cleanup còn dư có được công bố không?
11. Portal/CLI/API có thể hiện tiến độ và hướng xử lý mà không rò rỉ secret không?
12. Audit và metric có giúp tìm tài nguyên mồ côi và các bước bù lỗi không?

### Bài tập thực hành: hủy môi trường preview

IDP cung cấp action **“Tạo preview environment cho pull request”**. Workflow gồm: giữ quota, tạo namespace, triển khai workload, tạo secret version, mở private endpoint và đăng ký URL preview vào service catalog. Preview dùng dữ liệu giả và có TTL 48 giờ.

Hãy phân tích bốn tình huống:

- **A:** Người dùng hủy khi `QUEUED`, worker chưa claim. Nền tảng phải **ngăn claim và giải phóng reservation**, không chạy bước triển khai.
- **B:** Người dùng hủy sau khi tạo namespace trống nhưng chưa triển khai workload. Nền tảng xác minh namespace thuộc request, không có phụ thuộc/dữ liệu được bảo vệ; sau đó **xóa namespace và trả quota** theo policy.
- **C:** Worker mở private endpoint, rồi mất kết nối trước khi lưu ID. Nền tảng phải **đối soát endpoint theo operation ID/nhãn đáng tin**, không mặc định chưa tạo và không xóa theo tên tùy ý.
- **D:** Preview đã được service khác dùng để thử nghiệm và chứa dữ liệu được yêu cầu giữ lại. Yêu cầu hủy đến sau khi các bước cấp phát thành công. Nền tảng cần **xem xét điểm bàn giao và quy trình deprovision**, không tự xóa dữ liệu chỉ vì có một lệnh cancel.

Từ đó, hãy xây bảng `forward step → side effect → compensation → safety guard → postcondition`, thiết kế một endpoint `POST /v1/requests/{requestId}/cancel`, vẽ máy trạng thái và viết test cho cuộc đua giữa `SUCCEEDED` với `CANCEL_REQUESTED`.

**Hủy an toàn là khả năng biết chính xác có thể dừng ở đâu và còn phải xử lý điều gì.** IDP chỉ nên trả kết quả “đã hủy” sau khi đạt tiêu chí đã công bố; với tác động không thể bù, hệ thống cần bảo toàn dữ liệu, công bố trạng thái và giao việc cho đúng người chịu trách nhiệm. Nhờ vậy, lộ trình tự phục vụ vẫn nhanh và dễ dùng mà không đánh đổi an toàn tài nguyên, chi phí và trải nghiệm của đội phát triển.
