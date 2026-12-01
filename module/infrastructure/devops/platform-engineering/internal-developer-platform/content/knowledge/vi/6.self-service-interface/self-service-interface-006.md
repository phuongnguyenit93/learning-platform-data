# Phân biệt yêu cầu đã tiếp nhận, đang xử lý và tài nguyên đã sẵn sàng

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự yêu cầu dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một phần quan trọng của trải nghiệm self-service là cho người dùng biết chính xác yêu cầu đang ở đâu. Khi một API trả lời rằng yêu cầu đã được tiếp nhận, người dùng cần hiểu điều đó có nghĩa gì; khi hệ thống đang xử lý, họ cần biết bước hiện tại và việc gì đang chờ; khi tài nguyên đã sẵn sàng, họ cần biết điều kiện nào đã được kiểm tra và cách bắt đầu sử dụng.

Ba trạng thái **đã tiếp nhận**, **đang xử lý** và **đã sẵn sàng** thường xuất hiện trong cùng một hành trình, nhưng chúng mô tả những sự kiện khác nhau. Tiếp nhận xác nhận nền tảng đã ghi nhận yêu cầu. Đang xử lý cho biết một operation đang thực hiện các bước cần thiết. Sẵn sàng xác nhận tài nguyên đã được cấp phát và vượt qua các kiểm tra để có thể sử dụng theo hợp đồng. Nếu giao diện dùng lẫn các trạng thái này, developer có thể tưởng tài nguyên đã tồn tại khi hệ thống mới chỉ nhận được yêu cầu, hoặc không biết phải chờ, bổ sung thông tin hay xử lý lỗi.

## Vì sao cần phân biệt trạng thái?

Một yêu cầu tạo môi trường có thể đi qua xác thực, kiểm tra quyền, quota, phê duyệt, cấp compute, cấu hình mạng, tạo storage, kiểm tra kết nối và công bố endpoint. Các bước này có thể mất vài giây hoặc nhiều phút, thậm chí cần chờ một nhóm khác. API thường không thể giữ kết nối mở cho đến khi mọi bước hoàn tất.

Nếu hệ thống trả về một thông báo chung như “Success” ngay khi ghi nhận yêu cầu, người dùng có thể bắt đầu triển khai ứng dụng trước khi network hoặc storage sẵn sàng. Nếu giao diện chỉ hiện “Processing” trong suốt thời gian dài, người dùng không biết operation đang chạy bình thường, chờ phê duyệt hay bị mắc kẹt. Nếu tài nguyên được đánh dấu “Ready” ngay sau khi provider API trả thành công, lỗi DNS, quyền truy cập hoặc cấu hình chưa hoàn tất có thể chỉ được phát hiện khi ứng dụng bắt đầu sử dụng.

Phân biệt trạng thái giúp:

- **Đặt kỳ vọng chính xác:** người dùng biết yêu cầu đã được ghi nhận hay tài nguyên thực sự có thể dùng.
- **Hiển thị tiến độ có ý nghĩa:** giao diện cho biết bước đang chạy, đang chờ ai hoặc cần người dùng làm gì.
- **Tránh thao tác sai thời điểm:** developer không triển khai phụ thuộc vào tài nguyên chưa sẵn sàng.
- **Xử lý lỗi đúng cách:** lỗi xác thực, phê duyệt, cấp phát và xác minh có hành động khắc phục khác nhau.
- **Theo dõi vận hành:** đội nền tảng đo được thời gian tiếp nhận, thời gian xử lý, thời gian chờ và thời gian đạt trạng thái sẵn sàng.
- **Tạo khả năng truy vết:** một mã yêu cầu liên kết được giao diện, operation, controller và tài nguyên thực tế.

## Ba khái niệm cần tách biệt

### Yêu cầu đã được tiếp nhận (Request accepted)

Yêu cầu được xem là đã tiếp nhận khi API hoặc cổng self-service đã xác thực request ở mức cần thiết, kiểm tra cấu trúc cơ bản, ghi nhận yêu cầu và cấp một định danh để theo dõi. Hệ thống đã nhận trách nhiệm xử lý hoặc đưa yêu cầu vào hàng đợi.

Tiếp nhận không nhất thiết có nghĩa yêu cầu đã được phê duyệt, đã qua toàn bộ policy, đã bắt đầu cấp phát hay chắc chắn sẽ thành công. Một yêu cầu có thể được tiếp nhận rồi chuyển sang chờ phê duyệt, chờ quota, hoặc bị từ chối ở bước đánh giá chính sách. Vì vậy, giao diện cần phân biệt “đã nhận” với “đã chấp thuận” nếu quy trình có một quyết định phê duyệt riêng.

