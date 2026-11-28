# API error response — Trả lỗi phân quyền an toàn, nhất quán và có thể kiểm toán

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, một API phải xác minh **principal, action, resource và context** trước khi đọc hoặc thay đổi dữ liệu. Quyết định có thể kết hợp RBAC, ABAC, quyền trên đối tượng, tenant, quan hệ sở hữu và các chính sách kiểm soát bổ sung. Bài **API error response**, thuộc chương **API authorization**, tập trung vào **cách API phản hồi khi yêu cầu không được cấp quyền hoặc không thể đánh giá quyền một cách đáng tin**.

Sau bài học, người học có thể:

1. Phân biệt chính xác **401 Unauthorized, 403 Forbidden, 404 Not Found** và các mã lỗi thường gặp khi authorization có liên quan như **400, 409, 412, 422, 429, 500, 503**.
2. Thiết kế phản hồi **không tiết lộ tài nguyên ngoài quyền**, đồng thời đủ ổn định cho client xử lý đăng nhập, thông báo, retry và hỗ trợ người dùng.
3. Phân biệt **DENY**, **NOT_APPLICABLE**, **INDETERMINATE**, **authentication failure**, **resource not found** và **business conflict** mà không biến lỗi nội bộ thành PERMIT.
4. Xây dựng **error contract** với HTTP status, mã lỗi máy đọc, thông điệp an toàn, correlation/request ID và hướng xử lý thích hợp; không trả permission graph hay token nhạy cảm ra ngoài.
5. Giải thích các rủi ro **user/resource enumeration, BOLA/IDOR, cross-tenant metadata leak, side channel, cache sai, retry sai** và cách kiểm thử chúng.
6. Triển khai mapper lỗi và middleware TypeScript có ranh giới tin cậy rõ, kết hợp **PEP/PDP/PIP**, audit, kiểm thử âm tính và bài tập tình huống.

## 1. Vì sao error response cũng là một phần của bảo mật?

Hãy xét API:

~~~http
GET /api/tenants/north/invoices/inv-81
Authorization: Bearer <verified-access-token>
~~~

Giả sử user An đã đăng nhập ở tenant **north** nhưng không có quyền xem invoice **inv-81**. Server có thể đúng khi không trả invoice, nhưng **cách báo lỗi** vẫn ảnh hưởng tới bảo mật:

~~~text
Phản hồi A:
  403 Forbidden
  "Invoice inv-81 thuộc tenant south,
   owner là finance-chief, bạn không có role finance_admin."

Phản hồi B:
  404 Not Found
  "Không tìm thấy tài nguyên."

Phản hồi C:
  403 Forbidden
  "Bạn không được phép thực hiện thao tác này."
~~~

Phản hồi A đã tiết lộ **tenant, owner, cấu trúc role và sự tồn tại của invoice**. Phản hồi B có thể phù hợp khi policy yêu cầu che giấu sự tồn tại của object. Phản hồi C có thể phù hợp khi client vốn được phép biết object tồn tại nhưng không được thực hiện action.

**Bảo vệ dữ liệu không chỉ là không trả nội dung tài liệu; còn phải bảo vệ thông tin về sự tồn tại, quan hệ, người sở hữu và cấu trúc phân quyền khi chúng nhạy cảm.**

Mặt khác, mọi lỗi đều trả 404 cũng có thể làm người dùng và hệ thống vận hành khó phân biệt token hết hạn, không đủ quyền, resource không tồn tại hoặc authorization service đang lỗi. Cần một **hợp đồng nhất quán theo mức độ thông tin mà caller được phép biết**.

### 1.1. Error response không quyết định quyền thay PDP

Quyết định quyền thường đi qua:

~~~text
Client
  -> xác thực actor / token
  -> xác định action tại server
  -> resolve resource và tenant thật
  -> PDP kiểm tra policy và evidence
  -> PEP chỉ thực thi khi có PERMIT
  -> response thành công hoặc lỗi an toàn
~~~

Một lỗi **403**, **404** hay **503** là *biểu diễn ra giao thức* của trạng thái xử lý; nó không phải thuật toán authorization. Nếu PDP trả **DENY** nhưng code vẫn update database rồi trả 403, hệ thống **vẫn bị lỗi bảo mật**.

**Bất biến:** mọi yêu cầu không có PERMIT hợp lệ phải không gây ra protected side effect hoặc tiết lộ protected data.

### 1.2. Phân biệt ba câu hỏi

1. **Authentication:** server biết người gọi là ai, token có hợp lệ không?
2. **Authorization:** principal này có quyền thực hiện action trên resource/context hiện hành không?
3. **Response disclosure:** caller được biết *bao nhiêu* về việc tài nguyên tồn tại, nguyên nhân từ chối hoặc trạng thái nội bộ?

Ba câu hỏi liên quan nhưng không đồng nhất. Một principal bị từ chối **document.read** có thể được phép biết document tồn tại qua **document.discover**; một principal khác không có cả hai quyền thì có thể nhận 404 để tránh lộ metadata.

## 2. Nguyên tắc cốt lõi của lỗi phân quyền

Một API authorization error được thiết kế tốt cần đạt đồng thời:

| Nguyên tắc | Cách áp dụng |
| --- | --- |
| **Fail closed** | DENY, NOT_APPLICABLE hoặc INDETERMINATE không trở thành PERMIT |
| **Đúng ngữ nghĩa** | Phân biệt thiếu authentication, thiếu permission, object hidden và hạ tầng lỗi |
| **Không rò metadata** | Không lộ owner, tenant, group, policy path, role, object classification trái quyền |
| **Ổn định cho client** | Có mã lỗi/kiểu response nhất quán, không buộc client parse câu tiếng Việt |
| **Không nhận quyền từ client** | Tenant, owner, isAdmin, role và decision phải từ server/PIP đáng tin |
| **Chống enumeration** | Dùng 404/response shape nhất quán khi cần che giấu existence |
| **Khả năng điều tra** | Gắn request ID; log/audit lý do chi tiết ở nơi bảo vệ, không trong body public |
| **Không gây retry sai** | Thiếu quyền không phải lỗi có thể tự sửa bằng lặp request; outage có chính sách retry riêng |
| **Bảo vệ cache** | Response theo quyền không được chia sẻ giữa principal/tenant/context sai |
| **Không dựa vào UI** | API vẫn từ chối dù client bỏ qua menu, disabled button hay gọi trực tiếp |

Một lỗi có message thân thiện không bù được thiếu PEP. Cũng không nên dùng câu **“bạn không có quyền”** làm căn cứ tuyệt đối cho mọi lỗi, vì cùng lỗi có thể là token không hợp lệ, tài nguyên bị ẩn hoặc dịch vụ policy không truy cập được.

## 3. Các mã HTTP quan trọng

### 3.1. Bảng định hướng

| HTTP status | Ý nghĩa thường gặp | Ví dụ liên quan API authorization | Điều cần tránh |
| --- | --- | --- | --- |
| **400 Bad Request** | Request sai cú pháp hoặc cấu trúc không thể xử lý | ID sai định dạng; JSON lỗi; action input sai schema | Không dùng làm bình phong để bỏ authorization |
| **401 Unauthorized** | Thiếu hoặc không có authentication hợp lệ cho resource bảo vệ | Không có Bearer token; token hết hạn hoặc bị từ chối | Không nhầm “Unauthorized” trong tên status với thiếu permission |
| **403 Forbidden** | Server hiểu request nhưng từ chối thực hiện | Actor đã xác thực nhưng thiếu grant **invoice.approve** | Không lộ chi tiết role/owner/tenant nếu caller không được biết |
| **404 Not Found** | Không tìm thấy resource, hoặc cố ý không tiết lộ sự tồn tại | ID không tồn tại; object ngoài scope cần che giấu | Không dùng 404 để che outage của PDP |
| **409 Conflict** | Request xung đột với trạng thái hiện tại | Invoice đã được duyệt; optimistic locking thất bại theo contract | Không dùng thay một kiểm tra permission thất bại |
| **412 Precondition Failed** | Điều kiện HTTP conditional request không thỏa | **If-Match** ETag của resource không còn hợp lệ | Không tiết lộ ETag/trạng thái protected object cho người không được biết |
| **422 Unprocessable Content** | Payload đúng cú pháp nhưng sai điều kiện nghiệp vụ/validation thích hợp | Trường value không hợp lệ theo hợp đồng | Không gọi thiếu quyền là validation error |
| **429 Too Many Requests** | Vượt giới hạn request | Quá nhiều yêu cầu login/kiểm tra object | Rate limit không thay authorization |
| **500 Internal Server Error** | Server có lỗi không dự kiến | Bug hoặc failure nội bộ chưa phân loại | Không trả stack trace, query, secret |
| **503 Service Unavailable** | Phụ thuộc thiết yếu không khả dụng tạm thời | PDP/PIP outage khiến không thể quyết định quyền | Không dùng cached PERMIT không còn đáng tin để tiếp tục |

Mã trạng thái là **định hướng**, không phải bảng ánh xạ máy móc. Các chuẩn xác thực, chính sách ẩn sự tồn tại của resource, hợp đồng API và loại lỗi thực tế ảnh hưởng lựa chọn cuối cùng.

### 3.2. 401: authentication bị thiếu hoặc không hợp lệ

Ví dụ Bearer API:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Cần đăng nhập để thực hiện yêu cầu.",
  "code": "AUTHENTICATION_REQUIRED",
  "requestId": "req-8fa2"
}
~~~

**401 thường cần header WWW-Authenticate phù hợp phương thức xác thực**, đặc biệt khi dùng HTTP authentication scheme. Với Bearer, lỗi token không hợp lệ có thể dùng thông tin tiêu chuẩn như **invalid_token** theo profile tương ứng; tránh đưa raw token, nội dung claim, lý do xác minh khóa chi tiết hoặc cấu trúc tài khoản vào header/body.

Không trả **403** chỉ vì người dùng chưa gửi token, nếu endpoint yêu cầu authentication theo mô hình HTTP phù hợp. Client thường dùng 401 để hiển thị login/refresh token theo quy trình có giới hạn.

### 3.3. 403: đã hiểu request, nhưng không được phép

Ví dụ user có token hợp lệ nhưng chỉ được xem, không được xóa:

~~~http
DELETE /api/documents/doc-81 HTTP/1.1
Authorization: Bearer <valid-token>
~~~

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/action-forbidden",
  "title": "Forbidden",
  "status": 403,
  "detail": "Bạn không được phép thực hiện thao tác này.",
  "code": "ACTION_FORBIDDEN",
  "requestId": "req-c27e"
}
~~~

Không trả:

~~~json
{
  "error": "User thiếu role finance_admin và group owner_team",
  "resourceOwner": "usr-chief-finance",
  "tenantOfResource": "south"
}
~~~

nếu caller không được quyền biết các chi tiết đó. Nếu app có chức năng yêu cầu thêm quyền, có thể trả mã ổn định **INSUFFICIENT_PERMISSION**, nhưng chỉ bổ sung action/scope chi tiết khi disclosure policy cho phép.

### 3.4. 404: che giấu existence khi cần

Giả sử user An thuộc north cố truy cập document chỉ có ở tenant south. Việc trả:

~~~text
403: Có document này nhưng nó thuộc south.
~~~

có thể giúp attacker xác định ID tồn tại. Nếu chính sách không cho An biết document tồn tại, trả cùng **404** như với ID không tồn tại là hợp lý:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/resource-not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "Không tìm thấy tài nguyên.",
  "code": "RESOURCE_NOT_FOUND",
  "requestId": "req-520b"
}
~~~

**404 không có nghĩa database chắc chắn không có row.** Theo hợp đồng disclosure, nó có thể được dùng để không tiết lộ existence của resource bị cấm. Lỗi nội bộ cần giữ lý do cụ thể trong audit có bảo vệ.

### 3.5. 409 và 412: đừng nhầm permission với trạng thái dữ liệu

