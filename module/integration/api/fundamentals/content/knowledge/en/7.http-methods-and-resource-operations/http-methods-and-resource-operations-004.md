# PUT với ý nghĩa tạo hoặc thay thế tại một URI xác định

## 1. PUT là gì, và vì sao URI đích quan trọng?

Một hệ thống đối tác cần đồng bộ thông tin hồ sơ cửa hàng sang dịch vụ tích hợp. Đối tác đã có mã cửa hàng ổn định `store-hcm-01` và muốn mỗi lần gửi dữ liệu, máy chủ biết **đúng tài nguyên nào** cần được tạo hoặc cập nhật:

~~~http
PUT /v1/stores/store-hcm-01 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "name": "Cửa hàng Quận 1",
  "contactEmail": "store01@example.com",
  "active": true
}
~~~

Phương thức **PUT** trong HTTP có ý nghĩa: client yêu cầu **tạo hoặc thay thế trạng thái của tài nguyên đích** bằng trạng thái được mô tả trong representation gửi kèm, trong giới hạn mà server áp dụng cho tài nguyên đó. Điểm mấu chốt là **URI đích đã được xác định trong request**: `/v1/stores/store-hcm-01`.

PUT khác một yêu cầu `POST /v1/stores` thông thường ở chỗ với POST, client gửi dữ liệu cho **tập hợp/điểm xử lý** và server quyết định cách diễn giải, thường tự cấp URI cho tài nguyên mới. Với PUT, bên gọi hướng yêu cầu đến **một tài nguyên đích cụ thể**.

Điều này hữu ích khi hai hệ thống đã có **định danh nghiệp vụ ổn định**, cần gửi lại cùng dữ liệu sau lỗi mạng, hoặc muốn bảo đảm rằng thao tác đồng bộ không tạo thêm bản ghi mới chỉ vì thực hiện lại.

**Nhưng cần nhớ:** URI được client chỉ định không đồng nghĩa server bắt buộc cho phép tạo tài nguyên tại đó. Việc tạo mới, thay thế, kiểm soát quyền, kiểm tra dữ liệu và thay đổi trạng thái đều phải được quy định trong **hợp đồng API**.

Trong module **INTEGRATION_API_FUNDAMENTALS**, PUT là một ví dụ quan trọng về thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**: method, target URI, request body, mã HTTP, lỗi, bảo mật, độ tin cậy và khả năng tương thích cùng xác định điều bên tích hợp có thể tin cậy.

## 2. Ba thành phần phải đọc cùng nhau: method, target URI, representation

Xét request:

~~~http
PUT /v1/stores/store-hcm-01 HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "name": "Cửa hàng Quận 1",
  "contactEmail": "store01@example.com",
  "active": true
}
~~~

| Thành phần | Vai trò | Điều cần thống nhất |
| --- | --- | --- |
| **PUT** | Yêu cầu trạng thái tài nguyên đích được tạo/thay thế theo representation | Có cho tạo khi chưa tồn tại hay chỉ cho thay thế? |
| **`/v1/stores/store-hcm-01`** | Định danh tài nguyên mà request tác động | `store-hcm-01` do ai cấp, có duy nhất trong phạm vi nào? |
| **`Content-Type: application/json`** | Cho biết media type của body | Server hỗ trợ media type và schema nào? |
| **JSON body** | Đề xuất representation để xác lập trạng thái đích | Những trường bắt buộc, server-managed, bất biến và ràng buộc nghiệp vụ? |
| **`Authorization`** | Thông tin xác thực của bên gọi | Bên gọi có quyền tạo/thay thế đúng cửa hàng đó không? |

HTTP định nghĩa **ngữ nghĩa chung** của PUT; **schema và quy tắc miền nghiệp vụ** quyết định trạng thái được hiểu ra sao. Ví dụ, server có thể từ chối client thay `storeId` hoặc `createdAt` vì đó là các trường bất biến hoặc do server quản lý. Không được suy ra rằng có thể thay tất cả các trường chỉ vì endpoint dùng PUT.

### 2.1. URI chỉ tài nguyên, không chỉ một câu lệnh

Hai mẫu dưới đây mô tả ý định khác nhau:

~~~text
PUT  /v1/stores/store-hcm-01
POST /v1/stores
~~~

- PUT hướng đến **cửa hàng đã định danh `store-hcm-01`**, với ý định tạo/thay thế trạng thái tài nguyên này.
- POST hướng đến **tập hợp cửa hàng**; server xử lý body theo ngữ nghĩa do tài nguyên tập hợp công bố, thường là tạo một cửa hàng mới và cấp ID.

Một đường dẫn như `PUT /v1/stores/store-hcm-01/activate` có thể được triển khai nhưng dễ làm ngữ nghĩa mơ hồ nếu chỉ là “gọi lệnh kích hoạt” thay vì thay thế trạng thái của một tài nguyên. Với tác vụ trạng thái, cần cân nhắc mô hình tài nguyên phù hợp, dùng PATCH hoặc POST khi hợp đồng thực chất là một hành động, thay vì ép mọi thao tác vào PUT.

### 2.2. PUT tác động tài nguyên đích, không đương nhiên tác động mọi tài nguyên liên quan

Cửa hàng `store-hcm-01` có thể có địa chỉ giao hàng, người quản lý, đơn hàng và lịch sử thay đổi. PUT thay thế **trạng thái của tài nguyên đích theo representation và schema công bố**, không có nghĩa server bắt buộc xóa toàn bộ đơn hàng hoặc dữ liệu liên quan không có trong body.

Quan hệ nào là một phần representation có thể thay thế, trường nào do server quản lý và trường nào cần thao tác riêng phải được tài liệu hóa. Đây là ranh giới giữa **ngữ nghĩa HTTP** và **ngữ nghĩa miền ứng dụng**.

