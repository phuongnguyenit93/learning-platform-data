# Cung cấp API ổn định cho tự động hóa mà không phụ thuộc thao tác giao diện

Một Internal Developer Platform (IDP) cần cho phép lập trình viên và các hệ thống tự động thực hiện những công việc như tạo dịch vụ, cấp môi trường, yêu cầu tài nguyên, triển khai và tra cứu trạng thái. Nếu những khả năng này chỉ có thể sử dụng bằng cách mở portal, điền biểu mẫu và nhấn nút, các nhóm sẽ khó tích hợp chúng vào pipeline CI/CD, GitOps, CLI hoặc quy trình nội bộ khác.

API self-service cung cấp một hợp đồng máy có thể gọi để thực hiện các công việc đó. Khi API được thiết kế ổn định, người dùng có thể tự động hóa theo cùng một quy trình và quy tắc mà giao diện portal sử dụng. Portal trở thành một trong các client của nền tảng; pipeline, CLI và các công cụ khác cũng có thể gọi API trực tiếp theo quyền được cấp.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, API là một năng lực cốt lõi để biến IDP thành sản phẩm nội bộ có thể tích hợp. API cần có tài nguyên và thao tác rõ ràng, xác thực và phân quyền nhất quán, trạng thái có thể theo dõi, lỗi có cấu trúc và chính sách tương thích được quản lý. Nhờ đó, nhóm phát triển có thể tự phục vụ bằng giao diện phù hợp với công việc của họ mà không phụ thuộc vào cách portal được triển khai.

## Vì sao API self-service cần độc lập với giao diện?

Portal hữu ích cho khám phá và tương tác trực tiếp. Tuy nhiên, nhiều công việc nền tảng diễn ra trong quy trình tự động:

- Pipeline cần yêu cầu môi trường kiểm thử sau khi một nhánh được tạo.
- GitOps cần đăng ký hoặc cập nhật cấu hình dịch vụ từ repository.
- CLI cần tạo service scaffold hoặc truy vấn trạng thái deployment.
- Một hệ thống quản lý thay đổi cần gửi yêu cầu cấp tài nguyên và chờ phê duyệt.
- Một công cụ nội bộ cần liệt kê dịch vụ thuộc một nhóm để kiểm tra quyền sở hữu.

Nếu các thao tác này chỉ có trong UI, automation thường phải mô phỏng thao tác người dùng bằng cách điều khiển trình duyệt hoặc gọi những endpoint nội bộ không được hỗ trợ. Cách làm đó dễ hỏng khi giao diện thay đổi, khó kiểm soát quyền và không có hợp đồng tương thích rõ ràng.

API self-service giải quyết vấn đề bằng cách công bố các năng lực nền tảng qua giao diện lập trình có chủ đích. Ví dụ, thay vì tự động mở trang portal rồi điền biểu mẫu, pipeline có thể gửi yêu cầu tạo môi trường qua API và nhận về mã định danh để theo dõi.

| Cách tương tác | Phù hợp với | Hạn chế nếu dùng làm giao diện tự động hóa chính |
|---|---|---|
| Developer portal | Khám phá năng lực, điền thông tin, xem hướng dẫn và trạng thái | Cấu trúc trang, nút bấm và luồng điều hướng có thể thay đổi |
| CLI | Tác vụ từ terminal, script và quy trình của developer | CLI cần được cài đặt, cập nhật và vẫn phụ thuộc vào API phía sau |
| API | Pipeline, GitOps, tích hợp hệ thống và công cụ tự động | Cần hợp đồng, xác thực, versioning và tài liệu rõ ràng |
| Git-based workflow | Khai báo trạng thái mong muốn qua pull request và review | Cần controller đồng bộ repository với API hoặc hệ thống đích |

Các cách tương tác này có thể cùng tồn tại. Portal và CLI nên sử dụng cùng hợp đồng API công khai, để hành vi, validation và policy không bị tách thành nhiều phiên bản logic khác nhau.

## API-first trong thiết kế IDP

API-first nghĩa là xác định hợp đồng và hành vi của năng lực nền tảng trước khi xây dựng giao diện cụ thể. Đội nền tảng bắt đầu bằng việc làm rõ người dùng cần hoàn thành công việc gì, đối tượng nào được quản lý, thao tác nào được hỗ trợ và kết quả nào được trả về.

