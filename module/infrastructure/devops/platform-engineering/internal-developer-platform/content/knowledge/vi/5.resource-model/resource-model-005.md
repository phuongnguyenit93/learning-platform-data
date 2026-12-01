# Thiết kế hợp đồng yêu cầu đầu vào, kết quả đầu ra và trạng thái lỗi

## Hợp đồng rõ ràng giúp khả năng tự phục vụ có thể sử dụng

Một Internal Developer Platform (IDP) cung cấp các khả năng như tạo dịch vụ, cấp môi trường, tạo database, đăng ký tài nguyên hoặc triển khai phiên bản. Để người dùng và hệ thống tự động sử dụng các khả năng đó một cách nhất quán, nền tảng cần định nghĩa một hợp đồng rõ ràng: người gọi phải gửi thông tin gì, hệ thống trả lại điều gì, quá trình được theo dõi ra sao và lỗi được biểu diễn như thế nào.

Hợp đồng (*contract*) là thỏa thuận có thể kiểm tra giữa bên gọi và bên cung cấp. Nó bao gồm cấu trúc dữ liệu, ý nghĩa của từng trường, quy tắc xác thực, quyền và điều kiện thực hiện, hình dạng phản hồi, trạng thái vòng đời, mã lỗi và quy tắc tương thích phiên bản. Một endpoint có tài liệu về URL và HTTP method nhưng không định nghĩa rõ các phần này vẫn là một hợp đồng chưa hoàn chỉnh.

Hợp đồng tốt giúp:

- Người dùng biết cần cung cấp thông tin nào và giá trị nào được chấp nhận.
- Portal, CLI, API và pipeline có thể sử dụng cùng một khả năng.
- Client xử lý được cả kết quả thành công, đang xử lý và thất bại.
- Đội nền tảng thay đổi phần triển khai mà không làm hỏng tích hợp của người dùng.
- Hệ thống ghi nhận, truy vết và hỗ trợ sự cố dựa trên dữ liệu nhất quán.

Trong bài này, ví dụ xuyên suốt là yêu cầu tạo môi trường staging cho dịch vụ `orders-api`. Các tên endpoint, trường dữ liệu và mã trạng thái là ví dụ minh họa; một nền tảng thực tế cần công bố schema và quy tắc cụ thể của mình.

## Phân biệt tài nguyên, yêu cầu và operation

Trước khi thiết kế request và response, cần phân biệt ba đối tượng thường bị gộp chung:

- **Resource (tài nguyên)** mô tả một đối tượng được quản lý và có vòng đời, ví dụ dịch vụ `orders-api`, môi trường staging hoặc database.
- **Request (yêu cầu)** mô tả ý định của người gọi và dữ liệu cần để yêu cầu một hành động, ví dụ yêu cầu tạo môi trường staging với profile `standard`.
- **Operation (tiến trình thực hiện)** mô tả quá trình hệ thống xử lý request, gồm các bước, trạng thái, thời gian, lỗi và kết quả.

Một request có thể tạo ra một resource và một operation. Một request cập nhật có thể tác động lên resource đã tồn tại. Một operation có thể thất bại trong khi resource vẫn tồn tại ở trạng thái một phần hoặc cần xử lý. Vì vậy, không nên dùng một trường `status` duy nhất để đại diện đồng thời cho trạng thái request, operation và sức khỏe của resource.

| Đối tượng | Câu hỏi mà nó trả lời | Ví dụ |
|---|---|---|
| Resource | Đối tượng nào đang được quản lý? | `orders-api/staging` |
| Request | Người gọi muốn nền tảng làm gì? | Tạo môi trường staging với profile `standard` |
| Operation | Nền tảng đang xử lý yêu cầu đến đâu? | `op-8f31a` đang ở bước `PROVISIONING` |

Resource thường có định danh ổn định và thông tin cấu hình hoặc trạng thái hiện tại. Request giữ lại ý định ban đầu và danh tính người yêu cầu. Operation giúp theo dõi công việc bất đồng bộ và có thể tham chiếu tới resource liên quan khi tài nguyên được tạo.

## Thiết kế đầu vào của request

### Chỉ yêu cầu thông tin cần cho kết quả

Mỗi trường đầu vào cần có lý do rõ ràng. Người dùng không nên phải cung cấp chi tiết hạ tầng mà Platform có thể quyết định từ cấu hình chuẩn, chính sách hoặc metadata đã có.