Một phản hồi HTTP 202 Accepted thường phù hợp với operation bất đồng bộ: máy chủ đã chấp nhận yêu cầu để xử lý, nhưng kết quả chưa hoàn tất. Phản hồi nên trả mã yêu cầu hoặc operation ID, trạng thái hiện tại và URL hoặc cơ chế để truy vấn tiến độ. 202 không khẳng định tài nguyên đã được tạo.

Ví dụ:

~~~http
HTTP/1.1 202 Accepted
Location: /platform/operations/op-82d1
Content-Type: application/json
~~~

~~~json
{
  "requestId": "req-82d1",
  "operationId": "op-82d1",
  "status": "ACCEPTED",
  "message": "Yêu cầu đã được ghi nhận và đang chờ xử lý.",
  "statusUrl": "/platform/operations/op-82d1"
}
~~~

Ví dụ này chỉ minh họa một hợp đồng API. Tên trường và URL thực tế phụ thuộc vào thiết kế nền tảng.

### Operation đang xử lý (Operation processing)

Sau khi tiếp nhận, một operation điều phối các công việc để thực hiện yêu cầu. Operation có thể kiểm tra policy, đợi phê duyệt, gọi module IaC, tạo tài nguyên trên provider, cấu hình DNS, gắn volume, cập nhật GitOps hoặc xác minh kết quả.

Operation có vòng đời riêng với yêu cầu và tài nguyên. Một yêu cầu có thể tạo nhiều operation con; một operation có thể tác động đến nhiều tài nguyên. Ví dụ, yêu cầu tạo môi trường có thể khởi chạy các operation tạo network, database và compute theo quan hệ phụ thuộc. Trạng thái operation phản ánh tiến trình thực thi, còn trạng thái tài nguyên phản ánh tình trạng hiện tại của đối tượng được quản lý.

Trong giai đoạn này, trạng thái có thể là QUEUED, VALIDATING, WAITING_FOR_APPROVAL, PROVISIONING, CONFIGURING, VERIFYING hoặc một trạng thái tương đương. Các tên cần được định nghĩa nhất quán để giao diện và API không diễn giải khác nhau.

### Tài nguyên đã sẵn sàng (Resource ready)

Tài nguyên chỉ nên được đánh dấu sẵn sàng khi nền tảng xác nhận các điều kiện trong hợp đồng đã đạt. Tùy loại tài nguyên, điều đó có thể gồm:

- Tài nguyên vật lý hoặc dịch vụ được quản lý đã tồn tại và có định danh.
- Cấu hình yêu cầu đã được áp dụng, chẳng hạn kích thước, profile, network policy hoặc mã hóa.
- Các phụ thuộc bắt buộc đã sẵn sàng.
- Endpoint hoặc thông tin định tuyến đã được công bố và có thể phân giải.
- Kiểm tra kết nối, quyền truy cập hoặc health check phù hợp đã thành công.
- Các điều kiện bắt buộc về backup, encryption hoặc policy đã được xác minh.

“Ready” cần được định nghĩa theo capability. Một bucket object storage có thể sẵn sàng khi được tạo, policy truy cập được áp dụng và endpoint sử dụng được. Một database có thể cần thêm kiểm tra kết nối, trạng thái replica và backup policy. Một môi trường ứng dụng có thể cần cả compute, network, storage và rollout workload đạt tiêu chí.

Không nên dùng trạng thái sẵn sàng của hạ tầng để khẳng định ứng dụng đã khỏe mạnh nếu nền tảng chưa kiểm tra ứng dụng. Có thể biểu diễn riêng InfrastructureReady, DeploymentSynced và WorkloadHealthy, sau đó tổng hợp theo mục tiêu mà người dùng yêu cầu.

## Tách trạng thái request, operation và resource

Ba đối tượng này có quan hệ với nhau nhưng không đồng nhất:

| Đối tượng | Trả lời câu hỏi | Định danh | Ví dụ trạng thái |
| --- | --- | --- | --- |
| Request | Người dùng đã gửi yêu cầu gì và yêu cầu đó được tiếp nhận ra sao? | requestId | ACCEPTED, REJECTED, CANCELLED |
| Operation | Công việc thực thi yêu cầu đang ở bước nào? | operationId | QUEUED, RUNNING, WAITING, SUCCEEDED, FAILED |
| Resource | Tài nguyên hiện tại có tình trạng gì? | resourceId hoặc logical resource ID | PENDING, READY, DEGRADED, DELETING, DELETED |