## 3. Tạo tài nguyên mới bằng PUT tại URI đã biết

Khi URI đích chưa có representation hiện tại và server **cho phép tạo tại URI đó**, xử lý thành công bằng PUT sẽ tạo tài nguyên và phản hồi **201 Created**.

Ví dụ dự án tích hợp giả định cho phép đối tác định danh kho hàng bằng `externalWarehouseId`:

~~~http
PUT /v1/warehouses/wh-partner-a-001 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "name": "Kho miền Nam",
  "region": "SOUTH",
  "enabled": true
}
~~~

Phản hồi minh họa:

~~~http
HTTP/1.1 201 Created
Location: /v1/warehouses/wh-partner-a-001
Content-Type: application/json

{
  "id": "wh-partner-a-001",
  "name": "Kho miền Nam",
  "region": "SOUTH",
  "enabled": true
}
~~~

**Điểm cần quan sát:**

1. `wh-partner-a-001` do client chọn theo hợp đồng; server không tự sinh một URI đích khác rồi bỏ qua URI PUT.
2. **201 Created** phản ánh việc tạo tài nguyên đích.
3. `Location` trong ví dụ công bố URI tài nguyên mới; nếu dùng, phải trỏ chính xác và không lộ dữ liệu không được phép.
4. Việc tài nguyên chưa tồn tại **không bắt buộc mọi server phải cho phép PUT tạo mới**. API có thể chỉ hỗ trợ thay thế tài nguyên được cấp trước hoặc từ chối giá trị ID ngoài phạm vi được cấp.

### 3.1. Khi nào client được quyền chọn ID?

Hợp đồng cần ghi rõ:

- ID là **định danh do client chọn**, **do server cấp**, hay do hệ thống nguồn/đối tác quản lý?
- ID duy nhất trên toàn hệ thống hay chỉ trong một `partnerId`?
- Có cho tạo tùy ý dưới namespace đó không?
- Có thể đổi ID sau khi tạo không?
- Nếu hai đối tác gửi cùng ID, API phân biệt tenant và quyền như thế nào?

Để tránh lộ dữ liệu, **không tin vào ID trong path như bằng chứng quyền sở hữu**. Server phải xác minh tenant và phạm vi quyền dựa trên danh tính đáng tin cậy. Với URI có ID toàn cục, server phải kiểm soát trường hợp bên gọi cố tình chọn ID đã thuộc người khác.

### 3.2. Chỉ tạo nếu chưa tồn tại: If-None-Match

Một trường hợp rất hữu ích là **create-only**: bên gọi muốn tạo tại URI cụ thể nhưng **tuyệt đối không muốn ghi đè** tài nguyên đang tồn tại. HTTP có điều kiện:

~~~http
PUT /v1/warehouses/wh-partner-a-001 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
If-None-Match: *

{
  "name": "Kho miền Nam",
  "region": "SOUTH",
  "enabled": true
}
~~~

Với `If-None-Match: *`, server chỉ thực hiện phương thức khi **không có representation hiện tại** tại URI đích theo ngữ nghĩa điều kiện của HTTP. Nếu đã tồn tại representation hiện tại và điều kiện không thỏa, kết quả thường là:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/resource-already-exists",
  "title": "Precondition failed",
  "status": 412,
  "detail": "Tài nguyên tại URI này đã tồn tại.",
  "code": "RESOURCE_ALREADY_EXISTS"
}
~~~

`code` là phần mở rộng **do API minh họa định nghĩa**, không phải mã chuẩn bắt buộc. Cơ chế điều kiện vẫn phải phối hợp với phân quyền và xử lý đồng thời ở server để hai request tạo cùng lúc không ghi chồng nhau.

Không nhầm **412** với **409 Conflict**: 412 cho biết **điều kiện HTTP** như `If-None-Match` không được thỏa; 409 thường phản ánh **xung đột trạng thái/nghiệp vụ** không nhất thiết do header điều kiện.

## 4. Thay thế tài nguyên hiện có bằng PUT

Khi URI đích đã tồn tại và yêu cầu PUT thành công, server phải trả **200 OK** hoặc **204 No Content** theo HTTP semantics.

- **200 OK:** response có thể chứa representation hoặc thông tin trạng thái của kết quả.
- **204 No Content:** thao tác thành công nhưng không có body; client không được cố parse JSON từ response rỗng.

Ví dụ client muốn thay thế representation được phép chỉnh sửa của một cửa hàng:

~~~http
PUT /v1/stores/store-hcm-01 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "name": "Cửa hàng Trung tâm",
  "contactEmail": "hcm01@example.com",
  "active": false
}
~~~

Server có thể trả:

~~~http
HTTP/1.1 204 No Content
~~~

Sau thao tác, một request GET mới có thể xác minh trạng thái:

~~~http
GET /v1/stores/store-hcm-01 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "store-hcm-01",
  "name": "Cửa hàng Trung tâm",
  "contactEmail": "hcm01@example.com",
  "active": false,
  "updatedAt": "2026-11-27T08:00:00Z"
}
~~~

`updatedAt` ở ví dụ do server quản lý, nên **body PUT không chứa trường này**. Điều đó không làm ví dụ trở thành PATCH: hợp đồng có thể định nghĩa representation **mà client được phép thay thế** khác với representation **mở rộng do server trả khi đọc**. Quan trọng là mô tả đầy đủ phần trạng thái client chịu trách nhiệm.

## 5. “PUT là thay thế” tác động thế nào đến trường bị thiếu?

Đây là điểm dễ mắc lỗi nhất khi tích hợp. Giả sử tài nguyên hiện có:

~~~json
{
  "name": "Cửa hàng Quận 1",
  "contactEmail": "old@example.com",
  "active": true
}
~~~

Client gửi:

~~~json
{
  "name": "Cửa hàng Quận 1 - Mới"
}
~~~

**Không nên mặc định** server sẽ giữ `contactEmail` và `active` vì hai trường không được gửi. Nếu API định nghĩa PUT là **thay thế toàn bộ phần trạng thái có thể chỉnh sửa**, server có thể áp dụng giá trị mặc định, loại bỏ giá trị cũ hoặc từ chối request thiếu trường bắt buộc.

| Trạng thái field | Câu hỏi phải chốt trong hợp đồng |
| --- | --- |
| **Không có trong body** | Là thiếu dữ liệu bắt buộc, bị reset hay có ý nghĩa riêng? |
| **Có giá trị `null`** | Được phép xóa giá trị, không hợp lệ hay khác với vắng mặt? |
| **Có chuỗi rỗng** | Hợp lệ, đồng nghĩa xóa hay phải trả validation error? |
| **Field server-managed** | Client không được gửi, được gửi nhưng bỏ qua hay phải giữ bất biến? |
| **Field bất biến** | Có thể lặp lại đúng giá trị cũ, nhưng không được đổi? |
| **Collection con** | Thay toàn bộ danh sách, thay một phần hay do endpoint riêng quản lý? |

Vì PUT mang ý nghĩa **tạo hoặc thay thế trạng thái tài nguyên đích**, thiết kế phù hợp thường yêu cầu client gửi **đủ các trường cần thiết để mô tả trạng thái đích của phần tài nguyên được thay thế**. Không nên âm thầm diễn giải PUT là “chỉ sửa những trường xuất hiện” nếu không có hợp đồng rõ ràng; đó thường là bài toán phù hợp hơn với PATCH.

### 5.1. Tại sao không nhất thiết phải gửi mọi trường GET trả về?

Server có thể có `id`, `createdAt`, `updatedAt`, `version` và trạng thái tính toán. Client không cần, thậm chí **không được**, thay những giá trị này. Một thiết kế rõ ràng tách:

- **PUT request schema:** trạng thái client được phép và phải cung cấp.
- **GET response schema:** trạng thái tài nguyên công bố cho bên gọi, có cả metadata.
- **Quy tắc replace:** những trường PUT không đề cập được xử lý thế nào, trường nào được giữ do server quản lý.

Không nên yêu cầu client gửi `createdAt` giả chỉ để “đủ toàn bộ JSON”; điều đó làm hợp đồng khó dùng và tạo rủi ro ghi đè dữ liệu nội bộ.

### 5.2. Nếu thực sự chỉ cần thay một trường?

Ví dụ chỉ muốn đổi email liên hệ mà giữ nguyên các trường khác, có thể xem xét PATCH:

~~~http
PATCH /v1/stores/store-hcm-01 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{
  "contactEmail": "new@example.com"
}
~~~

Đây là ví dụ **JSON Merge Patch**: những trường không xuất hiện được giữ theo ngữ nghĩa của media type này; khi giá trị `null` xuất hiện, nó có ý nghĩa xóa member theo RFC 7396. Không áp dụng ngữ nghĩa này cho mọi PATCH media type, và server phải công bố hỗ trợ.

## 6. PUT idempotent: một yêu cầu lặp lại có ý nghĩa gì?

**PUT là phương thức idempotent theo ngữ nghĩa HTTP.** Nghĩa là **hiệu ứng dự kiến trên server** của nhiều request PUT giống hệt nhau có cùng ý nghĩa như một request PUT, đối với trạng thái đích mà phương thức yêu cầu.

~~~text
PUT /v1/stores/store-hcm-01
{ "name": "Cửa hàng Trung tâm", "active": true }

Lần 1  -> trạng thái đích: name="Cửa hàng Trung tâm", active=true
Lần 2  -> trạng thái đích: name="Cửa hàng Trung tâm", active=true
Lần n  -> trạng thái đích: name="Cửa hàng Trung tâm", active=true
~~~

Đây là **tính chất ngữ nghĩa của thao tác PUT**, không phải lời hứa rằng mọi response giống nhau, không phát sinh log hay server không xử lý gì thêm. Ví dụ:
- Lần PUT đầu tiên tạo tài nguyên có thể trả **201**.
- Lần PUT thứ hai thay thế tài nguyên đã tồn tại có thể trả **200** hoặc **204**.
- Log, audit hoặc số liệu thống kê có thể ghi nhận nhiều request.

Tuy nhiên, **API không nên gắn PUT cho một thao tác mà mỗi lần gọi lại làm tăng số tiền, tăng số lượng hay tạo thêm giao dịch không chủ ý**. Ví dụ `PUT /wallets/123/increment` với mỗi request tăng số dư là một lựa chọn method sai ngữ nghĩa, trừ khi thực chất đang thay thế một tài nguyên đã định danh và hiệu ứng lặp lại không đổi.

### 6.1. Idempotent không đồng nghĩa “gửi lại lúc nào cũng an toàn”

Vẫn phải xét:

- **Request giống hệt hay không?** Payload thay đổi giữa hai lần thì không phải lặp cùng thao tác.
- **Trạng thái có thể đổi giữa các lần?** Đối tác khác có thể đã sửa tài nguyên.
- **Có điều kiện `If-Match`?** Khi phiên bản đổi, retry có thể nhận **412**.
- **Có tác dụng phụ bên ngoài?** Ví dụ email thông báo, webhook, thanh toán; API phải giới hạn tác dụng phụ theo ngữ nghĩa đã cam kết.
- **Có mất quyền hoặc tài nguyên chuyển trạng thái?** Request mới có thể bị từ chối hợp lệ.