Ví dụ, để tạo môi trường staging, người dùng có thể cần cung cấp:

- `serviceId`: dịch vụ mà môi trường thuộc về.
- `environment`: loại môi trường cần tạo.
- `region`: vùng triển khai nếu người dùng được phép chọn.
- `resourceProfile`: profile tài nguyên nằm trong danh mục được hỗ trợ.
- `ttlSeconds`: thời hạn tồn tại tính bằng giây nếu môi trường có vòng đời giới hạn và người dùng được chọn.

Người dùng thường không cần gửi cluster name, namespace name, subnet ID, cloud account hoặc tên node pool. Đây là chi tiết triển khai có thể thay đổi theo môi trường và nên được quyết định ở phía nền tảng trừ khi chúng thực sự là lựa chọn nghiệp vụ.

### Phân loại trường dữ liệu

Hợp đồng nên phân biệt các loại trường để client biết cách xử lý:

| Loại trường | Ý nghĩa | Ví dụ |
|---|---|---|
| Bắt buộc | Phải có để xác định ý định | `serviceId` |
| Tùy chọn | Người gọi có thể cung cấp nếu cần | `ttl` |
| Có giá trị mặc định | Nền tảng dùng giá trị công bố khi bỏ qua | `resourceProfile` mặc định là `standard` |
| Chỉ đọc | Server tạo hoặc quản lý; client không được ghi | `resourceId`, `createdAt` |
| Do server suy ra | Được xác định từ danh tính hoặc metadata đáng tin cậy | `requestedBy`, `tenantId` |
| Nhạy cảm | Cần xử lý bằng cơ chế bí mật chuyên biệt | credential hoặc secret reference |

Không nên yêu cầu client gửi lại dữ liệu mà server đã biết từ token hoặc context xác thực. Nếu API cho phép khai báo `owner`, backend vẫn phải kiểm tra người gọi có quyền tạo tài nguyên thay mặt nhóm đó. Trường do client gửi không phải bằng chứng về quyền sở hữu.

### Kiểu dữ liệu, miền giá trị và đơn vị

Mỗi trường cần có kiểu dữ liệu và giới hạn rõ ràng. Ví dụ, tên dịch vụ là chuỗi theo quy tắc đặt tên; `ttl` là số nguyên kèm đơn vị; `resourceProfile` là một giá trị trong danh sách được hỗ trợ. Tránh dùng chuỗi tự do cho trường có miền giá trị hữu hạn vì client không thể biết trước lựa chọn hợp lệ.

Đơn vị phải được công bố rõ. `ttl: 24` có thể là 24 giây, phút hay giờ; hợp đồng nên dùng tên có đơn vị hoặc một cấu trúc biểu diễn rõ ràng, ví dụ `ttlSeconds: 86400`. Tương tự, tài nguyên CPU và bộ nhớ cần quy định cách biểu diễn, đơn vị và giới hạn.

Các giá trị như `null`, chuỗi rỗng và việc bỏ qua trường có thể mang ý nghĩa khác nhau. Ví dụ, bỏ qua `description` có thể dùng mô tả mặc định, còn `description: null` có thể yêu cầu xóa mô tả trong một API cập nhật. Hãy định nghĩa rõ hành vi này thay vì để mỗi client tự suy đoán.

### Giá trị mặc định phải có thể quan sát

Giá trị mặc định giúp giảm số trường người dùng phải điền, nhưng chúng cần được công bố. Khi nền tảng tự chọn region hoặc profile, response nên cho biết giá trị hiệu lực để người dùng hiểu tài nguyên thực tế được tạo với cấu hình nào.

Nếu giá trị mặc định thay đổi theo nhóm, môi trường hoặc thời điểm, cần ghi lại giá trị đã áp dụng trong resource hoặc operation. Điều này giúp kết quả có thể truy vết và tránh việc cùng một request ở hai thời điểm tạo ra cấu hình khác nhau mà không giải thích được.

## Ví dụ hợp đồng tạo môi trường

Một request tạo môi trường staging có thể có cấu trúc như sau:

```http
POST /v1/environments
Authorization: Bearer <access-token>
Idempotency-Key: 6c9d4b2a-...
Content-Type: application/json

{
  "serviceId": "orders-api",
  "environment": "staging",
  "region": "ap-southeast-1",
  "resourceProfile": "standard",
  "ttlSeconds": 86400
}
```