Ví dụ, request req-82d1 có thể được tiếp nhận và tạo operation op-82d1. Operation này tạo ba resource: network-17, database-42 và runtime-09. Network có thể đã Ready trong khi database đang Provisioning và runtime đang chờ database. Request tổng thể vẫn chưa hoàn tất.

Một mô hình dữ liệu rõ ràng giúp tránh việc ghi đè một trạng thái lên nhiều đối tượng. Khi một operation thành công, tài nguyên có thể vẫn chuyển sang DEGRADED sau này nếu health check thất bại. Khi tài nguyên đã Ready, operation tạo ban đầu vẫn giữ kết quả SUCCEEDED; một operation cập nhật mới sẽ theo dõi thay đổi tiếp theo.

## Mô hình trạng thái cho operation

Một state machine điển hình:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> VALIDATING
    VALIDATING --> WAITING_FOR_APPROVAL
    VALIDATING --> PROVISIONING
    WAITING_FOR_APPROVAL --> PROVISIONING: approved
    WAITING_FOR_APPROVAL --> REJECTED: denied
    PROVISIONING --> CONFIGURING
    CONFIGURING --> VERIFYING
    VERIFYING --> SUCCEEDED
    VALIDATING --> FAILED
    PROVISIONING --> FAILED
    CONFIGURING --> FAILED
    VERIFYING --> FAILED
    QUEUED --> CANCELLED
    WAITING_FOR_APPROVAL --> CANCELLED
    FAILED --> RETRYING
    RETRYING --> PROVISIONING
    SUCCEEDED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
~~~

Đây là mô hình tham khảo. Hệ thống có thể dùng các trạng thái khác, nhưng cần xác định rõ trạng thái nào là trạng thái trung gian, trạng thái kết thúc và điều kiện chuyển tiếp. Một số operation không cần phê duyệt sẽ đi từ VALIDATING thẳng sang PROVISIONING. Một operation có thể có bước chờ quota hoặc chờ phụ thuộc khác.

| Trạng thái operation | Ý nghĩa | Thông tin giao diện nên hiển thị |
| --- | --- | --- |
| ACCEPTED | Request đã được ghi nhận | Mã yêu cầu, thời điểm tiếp nhận, liên kết theo dõi |
| QUEUED | Đang chờ worker hoặc slot xử lý | Đang chờ hệ thống xử lý; không hứa thời gian nếu chưa có dữ liệu |
| VALIDATING | Kiểm tra schema, quyền, quota và policy | Đang kiểm tra yêu cầu |
| WAITING_FOR_APPROVAL | Chờ người có thẩm quyền quyết định | Lý do, nhóm hoặc vai trò phê duyệt và hành động cần thiết |
| PROVISIONING | Đang tạo hoặc thay đổi tài nguyên | Loại tài nguyên hoặc bước đang thực hiện |
| CONFIGURING | Đang áp dụng cấu hình và liên kết phụ thuộc | Đang cấu hình kết nối, quyền hoặc metadata |
| VERIFYING | Đang kiểm tra điều kiện sẵn sàng | Các kiểm tra đã đạt và còn đang chạy |
| SUCCEEDED | Operation hoàn tất theo mục tiêu | Kết quả, tài nguyên liên quan và thời điểm hoàn tất |
| FAILED | Operation thất bại | Mã lỗi, nguyên nhân, bước lỗi và hướng xử lý |
| CANCELLED | Operation được hủy | Ai hủy, thời điểm và tài nguyên đã tạo được xử lý ra sao |
| RETRYING | Hệ thống đang thử lại một bước an toàn | Lý do retry và số lần thử nếu hữu ích |

Trạng thái WAITING_FOR_APPROVAL hoặc WAITING_FOR_QUOTA vẫn là operation chưa hoàn tất, nhưng không nhất thiết đang tiêu thụ worker. Giao diện nên nói rõ điều kiện chờ để người dùng không nghĩ hệ thống bị treo.

## Mô hình trạng thái cho resource

Resource có vòng đời dài hơn operation tạo ra nó. Một mô hình đơn giản có thể gồm:

| Trạng thái resource | Ý nghĩa |
| --- | --- |
| PENDING | Đã có bản ghi logic hoặc yêu cầu tạo, chưa có tài nguyên dùng được |
| PROVISIONING | Provider hoặc controller đang tạo tài nguyên |
| CONFIGURING | Tài nguyên tồn tại nhưng cấu hình hoặc phụ thuộc chưa hoàn tất |
| READY | Các điều kiện sẵn sàng theo hợp đồng đã được xác minh |
| DEGRADED | Tài nguyên còn tồn tại nhưng một hoặc nhiều điều kiện sức khỏe không đạt |
| UPDATING | Đang áp dụng thay đổi |
| DELETING | Đang thu hồi tài nguyên |
| DELETED | Tài nguyên đã được thu hồi theo chính sách |
| ERROR | Tài nguyên ở trạng thái lỗi cần can thiệp hoặc xử lý riêng |

Resource có thể chuyển từ READY sang DEGRADED mà không cần tạo lại request ban đầu. Ví dụ, database đã sẵn sàng nhưng replica bị lỗi. Đây là lý do trạng thái resource phải được theo dõi liên tục, không chỉ ghi lại kết quả provisioning ban đầu.

Với một yêu cầu tạo nhiều resource, giao diện nên hiển thị trạng thái từng resource và trạng thái tổng hợp. Trạng thái tổng hợp chỉ được đánh dấu Ready khi tất cả điều kiện bắt buộc của yêu cầu đã đạt. Nếu một resource tùy chọn chưa sẵn sàng, nền tảng cần thể hiện rõ nó có nằm trong tiêu chí hoàn tất hay không.

## Quy tắc chuyển trạng thái và điều kiện Ready

Mỗi trạng thái cần có định nghĩa có thể kiểm tra, tránh để trạng thái chỉ là chuỗi do từng thành phần tự đặt.

**Tiếp nhận:** request đã vượt qua các kiểm tra cần thiết để ghi nhận, được lưu bền vững và có request ID. Nếu chỉ mới nhận được byte từ client nhưng chưa lưu được yêu cầu, không nên hiển thị đã tiếp nhận.

**Bắt đầu xử lý:** operation đã được đưa vào hệ thống điều phối hoặc worker đã nhận việc. Có thể có khoảng chờ giữa accepted và processing. Nếu có, cần thể hiện rõ queue time.

**Chờ:** operation không thể tiếp tục cho đến khi có điều kiện bên ngoài, như phê duyệt, quota, thông tin bổ sung hoặc dependency. Trạng thái chờ cần có reason code và chủ thể có thể hành động.

**Thực thi:** hệ thống gọi provider API, IaC workflow hoặc controller. Trạng thái cần được cập nhật từ kết quả thực thi thực tế, không chỉ dựa trên việc gửi request thành công.

**Xác minh:** nền tảng kiểm tra thuộc tính cần thiết. Có thể bao gồm API health, endpoint resolution, connectivity, policy compliance, encryption, backup hoặc workload health tùy loại resource.

**Sẵn sàng:** toàn bộ điều kiện bắt buộc trong readiness contract đã đạt và bằng chứng kiểm tra được ghi nhận. Nếu kiểm tra thất bại, resource không được đánh dấu Ready chỉ vì provider trả mã thành công.

Một readiness contract có thể được mô tả như sau:

| Loại tài nguyên | Điều kiện sẵn sàng ví dụ |
| --- | --- |
| Compute workload | Instance/pod được tạo, trạng thái chạy, cấu hình CPU/bộ nhớ áp dụng, health check đạt |
| Network endpoint | Route và policy được áp dụng, DNS phân giải, kết nối từ phạm vi được phép thành công |
| Database | Instance sẵn sàng, endpoint hoạt động, quyền truy cập được cấu hình, encryption và backup policy được xác minh |
| Object storage | Bucket/container tồn tại, encryption và access policy được áp dụng, API truy cập được theo quyền |
| Môi trường dịch vụ | Các resource bắt buộc Ready, workload được triển khai và kiểm tra tổng thể đạt tiêu chí đã công bố |

Điều kiện phải phù hợp với lời hứa của profile. Không nên đưa một kiểm tra tùy chọn vào tiêu chí Ready nếu nó không phải cam kết của capability; cũng không được bỏ qua một kiểm tra bắt buộc để làm trạng thái chuyển nhanh hơn.

## Thiết kế API cho operation bất đồng bộ

Một API self-service thường nhận yêu cầu, lưu request và khởi chạy operation bất đồng bộ. Một hợp đồng tối thiểu cần có:

- Request ID hoặc resource logical ID để tham chiếu yêu cầu.
- Operation ID để theo dõi lần thực thi.
- Trạng thái hiện tại và thời điểm cập nhật.
- URL truy vấn operation hoặc cách nhận sự kiện.
- Kết quả hoặc lỗi có cấu trúc khi operation kết thúc.
- Cơ chế idempotency để gửi lại request sau timeout mà không tạo tài nguyên trùng.