User được quyền sửa invoice nhưng gửi version cũ:

~~~http
PATCH /api/invoices/inv-81 HTTP/1.1
If-Match: "invoice-v12"
~~~

Invoice hiện là version 13, nên **412 Precondition Failed** phù hợp khi lỗi là điều kiện **If-Match** theo HTTP. Nếu API dùng trường **expectedVersion** trong body và workflow có conflict, **409 Conflict** có thể phù hợp.

Tuy nhiên phải đảm bảo caller được phép biết và thực hiện thao tác trước khi trả chi tiết về **version/current state**. Với resource hoàn toàn bị ẩn, trả **412 với ETag hiện hành** có thể tiết lộ sự tồn tại, nên cần chính sách về thứ tự kiểm tra và message.

### 3.6. 503: authorization dependency lỗi nhưng không mở quyền

Giả sử PDP hoặc PIP timeout:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 5

{
  "type": "https://api.example/problems/authorization-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Không thể xử lý yêu cầu lúc này. Vui lòng thử lại sau.",
  "code": "AUTHORIZATION_UNAVAILABLE",
  "requestId": "req-4e92"
}
~~~

**503 phù hợp khi dependency thực sự không khả dụng tạm thời**. Với lỗi policy/configuration không dự kiến, có thể dùng **500**; quyết định không rõ do bằng chứng thiếu có thể cần phân loại riêng trong nội bộ. Điều bất biến là **không PERMIT khi cần quyết định quyền mà PDP/PIP không thể xác minh**.

Không nên trả **403 Permission denied** cho mọi outage nếu điều đó khiến client hiểu nhầm user cần xin quyền mới. Cũng không được trả **200** với dữ liệu chỉ vì “authorization service đang lỗi”.

## 4. Response contract: một lỗi có thể đọc bằng máy và an toàn với con người

Một response tốt tách **HTTP status**, **machine-readable error code**, **message public** và **internal reason**.

### 4.1. Gợi ý dùng Problem Details

Có thể dùng media type **application/problem+json** theo mô hình Problem Details (RFC 9457) với các trường quen thuộc:

- **type:** định danh loại vấn đề; không cần là URL thật truy cập được nếu dùng dạng URI phù hợp contract.
- **title:** tóm tắt ngắn, ổn định cho loại lỗi.
- **status:** mã HTTP phù hợp với status thực.
- **detail:** mô tả an toàn cho trường hợp hiện tại.
- **instance:** định danh occurrence khi có chính sách dùng; không buộc phải là đường URL thật của resource.
- Các **extension members** như **code** và **requestId** nếu API tự định nghĩa.

Ví dụ:

~~~json
{
  "type": "https://api.example/problems/forbidden",
  "title": "Forbidden",
  "status": 403,
  "detail": "Bạn không được phép thực hiện thao tác này.",
  "code": "ACTION_FORBIDDEN",
  "requestId": "req-1734"
}
~~~

Đây là một **mẫu hợp đồng**, không phải yêu cầu tất cả ứng dụng phải dùng đúng JSON này. Nếu dự án đã dùng định dạng error envelope khác, cần nhất quán giữa các endpoint và định nghĩa rõ các trường ổn định.

### 4.2. Machine code không được là thông tin bí mật

Các mã công khai có thể gồm:

~~~text
AUTHENTICATION_REQUIRED
INVALID_ACCESS_TOKEN
ACTION_FORBIDDEN
RESOURCE_NOT_FOUND
REQUEST_VALIDATION_FAILED
RESOURCE_VERSION_CONFLICT
RATE_LIMITED
AUTHORIZATION_UNAVAILABLE
INTERNAL_ERROR
~~~

Không nên đưa vào public code những chi tiết như:

~~~text
OWNER_IS_USR_782
TENANT_SOUTH_SECRET_PAYROLL_EXISTS
DENY_BY_GROUP_EXECUTIVE_FINANCE
USER_HAS_UNPAID_FRAUD_FLAG
PDP_DATABASE_CONNECTION_PASSWORD_INVALID
~~~

**Client nên dựa vào status và machine code**, không parse câu tiếng Việt hoặc tiếng Anh. Message có thể bản địa hóa, code cần ổn định và được version hóa theo contract.

### 4.3. Request ID không phải token xác thực

**requestId** hoặc **correlationId** giúp người dùng báo sự cố và operator tìm log tương ứng. Nó không phải access token, không tạo permission và không nên chứa PII, secret hoặc thông tin có thể bị lợi dụng.

Nếu client gửi **X-Request-ID**, server phải validate độ dài/ký tự, chống injection và khi cần có ID server-generated độc lập. Không dùng nguyên một chuỗi client tự khai làm khóa tin cậy cho audit.

## 5. Deny, NotApplicable, Indeterminate và lỗi authentication

Một policy evaluator có thể có các trạng thái riêng:

| Trạng thái | Ý nghĩa | Hướng xử lý PEP |
| --- | --- | --- |
| **PERMIT** | Chính sách xác nhận được phép | Chỉ tiếp tục sau khi obligations thỏa |
| **DENY** | Chính sách từ chối rõ | Không thực thi; 403 hoặc 404 theo disclosure policy |
| **NOT_APPLICABLE** | Không có rule phù hợp/không cấp grant | Default deny; 403/404 theo contract |
| **INDETERMINATE** | Không thể đánh giá đáng tin | Không thực thi; 500/503 hoặc lỗi phù hợp nguồn gốc |
| **UNAUTHENTICATED** | Không có danh tính/credential hợp lệ | Thường 401 cho protected HTTP endpoint |
| **RESOURCE_NOT_FOUND** | Tra cứu có thẩm quyền xác nhận không có object | Thường 404 nếu cần biết sự tồn tại |
| **RESOURCE_HIDDEN** | Object có thể tồn tại nhưng caller không được discover | Thường 404 theo disclosure policy |
| **BUSINESS_CONFLICT** | Có quyền nhưng trạng thái không cho chuyển | 409 hoặc 412 theo hợp đồng |

Cần tránh gộp **unknown** vào **false** một cách làm mất lý do vận hành. Ở mức thực thi cả hai đều **không PERMIT**, nhưng phản hồi public và audit nội bộ nên phản ánh đúng **bản chất lỗi** khi an toàn.

### 5.1. Lỗi authentication trước, authorization sau

Thông thường server phải xác thực danh tính trước khi xét grants. Một token không hợp lệ không nên khiến hệ thống tải dữ liệu resource nhạy cảm rồi trả thông tin giúp dò object.

Đồng thời, khi một user đã xác thực nhưng hoàn toàn không được phép **discover** một object, ứng dụng có thể chủ động **404** dù resource có tồn tại. Đó là **disclosure decision** của policy, không phải bug database.

### 5.2. Không lấy NOT_APPLICABLE làm PERMIT

Một số hệ thống coi “không có rule deny” là đủ cho phép. Với API cần authorization, điều này nguy hiểm:

~~~text
No matching allow rule
  -> NOT_APPLICABLE
  -> PEP must not execute protected action
~~~

**Default deny** yêu cầu chứng cứ ALLOW hợp lệ, không chỉ không nhìn thấy DENY. Ngoại lệ là một API **public** được công bố rõ, nơi policy khác chủ động cho phép anonymous access theo action/resource, không phải vì authz check bị bỏ quên.

### 5.3. Chọn 403 hay 404 dựa trên quyền biết existence

Một quy tắc hữu ích:

~~~text
Nếu caller có quyền discover object
  nhưng không được thực hiện action:
    403 có thể phù hợp.

Nếu caller không được biết object tồn tại:
    404 có thể phù hợp.

Nếu object thật sự không tồn tại:
    404.

Nếu không xác minh được policy/PIP do lỗi:
    không thực thi; phân loại 500/503 phù hợp,
    không giả làm resource_not_found đã xác nhận.
~~~

**Không coi mọi 403 là lộ thông tin**. Với ứng dụng cộng tác, việc user biết một tài liệu tồn tại nhưng không được sửa có thể là thiết kế bình thường; 403 có ích hơn. Quyết định quan trọng là **caller có được biết existence và reason đến mức nào**.

## 6. Chống rò rỉ sự tồn tại của tài nguyên (enumeration)

Một API có thể chặn đọc dữ liệu nhưng vẫn lộ thông tin qua status và nội dung lỗi.

Ví dụ:

~~~text
GET /api/payroll/employee-101 -> 404 "Không tồn tại"
GET /api/payroll/employee-102 -> 403 "Không được xem hồ sơ"
GET /api/payroll/employee-103 -> 404 "Không tồn tại"
~~~

Nếu caller không được biết một nhân viên có hồ sơ lương hay không, phản hồi **403 cho ID 102** đã tạo một tín hiệu tồn tại. Việc đổi ID từ số tuần tự sang UUID không loại bỏ vấn đề nếu attacker có được ID qua một nguồn khác.

### 6.1. Những tín hiệu có thể bị khai thác

| Tín hiệu | Ví dụ | Giảm rủi ro |
| --- | --- | --- |
| **Status khác nhau** | 403 cho tồn tại, 404 cho không tồn tại | Ánh xạ object hidden thành 404 theo policy |
| **Message chi tiết** | “Hóa đơn của phòng nhân sự” | Dùng message trung tính cho caller ngoài quyền |
| **Error code khác nhau** | RESOURCE_EXISTS_BUT_DENIED | Thống nhất code public cho hidden và nonexistent |
| **Response shape** | Hidden object có field ownerId, absent thì không | Dùng schema lỗi thống nhất |
| **Header khác nhau** | ETag, Last-Modified, resource version chỉ có ở object tồn tại | Không trả metadata protected trên lỗi |
| **Timing** | Có object thì PDP tra nhiều quan hệ, không có thì nhanh | Thiết kế đường xử lý gần nhau theo nhu cầu và đo side channel |
| **Cache behavior** | 404 nonexistent cache khác với 404 hidden | Cấu hình cache theo principal/tenant hoặc no-store |
| **Pagination/search** | TotalHits/facet đếm dữ liệu không thuộc quyền | Lọc nguồn kết quả/aggregation theo authorization |
| **Validation chi tiết** | “Invoice này đã paid” trước khi authz | Không lộ trạng thái nghiệp vụ trước permission check |
| **Resource links** | Response DENY vẫn kèm URL xem file/preview | Không phát link protected khi chưa có PERMIT |

Mục tiêu là **giảm tín hiệu về object mà caller không được phép khám phá**. Không cần tuyên bố có thể đạt **constant-time** tuyệt đối qua mạng, cache, database và policy engine. Nhưng phải kiểm thử các khác biệt dễ nhận biết và không cố ý trả dữ liệu không cần thiết.

### 6.2. 404 cho hidden và nonexistent cần đủ nhất quán

Đối với caller không được phép discover, hai trường hợp nên có **status, body và error code public giống nhau** theo hợp đồng:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/resource-not-found",
  "title": "Not Found",
  "status": 404,
  "code": "RESOURCE_NOT_FOUND",
  "detail": "Không tìm thấy tài nguyên.",
  "requestId": "req-random"
}
~~~

**requestId** đương nhiên khác cho từng request; khác biệt này không nên mã hóa “row tồn tại hay không”. Audit nội bộ vẫn có thể ghi **denied_hidden** hoặc **truly_missing** nếu nguồn dữ liệu tin cậy xác nhận.

### 6.3. Không rò user/account enumeration

Dù bài tập trung API authorization trên object, cùng nguyên tắc áp dụng cho các hành động như **user.invite**, **password.reset.request**, **organization.member.lookup**:

- Không trả “email này có tài khoản tại tenant khác” cho actor không được biết.
- Tránh khác biệt rõ ràng giữa “user không tồn tại” và “user tồn tại nhưng không thể mời” nếu quy trình không cấp quyền tìm user.
- Cần giới hạn rate, audit các lần dò và xử lý đúng cơ chế chống lạm dụng.