Trong ví dụ này:

- `serviceId`, `environment` và `resourceProfile` xác định mục tiêu nghiệp vụ.
- `region` là lựa chọn được kiểm tra theo quyền và danh sách vùng được hỗ trợ.
- `ttlSeconds` biểu diễn thời hạn bằng giây, tránh mơ hồ về đơn vị.
- `Idempotency-Key` giúp nhận diện lần gửi lại cùng ý định khi client không nhận được phản hồi.
- Danh tính người yêu cầu được xác định từ access token, không lấy từ trường do client tự khai báo.

Một schema JSON giản lược có thể mô tả kiểu dữ liệu và miền giá trị:

```json
{
  "type": "object",
  "additionalProperties": false,
      "required": ["serviceId", "environment"],
  "properties": {
    "serviceId": {
      "type": "string",
      "minLength": 1,
      "maxLength": 63
    },
    "environment": {
      "type": "string",
      "enum": ["development", "staging", "production"]
    },
    "region": {
      "type": "string",
      "enum": ["ap-southeast-1", "ap-southeast-2"]
    },
    "resourceProfile": {
      "type": "string",
      "default": "standard",
      "enum": ["small", "standard", "large"]
    },
    "ttlSeconds": {
      "type": "integer",
      "minimum": 3600,
      "maximum": 604800
    }
  }
}
```

Schema trên chỉ minh họa kiểm tra cấu trúc. Nó không thay thế kiểm tra quyền, quota, trạng thái dịch vụ, capacity hoặc policy. Ví dụ, `production` có thể hợp lệ về enum nhưng vẫn cần quyền đặc biệt và bước phê duyệt. Danh sách vùng trong schema cũng cần phản ánh những vùng mà nền tảng thực sự hỗ trợ.

## Thiết kế kết quả đầu ra

### Phản hồi thành công đồng bộ

Với thao tác hoàn tất nhanh, API có thể trả resource representation cùng mã HTTP thành công phù hợp. Response nên cho biết định danh tài nguyên, trạng thái, cấu hình hiệu lực và các liên kết cần thiết.

Ví dụ khi tạo một tài nguyên đơn giản hoàn tất ngay:

```http
HTTP/1.1 201 Created
Location: /v1/environments/env-42
Content-Type: application/json

{
  "id": "env-42",
  "serviceId": "orders-api",
  "name": "staging",
  "region": "ap-southeast-1",
  "resourceProfile": "standard",
  "lifecycleState": "READY",
  "createdAt": "2026-12-01T02:00:00Z",
  "links": {
    "self": "/v1/environments/env-42",
    "operation": "/v1/operations/op-8f31a"
  }
}
```

Response chỉ nên chứa thông tin cần thiết cho người gọi. Không trả password, access token hoặc secret value trong resource representation. Nếu người dùng cần thông tin kết nối, hãy cung cấp một tham chiếu hoặc quy trình truy cập secret có kiểm soát.

### Phản hồi tiếp nhận cho thao tác bất đồng bộ

Tạo môi trường hoặc cấp database thường phụ thuộc vào hệ thống bên ngoài và có thể mất nhiều thời gian. API nên tách thời gian tiếp nhận khỏi thời gian thực thi. Một phản hồi `202 Accepted` cho biết request đã được tiếp nhận để xử lý, kèm mã operation để client theo dõi.

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-8f31a
Retry-After: 3
Content-Type: application/json