Một cách tiếp cận thực tế:

1. **Xác định use case:** ví dụ tạo service, yêu cầu database, tạo preview environment hoặc truy vấn operation.
2. **Xác định tài nguyên:** service, environment, resource request, deployment hoặc operation.
3. **Định nghĩa contract:** endpoint, method, schema, trạng thái, lỗi và quy tắc tương thích.
4. **Thiết kế bảo mật:** danh tính người gọi, phạm vi quyền và audit trail.
5. **Xác định hành vi khi chạy lâu:** đồng bộ hay bất đồng bộ, retry, timeout và cách truy vấn tiến độ.
6. **Xây dựng client:** portal, CLI và automation cùng gọi API theo hợp đồng đã công bố.
7. **Kiểm thử và quản lý vòng đời:** contract tests, tài liệu, versioning, deprecation và thông báo thay đổi.

API-first không yêu cầu mọi chức năng phải được đưa ra thành endpoint. Chỉ công bố các năng lực có người dùng và có hợp đồng rõ ràng. Một API quá rộng hoặc để lộ chi tiết nội bộ của từng công cụ sẽ làm tăng gánh nặng duy trì và khiến client phụ thuộc vào kiến trúc bên trong.

## Thiết kế tài nguyên và endpoint có ý nghĩa

Một API self-service tốt thường mô hình hóa những đối tượng mà người dùng muốn quản lý, thay vì chỉ cung cấp endpoint tương ứng với từng nút bấm trên portal.

Ví dụ, nếu người dùng muốn tạo một dịch vụ, API có thể cung cấp tài nguyên services. Nếu người dùng yêu cầu một môi trường, API có thể cung cấp environments hoặc environment-requests. Với các thao tác kéo dài, API có thể tạo một operation để theo dõi công việc.

Một bộ endpoint minh họa:

| Method | Endpoint | Mục đích |
|---|---|---|
| GET | /v1/services | Liệt kê dịch vụ mà caller được phép xem |
| POST | /v1/services | Tạo một dịch vụ từ template |
| GET | /v1/services/{serviceId} | Xem chi tiết dịch vụ |
| PATCH | /v1/services/{serviceId} | Cập nhật các trường được phép thay đổi |
| GET | /v1/services/{serviceId}/environments | Liệt kê môi trường của dịch vụ |
| POST | /v1/services/{serviceId}/environment-requests | Yêu cầu tạo môi trường |
| GET | /v1/operations/{operationId} | Theo dõi một tác vụ bất đồng bộ |
| DELETE | /v1/services/{serviceId} | Yêu cầu xóa dịch vụ theo chính sách vòng đời |

Đây là cách đặt tên minh họa, không phải API chuẩn bắt buộc. Điều quan trọng là tài nguyên có định danh ổn định, endpoint có ý nghĩa nhất quán và hành vi của từng method được mô tả rõ.

### Dùng HTTP method theo ngữ nghĩa

Với API theo phong cách REST:

- GET dùng để đọc tài nguyên, không tạo tác dụng phụ ngoài ý muốn.
- POST thường tạo tài nguyên hoặc khởi chạy một hành động không thể biểu diễn đơn giản bằng cập nhật.
- PUT thay thế biểu diễn tài nguyên theo hợp đồng đã định nghĩa.
- PATCH cập nhật một phần các trường được phép thay đổi.
- DELETE yêu cầu xóa tài nguyên hoặc bắt đầu quy trình thu hồi.

Không nên dùng GET để cấp tài nguyên hoặc thay đổi cấu hình. Client, proxy và hệ thống cache thường giả định GET không làm thay đổi trạng thái. Dùng sai ngữ nghĩa có thể gây ra hành động ngoài dự kiến khi request được retry hoặc cache.

Cũng cần phân biệt **tạo yêu cầu** với **tạo tài nguyên đã sẵn sàng**. API có thể tiếp nhận yêu cầu ngay lập tức nhưng quá trình cấp phát còn phải chờ policy, quota, nhà cung cấp cloud hoặc controller hoàn thành.

## Hợp đồng request và response rõ ràng

Mỗi endpoint cần công bố schema đầu vào và đầu ra. Client phải biết trường nào bắt buộc, trường nào tùy chọn, giá trị mặc định là gì, đơn vị đo ra sao và trường nào có thể thay đổi sau khi tạo.

Ví dụ request tạo dịch vụ:

~~~http
POST /v1/services
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: 6f3c7f7a-6aef-4f12-a5f7-4b8bbad120b4
~~~

~~~json
{
  "name": "orders-api",
  "owner": "team-commerce",
  "template": "web-api",
  "environment": "development",
  "resourceProfile": "small"
}
~~~

Response minh họa khi hệ thống tiếp nhận tác vụ bất đồng bộ:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/op_01JQ7M8P4N
~~~

~~~json
{
  "operationId": "op_01JQ7M8P4N",
  "status": "PENDING",
  "resource": {
    "kind": "service",
    "id": "svc_01JQ7M7W2A",
    "href": "/v1/services/svc_01JQ7M7W2A"
  },
  "operation": {
    "href": "/v1/operations/op_01JQ7M8P4N"
  }
}
~~~

Các giá trị ID trong ví dụ chỉ để minh họa. Contract thực tế cần quy định định dạng ID, tính duy nhất và thời gian lưu trạng thái operation.

Một số nguyên tắc cho schema:

- Dùng kiểu dữ liệu rõ ràng, ví dụ chuỗi, số nguyên, boolean, enum hoặc object.
- Ghi rõ trường bắt buộc và trường tùy chọn.
- Định nghĩa default ở phía server và trả về giá trị hiệu lực để client biết cấu hình thực tế.
- Nêu đơn vị và giới hạn, ví dụ ttlSeconds tính bằng giây hay memoryMiB tính bằng MiB.
- Phân biệt trường không được gửi, trường có giá trị null và trường có giá trị rỗng.
- Xác định trường nào do client khai báo và trường nào do server quản lý.
- Không yêu cầu client gửi lại những thông tin mà server có thể xác định an toàn từ danh tính hoặc chính sách.

Đừng dựa vào tên trường để client tự đoán ý nghĩa. Ví dụ, timeout: 30 không rõ là 30 giây hay 30 phút; size: 2 không rõ là hai replica hay hai đơn vị tài nguyên. Schema và tài liệu cần giải thích chính xác.

## Xử lý tác vụ bất đồng bộ

Tạo môi trường, cấp database hoặc triển khai ứng dụng có thể mất từ vài giây đến vài phút, thậm chí lâu hơn khi phải chờ phê duyệt. API không nên giữ một kết nối HTTP mở trong toàn bộ thời gian này.

Mẫu phổ biến là **long-running operation**:

1. Client gửi yêu cầu.
2. Server kiểm tra đầu vào, xác thực quyền và tiếp nhận yêu cầu.
3. Server trả 202 Accepted cùng operationId và URL để truy vấn trạng thái.
4. Worker hoặc controller xử lý công việc ở phía sau.
5. Client truy vấn operation hoặc nhận sự kiện khi trạng thái thay đổi.
6. Khi hoàn tất, client đọc tài nguyên đã tạo hoặc xử lý thông tin lỗi.

Ví dụ truy vấn:

~~~http
GET /v1/operations/op_01JQ7M8P4N
Authorization: Bearer <access-token>
~~~

~~~json
{
  "id": "op_01JQ7M8P4N",
  "status": "RUNNING",
  "createdAt": "2026-12-01T02:00:00Z",
  "updatedAt": "2026-12-01T02:00:15Z",
  "progress": {
    "currentStep": "provisioning-environment",
    "completedSteps": 2,
    "totalSteps": 4
  },
  "resource": {
    "kind": "service",
    "id": "svc_01JQ7M7W2A"
  }
}
~~~

Một operation có thể có các trạng thái như PENDING, RUNNING, SUCCEEDED, FAILED, CANCELLED. Trạng thái cần có chuyển tiếp hợp lệ và ý nghĩa rõ. Ví dụ, SUCCEEDED nghĩa là tác vụ đã hoàn tất theo điều kiện được định nghĩa; nó không nhất thiết đồng nghĩa ứng dụng sẽ không bao giờ gặp lỗi runtime.

Nếu hỗ trợ hủy, API cần định nghĩa cancel có hiệu lực ở giai đoạn nào. Một số thao tác không thể hoàn tác sau khi tài nguyên đã được tạo hoặc dữ liệu đã thay đổi. API nên báo rõ điều kiện hủy và kết quả dọn dẹp.