Một flow password reset có thể dùng phản hồi trung tính kiểu **“Nếu tài khoản đủ điều kiện, hướng dẫn sẽ được gửi”** theo chính sách. Tuy nhiên logic phát thư, rate limiting và chống abuse vẫn phải được bảo vệ; message trung tính không giải quyết toàn bộ vấn đề.

### 6.4. Thứ tự validation và authorization

Không có một thứ tự lý tưởng cho mọi API. Có thể kiểm tra **cú pháp request, kích thước payload và token validity** trước khi tải resource để bảo vệ hạ tầng. Nhưng không nên kiểm tra **trạng thái nghiệp vụ bí mật** rồi phản hồi chi tiết trước khi xác định caller được phép biết.

Ví dụ sai:

~~~text
Request DELETE /invoices/inv-81
  -> load invoice
  -> if invoice.paid return 409 "Invoice đã thanh toán"
  -> check permission delete

Caller không có quyền vẫn suy ra trạng thái invoice.
~~~

Thiết kế phù hợp hơn:

~~~text
Authenticate
  -> parse request safely
  -> resolve trusted minimal resource metadata
  -> evaluate discover/action permission
  -> nếu hidden: generic 404
  -> nếu thiếu action grant nhưng biết object: 403
  -> nếu PERMIT: kiểm tra business preconditions
  -> nếu conflict: 409/412 với detail được phép tiết lộ
  -> thực hiện action hoặc trả lỗi
~~~

Lưu ý: với action **read** và **discover**, một số policy chỉ cho phép read mà không định nghĩa discover riêng. Khi đó cần một **disclosure decision nhất quán** cho endpoint đó, không tự thêm điều kiện khiến user hợp lệ bị chặn ngoài ý định.

## 7. Bảng tình huống API và thông điệp trả lỗi

Giả sử hệ thống tài liệu có tenant **north** và **south**. User An thuộc north, được đọc **doc-81** nhưng không được sửa; **doc-82** thuộc cùng tenant nhưng ngoài ACL của An; **doc-s-99** thuộc south.

| Request | Điều đã xác minh | Hướng response | Điều không được xảy ra |
| --- | --- | --- | --- |
| An GET doc-81 | Có grant document.read | 200 với projection được phép | Không trả field ngoài quyền |
| Không có token GET doc-81 | Thiếu authentication | 401 | Không resolve và tiết lộ owner/tenant |
| Token hết hạn | Authentication invalid | 401 | Không nói “bạn thiếu role” nếu chưa authenticate |
| An PATCH doc-81 | Có discover/read, thiếu update | 403 | Không cập nhật rồi mới báo lỗi |
| An GET doc-82 | Không có discover/read | 404 nếu policy che existence | Không tiết lộ tên/owner doc-82 |
| An GET doc-s-99 | Không có quyền tenant/resource | 404 nếu policy che existence | Không lộ tenant south |
| An GET ID không tồn tại | Nguồn xác nhận missing | 404 | Không mô tả khác biệt public với hidden |
| An PUT doc-81, version đã đổi | Có permission update, sai precondition | 412/409 theo contract | Không trả current version trái quyền |
| An DELETE doc-81, legal hold | Có quyền delete nhưng policy chặn | 403 hoặc business-rule response đã quy định | Không xóa; không lộ hold reason nếu không được biết |
| PIP membership timeout | Không đánh giá quyền tin cậy | 503 khi outage tạm thời | Không fallback PERMIT |
| Role/grant không có rule | NOT_APPLICABLE | 403/404 | Không default allow |
| API yêu cầu MFA nhưng chưa step-up | Đã xác thực, thiếu điều kiện ABAC | 403 hoặc flow step-up được thiết kế | Không tự coi MFA chưa có là PERMIT |
| Payload malformed | Request sai cấu trúc | 400 | Không parse SQL hoặc thực thi action |
| Quá nhiều request | Rate limit | 429 | Không coi rate limit thay authorization |
| Worker nhận batch có một object ngoài quyền | Một item bị DENY | Reject batch hoặc partial theo contract | Không âm thầm export item bị cấm |

**Bảng giả định quyền discover rõ.** Một API có thể chọn thông điệp khác cho user được phép biết object nhưng không được thao tác. Điều cần kiểm chứng là lựa chọn đó có **policy, nhất quán và không làm lộ dữ liệu ngoài quyền**.

### 7.1. Khi cần step-up MFA

Một số hệ thống có thêm **MFA_REQUIRED** hoặc challenge/interaction để người dùng thực hiện xác minh mạnh hơn. Với API chuẩn dựa trên bearer token, không nên tùy tiện phát một 401 như thể access token không hợp lệ nếu token thực ra hợp lệ nhưng **thiếu mức xác thực cho action**.

Có thể dùng một hợp đồng **403** với machine code **STEP_UP_REQUIRED**, hoặc một challenge theo chuẩn/hệ thống identity được lựa chọn rõ, kèm thông tin an toàn để client bắt đầu flow step-up.

**MFA là một điều kiện authorization bổ sung, không phải bằng chứng user có quyền trên mọi object.** Sau step-up vẫn phải kiểm tra tenant, ACL/role và resource.

### 7.2. Khi policy deny do legal hold hoặc separation of duties

Ví dụ chủ sở hữu có grant **invoice.delete**, nhưng invoice thuộc legal hold. Từ chối vẫn là từ chối quyền thực hiện action theo một **mandatory condition**, không phải “API hỏng”.

Nếu người dùng được phép biết tài liệu đang legal hold, response có thể cung cấp mã **DELETE_BLOCKED_BY_RETENTION** và hướng liên hệ. Nếu không được biết, trả **ACTION_FORBIDDEN** hoặc **RESOURCE_NOT_FOUND** theo disclosure policy.

Tương tự, một actor tự duyệt giao dịch của mình có thể bị SoD DENY. Không trả danh tính tất cả người duyệt hoặc group nội bộ chỉ để giải thích lỗi.

### 7.3. Khi resource bị chuyển tenant hoặc owner thay đổi

Một quyết định PERMIT được cache trước đây có thể không còn đúng khi document chuyển project/tenant hoặc owner/grant bị thu hồi. Nếu API nhận version cũ, không tự trả **409** trước khi xác minh quyền hiện hành.

Thứ tự và mức độ thông tin cần phụ thuộc **policy về những gì caller được biết** ở thời điểm hiện tại, không phải quyền ở thời điểm họ lưu ID.

## 8. API error response và hệ thống đa tenant

Multi-tenant APIs cần đặc biệt cẩn thận với error body.

Một endpoint:

~~~http
GET /api/tenants/north/files/file-s-99
X-Tenant-Id: north
Authorization: Bearer <north-token>
~~~

trong khi **file-s-99** thực thuộc south. Một response sai:

~~~json
{
  "status": 403,
  "error": "File belongs to south; contact tenant owner usr-900"
}
~~~

có thể tiết lộ thông tin tenant ngoài quyền.

Một response phù hợp hơn khi **file không được phép discover**:

~~~json
{
  "type": "https://api.example/problems/resource-not-found",
  "title": "Not Found",
  "status": 404,
  "code": "RESOURCE_NOT_FOUND",
  "detail": "Không tìm thấy tài nguyên.",
  "requestId": "req-1d31"
}
~~~

Server phải dùng **tenant của file từ nguồn có thẩm quyền**, không tin X-Tenant-Id hoặc tenant trong path để kết luận tài nguyên thuộc north.

### 8.1. ID ngẫu nhiên không giải quyết enumeration qua error

Ngay cả UUIDv4 khó đoán cũng có thể bị lộ từ logs, search, notification, share link hoặc người dùng khác. **Khi attacker có một ID hợp lệ**, một response khác nhau giữa hidden và nonexistent có thể làm lộ thêm thông tin.

Mục tiêu không phải **che URL để khỏi đoán**, mà là **bảo vệ cả khi ID đã biết**.

### 8.2. Nguy cơ “403 = resource chắc chắn tồn tại”

Nếu API luôn trả 403 cho object hiện hữu nhưng ngoài tenant, caller có thể dùng phản hồi như oracle kiểm tra xem ID đã biết có trong hệ thống hay không.

Lựa chọn 404 để che giấu là biện pháp hỗ trợ. **Nếu PEP cho phép đọc object khi biết ID**, trả 404 ở nơi khác không sửa được lỗ hổng; phải kiểm tra authorization đầy đủ ở backend.

## 9. Khác biệt giữa lỗi public và dữ liệu nội bộ

Nhà phát triển, support và đội bảo mật cần lý do cụ thể để điều tra, trong khi client ngoài quyền chỉ cần biết request không thể thực hiện.

### 9.1. Phân tách hai lớp thông tin

| Thông tin | Public response | Internal audit/log có quyền |
| --- | --- | --- |
| HTTP status | Có | Có |
| Stable error code | Có, mức trừu tượng an toàn | Có, kèm reason nội bộ |
| Human-readable message | Có, không chứa bí mật | Có thể có context kỹ thuật hạn chế |
| requestId | Có | Có |
| principalId | Thường không cần | Có, từ identity layer |
| actor tenant/resource tenant | Chỉ khi caller được phép biết | Có, theo chính sách log và privacy |
| action và resource type | Có thể khi an toàn | Có |
| resource owner/group/role path | Không mặc định | Chỉ trong audit hạn chế khi cần |
| policyVersion/decision reason | Thường không cần chi tiết | Có thể cần để tái hiện |
| PIP/PDP error details | Không | Sanitized technical reason |
| JWT, refresh token, secret, private key | Không | **Không log raw secrets** |
| SQL query, stack trace | Không | Log nội bộ được scrub và hạn chế |
| execution outcome | Thông báo cần thiết | Phải phân biệt authorized/committed |

### 9.2. Ví dụ hai bản ghi cho cùng sự kiện

Public:

~~~json
{
  "type": "https://api.example/problems/resource-not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "Không tìm thấy tài nguyên.",
  "code": "RESOURCE_NOT_FOUND",
  "requestId": "req-81ca"
}
~~~

Internal audit:

~~~json
{
  "eventId": "audit-714",
  "requestId": "req-81ca",
  "actorPrincipalId": "usr-an",
  "action": "document.read_summary",
  "resourceType": "document",
  "resourceReference": "doc-s-99",
  "actorTenantId": "north",
  "resourceTenantId": "south",
  "policyVersion": "document-policy-v12",
  "decision": "DENY",
  "internalReason": "cross_tenant_no_grant",
  "publicStatus": 404,
  "publicCode": "RESOURCE_NOT_FOUND",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

**Public 404 và internal DENY không mâu thuẫn**: một bên phục vụ chính sách không tiết lộ existence, bên kia phục vụ kiểm toán truy cập. Nhưng audit cũng chứa metadata nhạy cảm, cần tenant partitioning, retention, quyền truy cập hạn chế và không log secrets.

### 9.3. Không trả trực tiếp exception message

Sai:

~~~typescript
// SAI: tiết lộ nội bộ và có thể lộ policy/DB structure.
catch (error) {
  response.status(500).json({
    message: String(error),
    stack: error.stack
  });
}
~~~

Đúng về nguyên tắc:

~~~text
internal error:
  classify cause
  -> choose sanitized public status/code
  -> log safe diagnostic with requestId
  -> no protected side effect after failed authz
  -> send stable error envelope without stack/secret
~~~

Không coi **“ẩn stack trace”** là đủ. Lỗi ở data path có thể vẫn trả một phần protected body hoặc stream file trước khi check quyền; phải enforce sớm.

## 10. Mã lỗi phải ổn định qua những lớp API

Một API có thể đi qua **gateway → authn middleware → authorization PEP → business service → database → asynchronous worker**. Nếu mỗi lớp tự trả một định dạng khác nhau, client dễ xử lý sai.

Một contract nên quy định:

- **Bảng mapping:** internal authn/authz/resource/business state → HTTP status và public code.
- **Owner của mapping:** nơi có đủ evidence quyết định, thường ở lớp API/PEP hoặc centralized exception mapper.
- **Đồng nhất requestId:** qua gateway, API, policy engine và audit.
- **Không làm rơi trạng thái:** một denied decision không được biến thành HTTP 200 vì middleware đã trả default object.
- **Schema lỗi thống nhất:** body có những field nào, field nào optional và được bản địa hóa ra sao.
- **Security headers:** cache control, auth challenges và CORS theo contract.
- **Versioning:** thay đổi machine codes/status phải được review như thay đổi API contract.
- **Test end-to-end:** cả đường REST, GraphQL, batch, worker và phiên bản API cũ.

### 10.1. Không để gateway trả thông tin vượt quyền

Gateway có thể xác thực token và chặn route theo scope thô, nhưng **không phải lúc nào cũng biết object owner, tenant, ACL hoặc ABAC context**.

Nếu gateway tự trả 403 trước khi đọc object thì đó có thể là một từ chối hợp lệ theo rule thô. Tuy nhiên **gateway cho đi tiếp** không đồng nghĩa business service được phép trả protected data; PEP mức resource vẫn phải kiểm tra quyền thật.

### 10.2. CORS và security headers không thay authorization

CORS chỉ kiểm soát cách browser được phép đọc cross-origin response, không ngăn kẻ tấn công gửi HTTP request ngoài browser. Không được dựa vào CORS như bằng chứng quyền.

Các header quan trọng tùy trường hợp:

| Header | Khi nào cần xem xét | Lưu ý |
| --- | --- | --- |
| **WWW-Authenticate** | 401 dùng HTTP authentication scheme | Không tiết lộ raw token hoặc thông tin nhạy cảm |
| **Cache-Control: no-store** | Phản hồi gắn danh tính, permission hoặc metadata nhạy cảm | Tránh cache công khai nhầm |
| **Vary** | Cache theo header khi cố ý cho phép caching | Không thay per-user authorization |
| **Retry-After** | 429 hoặc 503 có thời hạn retry hữu ích | Không khiến client retry vô hạn |
| **Content-Type: application/problem+json** | Dùng Problem Details | Status/body phải nhất quán |
| **X-Request-ID** | Correlate audit/debug | Validate hoặc sinh bởi server, không coi là secret |

**Error body dù “chỉ là lỗi” cũng có thể chứa metadata nhạy cảm**, do đó cần xem xét caching và cross-origin exposure tương tự response dữ liệu.

## 11. TypeScript: ánh xạ lỗi phân quyền thành response công khai

Một lỗi phổ biến là để từng route tự quyết định status/message bằng các câu **if** rời rạc. Cần có một **hợp đồng error mapper** thống nhất, nhưng mapper không được tự cấp quyền hoặc tin lý do lỗi do client gửi.

### 11.1. Phân loại lỗi nội bộ và lỗi public

~~~typescript
type PublicErrorCode =
  | "AUTHENTICATION_REQUIRED"
  | "INVALID_ACCESS_TOKEN"
  | "ACTION_FORBIDDEN"
  | "RESOURCE_NOT_FOUND"
  | "REQUEST_VALIDATION_FAILED"
  | "RESOURCE_VERSION_CONFLICT"
  | "RATE_LIMITED"
  | "AUTHORIZATION_UNAVAILABLE"
  | "INTERNAL_ERROR";

type PublicProblem = {
  type: string;
  title: string;
  status: number;
  detail: string;
  code: PublicErrorCode;
  requestId: string;
};

type HttpErrorResponse = {
  status: number;
  headers: Record<string, string>;
  body: PublicProblem;
};

type RejectReason =
  | "missing_authentication"
  | "invalid_authentication"
  | "permission_denied_visible"
  | "resource_hidden"
  | "resource_missing"
  | "bad_request"
  | "version_conflict"
  | "rate_limited"
  | "authorization_unavailable"
  | "unexpected_error";

const BASE = "https://api.example/problems/";

function problem(
  reason: RejectReason,
  requestId: string
): HttpErrorResponse {
  const commonHeaders: Record<string, string> = {
    "Content-Type": "application/problem+json",
    "Cache-Control": "no-store"
  };

  const table: Record<
    RejectReason,
    Pick<PublicProblem, "type" | "title" | "status" | "detail" | "code">
  > = {
    missing_authentication: {
      type: BASE + "authentication-required",
      title: "Authentication required",
      status: 401,
      detail: "Cần đăng nhập để thực hiện yêu cầu.",
      code: "AUTHENTICATION_REQUIRED"
    },
    invalid_authentication: {
      type: BASE + "invalid-access-token",
      title: "Authentication failed",
      status: 401,
      detail: "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.",
      code: "INVALID_ACCESS_TOKEN"
    },
    permission_denied_visible: {
      type: BASE + "action-forbidden",
      title: "Forbidden",
      status: 403,
      detail: "Bạn không được phép thực hiện thao tác này.",
      code: "ACTION_FORBIDDEN"
    },
    resource_hidden: {
      type: BASE + "resource-not-found",
      title: "Not Found",
      status: 404,
      detail: "Không tìm thấy tài nguyên.",
      code: "RESOURCE_NOT_FOUND"
    },
    resource_missing: {
      type: BASE + "resource-not-found",
      title: "Not Found",
      status: 404,
      detail: "Không tìm thấy tài nguyên.",
      code: "RESOURCE_NOT_FOUND"
    },
    bad_request: {
      type: BASE + "invalid-request",
      title: "Invalid request",
      status: 400,
      detail: "Yêu cầu không hợp lệ.",
      code: "REQUEST_VALIDATION_FAILED"
    },
    version_conflict: {
      type: BASE + "resource-version-conflict",
      title: "Conflict",
      status: 409,
      detail: "Tài nguyên đã thay đổi. Hãy tải lại và thử lại.",
      code: "RESOURCE_VERSION_CONFLICT"
    },
    rate_limited: {
      type: BASE + "rate-limited",
      title: "Too Many Requests",
      status: 429,
      detail: "Có quá nhiều yêu cầu. Vui lòng thử lại sau.",
      code: "RATE_LIMITED"
    },
    authorization_unavailable: {
      type: BASE + "authorization-unavailable",
      title: "Service temporarily unavailable",
      status: 503,
      detail: "Không thể xử lý yêu cầu lúc này. Vui lòng thử lại sau.",
      code: "AUTHORIZATION_UNAVAILABLE"
    },
    unexpected_error: {
      type: BASE + "internal-error",
      title: "Internal Server Error",
      status: 500,
      detail: "Đã xảy ra lỗi. Vui lòng thử lại sau.",
      code: "INTERNAL_ERROR"
    }
  };

  const selected = table[reason];
  const headers = { ...commonHeaders };

  if (
    reason === "missing_authentication" ||
    reason === "invalid_authentication"
  ) {
    // Chỉ ví dụ cho API sử dụng HTTP Bearer scheme.
    headers["WWW-Authenticate"] = 'Bearer realm="api"';
  }

  return {
    status: selected.status,
    headers,
    body: { ...selected, requestId }
  };
}
~~~

### 11.2. Điều gì được bảo đảm?

- **resource_hidden** và **resource_missing** có cùng status, type, code, title và detail.
- Response không chứa policy path, owner, tenant của object bị ẩn hoặc danh sách grants.
- **401** có WWW-Authenticate phù hợp ví dụ Bearer API.
- HTTP status và body.status được xây cùng một bảng nên không dễ lệch.
- **Cache-Control: no-store** giảm rủi ro chia sẻ response lỗi gắn với danh tính.
- **Request ID** xuất hiện để liên kết với log nội bộ.

### 11.3. Giới hạn của mapper

1. Không được để client gửi **reason='resource_hidden'** rồi quyết định quyền. Reason phải được tạo từ identity, PDP, resource store và business layer đã xác minh.
2. **409** được dùng khi conflict trạng thái/version theo contract; với HTTP **If-Match**, cần bổ sung **412 Precondition Failed**. Không coi tất cả version errors là 409.
3. **400** được dùng minh họa cho request không hợp lệ; dự án có thể dùng 422 cho một số validation mang ngữ nghĩa phù hợp.
4. Với Bearer token có lỗi tiêu chuẩn, ứng dụng có thể thêm **error="invalid_token"** vào WWW-Authenticate theo profile được hỗ trợ, nhưng không trả raw token hoặc nội dung claim.
5. Khi 503/429 có retry policy, có thể thêm **Retry-After**; không tự bắt mọi client retry.
6. Mapper không tự audit, validate principal hoặc execute authorization.
7. **type URI** và error code là namespace minh họa; trong production cần contract/URI do ứng dụng quản lý.
8. Không phải mọi HTTP endpoint đều có JSON body: **HEAD**, redirect, streaming, GraphQL/gRPC có quy ước riêng. Phải giữ semantics thay vì cưỡng bức dùng cùng body.
9. Lỗi bất ngờ có thể là bug hoặc dependency failure; phân loại đúng từ hạ tầng, không gửi stack trace ra client.
10. Việc định dạng response giống nhau **không tự bảo đảm chống timing side channel** hoặc caching sai.

## 12. TypeScript: PEP đọc document và quyết định 403 hay 404

Ví dụ tiếp theo minh họa quyết định **document.read_summary** và một quyền **document.discover**. Policy giả định **nếu user được read thì có thể trả dữ liệu trực tiếp**, còn khi read không PERMIT, quyền discover quyết định liệu public response nên là 403 hay 404.

### 12.1. Trust boundary và dependency

~~~typescript
type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedPrincipal = {
  id: string;
  activeTenantId: string;
  active: boolean;
};

type DocumentMetadata = {
  id: string;
  tenantId: string;
  projectId: string;
  deleted: boolean;
  version: number;
};

type DocumentSummary = {
  id: string;
  title: string;
  updatedAt: string;
};

type AuthenticationResult =
  | { kind: "valid"; principal: VerifiedPrincipal }
  | { kind: "missing" }
  | { kind: "invalid" };

type LookupResult =
  | { kind: "found"; document: DocumentMetadata }
  | { kind: "not_found" }
  | { kind: "unavailable" };

type ProjectionResult =
  | { kind: "ok"; view: DocumentSummary }
  | { kind: "stale" }
  | { kind: "unavailable" };

interface TrustedAuthn {
  authenticate(): Promise<AuthenticationResult>;
}

interface TrustedResourceStore {
  findDocumentById(id: string): Promise<LookupResult>;
  readSummary(
    id: string, tenantId: string, expectedVersion: number
  ): Promise<ProjectionResult>;
}

interface TrustedPDP {
  check(
    principal: VerifiedPrincipal,
    action: "document.read_summary" | "document.discover",
    resource: DocumentMetadata
  ): Promise<Decision>;
}

interface TrustedAudit {
  record(event: {
    requestId: string;
    principalId: string;
    action: string;
    resourceId?: string;
    resourceTenantId?: string;
    decision: string;
    publicStatus: number;
    enforcementOutcome: "blocked" | "allowed";
  }): Promise<void>;
}

type HttpSuccess = {
  status: 200;
  headers: Record<string, string>;
  body: DocumentSummary;
};

type HttpResult = HttpSuccess | HttpErrorResponse;
~~~

**Trusted** là hợp đồng thiết kế, không phải phép chứng minh TypeScript. Các adapter phải thực sự lấy principal từ token/session, metadata từ database, policy từ PDP có thẩm quyền và audit ở nơi được bảo vệ.

### 12.2. Controller

~~~typescript
async function readDocument(
  requestedId: string,
  requestId: string,
  authn: TrustedAuthn,
  store: TrustedResourceStore,
  pdp: TrustedPDP,
  audit: TrustedAudit
): Promise<HttpResult> {
  const authentication = await authn.authenticate();

  if (authentication.kind === "missing") {
    return problem("missing_authentication", requestId);
  }
  if (authentication.kind === "invalid") {
    return problem("invalid_authentication", requestId);
  }

  const principal = authentication.principal;
  if (!principal.active) {
    return problem("permission_denied_visible", requestId);
  }

  // Chỉ validate độ dài/kiểu ID; đây không phải authorization.
  if (!/^[A-Za-z0-9_-]{1,128}$/.test(requestedId)) {
    return problem("bad_request", requestId);
  }

  const lookup = await store.findDocumentById(requestedId);

  if (lookup.kind === "unavailable") {
    return problem("authorization_unavailable", requestId);
  }
  if (lookup.kind === "not_found") {
    return problem("resource_missing", requestId);
  }

  const resource = lookup.document;

  // Policy minh họa: không expose object của tenant khác.
  if (resource.tenantId !== principal.activeTenantId) {
    await audit.record({
      requestId,
      principalId: principal.id,
      action: "document.read_summary",
      resourceId: resource.id,
      resourceTenantId: resource.tenantId,
      decision: "DENY_CROSS_TENANT",
      publicStatus: 404,
      enforcementOutcome: "blocked"
    });
    return problem("resource_hidden", requestId);
  }

  const readDecision = await pdp.check(
    principal, "document.read_summary", resource
  );

  if (readDecision === "INDETERMINATE") {
    return problem("authorization_unavailable", requestId);
  }

  if (readDecision !== "PERMIT") {
    // Chỉ hỏi quyền discover sau khi read không được cấp.
    const discoverDecision = await pdp.check(
      principal, "document.discover", resource
    );

    if (discoverDecision === "INDETERMINATE") {
      return problem("authorization_unavailable", requestId);
    }

    const canDiscover = discoverDecision === "PERMIT";
    const error = problem(
      canDiscover ? "permission_denied_visible" : "resource_hidden",
      requestId
    );

    await audit.record({
      requestId,
      principalId: principal.id,
      action: "document.read_summary",
      resourceId: resource.id,
      resourceTenantId: resource.tenantId,
      decision: readDecision,
      publicStatus: error.status,
      enforcementOutcome: "blocked"
    });
    return error;
  }

  const projection = await store.readSummary(
    resource.id, resource.tenantId, resource.version
  );

  if (projection.kind === "unavailable") {
    return problem("authorization_unavailable", requestId);
  }
  if (projection.kind === "stale") {
    return problem("version_conflict", requestId);
  }

  await audit.record({
    requestId,
    principalId: principal.id,
    action: "document.read_summary",
    resourceId: resource.id,
    resourceTenantId: resource.tenantId,
    decision: "PERMIT",
    publicStatus: 200,
    enforcementOutcome: "allowed"
  });

  return {
    status: 200,
    headers: { "Cache-Control": "no-store" },
    body: projection.view
  };
}
~~~

### 12.3. Diễn giải an toàn của ví dụ

**Đây là code minh họa, không phải adapter production hoàn chỉnh.** Các bất biến cần giữ:

1. **Authentication** được thực hiện trước khi tài nguyên được cung cấp cho client. Không tin principalId hoặc tenantId từ body/header.
2. **findDocumentById** chỉ trả metadata tối thiểu cho server; client chưa được xem nội dung cho đến khi PDP trả PERMIT.
3. **Cross-tenant 404** là lựa chọn policy minh họa. Nếu sản phẩm hỗ trợ chia sẻ xuyên tenant được phê duyệt, không được hard-code mọi cross-tenant access đều bị từ chối; phải dùng quan hệ/ủy quyền tin cậy.
4. **Read PERMIT** đủ để trả projection theo model; nếu read không PERMIT, **discover PERMIT** cho phép nói “Forbidden” mà không tiết lộ nội dung.
5. **Discover INDETERMINATE** không được coi là hidden đã xác nhận; API không thực thi và ví dụ trả 503.
6. **Missing object và hidden object** được mapping sang một public 404. Để hạn chế enumeration sâu hơn, phải kiểm tra cả độ trễ, headers và caching.
7. **Projection.stale** cho thấy resource thay đổi giữa read metadata và load projection. Trả 409 là lựa chọn minh họa cho caller đã được phép read; code cần đảm bảo projection chưa trả dữ liệu sai scope.
8. **Version resource không thay thế grant/policy revision**. Nếu membership hoặc ACL đổi, cần freshness/consistency được định nghĩa.
9. **Audit** trong ví dụ ghi một số đường đi chính, nhưng production phải có audit đầy đủ cho authn failures, PDP outages, not-found, conflict và execution outcome theo policy, đồng thời bảo vệ dữ liệu log.
10. **Audit failure** có thể làm Promise reject. Hệ thống phải có global error handling an toàn; nếu audit là obligation bắt buộc, không được lặng lẽ bỏ audit rồi trả protected data.
11. **PDP/store exceptions** phải đi qua handler sanitization của server. Không catch lỗi rồi mặc định PERMIT, không trả exception message ra ngoài.
12. **DocumentSummary** chỉ chứa các field được phép. Nếu một field nhạy cảm bị thêm vào model database, không được tự động serialize vào view.
13. **RequestId** phải được sinh/validate tại điểm đáng tin, không chứa PII hoặc token.
14. **Active principal** và grant/tenant membership phải có policy thực, không chỉ boolean từ token cũ.
15. **HTTP status 409** chỉ phù hợp với conflict dữ liệu sau khi đã được phép biết; với HTTP conditional request **If-Match** nên dùng semantics 412 thích hợp.
16. **PEP** phải được đặt trong route/handler thực, không phải hàm chỉ được gọi từ một màn hình UI.

### 12.4. Luồng lỗi và quyết định

~~~mermaid
flowchart TD
    A["Client request"] --> B{"Authn hợp lệ?"}
    B -->|"Không"| C["401 + challenge phù hợp"]
    B -->|"Có"| D["Validate input, resolve object thật"]
    D --> E{"PIP/resource store khả dụng?"}
    E -->|"Không"| F["503/500, fail closed"]
    E -->|"Có"| G{"Object tồn tại?"}
    G -->|"Không"| H["404 generic"]
    G -->|"Có"| I["PDP: action permission"]
    I -->|"INDETERMINATE"| F
    I -->|"PERMIT"| J["Safe projection/action + audit"]
    I -->|"DENY/NOT_APPLICABLE"| K["PDP: discover policy"]
    K -->|"PERMIT"| L["403 generic"]
    K -->|"DENY/NOT_APPLICABLE"| H
    K -->|"INDETERMINATE"| F
~~~

Sơ đồ tập trung đường read một object. Với **write**, ngoài các bước trên còn cần transaction/conditional update, kiểm tra version, field permission, SoD, ABAC và audit execution outcome.

## 13. PostgreSQL: chặn tại truy vấn dữ liệu và giữ response an toàn

Giả sử schema minh họa:

~~~text
documents(
  id, tenant_id, project_id, title, private_note,
  owner_user_id, deleted_at, version
)

tenant_memberships(
  tenant_id, user_id, active
)

document_grants(
  tenant_id, document_id, principal_id,
  action, active, expires_at
)
~~~

Một truy vấn giới hạn tóm tắt document:

~~~sql
-- $1: requested document ID
-- $2: verified principal ID
-- $3: verified active tenant ID
SELECT d.id, d.title, d.version
FROM documents AS d
WHERE d.id = $1
  AND d.tenant_id = $3
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS tm
    WHERE tm.tenant_id = d.tenant_id
      AND tm.user_id = $2
      AND tm.active = TRUE
  )
  AND (
    d.owner_user_id = $2
    OR EXISTS (
      SELECT 1
      FROM document_grants AS g
      WHERE g.tenant_id = d.tenant_id
        AND g.document_id = d.id
        AND g.principal_id = $2
        AND g.action = 'document.read_summary'
        AND g.active = TRUE
        AND (
          g.expires_at IS NULL
          OR g.expires_at > CURRENT_TIMESTAMP
        )
    )
  );