{
  "requestId": "req-31d0",
  "operationId": "op-8f31a",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-8f31a"
}
```

Client có thể truy vấn `statusUrl`, dùng webhook hoặc cơ chế thông báo khác nếu được hỗ trợ. `Retry-After` là gợi ý thời gian chờ trước lần truy vấn tiếp theo; client vẫn cần áp dụng backoff và giới hạn polling để tránh tạo tải không cần thiết.

### Phản hồi trạng thái operation

Operation cần cung cấp đủ thông tin để client biết việc gì đang xảy ra và có thể làm gì tiếp theo:

```http
GET /v1/operations/op-8f31a
```

```json
{
  "id": "op-8f31a",
  "requestId": "req-31d0",
  "action": "environment.create",
  "status": "RUNNING",
  "currentStep": "connectivity-check",
  "createdAt": "2026-12-01T02:00:00Z",
  "updatedAt": "2026-12-01T02:01:14Z",
  "resource": {
    "id": "env-42",
    "url": "/v1/environments/env-42"
  }
}
```

Trong ví dụ, tài nguyên đã được tạo nhưng vẫn đang được xác minh. Client không nên diễn giải `resource.id` xuất hiện là đồng nghĩa với việc môi trường đã sẵn sàng. Trạng thái operation và trạng thái vòng đời của resource cần được biểu diễn riêng nếu chúng có ý nghĩa khác nhau.

## Thiết kế mô hình trạng thái

### Tách trạng thái operation và trạng thái resource

Operation mô tả kết quả của một lần thực hiện hành động. Resource mô tả tình trạng hiện tại của đối tượng được quản lý. Ví dụ, operation tạo môi trường có thể kết thúc `SUCCEEDED`, nhưng môi trường sau đó có thể chuyển sang `DEGRADED` vì một phụ thuộc bị lỗi. Không nên sửa lịch sử operation thành `FAILED` chỉ vì sức khỏe resource thay đổi sau đó.

Một mô hình tham khảo:

| Đối tượng | Trạng thái | Ý nghĩa |
|---|---|---|
| Operation | `PENDING` | Đã ghi nhận, chờ xử lý |
| Operation | `RUNNING` | Các bước đang được thực hiện |
| Operation | `SUCCEEDED` | Hành động hoàn tất theo điều kiện đã định |
| Operation | `FAILED` | Hành động không hoàn tất |
| Operation | `CANCELLED` | Hành động được hủy theo quy tắc cho phép |
| Operation | `REQUIRES_ATTENTION` | Cần người dùng hoặc người vận hành can thiệp |
| Resource | `PROVISIONING` | Đang được tạo hoặc cấu hình |
| Resource | `READY` | Đạt điều kiện sẵn sàng đã công bố |
| Resource | `DEGRADED` | Tồn tại nhưng một phần chức năng không đạt |
| Resource | `UNAVAILABLE` | Không thể sử dụng theo điều kiện sức khỏe |
| Resource | `DELETING` | Đang được thu hồi |
| Resource | `DELETED` | Đã được thu hồi theo mô hình lưu trữ |

Đây là tập trạng thái ví dụ. Nền tảng cần định nghĩa ý nghĩa và chuyển đổi hợp lệ cho từng loại tài nguyên. Một resource không nhất thiết cần mọi trạng thái trên. Ví dụ, một bản ghi catalog có thể không có `PROVISIONING`, còn một môi trường chạy ứng dụng có thể cần trạng thái `DEGRADED`.

### Định nghĩa chuyển trạng thái hợp lệ

Không nên cho phép client tự gửi một giá trị `status` để ép resource chuyển sang `READY`. Trạng thái cần được cập nhật bởi thành phần có thẩm quyền dựa trên kết quả thực thi và xác minh.

Ví dụ luồng operation:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> REQUIRES_ATTENTION
    PENDING --> CANCELLED
    RUNNING --> CANCELLED
    REQUIRES_ATTENTION --> RUNNING: Resume sau khi xử lý
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Nếu thao tác cần các bước chi tiết, `RUNNING` có thể đi kèm `currentStep` như `VALIDATING`, `PROVISIONING`, `CONFIGURING` hoặc `VERIFYING`. Cách này tránh làm danh sách trạng thái tổng thể quá lớn, trong khi vẫn cho phép Portal hiển thị tiến độ. Nếu client cần xử lý theo từng bước, các giá trị `currentStep` cũng phải được công bố và quản lý tương thích.

### Trạng thái cuối cùng và khả năng tiếp tục

Một operation ở trạng thái cuối cùng không nên tự chuyển ngược sang trạng thái đang chạy. Nếu cần thử lại, nền tảng có thể tạo operation mới liên kết tới request hoặc resource trước đó, hoặc cung cấp một hành động resume rõ ràng khi operation ở trạng thái `REQUIRES_ATTENTION`.

Nếu người dùng hủy operation giữa chừng, response cần cho biết việc hủy đã được chấp nhận hay tài nguyên đã được thu hồi. Hủy một workflow không tự động đảo ngược mọi tác động đã xảy ra. Trạng thái cuối cùng cần phản ánh kết quả thực tế và những tài nguyên còn tồn tại.

## Thiết kế hợp đồng lỗi

### Lỗi cũng là một phần của API

Client cần phân biệt lỗi do request, quyền, chính sách, xung đột, giới hạn tốc độ, phụ thuộc hoặc sự cố nền tảng. Nếu mọi trường hợp đều trả `500 Internal Server Error` cùng thông báo “Something went wrong”, người dùng không thể tự sửa, còn hệ thống tự động không biết nên retry hay dừng.

Một hợp đồng lỗi tốt cần có:

- HTTP status code phù hợp với lớp lỗi.
- Mã lỗi ổn định do nền tảng định nghĩa.
- Thông điệp dễ hiểu cho người dùng hoặc người tích hợp.
- Chi tiết trường dữ liệu vi phạm nếu lỗi nằm ở đầu vào.
- Cờ hoặc hướng dẫn cho biết có nên retry không.
- Request ID hoặc correlation ID để đội vận hành tra cứu.
- Thông tin bổ sung an toàn, không tiết lộ bí mật hoặc chi tiết nội bộ nhạy cảm.

### Dùng HTTP status code theo ý nghĩa

| HTTP status | Trường hợp thường gặp | Client nên làm gì |
|---|---|---|
| `400 Bad Request` | JSON sai cú pháp hoặc request không thể phân tích | Sửa request trước khi gửi lại |
| `401 Unauthorized` | Thiếu hoặc thông tin xác thực không hợp lệ | Xác thực lại theo cơ chế được hỗ trợ |
| `403 Forbidden` | Danh tính hợp lệ nhưng không có quyền | Yêu cầu quyền phù hợp hoặc chọn tài nguyên được phép |
| `404 Not Found` | Resource hoặc endpoint không tồn tại trong phạm vi truy cập | Kiểm tra định danh và quyền nhìn thấy tài nguyên |
| `409 Conflict` | Trạng thái hiện tại xung đột với hành động yêu cầu | Đọc trạng thái mới và giải quyết xung đột |
| `422 Unprocessable Content` | Cấu trúc đọc được nhưng dữ liệu vi phạm quy tắc nghiệp vụ | Sửa trường hoặc điều kiện được chỉ ra |
| `429 Too Many Requests` | Vượt giới hạn tốc độ hoặc quota theo chính sách | Chờ theo hướng dẫn và giảm tần suất |
| `500 Internal Server Error` | Lỗi không dự kiến trong dịch vụ nền tảng | Tra cứu bằng request ID; retry có kiểm soát nếu được xác định an toàn |
| `502 Bad Gateway` / `503 Service Unavailable` | Phụ thuộc hoặc dịch vụ tạm thời không khả dụng | Retry theo backoff nếu response cho phép |
| `504 Gateway Timeout` | Không nhận được kết quả từ phụ thuộc trong thời gian chờ | Kiểm tra trạng thái trước khi gửi lại thao tác tạo |

Việc chọn giữa `400` và `422`, hoặc cách sử dụng một số status code khác, cần nhất quán trong API. HTTP status mô tả lớp kết quả ở mức giao thức; mã lỗi nghiệp vụ mới giúp client phân biệt chính xác nguyên nhân.

### Cấu trúc lỗi có thể máy đọc được

Nền tảng có thể dùng định dạng Problem Details cho HTTP API hoặc một cấu trúc tương đương. Ví dụ:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://platform.example.com/problems/invalid-resource-profile",
  "title": "Resource profile không hợp lệ",
  "status": 422,
  "detail": "Profile 'xlarge' không được hỗ trợ cho môi trường staging.",
  "code": "RESOURCE_PROFILE_UNSUPPORTED",
  "requestId": "req-31d0",
  "retryable": false,
  "errors": [
    {
      "field": "resourceProfile",
      "reason": "Giá trị phải thuộc danh sách profile được hỗ trợ.",
      "allowedValues": ["small", "standard", "large"]
    }
  ]
}
```