Idempotency giúp lý giải retry, nhưng không tự bảo đảm **exactly-once delivery**, không xóa race condition và không thay cơ chế đối soát.

## 7. Khi nhiều client cùng PUT: lost update và precondition

Giả sử hai đối tác cùng đọc cấu hình cửa hàng:

~~~text
GET /v1/stores/store-hcm-01
       |
       +-- Client A đọc ETag "store-v4"
       |
       +-- Client B đọc ETag "store-v4"

A PUT thay email  -> phiên bản tăng thành "store-v5"
B PUT từ bản v4    -> có nguy cơ ghi đè email A vừa đổi
~~~

Nếu API cho phép PUT thay thế nhiều trường, client B có thể gửi representation cũ và **ghi đè phần thay đổi mới của A**. Đây là **lost update**. HTTP có **conditional request** để phòng tránh.

### 7.1. GET lấy ETag

~~~http
GET /v1/stores/store-hcm-01 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "store-v4"

{
  "id": "store-hcm-01",
  "name": "Cửa hàng Quận 1",
  "contactEmail": "old@example.com",
  "active": true
}
~~~

ETag giúp client nhận diện phiên bản của **selected representation**. Trong tình huống kiểm soát cập nhật, nên sử dụng **strong ETag** phù hợp và quy tắc server công bố.

### 7.2. PUT kèm If-Match

~~~http
PUT /v1/stores/store-hcm-01 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "store-v4"

{
  "name": "Cửa hàng Quận 1",
  "contactEmail": "new@example.com",
  "active": true
}
~~~

Nếu phiên bản vẫn khớp và các điều kiện nghiệp vụ được thỏa, PUT có thể thành công (200 hoặc 204 với tài nguyên hiện có). Nếu dữ liệu đã thay đổi, response thường là:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/resource-version-changed",
  "title": "Precondition failed",
  "status": 412,
  "detail": "Tài nguyên đã thay đổi. Hãy tải bản mới trước khi ghi.",
  "code": "RESOURCE_VERSION_CHANGED"
}
~~~

Client cần **GET bản mới, so sánh và giải quyết xung đột**, không tự động bỏ `If-Match` để PUT lại. Cơ chế này thường được gọi là **optimistic concurrency control**.

### 7.3. Nếu server bắt buộc client dùng điều kiện

Một API có thể công bố rằng thao tác thay thế phải có `If-Match` để tránh ghi đè. Khi client không gửi precondition bắt buộc, **428 Precondition Required** là một HTTP status thích hợp (RFC 6585).

| Trường hợp | Status minh họa |
| --- | --- |
| Có điều kiện `If-Match`, nhưng không khớp | **412 Precondition Failed** |
| Hợp đồng bắt buộc precondition, nhưng client không gửi | **428 Precondition Required** |
| Xung đột nghiệp vụ không phát sinh từ điều kiện HTTP | Thường **409 Conflict** |

**Lưu ý chuyên sâu:** khi server biến đổi representation từ PUT trước khi lưu (ví dụ chuẩn hóa trường hoặc sinh metadata), HTTP có quy tắc hạn chế việc trả validator như `ETag` hoặc `Last-Modified` trong **response thành công trực tiếp của PUT**. Theo RFC 9110, server **không được gửi validator** trong response PUT thành công trừ khi representation được lưu không qua biến đổi và validator phản ánh representation mới. Ví dụ bài học chủ động dùng **GET sau PUT** để lấy ETag mới, tránh mặc định rằng PUT luôn trả ETag.

## 8. PUT, POST và PATCH: chọn đúng ngữ nghĩa thay vì chọn theo thói quen

| Tiêu chí | PUT | POST | PATCH |
| --- | --- | --- | --- |
| **Ý định chính** | Tạo hoặc thay thế trạng thái **tài nguyên đích** | Gửi dữ liệu cho tài nguyên đích xử lý theo ngữ nghĩa riêng, thường tạo mới/thực thi thao tác | Áp dụng tập thay đổi một phần lên tài nguyên |
| **URI đích** | Client biết URI tài nguyên cần tạo/thay thế | Có thể là tập hợp hoặc điểm xử lý; server thường quyết định ID tài nguyên mới | URI tài nguyên cần thay đổi |
| **Idempotent theo HTTP?** | **Có** | **Không mặc nhiên** | **Không mặc nhiên** |
| **Request body thường gặp** | Representation trạng thái đích theo schema | Payload tạo mới, lệnh nghiệp vụ hoặc dữ liệu gửi xử lý | Tài liệu patch theo media type công bố |
| **Response thành công thường gặp** | 201 nếu tạo, 200/204 nếu thay thế | 200/201/202/204 tùy nghiệp vụ | 200/204 thường gặp, tùy hợp đồng |
| **Rủi ro phổ biến** | Ghi đè trường bị thiếu hoặc phiên bản mới | Gửi lại sau timeout tạo giao dịch trùng | Merge sai, sửa trường ngoài quyền hoặc xung đột |

### 8.1. Ba tình huống với cùng miền “cửa hàng”

**Tạo cửa hàng với ID do server cấp:**

~~~http
POST /v1/stores HTTP/1.1
Content-Type: application/json

{ "name": "Cửa hàng Quận 1" }
~~~

Server có thể tạo `/v1/stores/store-901`, trả 201 và `Location`.

**Đồng bộ trạng thái đầy đủ tại ID do đối tác cấp:**

~~~http
PUT /v1/stores/store-hcm-01 HTTP/1.1
Content-Type: application/json

{
  "name": "Cửa hàng Quận 1",
  "contactEmail": "store01@example.com",
  "active": true
}
~~~