Ví dụ API tạo môi trường:

~~~http
POST /platform/environments
Idempotency-Key: 7d7e5b1a-2c9e-4c2f-9e31-2c3c2f4a0012
Content-Type: application/json
~~~

~~~json
{
  "service": "order-api",
  "environment": "staging",
  "resourceProfile": "standard",
  "networkExposure": "internal"
}
~~~

Phản hồi tiếp nhận:

~~~http
HTTP/1.1 202 Accepted
Location: /platform/operations/op-82d1
Retry-After: 5
Content-Type: application/json
~~~

~~~json
{
  "requestId": "req-82d1",
  "operationId": "op-82d1",
  "status": "ACCEPTED",
  "submittedAt": "2026-12-01T09:00:00+07:00",
  "statusUrl": "/platform/operations/op-82d1"
}
~~~

Client truy vấn:

~~~http
GET /platform/operations/op-82d1
~~~

Phản hồi trong lúc xử lý:

~~~json
{
  "operationId": "op-82d1",
  "status": "PROVISIONING",
  "currentStep": "create-database",
  "updatedAt": "2026-12-01T09:02:30+07:00",
  "resources": [
    {
      "logicalId": "network-order-api",
      "status": "READY"
    },
    {
      "logicalId": "database-order-api",
      "status": "PROVISIONING"
    }
  ]
}
~~~

Phản hồi khi hoàn tất:

~~~json
{
  "operationId": "op-82d1",
  "status": "SUCCEEDED",
  "completedAt": "2026-12-01T09:08:10+07:00",
  "resource": {
    "id": "env-491",
    "status": "READY",
    "endpoint": "order-api.staging.internal.example"
  }
}
~~~

Các payload trên là ví dụ minh họa. Thời gian, ID và endpoint không phải dữ liệu của hệ thống thật. API thực tế cần quy định rõ schema, quyền truy cập, thời gian lưu operation, lỗi và tương thích phiên bản.

Nếu operation kết thúc thất bại, API nên trả mã lỗi ổn định, bước thất bại, thông tin có thể chia sẻ an toàn và hành động khắc phục. Không nên trả stack trace, credential, token hoặc thông tin nội bộ nhạy cảm cho client.

## Cập nhật trạng thái cho giao diện

Giao diện có thể dùng polling, server-sent events, webhook hoặc WebSocket tùy môi trường. Cách chọn phụ thuộc vào độ trễ mong muốn, số lượng client và hạ tầng vận hành.

**Polling** đơn giản: client gọi endpoint trạng thái theo khoảng thời gian. Dùng Retry-After hoặc backoff để tránh truy vấn quá dày. Khi operation chạy lâu, có thể tăng khoảng polling; khi đã kết thúc, client dừng polling.

**Server-sent events (SSE)** phù hợp khi server cần đẩy trạng thái một chiều đến trình duyệt. Client mở một kết nối và nhận sự kiện như operation.updated hoặc resource.ready. Cần hỗ trợ reconnect và event ID để client tiếp tục từ sự kiện cuối đã nhận.

**Webhook** phù hợp khi hệ thống khác cần nhận sự kiện. Webhook cần chữ ký, xác thực, retry có giới hạn, chống xử lý trùng và cơ chế xem lại trạng thái hiện tại vì sự kiện có thể đến trễ hoặc mất.

**WebSocket** có thể dùng khi cần trao đổi hai chiều liên tục, nhưng thường phức tạp hơn nhu cầu hiển thị tiến độ provisioning. Không nên chọn chỉ vì muốn giao diện trông thời gian thực.

Dù dùng phương thức nào, trạng thái truy vấn phải là nguồn xác nhận cuối cùng. Sự kiện chỉ là thông báo thay đổi; client có thể bỏ lỡ sự kiện, nhận trùng hoặc nhận sai thứ tự. Khi reconnect, client cần truy vấn lại operation để đồng bộ.

## Nội dung giao diện theo từng trạng thái

Trạng thái cần được trình bày bằng ngôn ngữ hướng hành động. Người dùng cần biết điều gì đã xảy ra, điều gì đang xảy ra, họ có cần làm gì và khi nào nên kiểm tra lại.