Client có thể dùng `code` để quyết định hành vi và dùng `detail` để hiển thị thông tin. `errors` giúp Portal đánh dấu trường cần sửa. `requestId` cho phép đội nền tảng tra log. Trường `retryable` là gợi ý theo hợp đồng; client vẫn cần tuân theo HTTP status, retry policy và giới hạn của API.

Không trả stack trace, tên máy chủ nội bộ, truy vấn cơ sở dữ liệu, token hoặc dữ liệu nhạy cảm trong `detail`. Nếu cần chẩn đoán sâu, cung cấp request ID và giữ thông tin kỹ thuật trong hệ thống log có kiểm soát quyền truy cập.

### Mã lỗi ổn định và thông điệp có thể thay đổi

Client nên dựa vào mã lỗi có cấu trúc như `RESOURCE_PROFILE_UNSUPPORTED`, `QUOTA_EXCEEDED` hoặc `SERVICE_NOT_FOUND`, không phân tích chuỗi thông báo tự do. Thông điệp có thể được cải thiện, dịch sang ngôn ngữ khác hoặc bổ sung ngữ cảnh; mã lỗi cần giữ ý nghĩa ổn định trong phạm vi phiên bản API.

Một mã lỗi nên chỉ một điều kiện đủ rõ để client quyết định cách xử lý. Tránh dùng một mã chung như `INVALID_REQUEST` cho mọi lỗi từ thiếu trường, sai enum tới không đủ quota nếu client cần phản ứng khác nhau.