Server tạo hoặc thay thế tại URI cụ thể, **nếu được hợp đồng cho phép**.

**Đổi đúng một trường:**

~~~http
PATCH /v1/stores/store-hcm-01 HTTP/1.1
Content-Type: application/merge-patch+json

{ "active": false }
~~~

Server áp dụng thay đổi theo media type hỗ trợ. Trong thực tế, PUT có thể dùng cho thao tác cập nhật ở hệ thống đơn giản, nhưng nếu contract ngầm giữ các field bị thiếu như PATCH thì sẽ tạo bất ngờ khi tích hợp.

### 8.2. Khi nào không nên dùng PUT?

- Khi client **chưa biết URI của tài nguyên mới** và server sẽ cấp ID.
- Khi thao tác là **lệnh có tác dụng phụ mỗi lần chạy**, ví dụ “thanh toán 100.000 VND”, không phải thay thế trạng thái của một tài nguyên có định danh.
- Khi chỉ gửi một phần thuộc tính và muốn giữ các trường khác theo cơ chế patch.
- Khi một thao tác phải được xử lý bất đồng bộ theo luồng lệnh riêng, và resource đích chưa được mô hình hóa rõ.

Không có quy tắc “PUT cho update, POST cho create” tuyệt đối: **PUT có thể tạo** khi target chưa tồn tại và server cho phép; **POST cũng có thể tạo hoặc thực hiện nghiệp vụ khác**.

## 9. Các lỗi và status cần thiết kế cho endpoint PUT

HTTP status phải phản ánh kết quả thực tế, không chỉ đặt `success: false` trong response 200. Một error contract rõ giúp client biết khi nào sửa dữ liệu, tải lại trạng thái hoặc báo vận hành.

| Tình huống | HTTP status thường phù hợp | Hành vi client |
| --- | --- | --- |
| Tạo mới thành công tại target URI | **201 Created** | Lưu URI và trạng thái tài nguyên |
| Thay thế tài nguyên đã tồn tại thành công | **200 OK** hoặc **204 No Content** | Đọc body nếu có; không parse body của 204 |
| JSON hỏng cú pháp | **400 Bad Request** | Sửa cú pháp request |
| Body sai schema/ngữ nghĩa | **400** hoặc **422 Unprocessable Content** theo hợp đồng | Sửa input |
| Media type không được hỗ trợ | **415 Unsupported Media Type** | Đổi `Content-Type`/định dạng |
| Thiếu thông tin xác thực | **401 Unauthorized** | Xác thực theo luồng hợp lệ |
| Không đủ quyền tạo/thay thế target | **403 Forbidden**; một số trường hợp 404 để ẩn tài nguyên | Kiểm tra phạm vi quyền |
| Không hỗ trợ PUT tại URI đó | **405 Method Not Allowed** với `Allow` thích hợp | Dùng method/endpoint được hỗ trợ |
| Xung đột trạng thái nghiệp vụ | **409 Conflict** | Đọc trạng thái, giải quyết xung đột |
| `If-Match` hoặc `If-None-Match` không khớp | **412 Precondition Failed** | Xử lý điều kiện, không bỏ qua bảo vệ |
| Thiếu precondition bắt buộc | **428 Precondition Required** | Thêm điều kiện theo hợp đồng |
| Vượt hạn mức | **429 Too Many Requests** | Giảm tốc; theo `Retry-After` nếu có |
| Máy chủ tạm không sẵn sàng | **503 Service Unavailable** | Cân nhắc retry an toàn và có giới hạn |

Không cần trả đủ tất cả status này trong mọi API; hãy **chọn và công bố những trường hợp thực tế**. Khi trả lỗi có body, có thể dùng **RFC 9457 Problem Details** với `type`, `title`, `status`, `detail` và trường mở rộng `code`, `requestId`. Chương trình nên phân nhánh theo **status và mã lỗi ổn định**, không dựa vào thông điệp có thể được dịch.

### 9.1. Vì sao 404 không tự động có nghĩa “PUT sẽ tạo”?

Nếu tài nguyên chưa tồn tại, PUT **có thể** tạo nếu server cho phép. Nhưng nếu target nằm ngoài phạm vi cho phép, ID không hợp lệ hoặc API chỉ hỗ trợ thay thế bản ghi có trước, request có thể bị từ chối theo status/hợp đồng tương ứng. Client không được coi 404 trước đó là lời hứa rằng lần PUT tiếp theo sẽ thành công tạo mới.

### 9.2. An toàn khi báo lỗi

Không trả stack trace, truy vấn SQL, credential hoặc dữ liệu của tenant khác. Nếu client gửi PUT đến ID của tổ chức khác, lỗi cũng không nên tiết lộ thông tin riêng tư không được phép. Dùng `requestId` để hai đội đối chiếu sự cố, nhưng request ID **không phải token xác thực**.

## 10. Bảo mật và vòng đời tài nguyên khi cho phép PUT

PUT là thao tác **không safe**: nó có thể thay đổi trạng thái tài nguyên. Do đó server cần:

1. **Authentication:** xác minh danh tính bên gọi.
2. **Authorization:** kiểm tra quyền **tạo hoặc thay thế đúng target**, bao gồm tenant và các thuộc tính được phép chỉnh sửa.
3. **Validation:** áp dụng schema, ràng buộc miền và kiểm tra dữ liệu bất biến.
4. **Concurrency:** chống ghi đè khi nhiều client cùng sửa, nếu nghiệp vụ yêu cầu.
5. **Audit:** lưu lịch sử thay đổi an toàn theo chính sách, không để lộ bí mật.
6. **Rate limit và kích thước payload:** bảo vệ tài nguyên hệ thống.
7. **Xử lý thay đổi vòng đời:** quy định khi tài nguyên đã khóa, đóng, bị xóa mềm hoặc ID chuyển sở hữu.