Client có thể polling operation theo khoảng thời gian tăng dần và tôn trọng header Retry-After nếu server cung cấp. Với hệ thống có nhiều tác vụ, webhook hoặc event subscription có thể giảm polling, nhưng cần cơ chế xác thực chữ ký, retry, chống xử lý trùng và truy vấn lại trạng thái chuẩn từ API.

## Idempotency và retry an toàn

Trong automation, timeout không luôn có nghĩa server chưa thực hiện yêu cầu. Client có thể gửi POST /v1/services, server đã tạo dịch vụ nhưng response bị mất trên mạng. Nếu client gửi lại một request mới, nền tảng có thể tạo dịch vụ trùng.

**Idempotency key** giúp server nhận diện các lần gửi lại của cùng một ý định. Client tạo một key duy nhất cho một thao tác logic và gửi lại key đó khi retry. Server lưu kết quả gắn với key trong một khoảng thời gian được công bố.

Các quy tắc cần làm rõ:

- Cùng key và cùng payload trong thời hạn lưu giữ sẽ trả về cùng kết quả hoặc cùng operation.
- Cùng key nhưng payload khác phải bị từ chối vì xung đột.
- Key mới biểu thị một thao tác mới.
- Thời hạn lưu giữ key và phạm vi duy nhất của key phải được tài liệu hóa.
- Client không nên tái sử dụng một key cho nhiều yêu cầu độc lập.

Ví dụ:

~~~http
POST /v1/services/svc_01JQ7M7W2A/environment-requests
Idempotency-Key: deploy-preview-4821
Content-Type: application/json
~~~

~~~json
{
  "environment": "preview",
  "sourceRevision": "a8f42d1"
}
~~~

Idempotency không thay thế việc kiểm tra trạng thái tài nguyên. Nó giúp xử lý việc gửi lại cùng yêu cầu; client vẫn cần đọc resource hoặc operation để xác định kết quả cuối cùng.

Đối với cập nhật tài nguyên, có thể dùng optimistic concurrency với ETag và If-Match. Client đọc phiên bản hiện tại, sau đó gửi thay đổi kèm ETag. Nếu tài nguyên đã thay đổi kể từ lần đọc, server trả 412 Precondition Failed để tránh ghi đè cập nhật của client khác.

## Xác thực và phân quyền cho automation

API self-service thường được gọi từ người dùng, pipeline hoặc hệ thống tích hợp. Mỗi caller cần danh tính riêng và chỉ được cấp quyền cần thiết.

### Phân biệt authentication và authorization

- **Authentication (xác thực):** xác định ai hoặc thành phần nào đang gọi API.
- **Authorization (phân quyền):** quyết định caller được phép thực hiện hành động nào trên tài nguyên nào.

Một pipeline có thể được xác thực thành công nhưng vẫn không có quyền tạo môi trường production. API cần kiểm tra cả danh tính lẫn phạm vi quyền trên từng thao tác.

Các cơ chế thường dùng:

- OAuth 2.0 access token với scope hoặc audience phù hợp.
- Workload identity hoặc federation để pipeline lấy danh tính ngắn hạn.
- Service account riêng cho từng automation hoặc integration.
- Role-based access control (RBAC) kết hợp thuộc tính như owner, environment và resource scope.
- Chính sách phê duyệt cho hành động rủi ro cao như tạo production resource hoặc xóa tài nguyên dùng chung.

Không nên nhúng access token dài hạn vào repository, script hoặc image. Ưu tiên credential ngắn hạn do hệ thống danh tính cấp. Secret cần được lưu và xoay vòng qua secret manager phù hợp.

### Phân quyền theo hành động và phạm vi

Một ma trận quyền minh họa:

| Principal | Hành động | Phạm vi |
|---|---|---|
| Developer | Đọc service và operation | Dịch vụ thuộc nhóm được cấp quyền |
| Developer | Tạo preview environment | Service do nhóm sở hữu, quota cho phép |
| CI pipeline | Yêu cầu deployment | Repository, branch và môi trường đã liên kết |
| Release automation | Triển khai production | Chỉ dịch vụ được ủy quyền và policy đã đáp ứng |
| Platform operator | Quản lý template và policy | Phạm vi nền tảng được phân công |

API cần kiểm tra quyền ở phía server cho từng request. Không thể dựa vào việc portal đã ẩn nút hoặc frontend đã kiểm tra quyền, vì client có thể được gọi trực tiếp từ script hoặc công cụ khác.