~~~

**Không có row trả về** có thể có nhiều nghĩa:

- Document không tồn tại.
- Document ở tenant khác.
- Principal không có membership hoặc ACL.
- Document đã bị xóa mềm.
- Grant đã hết hạn.

API không được suy “không có row = chắc chắn document không tồn tại” rồi dùng kết luận đó trong audit có đòi hỏi provenance chính xác. Nhưng nếu disclosure policy quy định tất cả các trường hợp đều là **404 công khai**, một truy vấn đã scope như trên có thể hữu ích.

**Giới hạn của SQL:** nó chỉ mô hình hóa owner/direct grant, không thể hiện đầy đủ role hierarchy, group, ReBAC, ABAC, explicit deny, legal hold hoặc cross-tenant sharing. Không dùng truy vấn này như policy engine tổng quát.

### 13.1. Một query trả 0 row không chứng minh PDP outage

Nếu database/PIP **timeout, lỗi connection hoặc query exception**, không được biến exception thành danh sách rỗng và trả **404 như thể xác nhận không tồn tại**. Đây là **unknown/unavailable**, cần fail closed và công khai lỗi kỹ thuật phù hợp mà không lộ chi tiết DB.

### 13.2. Không trả current version khi chưa được phép biết

Một UPDATE trả **0 row** có thể do version mismatch, tenant mismatch, thiếu quyền, deleted hoặc row không tồn tại. Nếu layer trả ngay:

~~~json
{
  "code": "VERSION_CONFLICT",
  "currentVersion": 27,
  "currentOwner": "finance-chief"
}
~~~

mà chưa kiểm tra disclosure/authorization, response có thể tiết lộ resource. Chỉ nên trả conflict detail khi caller có quyền biết trạng thái hiện tại và policy cho phép.

### 13.3. RLS là defense in depth, không tự chọn public status

PostgreSQL Row-Level Security có thể hạn chế rows theo trusted tenant/principal context. Nhưng RLS không tự biết API nên trả **403, 404 hay 503**; đó là quyết định tại lớp application/PEP.

Cần kiểm tra database roles có thể bypass RLS, session context an toàn và việc app không dùng superuser cho mọi request. Không được dùng việc DB trả 0 row từ RLS như bằng chứng rằng user “chưa từng có tài nguyên”.

## 14. GraphQL, gRPC và các giao thức không dùng HTTP lỗi theo cùng cách

Không phải mọi API đều dùng response REST với một HTTP status cho mỗi business operation. Nhưng bất biến authorization **vẫn giống nhau**: chỉ trả dữ liệu và thực thi action khi có PERMIT hợp lệ.

### 14.1. GraphQL: HTTP 200 không đồng nghĩa truy cập thành công

Một GraphQL endpoint có thể trả HTTP 200 kèm **errors** và **data** rỗng hoặc một phần. Tùy phiên bản/spec và cách xử lý request, lỗi cũng có thể được biểu diễn bằng các HTTP status khác.

Ví dụ lỗi cấp field:

~~~json
{
  "data": {
    "document": {
      "id": "doc-81",
      "title": "Dự án Alpha",
      "owner": null
    }
  },
  "errors": [
    {
      "message": "Không thể truy cập trường được yêu cầu.",
      "path": ["document", "owner"],
      "extensions": {
        "code": "ACTION_FORBIDDEN",
        "requestId": "req-4ac0"
      }
    }
  ]
}
~~~

Mẫu này **chỉ an toàn nếu caller được phép biết document.id/title và việc owner field xuất hiện trong schema/query**. Nếu caller hoàn toàn không được discover document, không nên trả id/title hoặc chi tiết path tiết lộ object.

Các yêu cầu:

- **Resolver cho từng object/field** phải kiểm tra quyền tương ứng; guard top-level không tự bảo vệ mọi relation.
- **data** không được chứa protected field khi **errors** báo thiếu quyền.
- **extensions** không đưa nguyên PDP trace, owner/group ID hay stack trace ra client.
- Nếu dùng partial data, client phải được thiết kế để hiểu null/permission error; không biến partial success thành hiển thị “mọi dữ liệu đã tải”.
- Nếu request chưa authenticate, một lớp HTTP gateway có thể trả 401 trước resolver; cách này phải được thống nhất với hợp đồng GraphQL được áp dụng.
- GraphQL query aliases/fragment không được thay đổi authorization decision dựa trên principal/action/resource.