Ví dụ, đối tác A gửi `PUT /v1/stores/store-of-partner-b` không có quyền, dù JSON hợp lệ. Server không thể coi “client biết URL” là bằng chứng quyền. Các trường nhạy cảm như `ownerTenantId`, `createdAt` hoặc `balance` không nên được sửa chỉ bằng cách thêm vào body, kể cả một field có trong response GET.

### 10.1. Xử lý xóa và tạo lại

Nếu tài nguyên đã bị xóa mềm, `PUT` vào cùng URI có **khôi phục** tài nguyên, **tạo mới**, hay **bị từ chối**? Đây là quyết định nghiệp vụ quan trọng vì nhiều hệ thống có yêu cầu giữ lịch sử. Hợp đồng phải nêu rõ việc tái sử dụng ID, phạm vi duy nhất và các ràng buộc sau khi xóa, không suy luận chỉ từ method.

## 11. Độ tin cậy: PUT giúp retry, nhưng không thay thiết kế hệ thống

Ví dụ client gửi `PUT /v1/stores/store-hcm-01` rồi kết nối mất trước khi nhận response. Có thể server chưa nhận, đang xử lý hoặc đã ghi xong. Vì PUT là idempotent, **gửi lại request giống hệt** có thể là một chiến lược phục hồi phù hợp hơn so với POST tạo mới; tuy vậy cần xét đồng thời dữ liệu và điều kiện phiên bản.

~~~text
Client                        API                       Database
  |                            |                           |
  |---- PUT target + body ----->|                           |
  |                            |---- thay thế ------------>|
  |                            |<--- commit ---------------|
  X<--- response mất ----------|                           |
  |                            |                           |
  |---- PUT giống hệt -------->|   Có thể áp dụng lại trạng thái đích
  |                            |   nhưng phải xét precondition
~~~

**Khi có `If-Match`:** request đầu có thể đã thành công và ETag đổi. Retry cùng header cũ có thể nhận 412. Điều đó **không tự chứng minh** request đầu thất bại; client nên GET tài nguyên, xác minh trạng thái mục tiêu và quyết định bước tiếp theo.

**Khi có `If-None-Match: *`:** lần PUT tạo đầu thành công, retry create-only nhận 412 vì tài nguyên đã tồn tại. Client phải phân biệt “đã có kết quả của tôi” với “một đối tượng khác chiếm ID”; dùng định danh nghiệp vụ và bằng chứng phù hợp, không mặc định 412 là thành công.

**Khi có tác dụng phụ ngoài tài nguyên:** nếu mỗi lần PUT gửi email hoặc tạo một hóa đơn mới, server phải kiểm soát hành vi đó; tính idempotent của PUT không cho phép tăng tác dụng phụ nghiệp vụ tùy ý.

### 11.1. Chính sách retry phù hợp

- Chỉ retry **lỗi tạm thời** khi hợp đồng và ngữ nghĩa an toàn cho phép.
- Dùng **exponential backoff**, **jitter** và giới hạn tổng thời gian/số lần.
- Tôn trọng `Retry-After` nếu có, nhưng không gửi lại vô hạn.
- Với lỗi validation, 401, 403, 409 hoặc 412, thường cần sửa dữ liệu/quyền/điều kiện trước khi gọi lại.
- Có thể dùng GET hoặc cơ chế tra cứu để xác minh trạng thái sau timeout.
- Nếu đang đồng bộ dữ liệu theo phiên bản, đừng dùng retry mù để ghi đè thay đổi của nguồn khác.

## 12. Hợp đồng API và tương thích phiên bản của PUT

Cách PUT xử lý **trường thiếu, `null`, field chỉ đọc, enum mới, default và validation** là một phần của hợp đồng. Những thay đổi tưởng nhỏ có thể phá vỡ client:

| Thay đổi | Rủi ro |
| --- | --- |
| Thêm field PUT bắt buộc | Client cũ không gửi field -> request thất bại |
| Đổi nghĩa “field vắng mặt” từ reset sang giữ nguyên | Client nhận kết quả khác và mất dữ liệu/logic sai |
| Cho phép client đổi trường trước đây bất biến | Phát sinh rủi ro bảo mật và nhất quán |
| Đổi 201 thành 200 khi thực tế vẫn tạo mới | Client xử lý sai vòng đời tài nguyên |
| Đổi ID hoặc URI chuẩn | Client cũ vẫn PUT đến URI đã lưu |
| Bắt buộc `If-Match` mà không báo trước | Client cũ nhận 428, không thể cập nhật |
| Đổi giá trị enum hoặc đơn vị dữ liệu | Dữ liệu có thể bị hiểu sai dù JSON parse thành công |
| Thay response 200 có body thành 204 rỗng | Client cố đọc body có thể lỗi |

Trong thiết kế thực tế, nên khai báo operation trong **OpenAPI** để client biết request schema, status, header và response:

~~~yaml
openapi: 3.1.0
info:
  title: Store Integration API
  version: 1.0.0
paths:
  /v1/stores/{storeId}:
    put:
      summary: Tạo hoặc thay thế thông tin cửa hàng tại ID được phép
      parameters:
        - name: storeId
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [name, contactEmail, active]
              properties:
                name:
                  type: string
                contactEmail:
                  type: string
                active:
                  type: boolean
      responses:
        "201":
          description: Tạo tài nguyên mới
        "200":
          description: Thay thế thành công, có response body
        "204":
          description: Thay thế thành công, không có response body
        "412":
          description: Điều kiện cập nhật không thỏa
        "422":
          description: Dữ liệu không hợp lệ theo ràng buộc API