## Lỗi có cấu trúc và hành vi có thể dự đoán

Automation cần biết lỗi thuộc loại nào và nên xử lý ra sao. Nếu API chỉ trả một chuỗi văn bản tùy ý, script khó phân biệt lỗi đầu vào, lỗi quyền, xung đột, giới hạn tốc độ hay sự cố tạm thời.

Một hợp đồng lỗi nên có:

- HTTP status code phản ánh nhóm kết quả.
- Mã lỗi ổn định để client xử lý theo logic.
- Thông điệp có thể đọc được cho người vận hành.
- Chi tiết trường đầu vào sai nếu có.
- Request ID hoặc correlation ID để tra cứu log.
- Hướng dẫn retry hoặc thời điểm có thể thử lại nếu phù hợp.

Ví dụ response theo cấu trúc Problem Details:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://platform.example/problems/invalid-resource-profile",
  "title": "Resource profile is not allowed",
  "status": 422,
  "detail": "The selected profile is not available in production.",
  "code": "RESOURCE_PROFILE_NOT_ALLOWED",
  "instance": "/v1/services/svc_01JQ7M7W2A/environment-requests",
  "requestId": "req_01JQ7M9A2B",
  "errors": [
    {
      "field": "resourceProfile",
      "reason": "Use one of: small, medium."
    }
  ]
}
~~~

Một số status thường gặp:

| HTTP status | Ý nghĩa thường dùng | Cách client nên xử lý |
|---|---|---|
| 200 OK | Đọc hoặc cập nhật thành công với response | Xử lý nội dung trả về |
| 201 Created | Tài nguyên mới đã được tạo đồng bộ | Lưu ID và URL tài nguyên |
| 202 Accepted | Yêu cầu được tiếp nhận, đang xử lý bất đồng bộ | Theo dõi operation |
| 400 Bad Request | Request sai cấu trúc hoặc cú pháp | Sửa request |
| 401 Unauthorized | Thiếu hoặc không hợp lệ thông tin xác thực | Lấy credential hợp lệ |
| 403 Forbidden | Caller không có quyền thực hiện | Dừng hoặc yêu cầu cấp quyền phù hợp |
| 404 Not Found | Tài nguyên không tồn tại hoặc không hiển thị trong phạm vi caller | Kiểm tra ID và quyền |
| 409 Conflict | Xung đột trạng thái hoặc thao tác | Đọc trạng thái hiện tại và xử lý xung đột |
| 412 Precondition Failed | Điều kiện ETag/version không còn đúng | Đọc lại tài nguyên trước khi cập nhật |
| 422 Unprocessable Content | Dữ liệu hợp lệ về cú pháp nhưng vi phạm quy tắc nghiệp vụ | Sửa trường hoặc lựa chọn |
| 429 Too Many Requests | Vượt giới hạn tốc độ hoặc quota request | Tôn trọng Retry-After, giảm tốc độ |
| 5xx | Lỗi phía server hoặc phụ thuộc | Retry có giới hạn nếu thao tác an toàn |

Client nên dựa vào status và mã lỗi đã công bố, không phân tích chuỗi detail để quyết định logic. Nội dung detail có thể được cải thiện hoặc dịch mà không làm thay đổi hợp đồng máy.

## Phân trang, lọc và sắp xếp

Danh sách dịch vụ, môi trường hoặc tài nguyên có thể tăng rất lớn. API cần hỗ trợ truy vấn theo trang thay vì buộc client tải toàn bộ dữ liệu.

Ví dụ:

~~~http
GET /v1/services?owner=team-commerce&limit=50
~~~

Response có thể chứa items và nextCursor:

~~~json
{
  "items": [
    {
      "id": "svc_01JQ7M7W2A",
      "name": "orders-api",
      "owner": "team-commerce",
      "status": "READY"
    }
  ],
  "nextCursor": "eyJvZmZzZXQiOjUwfQ"
}
~~~

Cursor pagination thường phù hợp với danh sách thay đổi liên tục vì client có thể tiếp tục từ vị trí đã truy vấn mà ít bị ảnh hưởng bởi bản ghi mới. Nếu dùng offset pagination, cần hiểu rằng dữ liệu được thêm hoặc xóa giữa các lần gọi có thể khiến bản ghi bị lặp hoặc bỏ sót.