| Trạng thái | Thông điệp gợi ý | Hành động người dùng |
| --- | --- | --- |
| Đã tiếp nhận | “Yêu cầu đã được ghi nhận. Mã theo dõi: req-82d1.” | Mở chi tiết hoặc rời trang; có thể quay lại theo dõi |
| Đang xếp hàng | “Yêu cầu đang chờ hệ thống xử lý.” | Chờ; không gửi lại cùng yêu cầu |
| Đang kiểm tra | “Đang kiểm tra quyền, quota và chính sách.” | Chờ hoặc bổ sung dữ liệu nếu hệ thống yêu cầu |
| Chờ phê duyệt | “Yêu cầu đang chờ owner môi trường xác nhận.” | Xem người phê duyệt hoặc gửi nhắc theo quyền |
| Đang cấp phát | “Đang tạo network và database.” | Theo dõi tiến độ |
| Đang xác minh | “Tài nguyên đã được tạo; đang kiểm tra kết nối và cấu hình.” | Chờ kết quả kiểm tra |
| Đã sẵn sàng | “Môi trường đã sẵn sàng. Endpoint: …” | Mở hướng dẫn, kết nối hoặc triển khai ứng dụng |
| Thất bại | “Không thể tạo database vì quota đã hết.” | Xem chi tiết, sửa yêu cầu hoặc yêu cầu hỗ trợ |
| Đã hủy | “Yêu cầu đã được hủy. Hai tài nguyên tạm thời đã được thu hồi.” | Xem kết quả thu hồi hoặc tạo yêu cầu mới |

Một trang trạng thái hữu ích nên hiển thị:

- Tên dịch vụ, môi trường, người sở hữu và thời điểm gửi yêu cầu.
- Request ID và operation ID có thể sao chép.
- Trạng thái hiện tại, thời điểm cập nhật gần nhất và bước đang thực hiện.
- Các bước đã hoàn thành, bước đang chạy và bước đang chờ.
- Tài nguyên con cùng trạng thái riêng của từng tài nguyên.
- Lý do chờ hoặc lỗi, owner chịu trách nhiệm và hành động tiếp theo.
- Liên kết đến log, pipeline, IaC run hoặc tài liệu liên quan theo quyền truy cập.
- Endpoint và hướng dẫn sử dụng chỉ khi tài nguyên đã vượt qua điều kiện Ready.

Nếu có phần trăm tiến độ, cần tính từ các bước có trọng số và thời lượng tương đối ổn định. Không nên hiển thị 90% chỉ vì đã hoàn thành chín trên mười bước nếu bước cuối có thể kéo dài hơn tất cả bước trước. Khi không thể ước tính đáng tin cậy, hiển thị tên bước và trạng thái sẽ trung thực hơn một con số phần trăm giả chính xác.

## Thời gian dự kiến và thông báo chậm

Thời gian dự kiến (ETA) có thể giúp người dùng lập kế hoạch, nhưng chỉ nên hiển thị khi có dữ liệu lịch sử đủ tốt cho loại yêu cầu và điều kiện tương tự. ETA nên là khoảng thời gian hoặc phân vị, có thời điểm cập nhật và giải thích rằng nó có thể thay đổi khi gặp phụ thuộc.

Nếu operation vượt ngưỡng thời gian mục tiêu, hệ thống nên xác định bước bị chậm và phát tín hiệu. Ví dụ, operation chờ phê duyệt lâu cần thông báo owner hoặc người yêu cầu theo chính sách; operation provisioning bị kẹt cần cảnh báo đội nền tảng. Không nên liên tục gửi thông báo “đang xử lý” nếu không có thay đổi hoặc hành động mới.

Giao diện nên phân biệt:

- **Đang chạy:** có tiến triển hoặc worker đang thực thi.
- **Đang chờ:** phụ thuộc bên ngoài hoặc điều kiện chưa đạt.
- **Chậm hơn mục tiêu:** vượt ngưỡng vận hành đã công bố.
- **Có lỗi cần hành động:** operation không thể tự tiếp tục.

Thời gian mục tiêu là chỉ số vận hành, không phải lời hứa tuyệt đối nếu chưa có cam kết dịch vụ. Khi công bố SLA hoặc SLO, cần định nghĩa điểm bắt đầu, điểm kết thúc, các trường hợp loại trừ và cách đo.

## Lỗi, retry và tính lặp an toàn

Một client có thể timeout sau khi gửi yêu cầu dù server đã ghi nhận thành công. Nếu người dùng bấm gửi lại, hệ thống có nguy cơ tạo hai môi trường. Vì vậy, API cần idempotency key hoặc logical resource ID ổn định để nhận diện yêu cầu lặp.

Retry phải dựa trên loại lỗi:

- **Lỗi tạm thời:** throttling, lỗi mạng hoặc dịch vụ phụ thuộc không sẵn sàng có thể được retry với backoff và giới hạn.
- **Lỗi đầu vào:** schema sai hoặc thiếu trường cần người dùng sửa; retry cùng payload sẽ không giúp ích.
- **Lỗi quyền/policy:** cần thay đổi quyền hoặc yêu cầu phê duyệt hợp lệ; không tự thử lại liên tục.
- **Lỗi quota/capacity:** có thể chờ, chọn profile/vùng khác hoặc yêu cầu tăng quota theo quy trình.
- **Lỗi một phần:** cần đọc trạng thái resource đã tạo trước khi tiếp tục hoặc bù trừ.

Nút “Thử lại” trong giao diện cần làm rõ nó khởi chạy lại operation hiện tại, tiếp tục từ bước an toàn hay tạo request mới. Nếu operation đã thành công, gửi lại cùng idempotency key nên trả lại kết quả đã có hoặc tham chiếu resource hiện tại thay vì tạo bản sao.

Khi hủy operation, nền tảng phải xác định bước nào có thể dừng, tài nguyên nào đã được tạo và cách thu hồi. Hủy một yêu cầu đang tạo database không đồng nghĩa database đã bị xóa. Giao diện chỉ nên thông báo “đã hủy” khi trạng thái operation và việc xử lý tài nguyên theo chính sách đã được xác nhận.

## Ví dụ hành trình hoàn chỉnh

Giả sử developer yêu cầu môi trường staging cho dịch vụ order-api. IDP nhận request, tạo operation và cấp ID. Giao diện ban đầu hiển thị “Đã tiếp nhận”. Operation vào hàng đợi, kiểm tra owner, quota và policy. Khi các kiểm tra đạt, hệ thống bắt đầu tạo network, database và runtime. Network sẵn sàng trước; database vẫn provisioning; runtime chờ database. Giao diện hiển thị trạng thái riêng của từng resource và không báo toàn bộ môi trường Ready.

Khi database được tạo, nền tảng áp dụng quyền, encryption và backup policy rồi kiểm tra kết nối. Runtime được triển khai sau khi các dependency bắt buộc sẵn sàng. Cuối cùng, nền tảng kiểm tra DNS, kết nối nội bộ và health check của workload. Khi mọi điều kiện trong readiness contract đạt, operation chuyển SUCCEEDED, resource môi trường chuyển READY và IDP công bố endpoint cùng hướng dẫn sử dụng.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant I as IDP API
    participant O as Operation worker
    participant P as Provider / IaC
    participant V as Verifier
    D->>I: POST yêu cầu môi trường
    I->>I: Xác thực, lưu request
    I-->>D: 202 Accepted + operationId
    I->>O: Đưa operation vào hàng đợi
    O->>O: Validate, policy, quota
    O->>P: Tạo network, database, runtime
    P-->>O: Tài nguyên được cấp phát
    O->>V: Kiểm tra cấu hình và kết nối
    V-->>O: Readiness checks passed
    O->>I: Operation SUCCEEDED, resource READY
    I-->>D: Thông báo + endpoint + hướng dẫn
~~~

Nếu bước kiểm tra kết nối thất bại, operation có thể chuyển FAILED hoặc sang trạng thái xử lý lại theo chính sách. Resource đã tạo cần được giữ lại để điều tra hoặc thu hồi an toàn. Giao diện phải nói rõ tài nguyên nào đã tồn tại, bước nào lỗi và ai có thể xử lý.

## Đo chất lượng trải nghiệm trạng thái

Đội nền tảng cần đo cả tốc độ xử lý lẫn độ rõ ràng của thông tin mà người dùng nhận được:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Time to acknowledge | Thời gian từ khi gửi đến khi request được ghi nhận và có ID |
| Queue time | Thời gian operation chờ worker hoặc phụ thuộc |
| Processing time | Thời gian thực thi các bước chủ động |
| Time to Ready | Thời gian từ yêu cầu đến khi tài nguyên vượt qua readiness contract |
| Ready success rate | Tỷ lệ yêu cầu đạt Ready trong cửa sổ mục tiêu |
| First-attempt success | Tỷ lệ operation hoàn tất không cần retry hoặc can thiệp |
| Stale operation rate | Tỷ lệ operation không cập nhật trạng thái quá ngưỡng |
| Time in waiting states | Thời gian chờ theo lý do như approval, quota hoặc dependency |
| False-ready rate | Tỷ lệ tài nguyên được báo Ready nhưng kiểm tra sử dụng sau đó thất bại |
| Manual intervention rate | Tỷ lệ yêu cầu cần người vận hành can thiệp |