## Retry, idempotency và xung đột cập nhật

### Chỉ retry khi hành động an toàn

Không phải lỗi nào cũng nên retry. Lỗi validation, quyền hoặc policy cần sửa điều kiện. Lỗi tạm thời có thể retry nếu thao tác được thiết kế an toàn. Với timeout không rõ kết quả, client cần truy vấn operation hoặc resource trước khi gửi lại.

API nên công bố hướng retry qua HTTP status, mã lỗi, `Retry-After` nếu phù hợp và tài liệu hợp đồng. Client cần dùng exponential backoff có giới hạn và jitter khi nhiều client có thể retry cùng lúc.

### Idempotency cho thao tác tạo

Với thao tác tạo resource, client có thể gửi `Idempotency-Key`. Server lưu khóa cùng danh tính gọi và dấu vân tay của request trong một khoảng thời gian được công bố. Nếu cùng khóa và cùng nội dung được gửi lại, server trả lại kết quả hoặc operation tương ứng. Nếu cùng khóa được dùng với nội dung khác, server trả lỗi xung đột rõ ràng.

Idempotency key không thay thế định danh resource, kiểm tra quyền hoặc kiểm tra trùng tên. Nó giúp một lần thử lại mạng không tạo thêm tác động ngoài ý muốn.

### Kiểm soát cập nhật đồng thời

Hai người dùng có thể cập nhật cùng một resource gần như đồng thời. Nếu API không phát hiện xung đột, cập nhật sau có thể ghi đè thay đổi của người trước.

Với resource có phiên bản, API có thể trả `ETag` hoặc `version` và yêu cầu client gửi điều kiện cập nhật như `If-Match`. Nếu phiên bản đã thay đổi, server trả `412 Precondition Failed` hoặc một lỗi xung đột được công bố. Client đọc trạng thái mới, hợp nhất thay đổi và gửi lại khi phù hợp.

Ví dụ:

```http
GET /v1/environments/env-42
```

```http
HTTP/1.1 200 OK
ETag: "version-7"
```

```http
PATCH /v1/environments/env-42
If-Match: "version-7"
Content-Type: application/merge-patch+json

{
  "resourceProfile": "large"
}
```

Điều kiện phiên bản giúp bảo vệ thay đổi đồng thời. Cách biểu diễn phiên bản và semantics của PATCH cần được định nghĩa trong API.

## Tương thích và tiến hóa hợp đồng

Hợp đồng của Platform thường được sử dụng bởi nhiều nhóm và pipeline. Một thay đổi nhỏ trong schema có thể làm hỏng automation ở nơi đội nền tảng không kiểm soát trực tiếp. Vì vậy, cần phân biệt thay đổi tương thích và thay đổi phá vỡ.

### Thay đổi thường có thể tương thích

- Thêm một trường response tùy chọn mà client được yêu cầu bỏ qua trường chưa biết.
- Thêm một endpoint mới mà không thay đổi endpoint hiện tại.
- Thêm một mã lỗi mới khi client có nhánh xử lý mặc định an toàn.
- Bổ sung metadata không làm thay đổi ý nghĩa trường hiện có.