Các tham số filter, sort, limit và cursor cần có giới hạn cùng ngữ nghĩa rõ. Không nên cho phép client gửi biểu thức tùy ý có thể gây truy vấn tốn kém hoặc vượt phạm vi quyền.

## Versioning và duy trì tính tương thích

API self-service có thể được dùng bởi nhiều pipeline và hệ thống khác nhau. Một thay đổi nhỏ trong response cũng có thể làm hỏng automation nếu client dựa vào cấu trúc cũ.

Versioning giúp quản lý thay đổi theo hợp đồng. Ví dụ, API có thể dùng đường dẫn /v1 và /v2. Cách đánh số phiên bản chỉ là một lựa chọn; điều quan trọng là chính sách tương thích và deprecation phải rõ ràng.

### Thay đổi thường tương thích

- Thêm endpoint mới.
- Thêm trường response tùy chọn mà client cũ có thể bỏ qua.
- Thêm mã lỗi mới với nguyên tắc client xử lý lỗi chưa biết một cách an toàn.
- Thêm filter hoặc khả năng tùy chọn mới không thay đổi mặc định hiện có.

Ngay cả thay đổi có vẻ bổ sung cũng cần xem xét client thực tế. Một số client sinh code từ schema có thể xử lý enum hoặc trường mới theo cách nghiêm ngặt.

### Thay đổi có nguy cơ phá vỡ tương thích

- Xóa hoặc đổi tên trường.
- Đổi kiểu dữ liệu hoặc đơn vị.
- Thay đổi ý nghĩa của trường hiện có.
- Thay đổi default khiến tài nguyên được tạo khác trước.
- Xóa endpoint hoặc đổi trạng thái operation đã công bố.
- Siết validation làm request từng hợp lệ trở thành không hợp lệ.

Khi cần thay đổi không tương thích, nên tạo phiên bản mới hoặc có lộ trình chuyển đổi được quản lý. Chính sách deprecation cần nêu thời điểm thông báo, thời gian hỗ trợ song song, hướng dẫn migration và thời điểm ngừng phiên bản cũ. Đội nền tảng nên theo dõi mức sử dụng phiên bản để biết client nào còn cần hỗ trợ.

## Rate limit, quota và kiểm soát tài nguyên

API cần bảo vệ hệ thống khỏi lượng request quá lớn hoặc hành vi vô tình tạo nhiều tài nguyên. Cần phân biệt:

- **Rate limit:** giới hạn số request trong một khoảng thời gian.
- **Quota:** giới hạn mức sử dụng tài nguyên hoặc số đối tượng mà nhóm có thể sở hữu.
- **Concurrency limit:** giới hạn số tác vụ đồng thời, ví dụ số lần provisioning đang chạy.

API có thể trả 429 Too Many Requests kèm Retry-After khi caller gửi quá nhiều request. Với quota tài nguyên, response nên cho biết giới hạn nào bị chạm và cách yêu cầu tăng hạn mức. Không nên xem rate limit và quota là một khái niệm vì chúng bảo vệ những thứ khác nhau.

Automation cần retry có backoff và jitter để tránh nhiều client cùng gửi lại đồng thời. Các thao tác tạo tài nguyên cần idempotency để retry không tạo bản sao. Hành động có thể tiêu tốn chi phí nên được kiểm tra quota và policy trước khi chuyển sang provisioning.

## Quan sát, audit và truy vết yêu cầu

Khi automation gọi API, người vận hành cần biết yêu cầu đến từ ai, pipeline nào, tác vụ đã đi qua những bước nào và lỗi xuất hiện ở đâu.

Một API self-service nên cung cấp:

- requestId hoặc correlation ID trong response và log.
- operationId cho tác vụ bất đồng bộ.
- Audit record về caller, hành động, tài nguyên, thời điểm và kết quả.
- Metrics về request rate, latency, lỗi, tỷ lệ thành công và thời gian hoàn tất operation.
- Log có cấu trúc để liên kết API gateway, orchestrator, controller và hệ thống đích.
- Trạng thái operation đủ chi tiết để phân biệt đang chờ, đang chạy, bị chặn, thành công và thất bại.

Không ghi access token, secret hoặc dữ liệu nhạy cảm vào log. Audit cần đủ để truy vết nhưng cũng phải tuân theo chính sách lưu giữ và quyền truy cập dữ liệu vận hành.