Ví dụ một mutation **approvePayment** không nên trả **200 + data.approvePayment.success=true** khi PDP DENY rồi chỉ gắn warning trong errors. Business outcome phải phù hợp với enforcement thực tế.

### 14.2. gRPC status codes

Khi dùng gRPC, những mã lỗi thường tương ứng về ý nghĩa:

| gRPC code | Tình huống | Tương quan HTTP thường thấy |
| --- | --- | --- |
| **UNAUTHENTICATED** | Thiếu/không hợp lệ identity credentials | 401 |
| **PERMISSION_DENIED** | Có identity nhưng không có quyền | 403 |
| **NOT_FOUND** | Resource không tìm thấy hoặc bị ẩn | 404 |
| **INVALID_ARGUMENT** | Request invalid theo schema | 400 |
| **FAILED_PRECONDITION** | State không đáp ứng điều kiện nghiệp vụ | 409/412 tùy contract, không ánh xạ máy móc |
| **ABORTED** | Transaction conflict/retry theo semantics | Thường nhóm conflict, cần hiểu gRPC semantics |
| **RESOURCE_EXHAUSTED** | Quota/rate limit | 429 |
| **UNAVAILABLE** | Dependency tạm thời không khả dụng | 503 |
| **INTERNAL** | Lỗi nội bộ | 500 |

Đây là **bảng định hướng ý nghĩa**, không phải phép chuyển đổi 1–1 bắt buộc. gRPC có status và metadata/trailers riêng, cần đảm bảo nội dung lỗi public được scrub và debug details không lộ.

### 14.3. REST, GraphQL và gRPC phải thống nhất policy

Cùng một actor, action, resource, context:

~~~text
REST PATCH /documents/doc-81
GraphQL mutation updateDocument(id: "doc-81")
gRPC DocumentService.UpdateDocument(doc-81)
~~~

phải chịu **cùng ràng buộc quyền nghiệp vụ**, dù mã giao thức thể hiện lỗi khác nhau.

Không được cho GraphQL/gRPC bypass chỉ vì middleware REST mới có kiểm tra quyền và response formatter.

## 15. Batch và bulk API: một lỗi hay nhiều lỗi?

Một request bulk có thể chạm nhiều objects:

~~~http
POST /api/documents/export
Authorization: Bearer <verified-token>
Content-Type: application/json

{
  "documentIds": ["doc-A", "doc-B", "doc-s-99"]
}
~~~

Giả sử principal được export doc-A, không được export doc-B và doc-s-99 thuộc tenant khác.

### 15.1. Hợp đồng all-or-nothing

Nếu API yêu cầu toàn bộ batch hợp lệ:

~~~text
Nếu bất kỳ item nào không được PERMIT
  -> không xuất item nào
  -> trả error code chung: BATCH_NOT_AUTHORIZED
  -> không tiết lộ danh sách item hidden nếu caller không có discover
~~~

Ví dụ:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example/problems/batch-forbidden",
  "title": "Forbidden",
  "status": 403,
  "code": "BATCH_NOT_AUTHORIZED",
  "detail": "Không thể thực hiện yêu cầu trên tập tài nguyên đã chọn.",
  "requestId": "req-317e"
}
~~~

**403 ở ví dụ là lựa chọn theo contract batch**; nếu những ID bị ẩn và policy yêu cầu không lộ existence, cần thiết kế response không tạo oracle qua danh sách IDs, số lượng item hay trạng thái phân biệt.

### 15.2. Hợp đồng partial success

Nếu API cho phép xử lý từng item độc lập:

~~~json
{
  "requestId": "req-317e",
  "results": [
    {
      "clientReference": "line-1",
      "status": "completed"
    },
    {
      "clientReference": "line-2",
      "status": "not_processed"
    },
    {
      "clientReference": "line-3",
      "status": "not_processed"
    }
  ]
}
~~~

Ở đây **clientReference** là nhãn do caller tự đưa để đối chiếu, không chứng minh object nào tồn tại. Một API có thể trả per-item HTTP-like codes hoặc 207 Multi-Status nếu contract có chủ đích, nhưng **không bắt buộc dùng 207**. Cần định nghĩa rõ whole-request status và per-item semantics.

Nếu policy cấm tiết lộ item có tồn tại hay không, cả **missing và hidden** nên có error code công khai tương đương. Không trả tên, owner, title hoặc tenant của item bị DENY.

### 15.3. Không check item đầu rồi suy cả batch

Một PERMIT cho doc-A **không bao phủ doc-B**. Phải kiểm tra quyền **document.export** cho từng object và field, đồng thời giữ all-or-nothing khi có yêu cầu transaction hoặc xuất file nhất quán.

Ngay cả khi mọi item hợp lệ lúc enqueue, worker sau đó phải theo **ủy quyền được chốt có phạm vi/thời hạn** hoặc kiểm tra quyền hiện hành theo contract; không dùng service principal global để xuất item trái quyền.

## 16. Tác vụ bất đồng bộ: 202 Accepted không phải PERMIT vĩnh viễn

Một API có thể nhận job:

~~~http
POST /api/reports/export HTTP/1.1
Authorization: Bearer <verified-token>
Content-Type: application/json

{"reportId":"report-81"}
~~~

và phản hồi:

~~~http
HTTP/1.1 202 Accepted
Location: /api/jobs/job-971

{
  "jobId": "job-971",
  "status": "queued"
}
~~~

**202 chỉ có nghĩa request được chấp nhận xử lý theo contract**, không có nghĩa export đã hoàn tất hoặc user được phép đọc kết quả ở mọi thời điểm.

Cần tách:

1. **Permission enqueue:** actor có quyền yêu cầu report.export trên report-81, đúng tenant và scope?
2. **Permission execute:** worker phải reauthorize khi chạy, hoặc sử dụng delegated grant scope hẹp đã cấp có thời hạn/revoke.
3. **Permission job.status.read:** người gọi có quyền biết job-971 tồn tại và trạng thái không?
4. **Permission result.download:** người gọi có quyền đọc file kết quả và các trường trong đó không?
5. **Execution outcome:** job đã chạy, bị DENY, lỗi phụ thuộc, conflict hay hoàn tất?

### 16.1. Lỗi trong job status API

Không được trả:

~~~json
{
  "jobId": "job-971",
  "error": "Export denied: report is in south and owner is cfo-918",
  "internalSql": "SELECT * FROM sensitive_report ..."
}
~~~

cho caller không có quyền xem report/job.

Một response public phù hợp có thể là:

~~~json
{
  "jobId": "job-971",
  "status": "failed",
  "error": {
    "code": "EXPORT_NOT_COMPLETED",
    "message": "Không thể hoàn tất tác vụ.",
    "requestId": "job-req-188"
  }
}
~~~

với điều kiện **caller được phép biết job tồn tại và xem trạng thái**. Nếu không, endpoint status phải **404/403 theo policy**. Audit nội bộ mới ghi lý do cụ thể như delegated_scope_revoked.

### 16.2. Job retry không được vượt quyền

Giả sử job được queue khi user còn permission nhưng bị thu hồi trước khi worker chạy. Không được dùng một PERMIT cache cũ vô thời hạn. Worker phải tuân theo policy kiểm tra lúc chạy hoặc delegated authorization hợp lệ đã chốt, cùng audit.

Mã lỗi worker cần được ánh xạ sang **job state** và error contract; không đơn giản chuyển nội dung exception của worker thành response public.

## 17. Retry, cache và xử lý lỗi đúng phía client

Một API có response đúng nhưng client retry sai có thể gây lạm dụng, tăng tải hoặc tạo duplicate side effect.

### 17.1. Gợi ý cho client

| Status/error | Cách client thường nên xử lý | Tránh |
| --- | --- | --- |
| **401** | Đưa người dùng vào auth flow; refresh theo contract, giới hạn số lần | Vòng lặp refresh vô hạn |
| **403** | Hiển thị thiếu quyền hoặc đường yêu cầu cấp quyền nếu được hỗ trợ | Retry tự động cùng quyền không đổi |
| **404** | Hiển thị không tìm thấy/không có quyền biết object theo message trung tính | Suy chắc object bị xóa |
| **409** | Tải lại trạng thái nếu có quyền, giải quyết conflict | Gửi lại mutation mù quáng |
| **412** | Làm mới ETag/điều kiện phiên bản theo contract | Bỏ If-Match rồi ghi đè |
| **422/400** | Sửa input theo field-level validation an toàn | Retry cùng payload sai |
| **429** | Backoff theo Retry-After nếu có | Burst thêm request |
| **503** | Retry có giới hạn, backoff/jitter khi phù hợp | Lặp thao tác tài chính không có idempotency |
| **500** | Báo lỗi, lưu requestId và xử lý theo loại action | Tự động retry mọi POST không giới hạn |

**Client không có quyền suy “404 chắc chắn không tồn tại”.** 404 có thể được dùng để che giấu existence theo policy.

### 17.2. Retry mutation phải có idempotency hoặc trạng thái rõ

Với chuyển tiền, tạo đơn hoặc cập nhật quyền, một timeout có thể xảy ra **sau khi transaction đã commit nhưng trước khi response đến client**.

Nếu client tự retry, có thể tạo duplicate action. Cần thiết kế **idempotency key**, transaction ID hoặc endpoint kiểm tra trạng thái có phân quyền. Một response **503/500** không chứng minh mutation chắc chắn chưa diễn ra, trừ khi contract hệ thống đảm bảo điều đó.

### 17.3. Không cache error theo ID thuần

Sai:

~~~text
cache["doc-81:GET"] = 403
cache["doc-82:GET"] = 404
~~~

Nếu cache được chia sẻ giữa users hoặc tenant, một principal có quyền có thể nhận 403 cũ, hoặc người không có quyền có thể nhận metadata từ response khác.

Ngay cả **404** cũng có thể là kết quả của policy **resource hidden** ở một principal cụ thể. Không dùng negative-cache chỉ theo resource ID để áp dụng cho người khác nếu quyền discover khác nhau.

Các điều kiện cần xét trong cache/revalidation:

~~~text
principalId, tenantId, action, resourceId,
policyVersion, grantRevision, membershipEpoch,
resourceVersion, disclosurePolicy, relevantContext
~~~

Với lỗi xác thực và phân quyền gắn danh tính, **Cache-Control: no-store** là lựa chọn đơn giản và an toàn trong nhiều API. Nếu cache có chủ đích, phải có partitioning, Vary semantics, TTL và invalidation phù hợp.

### 17.4. Rate limit 429 và enumeration

429 có thể làm chậm brute-force ID hoặc token guessing. Nhưng nó **không thay kiểm tra quyền**: một attacker chỉ cần biết một document ID hợp lệ để khai thác endpoint thiếu authorization.

Không dùng 429 như cách che giấu tất cả 403/404. Rate limit vẫn cần áp dụng trước hoặc cùng các lớp bảo vệ khác theo policy và không được để client dùng thông tin rate limit để suy các object bí mật nếu có nguy cơ.

## 18. Error handling trong các đường middleware khác nhau

Một request có thể bị từ chối ở nhiều nơi:

~~~text
API gateway
  -> authn middleware
  -> route action guard
  -> resource loader
  -> PDP/PIP
  -> domain validation
  -> database transaction
  -> serializer
  -> response + audit
~~~

Cần thống nhất:

- **Gateway authn failure:** 401 phù hợp; không tiết lộ object.
- **Resource PEP DENY:** 403 hoặc 404 tùy discover policy.
- **PDP/PIP unavailable:** không thực thi; 503/500 phân loại an toàn.
- **Domain conflict sau PERMIT:** 409 hoặc 412 theo contract.
- **Serialization lỗi sau khi đọc:** 500 sanitized; không được stream partial sensitive data trước authorization.
- **Background worker failure:** ghi job state và audit, không trả raw worker exception.
- **GraphQL field error:** giữ data null/projection đúng permission; không trả protected field cùng errors.
- **Legacy API endpoint:** dùng cùng policy và error mapping, không bypass chỉ vì route cũ.