### Thay đổi có nguy cơ phá vỡ client

- Xóa hoặc đổi tên trường đang được sử dụng.
- Đổi kiểu dữ liệu hoặc đơn vị của trường.
- Chuyển trường tùy chọn thành bắt buộc.
- Thay đổi ý nghĩa của trạng thái hoặc mã lỗi đã công bố.
- Thu hẹp enum đầu vào theo cách khiến request hợp lệ trước đây bị từ chối.
- Thay đổi semantics của thao tác, chẳng hạn một lệnh trước đây chỉ kiểm tra nhưng nay lại thay đổi resource.

Client nên bỏ qua trường response chưa biết khi hợp đồng cho phép, nhưng không được bỏ qua trường đầu vào bắt buộc mà nó không hiểu. Với enum trạng thái hoặc loại resource, cần có cách xử lý giá trị chưa biết để client không bị lỗi khi server bổ sung trạng thái mới. Cách xử lý an toàn cần được mô tả trong tài liệu API.

### Quản lý phiên bản và ngừng hỗ trợ

Có thể dùng version trong URL như `/v1` hoặc cơ chế version header. Dù chọn cách nào, nền tảng cần công bố chính sách tương thích, thời gian hỗ trợ, quy trình thông báo và kế hoạch ngừng phiên bản cũ.

Khi cần thay đổi phá vỡ, nên cung cấp phiên bản mới hoặc lộ trình chuyển đổi rõ ràng. Có thể phát hành cảnh báo deprecation, tài liệu migration, ví dụ trước/sau và dữ liệu sử dụng để xác định client còn phụ thuộc. Không nên xóa endpoint đang dùng mà không có thời gian chuyển đổi đã công bố.

Schema, tài liệu API, ví dụ request/response và bộ kiểm tra hợp đồng cần được quản lý cùng phiên bản. Contract test giữa client và server có thể phát hiện sớm việc triển khai không còn đáp ứng hợp đồng đã công bố.

## Bảo mật và quyền riêng tư trong hợp đồng

Hợp đồng cần thể hiện rõ ranh giới tin cậy:

- Không tin trường `owner`, `requestedBy` hoặc `tenantId` do client gửi nếu server có thể xác định từ danh tính đã xác thực.
- Không nhận secret dạng rõ nếu có thể dùng secret reference hoặc quy trình cấp phát qua secret manager.
- Không trả credential trong response, operation detail, catalog hoặc log.
- Kiểm tra quyền trên từng resource và hành động, kể cả endpoint đọc trạng thái operation.
- Giới hạn kích thước request, số phần tử, độ dài chuỗi và tần suất gọi.
- Kiểm tra các trường URL, path hoặc tên tài nguyên để tránh injection và truy cập ngoài phạm vi.
- Giới hạn thông tin lỗi để không tiết lộ resource mà người gọi không có quyền nhìn thấy.
- Ghi audit về quyết định và thay đổi quan trọng, đồng thời giới hạn quyền đọc audit.

Một API trả lỗi `404` thay vì `403` trong một số trường hợp có thể giúp tránh tiết lộ sự tồn tại của resource. Quyết định này cần nhất quán và được cân nhắc theo mô hình bảo mật của nền tảng.

## Tài liệu hóa hợp đồng để nhiều giao diện cùng sử dụng

Một hợp đồng không chỉ dành cho người gọi API trực tiếp. Portal cần biết trường nào hiển thị, cách kiểm tra và thông báo lỗi ra sao. CLI cần biết kiểu dữ liệu, exit code, trạng thái và quy tắc retry. Pipeline cần biết request có idempotent không và cách chờ operation. Tài liệu vì vậy nên mô tả:

1. Mục đích và phạm vi của khả năng.
2. Danh tính và quyền cần có.
3. Endpoint, method và phiên bản.
4. Schema đầu vào, trường bắt buộc, giá trị mặc định và miền giá trị.
5. Response thành công đồng bộ hoặc bất đồng bộ.
6. Resource representation và operation state model.
7. Mã HTTP, mã lỗi nghiệp vụ và cách xử lý.
8. Idempotency, retry, timeout và concurrency.
9. Giới hạn, quota, rate limit và chính sách bảo vệ.
10. Quy tắc tương thích, deprecation và migration.