Một pipeline nên có thể đưa request ID hoặc operation ID vào log build để khi có sự cố, đội nền tảng tìm được hành trình tương ứng mà không phải yêu cầu developer mô tả lại từng bước.

## Tích hợp API với pipeline tự động hóa

Ví dụ sau minh họa pipeline gửi yêu cầu tạo preview environment và theo dõi operation. Endpoint và biến môi trường là giả định để giải thích luồng tích hợp.

~~~bash
set -euo pipefail

: "${IDP_API_TOKEN:?IDP_API_TOKEN must be provided by the CI secret store}"

response_file="$(mktemp)"
http_code="$(
  curl --silent --show-error \
    --output "$response_file" \
    --write-out "%{http_code}" \
    --request POST \
    "https://idp.example/v1/services/orders-api/environment-requests" \
    --header "Authorization: Bearer ${IDP_API_TOKEN}" \
    --header "Content-Type: application/json" \
    --header "Idempotency-Key: ${CI_PIPELINE_ID}-${CI_COMMIT_SHA}" \
    --data "{
      \"environment\": \"preview\",
      \"sourceRevision\": \"${CI_COMMIT_SHA}\"
    }"
)"

if [ "$http_code" != "202" ]; then
  cat "$response_file"
  exit 1
fi

operation_id="$(jq -r '.operationId' "$response_file")"
echo "IDP operation: $operation_id"
~~~

Trong hệ thống thực tế, script còn cần xử lý timeout, Retry-After, status khác 202, dọn file tạm và truy vấn operation đến trạng thái cuối. Token nên được cấp từ secret store hoặc workload identity của CI, không lưu trong repository.

Một pipeline tốt không cần biết portal có bao nhiêu trang hoặc nút nào được nhấn. Nó chỉ cần biết API endpoint, schema, quyền được cấp và cách xác định kết quả thành công.

### Portal và CLI cũng là API client

Portal không nên chứa một luồng nghiệp vụ riêng có thể tạo tài nguyên theo cách khác với API. Một kiến trúc hợp lý là:

~~~mermaid
flowchart TD
    User["Lập trình viên"]
    Portal["Developer portal"]
    CLI["CLI"]
    Pipeline["CI/CD và GitOps"]
    API["Self-service API"]
    Policy["Authentication, authorization và policy"]
    Workflow["Workflow / orchestrator"]
    Systems["Cloud, Kubernetes, SCM, secrets"]
    Catalog["Service catalog và operation status"]

    User --> Portal
    User --> CLI
    Portal --> API
    CLI --> API
    Pipeline --> API
    API --> Policy
    Policy --> Workflow
    Workflow --> Systems
    Workflow --> Catalog
    Catalog --> API
~~~

Các client có thể có trải nghiệm khác nhau, nhưng quy tắc xác thực, validation, policy, trạng thái và audit được thực hiện ở phía API và các dịch vụ nền tảng dùng chung. Điều này giúp tổ chức hỗ trợ nhiều công cụ mà không nhân bản logic nghiệp vụ.

## Tài liệu hóa và kiểm thử hợp đồng API

API chỉ hữu ích khi người dùng có thể tìm hiểu và tích hợp mà không phải hỏi trực tiếp đội nền tảng cho từng trường hợp. Tài liệu nên mô tả:

- Mục đích và phạm vi của API.
- Cách lấy danh tính và quyền truy cập.
- Endpoint, HTTP method và schema.
- Ví dụ request/response thành công và thất bại.
- Trạng thái tài nguyên và operation.
- Quy tắc retry, idempotency, timeout và rate limit.
- Pagination, filtering và concurrency.
- Versioning, deprecation và changelog.
- Môi trường thử nghiệm, cách hỗ trợ và kênh báo lỗi.

OpenAPI có thể được dùng để mô tả endpoint, schema, security scheme và response. Từ đặc tả này, đội nền tảng có thể tạo tài liệu, client SDK hoặc kiểm tra contract. Tuy nhiên, đặc tả phải phản ánh hành vi thật của server; một file OpenAPI đầy đủ nhưng không được cập nhật sẽ khiến client tin vào hợp đồng sai.

Contract test nên kiểm tra những điều mà client dựa vào: endpoint tồn tại, schema và status code đúng, lỗi có mã ổn định, quy tắc tương thích được giữ và quyền được thực thi ở phía server. Cần kiểm tra cả luồng thành công lẫn lỗi, tác vụ bất đồng bộ, retry và concurrency.