### 18.1. Error boundary không được biến DENY thành success

Một anti-pattern:

~~~typescript
// SAI: bắt mọi lỗi và trả object mặc định, che việc policy fail.
try {
  await authorizeUser();
} catch (_) {
  return { success: true, data: await loadProtectedData() };
}
~~~

Một anti-pattern khác:

~~~typescript
// SAI: response trả 403 nhưng mutation vẫn được thực hiện.
const decision = await authorizeUser();
await database.deleteDocument(documentId);
if (decision !== "PERMIT") {
  return sendForbidden();
}
~~~

Quy tắc: **authorize trước protected action**; bất kỳ DENY/unknown nào phải chặn, và transaction phải bảo vệ những thay đổi trạng thái/quyền có thể xảy ra giữa check và commit.

### 18.2. Lỗi trong streaming response

Nếu route tải CSV/file bắt đầu stream bytes trước khi hoàn tất authorization, phản hồi lỗi về sau **không thu hồi bytes đã gửi**.

Do đó phải xác minh quyền và projection **trước khi mở luồng protected data**, kiểm soát quyền từng item nếu cần. Khi quyền thay đổi giữa lúc stream dài, phải định nghĩa consistency model và khả năng ngắt theo policy; không dựa vào việc trả 403 sau khi đã gửi dữ liệu.

## 19. Audit, điều tra và giám sát authorization errors

Một HTTP error đúng về phía client là cần thiết nhưng chưa đủ để đánh giá hệ thống có thực sự chặn đúng hành động hay không.

### 19.1. Audit event cần những gì?

Một event minh họa khi server che giấu existence:

~~~json
{
  "eventId": "audit-authz-881",
  "requestId": "req-19a7",
  "occurredAt": "2026-11-28T10:30:00Z",
  "actorPrincipalId": "usr-an",
  "action": "document.read_summary",
  "resourceType": "document",
  "resourceReference": "doc-s-99",
  "actorTenantId": "north",
  "resourceTenantId": "south",
  "policyVersion": "document-policy-v12",
  "authorizationDecision": "DENY",
  "internalReasonCode": "CROSS_TENANT_NO_GRANT",
  "disclosureDecision": "HIDE_EXISTENCE",
  "publicHttpStatus": 404,
  "publicErrorCode": "RESOURCE_NOT_FOUND",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

Ví dụ khi policy engine lỗi:

~~~json
{
  "eventId": "audit-authz-882",
  "requestId": "req-19a8",
  "actorPrincipalId": "usr-an",
  "action": "document.read_summary",
  "resourceType": "document",
  "policyVersion": "document-policy-v12",
  "authorizationDecision": "INDETERMINATE",
  "internalReasonCode": "PIP_TIMEOUT",
  "publicHttpStatus": 503,
  "publicErrorCode": "AUTHORIZATION_UNAVAILABLE",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

Các event trên không phải schema bắt buộc. Cần xác định **data minimization, tenancy, privacy và retention** cho audit. Không lưu raw access token, OTP, private key, password, nội dung tài liệu hoặc raw request body có dữ liệu nhạy cảm trong log phân quyền.

### 19.2. Ba lớp trạng thái phải tách rõ

| Thuộc tính | Câu hỏi |
| --- | --- |
| **Authorization decision** | PDP có cho phép action trên resource không? |
| **Enforcement outcome** | PEP đã cho đi tiếp hay đã chặn? |
| **Execution outcome** | Side effect hoặc response đã thực sự xảy ra chưa? |

Ví dụ:

~~~text
Decision=DENY, Enforcement=blocked, Execution=not_started
  -> Phù hợp.

Decision=PERMIT, Enforcement=allowed, Execution=transaction_conflict
  -> Có quyền nhưng không commit.

Decision=DENY, Enforcement=allowed, Execution=committed
  -> Khả năng PEP bypass hoặc audit/enforcement sai: cần điều tra.
~~~

Nếu quyền bị từ chối mà **response vẫn trả document title**, hệ thống có thể bị rò dữ liệu ngay cả khi execution outcome của mutation là not_started.

### 19.3. Metrics hữu ích

| Metric | Mục đích |
| --- | --- |
| **api_authn_401_total** | Số lỗi authentication theo endpoint/nhóm token, không kèm secret |
| **api_authz_403_total** | Số lỗi forbidden có permission denied |
| **api_authz_hidden_404_total** | Số resource bị che theo disclosure policy |
| **api_resource_missing_404_total** | Số resource thật sự không có trong nguồn |
| **api_authz_indeterminate_total** | PDP/PIP không thể quyết định |
| **api_authz_dependency_unavailable_total** | Các lỗi policy dependency tạm thời |
| **api_authz_enforcement_mismatch_total** | DENY nhưng side effect/response xảy ra |
| **api_authz_cross_tenant_denied_total** | Các request bị chặn vì tenant scope |
| **api_authz_error_schema_violation_total** | Body/status/code không khớp contract |
| **api_authz_error_leak_detected_total** | Lỗi chứa metadata không nên công khai |
| **api_authz_stale_cache_total** | Decision hoặc response cache không phù hợp revision |
| **api_authz_batch_item_denied_total** | Item trong batch không được thực thi |
| **api_authz_retry_after_denial_total** | Client retry lặp sau 403/404 |
| **api_authz_response_latency_ms** | Theo dõi hiệu năng và timing khác biệt đáng kể |

Không dùng resourceId/userId/raw token làm labels có cardinality cao. Metrics dùng aggregate; chi tiết điều tra nằm trong audit được bảo vệ.

### 19.4. Alert là tín hiệu, không phải kết luận

Nhiều 401 có thể do token hết hạn hàng loạt. Nhiều 404 có thể do người dùng click link cũ hoặc attacker thử các ID. Nhiều 503 có thể báo outage của PDP/PIP.

Điều tra cần đối chiếu requestId, policyVersion, authenticated actor, action, resource type, tenant, rate, kết quả execution và dữ liệu PIP thật, không suy từ một error code công khai.

### 19.5. Bảo vệ log và correlation ID

- Ghi requestId do server tạo/kiểm tra ở response và audit.
- Dùng structured logs, không nối raw header/query gây log injection.
- Không log Bearer Authorization, cookies, signed download tokens hoặc credentials.
- Không để user thường truy vấn audit của tenant khác chỉ vì biết requestId.
- Xác minh audit sink permissions, retention và tính toàn vẹn khi cần.
- Nếu audit là obligation bắt buộc của một action, thiết kế **durable outbox hoặc precondition**; không bỏ audit trong silent catch rồi thực thi action.

## 20. Ma trận kiểm thử API error response

Môi trường giả định:

- Tenant **north** và **south**.
- User **An** có read/discover document **doc-81** thuộc north nhưng không có delete.
- **doc-82** ở north do Bình quản lý, An không có discover/read.
- **doc-s-99** ở south; An không có membership/grant.
- Document **doc-81** có version và policy có thể yêu cầu MFA/retention.
- API có REST, GraphQL, gRPC, batch, export worker, PDP/PIP, audit và response cache.

### 20.1. Authentication và authorization

| Tình huống | Response kỳ vọng | Bất biến kiểm tra |
| --- | --- | --- |
| Không có Bearer token gọi protected GET | 401 | Có challenge phù hợp, không trả data |
| Token hết hạn | 401 | Không expose token claims/debug details |
| Token sai chữ ký/issuer/audience | 401 | Không gọi đó là thiếu role |
| Token hợp lệ, principal inactive theo policy | 403 hoặc 401 tùy authn/session contract | Không cấp protected access |
| An GET doc-81 có read grant | 200 | Chỉ trả field được phép |
| An DELETE doc-81 chỉ có read | 403 | Không xóa |
| An GET doc-82 không có discover | 404 generic theo policy | Không rò owner/title |
| An GET doc-s-99 thuộc south | 404 generic theo policy | Không lộ tenant |
| An GET ID không tồn tại | 404 generic | Cùng public code/body với hidden object |
| An có discover doc-82 nhưng không có read | 403 | Không tiết lộ nội dung |
| An không có action grant, PDP NOT_APPLICABLE | 403/404 theo discover | Không default PERMIT |
| PDP trả DENY nhưng middleware vẫn vào handler | Lỗi phải bị test phát hiện | Side effect không được xảy ra |
| User cố đổi role=isAdmin trong request | Không tạo PERMIT | Role từ server identity/PIP |
| User sửa tenantId path/header thành north cho doc-s-99 | 404/403 theo policy | Server tin tenant thật |
| Client tự gửi action=read ở route delete | 403 | Action do server định nghĩa |
| Target object bị soft-delete | 404 hoặc trạng thái phù hợp sau authorization | Không tiết lộ dữ liệu deleted |
| API public được công bố | 200 nếu public policy PERMIT | Không dựa vào authz middleware bị bỏ qua |

### 20.2. 403/404 và kiểm soát metadata

| Tình huống | Kỳ vọng |
| --- | --- |
| Hidden doc-82 và ID không tồn tại | Cùng status, type, title, detail, code public |
| 404 hidden chứa ownerUserId | Test phát hiện metadata leak |
| 403 thiếu quyền trả group/role hierarchy | Không công khai group nội bộ nếu không được biết |
| 404 hidden chứa ETag/Last-Modified tài nguyên | Không công khai protected metadata |
| Hidden response chứa redirect tới file | Không phát protected URL |
| Error message chứa SQL/stack trace | Sanitized 500/503, không lộ internals |
| RequestId sinh từ client có ký tự injection | Validate/sinh ID an toàn |
| Public response body khác schema theo đường deny | Contract test phát hiện |
| 403 body.status=404 trong khi HTTP=403 | Contract test phát hiện |
| HEAD trên hidden object | Status/header đúng, không có body |
| GraphQL errors chứa resource owner/tenant | Loại bỏ chi tiết trái quyền |
| Error response lộ policy condition “VIP fraud score” | Dùng generic code, audit nội bộ giữ reason |
| Resource đã đổi tenant nhưng cached 403/404 cũ | Revalidate theo policy/revision |
| Timing hidden vs nonexistent chênh lệch lớn có thể lặp lại | Đánh giá side channel và giảm theo risk |

### 20.3. PDP/PIP failure và business state

| Tình huống | Kỳ vọng |
| --- | --- |
| PIP timeout | Không thực thi; 503 nếu outage tạm thời |
| PDP network unreachable | Không dùng stale PERMIT ngoài SLA; fail closed |
| PDP trả INDETERMINATE | Không PERMIT |
| Missing policy data nhưng vẫn có document | Không suy “không tồn tại” trong audit |
| Rule policy không match | NOT_APPLICABLE → default deny |
| Unexpected exception trong route | Sanitized 500 |
| Database read timeout | Không convert thành 404 chắc chắn |
| Delete doc-81 đang legal hold | DENY/business response theo policy, không xóa |
| An có quyền update nhưng expectedVersion cũ | 409 hoặc 412 theo contract |
| PATCH If-Match sai | 412 nếu dùng HTTP conditional semantics |
| No If-Match khi API yêu cầu | 428 Precondition Required có thể phù hợp nếu contract chọn |
| Validation body malformed | 400 |
| Payload đúng JSON nhưng sai business constraint | 422 hoặc contract khác, sau disclosure check |
| Request quá rate limit | 429, Retry-After khi có |
| Authorization service outage | 503 hoặc 500 phân loại, không 200 |
| 503 tới client nhưng mutation đã commit | Investigate transaction boundary; retry phải idempotent |
| Audit sink fail với action yêu cầu audit bắt buộc | Không bypass nghĩa vụ audit |

### 20.4. Các đường API và dữ liệu phụ

| Tình huống | Kỳ vọng |
| --- | --- |
| GraphQL resolver top-level DENY | Không trả protected data trong response |
| GraphQL nested field thiếu quyền | Null/omit + safe error theo schema/contract |
| GraphQL query dùng alias/fragment | Không bypass authorization |
| GraphQL mutation DENY nhưng response success=true | Integration test phát hiện |
| gRPC thiếu authn | UNAUTHENTICATED, không protected data |
| gRPC thiếu quyền | PERMISSION_DENIED hoặc NOT_FOUND khi cần che |
| gRPC PDP outage | UNAVAILABLE/INTERNAL phù hợp và fail closed |
| Batch doc-81 + doc-s-99 theo all-or-nothing | Không thực thi bất cứ item trái policy |
| Batch partial success | Per-item outcomes không lộ hidden metadata |
| Bulk response hiển thị count của secret items | Không tiết lộ ngoài quyền |
| Search trả facet của tài liệu ngoài ACL | Không rò facet/count |
| Worker export sau khi actor bị revoke | Reauthorize hoặc delegated scope hợp lệ |
| Job.status bị gọi bởi người không phải owner | 403/404 theo discover policy |
| Job thất bại trả raw worker exception | Sanitized error với requestId |
| Response stream gửi bytes trước authz | Test phát hiện protected data leak |
| CDN cache 404 hidden theo ID dùng cho user khác | Không reuse cross-principal |
| Shared cache 403 theo docId làm owner không đọc được | Không reuse sai context |
| Signed capability hết hạn | Trả lỗi theo capability contract, không file |
| Retry request tạo payment sau 503 | Idempotency tránh duplicate |
| Client retry 403 liên tục | Không tự coi thiếu permission là lỗi transient |
| Client refresh token vô hạn sau 401 | Có giới hạn và flow đăng nhập lại |
| CORS được cấu hình chặt nhưng API thiếu PEP | Test vẫn phát hiện authz bypass qua non-browser client |

### 20.5. Test mã lỗi công khai và audit nội bộ

Một test có thể kiểm tra **cùng response public nhưng audit khác nhau đúng nguyên nhân**:

~~~typescript
// Pseudocode minh họa; không dùng làm bộ test production.
const hidden = problem("resource_hidden", "req-a");
const missing = problem("resource_missing", "req-b");

const comparable = (x: HttpErrorResponse) => ({
  status: x.status,
  type: x.body.type,
  title: x.body.title,
  code: x.body.code,
  detail: x.body.detail
});

if (JSON.stringify(comparable(hidden)) !==
    JSON.stringify(comparable(missing))) {
  throw new Error("Resource existence leak through public error");
}

if (problem("authorization_unavailable", "req-c").status !== 503) {
  throw new Error("Authorization outage mapped incorrectly");
}
~~~

**Test mã lỗi chưa đủ để chứng minh timing/cache an toàn.** Cần integration tests trên request thực, kiểm tra response headers, body và database side effects, audit, queue và retry.

## 21. Bài tập tình huống: lỗi 403 tiết lộ khách hàng ở tenant khác

**Bối cảnh:** Một SaaS hóa đơn có tenant **atlas** và **nova**.

- User An thuộc atlas, có role **invoice_reader** trong project **alpha**.
- Invoice **INV-A** thuộc atlas/alpha; An được đọc.
- Invoice **INV-B** thuộc atlas/beta; An không được discover.
- Invoice **INV-C** thuộc nova; An không có quyền hoặc membership.
- API **GET /invoices/{id}** dùng UUIDv4 và trả 403 nếu row tồn tại mà user không có quyền, 404 nếu không có row.
- Body 403 hiện ghi **ownerUserId, tenantId và requiredRole**.
- Một endpoint **PATCH /invoices/{id}** cho phép user có role **invoice_editor** sửa title, nhưng kiểm tra version trước khi kiểm quyền object.
- Authorization PDP đôi khi timeout; API fallback sang cached PERMIT 20 phút.
- Search API đếm tất cả invoice trước khi lọc kết quả theo role.
- API export chấp nhận mảng UUID và worker chạy bằng service account có quyền xem mọi tenant.
- Có gRPC service **InvoiceService.GetInvoice** và GraphQL resolver **invoice.owner.privateEmail**.
- UI khi nhận 401 tự refresh token không giới hạn số lần, khi nhận 503 tự retry mọi POST.
- Audit chỉ ghi public status, không ghi policy version hoặc enforcement outcome.
- Bộ phận hỗ trợ muốn trả error detail chính xác cho người dùng để đỡ phải điều tra.

**Câu hỏi:**

1. Vì sao UUIDv4 không chặn việc An có thể kiểm tra INV-C nếu đã biết ID?
2. Phản hồi 403 với tenantId và ownerUserId tạo rò rỉ gì?
3. Khi An không được discover INV-B hoặc INV-C, nên cân nhắc response nào? Vì sao?
4. An GET INV-A với token hết hạn nên nhận gì? Có nên gửi role details không?
5. Nếu An được discover một invoice nhưng không được sửa, nên trả gì khi PATCH?
6. Có nên kiểm tra version và trả currentVersion cho một invoice trước khi xét quyền không?
7. Khi PDP timeout, dùng cached PERMIT 20 phút có tự động an toàn không?
8. Nếu PIP timeout, API có nên trả 404 “invoice không tồn tại” không?
9. Search totalHits được tính trước ACL có thể tiết lộ điều gì?
10. Worker có được xuất tất cả UUID chỉ vì dùng service principal quyền rộng không?
11. Lỗi của GraphQL nested field cần bảo vệ những thuộc tính nào?
12. gRPC nên phân biệt UNAUTHENTICATED, PERMISSION_DENIED và UNAVAILABLE ra sao?
13. Vì sao tự retry mọi POST sau 503 có thể gây duplicate thanh toán/hóa đơn?
14. Audit cần bổ sung những trường nào để phân biệt một DENY đúng với một mutation vẫn commit?
15. Nếu support cần biết lý do “không có role X”, có nên đưa thẳng vào body 403 cho mọi client không?
16. Những test ưu tiên nào chứng minh hidden và nonexistent không bị phân biệt qua response?
17. Nếu caller có quyền biết INV-B tồn tại nhưng không được xem private fields, response nào hữu ích?
18. Khi INV-A chuyển project, cache error/permission phải xử lý thế nào?

**Gợi ý lời giải:**

1. UUID là locator. ID có thể lộ qua email/log/search; khi đã biết, authorization vẫn phải xét object/tenant.
2. Body giúp An suy INV-C thuộc nova, ai quản lý và role nội bộ; đây là metadata ngoài quyền.
3. **404 generic** là lựa chọn phù hợp khi chính sách không cho biết existence; giữ cùng code/body với ID không tồn tại.
4. **401** với challenge phù hợp Bearer API; không trả cấu trúc role hoặc token content.
5. **403** nếu được phép discover nhưng thiếu quyền update.
6. **Không**, nếu version/state là metadata ngoài quyền. Kiểm tra disclosure/permission trước khi lộ chi tiết conflict.
7. **Không mặc định**. Cần policy về token/grant revision, TTL và revoke SLA; khi không có bằng chứng PERMIT đáng tin phải fail closed.
8. **Không.** Timeout là unknown/unavailable, không phải known-missing. Có thể trả 503 sanitized khi outage tạm thời.
9. Tổng số invoice, đặc điểm tenant hoặc số hồ sơ nhạy cảm dù không trả các row.
10. **Không.** Worker phải xét permission export trên từng invoice hoặc delegated grant có scope/expiry/revocation.
11. Field-level permission trên owner profile, tenant, error extensions, partial data và cache/DataLoader isolation.
12. Thiếu authn → UNAUTHENTICATED; thiếu permission → PERMISSION_DENIED hoặc hidden NOT_FOUND; dependency outage → UNAVAILABLE phù hợp.
13. Timeout có thể xảy ra sau commit; retry không có idempotency có thể tạo hành động lặp.
14. Principal, action, resource/tenant tin cậy, policyVersion, decision/internal reason, public status, enforcement và execution outcome, requestId.
15. **Không cho mọi client**. Support có thể tra trong hệ thống audit được phân quyền, còn response public giới hạn theo disclosure policy.
16. So sánh HTTP status, type/code, message, response shape, protected headers, caching và chênh lệch timing có ý nghĩa.
17. Có thể 403 cho action cấm và trả một số metadata discover được cấp, nhưng không trả private fields.
18. Invalidate/revalidate theo scope, resource/policy/grant revision và revoke SLA; không dùng cache chỉ theo invoice ID.

## 22. Checklist thiết kế API error response

- [ ] Authentication và authorization được phân biệt rõ.
- [ ] 401 dùng cho thiếu/không hợp lệ credentials theo HTTP auth scheme phù hợp.
- [ ] 403 dùng khi action bị cấm và caller có quyền nhận loại thông báo đó.
- [ ] 404 được cân nhắc để che existence khi caller không có quyền discover.
- [ ] Hidden và nonexistent có public schema/status/code/message nhất quán khi cần.
- [ ] 409/412 chỉ trả conflict detail sau khi bảo đảm disclosure/authorization.
- [ ] 400/422 là validation errors, không thay lỗi thiếu permission.
- [ ] 429 không thay permission check; 503/500 do outage/bug phải fail closed.
- [ ] Không coi NOT_APPLICABLE hoặc INDETERMINATE là PERMIT.
- [ ] HTTP status và body.status/machine code khớp hợp đồng.
- [ ] Error body không tiết lộ tenant, owner, role, group, policy trace hoặc PII ngoài quyền.
- [ ] Không trả stack trace, SQL, access token, secret hoặc raw exception trong response.
- [ ] Request ID an toàn giúp correlate response với audit.
- [ ] Public errors được tách khỏi reason codes và metadata nội bộ.
- [ ] PEP kiểm tra principal, action, resource, tenant/context trước protected data/side effect.
- [ ] Không dùng UI, ID khó đoán hoặc CORS như một ranh giới authorization.
- [ ] Authorization dependency lỗi không được fallback ALLOW.
- [ ] Response headers/caching không làm lộ existence hoặc quyền giữa users.
- [ ] Client không retry vô hạn 401/403/404; retry 503/429 có giới hạn, idempotency khi cần.
- [ ] GraphQL partial data/errors không tiết lộ protected field.
- [ ] gRPC status và metadata được chuẩn hóa theo giao thức.
- [ ] Batch error contract che hidden items và không xử lý item trái quyền.
- [ ] Async job tách enqueue/execute/status/download permission và execution outcome.
- [ ] Stream protected data chỉ bắt đầu sau khi đã xác minh quyền.
- [ ] Audit phân biệt decision, enforcement và execution, có policyVersion và requestId.
- [ ] Negative tests dùng ID hợp lệ của người khác, cross-tenant và authz outage.
- [ ] Kiểm tra consistency ở cả REST, GraphQL, gRPC, worker và legacy API.
- [ ] Có giám sát dấu hiệu enumeration nhưng không dùng rate limit thay authorization.

## Ghi nhớ

**API error response là một phần của thực thi phân quyền an toàn, không chỉ là lựa chọn thông báo đẹp.** **401** nói về authentication chưa hợp lệ; **403** thường nói về action bị từ chối; **404** có thể che giấu existence của object mà caller không được biết; **409/412** nói về conflict/trạng thái khi được phép công khai; còn **500/503** phản ánh lỗi hệ thống hoặc phụ thuộc không khả dụng và **không được trở thành lối mở quyền**. Khi PDP/PIP trả **DENY, NOT_APPLICABLE hoặc INDETERMINATE**, PEP phải **fail closed**, không thực hiện protected action. Hãy dùng **public error contract nhất quán, machine code ổn định, requestId, audit nội bộ đầy đủ và kiểm thử phản hồi lẫn side effects**, đồng thời bảo vệ tenant/object metadata, cache, batch, worker và các đường API khác để một lỗi phân quyền **không trở thành kênh rò rỉ thông tin**.