~~~

Đây là **bản rút gọn để minh họa**, chưa khai báo security scheme, schema response, headers và mọi lỗi. Hợp đồng triển khai phải hoàn thiện những phần đó, thống nhất trường bắt buộc với cách server xử lý và mô tả rõ **có chấp nhận PUT tạo mới hay không**.

## 13. Tình huống thực hành: đồng bộ cấu hình cửa hàng giữa hai hệ thống

Hệ thống A là nguồn dữ liệu cấu hình cửa hàng; B dùng dữ liệu đó để điều phối đơn hàng. Mỗi cửa hàng có `externalStoreId` duy nhất trong một đối tác và A muốn đồng bộ trạng thái định kỳ.

### 13.1. Quyết định thiết kế

| Vấn đề | Quyết định minh họa |
| --- | --- |
| **URI đích** | `PUT /v1/partners/{partnerId}/stores/{externalStoreId}` |
| **Định danh** | Cặp `partnerId + externalStoreId` duy nhất và ổn định |
| **Tạo mới** | Cho phép tạo tại URI khi chưa tồn tại và quyền hợp lệ |
| **Thay thế** | Body chứa tất cả field do A quản lý: tên, email, active |
| **Field do B quản lý** | ID nội bộ, createdAt, updatedAt và trạng thái tính toán không thể bị A ghi đè |
| **Đồng thời** | Khi cập nhật tương tác, dùng `If-Match` và ETag theo hợp đồng |
| **Lỗi** | 401/403/422/409/412/429/503 theo tình huống thực tế |
| **Phục hồi** | GET để xác minh sau timeout; retry có backoff và chống ghi đè |
| **Phiên bản** | Thay đổi schema và quy tắc field phải được đánh giá tương thích |

Tất cả các con số, URI và quy tắc là **ví dụ học tập**, không phải yêu cầu sẵn có của một hệ thống thật.

### 13.2. Minh họa hai cách tránh ghi đè

**Nhánh A – lần đầu tạo tại target URI**

~~~http
PUT /v1/partners/partner-a/stores/store-hcm-01 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
If-None-Match: *

{
  "name": "Cửa hàng Quận 1",
  "contactEmail": "hcm01@example.com",
  "active": true
}
~~~

Server xác minh quyền thuộc `partner-a` và khi chưa tồn tại có thể trả 201. Khi ID đã tồn tại, trả 412 cho điều kiện create-only không thỏa.

**Nhánh B – thay thế có kiểm tra phiên bản**

1. GET cửa hàng, lấy strong ETag.
2. Xây body đầy đủ theo trạng thái mong muốn.
3. PUT với `If-Match` là ETag vừa đọc.
4. Nếu 204/200, xác nhận thành công; nếu 412, GET lại và so sánh để giải quyết xung đột.
5. Nếu timeout, GET để kiểm tra liệu trạng thái mục tiêu đã được áp dụng.

~~~text
GET store -> ETag "v7"
       |
PUT store + If-Match "v7"
       |
       +-- 200/204 -> Xác nhận thành công
       |
       +-- 412 -> Đọc lại phiên bản, giải quyết xung đột
       |
       +-- Timeout -> GET kiểm tra trạng thái rồi mới quyết định retry
~~~

### 13.3. Tiêu chí nghiệm thu

- URI do client chọn chỉ được tạo/thay thế khi ID và quyền hợp lệ.
- PUT tạo mới trả **201**; PUT thay thế hiện có trả **200 hoặc 204**.
- Khi body thiếu field bắt buộc, phản hồi đúng error contract, không âm thầm giữ trạng thái cũ nếu hợp đồng là replace.
- Không cho đổi trường bất biến hoặc trường thuộc tenant khác.
- `If-None-Match: *` ngăn ghi đè khi client chỉ muốn tạo.
- `If-Match` không khớp trả **412**, tránh ghi đè cập nhật người khác.
- Retry request giống hệt không tạo nhiều tài nguyên khác nhau hay nhiều tác dụng phụ nghiệp vụ ngoài dự kiến.
- GET sau PUT phản ánh trạng thái mới theo cam kết nhất quán của API.

## 14. Những ngộ nhận phổ biến

| Ngộ nhận | Hiểu đúng |
| --- | --- |
| “PUT chỉ dùng để cập nhật, không bao giờ tạo.” | PUT có thể tạo tại URI đích nếu server cho phép; khi tạo thành công trả 201 |
| “PUT lúc nào cũng tạo nếu URL chưa tồn tại.” | Server có quyền áp dụng chính sách và ràng buộc tạo mới |
| “PUT và PATCH đều chỉ thay field được gửi.” | PUT mang ngữ nghĩa tạo/thay thế; PATCH áp dụng thay đổi theo media type |
| “PUT và POST chỉ khác tên method.” | PUT tác động một tài nguyên đích xác định; POST để tài nguyên đích xử lý body theo ngữ nghĩa riêng |
| “Idempotent nghĩa là response nào cũng giống nhau.” | Xét hiệu ứng dự kiến, không yêu cầu status/body giống hệt |
| “Idempotent nghĩa là không cần xử lý concurrency.” | Vẫn có race condition/lost update; dùng precondition khi thích hợp |
| “If-Match là idempotency key.” | If-Match là điều kiện so với validator/phiên bản; idempotency key nhận diện ý định request theo cơ chế riêng |
| “Field thiếu trong PUT chắc chắn giữ nguyên.” | Cần hợp đồng thay thế; field thiếu có thể bị reset/từ chối |
| “Một URI biết được là một URI được phép ghi.” | Server phải xác thực và kiểm tra quyền trên đúng đối tượng |
| “204 trả JSON rỗng `{}`.” | 204 không có response body |
| “Nếu retry PUT với If-Match nhận 412 thì request đầu thất bại.” | Có thể request đầu đã thành công làm ETag đổi; cần kiểm tra trạng thái |
| “Đổi từ 200 sang 204 không ảnh hưởng client.” | Client có thể phụ thuộc body; phải đánh giá tương thích |