Có thể dùng consumer-driven contract testing khi nhiều nhóm phát triển client độc lập. Nhóm tiêu thụ mô tả những phần hợp đồng họ cần; đội nền tảng kiểm tra thay đổi API có làm hỏng các client đó hay không.

## Những sai lầm thường gặp

- **Xem API như endpoint nội bộ của portal:** client bên ngoài không có hợp đồng ổn định và dễ bị ảnh hưởng khi UI thay đổi.
- **Đưa logic nghiệp vụ vào frontend:** portal và CLI có thể đưa ra kết quả khác nhau vì mỗi client tự kiểm tra hoặc áp dụng policy.
- **Chỉ hỗ trợ thao tác đồng bộ:** request bị timeout trong khi tác vụ cấp phát vẫn chạy, khiến client không biết nên chờ hay gửi lại.
- **Không có idempotency:** retry sau lỗi mạng tạo dịch vụ hoặc tài nguyên trùng lặp.
- **Dùng lỗi chỉ có thông điệp tự do:** script không thể phân biệt lỗi cần sửa đầu vào với lỗi tạm thời.
- **Không quản lý version:** một thay đổi schema làm hỏng nhiều pipeline đang hoạt động.
- **Cấp quyền quá rộng cho automation:** token của pipeline có thể tạo hoặc xóa tài nguyên ngoài phạm vi cần thiết.
- **Không có operation status:** người dùng chỉ biết request đã được nhận nhưng không biết provisioning đang tiến triển hay bị kẹt.
- **Không đo hành vi client:** đội nền tảng không biết API nào được sử dụng, phiên bản nào còn hoạt động hoặc lỗi nào gây khó cho automation.

## Checklist thiết kế API self-service

Trước khi công bố một năng lực API, đội nền tảng có thể rà soát các câu hỏi sau:

| Nhóm | Câu hỏi kiểm tra |
|---|---|
| Use case | API hỗ trợ công việc cụ thể nào của developer hoặc automation? |
| Contract | Resource, endpoint, schema, default và trạng thái có được định nghĩa rõ không? |
| Tính ổn định | Thay đổi tương thích và không tương thích được quản lý thế nào? |
| Tác vụ dài | Có operation ID, polling hoặc event để theo dõi không? |
| Retry | Tác vụ tạo/cập nhật có idempotency và concurrency control phù hợp không? |
| Bảo mật | Caller được xác thực, phân quyền theo phạm vi và audit đầy đủ không? |
| Lỗi | Status code và mã lỗi có thể được client xử lý ổn định không? |
| Quy mô | Có pagination, rate limit, quota và giới hạn concurrency không? |
| Quan sát | Có request ID, operation ID, metrics và log có cấu trúc không? |
| Tài liệu | Có ví dụ, đặc tả OpenAPI, hướng dẫn migration và changelog không? |
| Client | Portal, CLI và pipeline có sử dụng cùng hợp đồng và policy không? |

Không nhất thiết mọi API đều cần webhook, SDK hoặc nhiều phiên bản ngay từ đầu. Phạm vi nên tương xứng với nhu cầu thực tế, nhưng các nguyên tắc về quyền truy cập, hành vi lỗi, khả năng theo dõi và tương thích cần được tính đến từ thiết kế ban đầu.

## Kết luận

API self-service là hợp đồng ổn định để lập trình viên và hệ thống tự động yêu cầu, quản lý và theo dõi các năng lực của Internal Developer Platform. Khi API được thiết kế độc lập với giao diện, portal, CLI, CI/CD và GitOps có thể cùng sử dụng một quy trình, một bộ chính sách và một cách diễn giải trạng thái.

Một API đáng tin cậy cần tài nguyên và schema rõ ràng, hỗ trợ tác vụ bất đồng bộ, retry an toàn, idempotency, xác thực và phân quyền đúng phạm vi, lỗi có cấu trúc, versioning và khả năng quan sát. Đội platform engineering cần duy trì hợp đồng đó như một sản phẩm có người tiêu thụ, kiểm thử tính tương thích và công bố thay đổi có lộ trình. Nhờ vậy, người phát triển có thể tự động hóa công việc theo nhu cầu mà không bị ràng buộc vào thao tác trên giao diện portal.