Tài liệu nên có ví dụ hoàn chỉnh cho luồng thành công, lỗi đầu vào, thiếu quyền, vượt quota, timeout và truy vấn trạng thái. Ví dụ cần được kiểm tra cùng schema để tránh tài liệu và triển khai bị lệch nhau.

## Ví dụ hoàn chỉnh: tạo môi trường staging cho `orders-api`

Giả sử lập trình viên gửi request tạo staging với profile `standard`.

**Trường hợp được tiếp nhận:** API xác thực người dùng, kiểm tra schema, quyền, policy và quota. Nếu hợp lệ, server lưu request, tạo operation `op-8f31a` và trả `202 Accepted`. Người dùng biết request đã được tiếp nhận và có URL để theo dõi.

**Trong lúc xử lý:** operation chuyển từ `PENDING` sang `RUNNING`. Response trạng thái có thể cho biết `currentStep` là `provision-environment`, sau đó là `configure-access` và `verify-connectivity`. Resource có thể xuất hiện ở trạng thái `PROVISIONING` trước khi sẵn sàng.

**Hoàn tất:** sau khi tài nguyên tồn tại, đúng profile, quyền truy cập hợp lệ và kiểm tra kết nối đạt, operation chuyển `SUCCEEDED`; resource chuyển `READY`. Client nhận định danh resource và các liên kết cần thiết.

**Sai profile:** nếu người dùng gửi `resourceProfile: "xlarge"` nhưng profile này không được hỗ trợ, API trả `422` với mã `RESOURCE_PROFILE_UNSUPPORTED`, trường lỗi là `resourceProfile` và danh sách giá trị được phép. Client sửa request trước khi gửi lại.

**Không đủ quota:** nếu nhóm đã hết quota, API trả mã `QUOTA_EXCEEDED` theo quy ước của nền tảng. Response có thể nêu giới hạn và thời điểm thử lại nếu có thông tin đáng tin cậy. Client không nên retry liên tục khi điều kiện quota chưa thay đổi.

**Timeout sau khi tiếp nhận:** nếu client không nhận được phản hồi nhưng đã gửi idempotency key, client gửi lại cùng request và cùng khóa. Server trả lại operation đã tạo, tránh tạo thêm môi trường.

**Lỗi xác minh:** nếu môi trường đã được tạo nhưng kết nối thử thất bại, operation không được đánh dấu `SUCCEEDED`. Server trả trạng thái đang xử lý, thất bại hoặc cần can thiệp theo mô hình đã công bố, kèm mã lỗi và request ID. Người dùng có thể theo dõi cùng operation và biết bước cần xử lý.

## Checklist rà soát hợp đồng

Trước khi công bố API hoặc khả năng tự phục vụ, hãy kiểm tra:

- [ ] Resource, request và operation được phân biệt rõ.
- [ ] Mỗi trường đầu vào có kiểu, ý nghĩa, đơn vị, giới hạn và tính bắt buộc rõ ràng.
- [ ] Giá trị mặc định, `null` và trường bị bỏ qua có semantics được công bố.
- [ ] Server xác định danh tính và kiểm tra quyền; không tin dữ liệu sở hữu do client tự khai báo.
- [ ] Response phân biệt hoàn tất đồng bộ với tiếp nhận bất đồng bộ.
- [ ] Resource state và operation state có ý nghĩa riêng và chuyển đổi hợp lệ.
- [ ] Mã HTTP và mã lỗi nghiệp vụ đủ rõ để client quyết định hành động.
- [ ] Lỗi có request ID, chi tiết an toàn và thông tin trường liên quan khi phù hợp.
- [ ] Retry, idempotency và cập nhật đồng thời được định nghĩa.
- [ ] Quy tắc versioning, tương thích và deprecation được công bố.
- [ ] Response không làm lộ secret hoặc dữ liệu ngoài phạm vi quyền.
- [ ] Ví dụ và tài liệu được kiểm tra cùng schema và triển khai.

Hợp đồng tốt giúp Platform cung cấp một khả năng theo cách có thể dự đoán và tích hợp. Khi đầu vào, kết quả, trạng thái và lỗi được định nghĩa rõ, lập trình viên có thể tự động hóa công việc, giao diện có thể hướng dẫn đúng và đội nền tảng có thể thay đổi hệ thống phía sau mà vẫn duy trì trải nghiệm ổn định.