## 15. Câu hỏi tự kiểm tra

**Câu 1:** Client có quyền tạo bản ghi với ID `wh-01` và gửi PUT vào `/warehouses/wh-01` khi chưa tồn tại. Thành công nên trả status gì?

**Trả lời:** **201 Created**, vì server đã tạo tài nguyên đích. Quyền tạo và schema phải được kiểm tra trước.

**Câu 2:** Cùng request PUT được gửi hai lần; lần đầu trả 201, lần hai trả 204. Điều này có vi phạm idempotent không?

**Trả lời:** Không. Hiệu ứng dự kiến lên trạng thái tài nguyên vẫn như nhau, dù response khác vì tài nguyên đã tồn tại ở lần sau.

**Câu 3:** Một client chỉ muốn sửa `contactEmail`, không muốn đụng đến `name` và `active`. Nên cân nhắc PUT hay PATCH?

**Trả lời:** **PATCH** với media type và schema phù hợp thường rõ hơn. Nếu dùng PUT, phải gửi đủ representation của phần trạng thái cần thay thế và hiểu quy tắc trường vắng mặt.

**Câu 4:** Client A đọc ETag v4; client B sửa lên v5; A PUT với `If-Match: "v4"`. Nên xử lý thế nào?

**Trả lời:** Server thường trả **412 Precondition Failed**, A đọc bản mới rồi giải quyết xung đột, không tự động bỏ header để ghi đè.

**Câu 5:** Client dùng `If-None-Match: *` để tạo và bị timeout. Lần retry nhận 412. Có thể kết luận yêu cầu đầu đã thất bại?

**Trả lời:** Không. Yêu cầu đầu có thể đã tạo tài nguyên. Cần GET/tra cứu và xác minh ID, quyền, trạng thái phù hợp.

**Câu 6:** Server muốn bắt buộc mọi PUT thay thế phải có `If-Match`. Nếu client bỏ qua header, status nào có thể dùng?

**Trả lời:** **428 Precondition Required** phù hợp nếu chính sách yêu cầu điều kiện trước thao tác. Server phải công bố quy tắc đó cho client.

## 16. Checklist trước khi công bố endpoint PUT

- [ ] **Target URI** nhận diện rõ tài nguyên; ID do ai cấp, duy nhất theo phạm vi nào?
- [ ] API có **cho phép tạo tại URI chưa tồn tại** hay chỉ cho thay thế?
- [ ] Request body mô tả đủ **trạng thái có thể thay thế**, kèm quy tắc thiếu field/`null`/default.
- [ ] Những field do server quản lý hoặc bất biến có quy tắc rõ ràng.
- [ ] Trả **201** khi tạo thành công; **200/204** khi thay thế thành công.
- [ ] Không gửi body cho **204 No Content**.
- [ ] Client không thể PUT vào tài nguyên/tenant ngoài quyền.
- [ ] Có validation và mã lỗi nhất quán cho cú pháp, schema, xung đột, quyền và media type.
- [ ] Khi cần chống lost update, hỗ trợ `ETag` và `If-Match`.
- [ ] Khi cần create-only, xem xét `If-None-Match: *`.
- [ ] Có chính sách retry/timeout, quan sát sự cố và giới hạn lưu lượng phù hợp.
- [ ] Không dùng PUT cho thao tác tăng dần hoặc tạo giao dịch mới sau mỗi lần retry.
- [ ] API mô tả hành vi khi tài nguyên bị xóa mềm, khóa, chuyển chủ sở hữu hoặc ID tái sử dụng.
- [ ] OpenAPI, ví dụ HTTP và kiểm thử hợp đồng phản ánh đúng triển khai.
- [ ] Thay đổi ngữ nghĩa PUT, field hay response được đánh giá như thay đổi tương thích phiên bản.

## 17. Kết luận

**PUT yêu cầu tạo hoặc thay thế trạng thái tại một URI đích xác định.** Khi tài nguyên chưa tồn tại và API cho phép tạo, phản hồi thành công là **201 Created**; khi thay thế tài nguyên hiện có thành công, phản hồi là **200 OK** hoặc **204 No Content**. PUT **idempotent** theo ngữ nghĩa HTTP, nhưng không có nghĩa mọi lần retry đều an toàn trước cạnh tranh, quyền thay đổi hoặc tác dụng phụ ngoài dự kiến.

Thiết kế PUT tốt không dừng ở việc gắn method vào một URL. Nó phải làm rõ **quyền chọn ID, schema thay thế, trường bất biến, điều kiện cập nhật, mã phản hồi, lỗi, cách phục hồi sau timeout và chính sách tương thích**. Khi những điều đó là cam kết rõ ràng, hai hệ thống có thể đồng bộ tài nguyên một cách dễ dự đoán ngay cả khi hoạt động và được triển khai độc lập.

**Tài liệu tham khảo:** RFC 9110 (*HTTP Semantics*, đặc biệt ngữ nghĩa PUT và conditional requests); RFC 9111 (*HTTP Caching*); RFC 6585 (*Additional HTTP Status Codes*, bao gồm 428); RFC 7396 (*JSON Merge Patch*); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1. Các endpoint, ID và chính sách trong bài là ví dụ học tập, không phải quy định bắt buộc của mọi API.