Các chỉ số cần được phân đoạn theo loại tài nguyên, profile, môi trường và mức độ phức tạp. P50 và P90 của Time to Ready cho biết trải nghiệm điển hình và các trường hợp chậm. Time to acknowledge có thể rất thấp trong khi Time to Ready vẫn cao; hai chỉ số không được dùng thay thế cho nhau.

Nên theo dõi false-ready đặc biệt cẩn thận. Đây là tín hiệu cho thấy readiness contract hoặc quy trình xác minh chưa phản ánh đúng cách người dùng sử dụng tài nguyên. Nếu tỷ lệ này cao, cần cải thiện kiểm tra sau cấp phát thay vì chỉ tối ưu thời gian chuyển trạng thái.

## Các lỗi thiết kế thường gặp

- **Đánh đồng 202 Accepted với thành công:** API đã nhận request nhưng giao diện nói tài nguyên đã sẵn sàng.
- **Chỉ có một trạng thái cho toàn bộ hệ thống:** không phân biệt request, operation và resource.
- **Đánh dấu Ready khi provider API trả thành công:** chưa kiểm tra cấu hình, phụ thuộc hoặc khả năng sử dụng.
- **Không công bố lý do chờ:** người dùng không biết đang chờ phê duyệt, quota hay worker.
- **Hiển thị phần trăm tiến độ không có cơ sở:** tạo kỳ vọng sai về thời gian còn lại.
- **Không có request ID hoặc operation ID:** hỗ trợ và truy vết phải dựa vào tên dịch vụ hoặc thời điểm gần đúng.
- **Polling quá dày:** tạo tải không cần thiết lên API và làm tăng chi phí vận hành.
- **Chỉ dựa vào sự kiện đẩy:** client mất kết nối có thể bỏ lỡ trạng thái cuối cùng.
- **Retry không idempotent:** một lần bấm lại có thể tạo thêm tài nguyên.
- **Hủy nhưng không xử lý resource:** operation dừng nhưng tài nguyên một phần bị bỏ lại không có owner.
- **Không phân biệt Infrastructure Ready và Workload Healthy:** hạ tầng sẵn sàng bị hiểu nhầm là ứng dụng đã hoạt động tốt.

## Checklist thiết kế trạng thái self-service

Khi thiết kế một API hoặc giao diện theo dõi yêu cầu, hãy xác nhận:

1. Request có được lưu bền vững và cấp request ID ngay khi được tiếp nhận không?
2. API có nói rõ ACCEPTED chỉ xác nhận đã nhận yêu cầu không?
3. Operation có ID, state machine, thời điểm cập nhật và reason code không?
4. Trạng thái chờ có chỉ ra phụ thuộc hoặc người cần hành động không?
5. Resource có định danh và trạng thái riêng với operation không?
6. Readiness contract có quy định điều kiện kiểm tra theo từng capability không?
7. READY có dựa trên bằng chứng xác minh thực tế không?
8. Giao diện có hiển thị resource con, lỗi, bước tiếp theo và endpoint đúng thời điểm không?
9. Polling hoặc event có hỗ trợ reconnect, đồng bộ lại và chống xử lý trùng không?
10. Retry, cancel và timeout có xử lý an toàn tài nguyên được tạo một phần không?
11. Có đo riêng Time to acknowledge, queue time, processing time và Time to Ready không?
12. Có phát hiện operation bị treo và tài nguyên báo Ready sai không?

## Kết luận

“Đã tiếp nhận”, “đang xử lý” và “đã sẵn sàng” là ba mốc khác nhau trong hành trình self-service. Request accepted xác nhận nền tảng đã ghi nhận yêu cầu và cấp định danh theo dõi. Operation processing thể hiện công việc đang chạy hoặc chờ các điều kiện cần thiết. Resource ready xác nhận tài nguyên đã được cấp phát, cấu hình và vượt qua các kiểm tra trong readiness contract.

IDP cần mô hình hóa riêng request, operation và resource; cung cấp API trạng thái bất đồng bộ; cập nhật tiến độ có thể truy vết; và chỉ công bố Ready khi có bằng chứng xác minh. Khi giao diện nói rõ điều gì đã xảy ra và người dùng cần làm gì tiếp theo, developer có thể tin cậy quy trình self-service và đội nền tảng có thể vận hành, đo lường và cải thiện toàn bộ hành trình.
