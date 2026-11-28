# Phân định trách nhiệm bảo vệ giữa gateway và dịch vụ thực thi nghiệp vụ

Một API được đặt sau gateway không tự động trở thành API an toàn. Gateway có thể từ chối request vượt tốc độ, xác thực token và giới hạn kích thước payload, nhưng nó thường không biết đơn hàng thuộc khách hàng nào, số tiền nào cần phê duyệt, hoặc trạng thái nào cho phép hoàn tiền. Ngược lại, nếu mỗi dịch vụ nghiệp vụ phải tự xử lý tất cả chống DDoS, kiểm tra TLS, CORS, bot detection và quota ở ranh giới Internet, hệ thống dễ trùng lặp logic, cấu hình không thống nhất và tạo điểm yếu ở những route bị bỏ sót.

Vấn đề thiết kế là **phân định trách nhiệm**, không phải chọn một trong hai:

> **Gateway bảo vệ đường vào và áp chính sách chung theo ngữ cảnh nó có thể tin cậy; dịch vụ nghiệp vụ bảo vệ hành động, tài nguyên và dữ liệu mà chỉ nó hiểu rõ.** Những kiểm soát có tính chồng lấp phải có chủ sở hữu, hợp đồng truyền ngữ cảnh và cơ chế xác minh rõ ràng.

Bài học **“Phân định trách nhiệm bảo vệ giữa gateway và dịch vụ thực thi nghiệp vụ”** thuộc chương **Bảo vệ API trước đầu vào và lưu lượng không tin cậy** trong module `INTEGRATION_API_FUNDAMENTALS`. Trong mô hình API như hợp đồng giữa các hệ thống, cần hiểu yêu cầu HTTP, xác thực/phân quyền, độ tin cậy, hiệu năng, lỗi, metadata và các giới hạn bảo vệ xuyên suốt từ client đến nơi thực sự ghi dữ liệu.

Tình huống xuyên suốt: ứng dụng bán hàng gọi `Orders API` để tạo và xác nhận đơn; `Orders Service` gọi `Inventory Service`; một ứng dụng đối tác dùng API trong phạm vi tenant của mình. Tại mỗi bước, ta xác định **ai thực sự biết điều gì** và **ai phải chịu trách nhiệm kiểm tra điều đó**.

Sau bài này, bạn có thể:

1. Xác định trust boundary giữa client, CDN/WAF, API gateway, service mesh và backend.
2. Phân biệt xác thực token ở gateway với phân quyền trên tài nguyên trong dịch vụ nghiệp vụ.
3. Phân lớp kiểm tra request: giới hạn lưu lượng, cú pháp, schema, ngữ nghĩa nghiệp vụ và quyền truy cập.
4. Phân định rate limit với quota, chống lặp request với idempotency, timeout với kết quả ghi thực tế.
5. Thiết kế ngữ cảnh định danh đáng tin, lỗi HTTP nhất quán, logging không lộ dữ liệu và đường kiểm thử từ public endpoint.
6. Tránh lỗ hổng do tin quá mức vào gateway, do route bypass hoặc do nhiều tầng bảo vệ xung đột.

## 1. Một request đi qua những lớp nào?

Giả sử đối tác gửi yêu cầu tạo đơn:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-partner-7821

{
  "customerId": "cus_104",
  "items": [
    {"sku": "SKU-RED-01", "quantity": 2}
  ]
}
~~~

Luồng minh họa:

~~~mermaid
flowchart LR
    C["Client / Partner"] --> W["CDN / WAF / Edge"]
    W --> G["API Gateway"]
    G --> O["Orders Service"]
    O --> I["Inventory Service"]
    O --> D[("Orders DB")]
    I --> K[("Inventory DB")]
    G -.-> T["Telemetry"]
    O -.-> T
~~~

Tại mỗi lớp có một tập thông tin khác nhau.

| Lớp | Thường thấy gì? | Thường không biết đầy đủ gì? |
| --- | --- | --- |
| CDN/WAF | IP/kết nối, host, path, HTTP metadata, mẫu lưu lượng | Quan hệ khách hàng–đơn hàng và giao dịch |
| API gateway | Route, method, token/client theo cấu hình, kích thước, tốc độ, request ID | Tất cả trạng thái nghiệp vụ và quyền trên từng record |
| Orders Service | Principal đã xác thực, yêu cầu tạo đơn, tenant, customer, trạng thái đơn | Toàn bộ tình trạng hạ tầng ở mọi edge hoặc luật chống bot chung |
| Inventory Service | Quyền của caller đối với operation giữ hàng, SKU, kho, tồn kho | Không mặc nhiên biết user ban đầu nếu chưa có delegation |
| Database | Transaction, constraints, row và index | Không biết toàn bộ chính sách API/gateway nếu không được thiết kế để biết |

**Mỗi lớp cần kiểm tra theo dữ kiện nó thực sự có thẩm quyền**, không suy diễn từ một dấu hiệu không đáng tin.

## 2. Trust boundary là ranh giới quan trọng hơn tên sản phẩm

**Trust boundary** là điểm chuyển từ dữ liệu/kết nối không tin cậy sang một ngữ cảnh mà hệ thống dựa vào để ra quyết định. Ví dụ:

~~~text
Internet client
  |  tất cả header và body do client kiểm soát
  v
Public gateway
  |  xác thực, xóa header giả mạo, tạo ngữ cảnh đã bảo vệ
  v
Orders Service
  |  kiểm tra quyền theo ID, trạng thái và tenant
  v
Inventory Service
  |  xác thực workload hoặc token được cấp cho Inventory
  v
Inventory DB
~~~

Không phải cứ nằm “trong mạng nội bộ” là đáng tin. Một container bị xâm nhập, một service với credential quá rộng hoặc một route backend lộ ra Internet vẫn có thể gửi request trái quyền.

### Đừng nhầm forward request với bảo chứng nội dung

Gateway có thể chuyển tiếp:

~~~http
X-User-Id: usr_admin
X-Tenant-Id: org_b
~~~

nhưng **ai tạo ra hai header này**? Nếu client công khai tự gửi rồi gateway không xóa, backend không được coi chúng là kết quả xác thực.

Muốn sử dụng ngữ cảnh gateway đã xác minh, phải có hợp đồng về:

1. Gateway có phải là điểm vào **duy nhất được phép** không?
2. Các header nội bộ nào bị **strip/overwrite** tại biên?
3. Gateway xác thực principal theo issuer, audience, credential nào?
4. Ngữ cảnh truyền xuống được bảo vệ bằng kết nối tin cậy, token nội bộ có chữ ký hay cơ chế phù hợp nào?
5. Backend kiểm tra nguồn của context bằng cách nào?
6. Nếu gateway không gửi/không xác minh được context, backend phải **từ chối** hay có cơ chế xác thực độc lập?

Không có một đáp án bắt buộc cho mọi kiến trúc, nhưng **phải có đáp án rõ**.

## 3. Ma trận chủ sở hữu kiểm soát bảo vệ

Một bản phân công khởi đầu:

| Kiểm soát | Gateway/edge thường chủ trì | Dịch vụ nghiệp vụ phải làm |
| --- | --- | --- |
| TLS tại public edge | Kết thúc TLS, chính sách giao thức/chứng chỉ | Bảo vệ hop nội bộ theo trust model |
| Route/method | Chỉ đưa request tới API được công bố | Chỉ thực hiện operation đã định nghĩa |
| Xác thực bearer token | Có thể xác minh issuer/audience/signature/profile | Chỉ tin context được bảo vệ hoặc tự xác minh token; kiểm tra principal phù hợp |
| Scope thô | Có thể chặn token thiếu scope của route | Không dùng scope để bỏ qua object/tenant/field authorization |
| Rate limiting | Tốc độ và burst theo IP/client/principal | Quota và mức tiêu thụ nghiệp vụ, concurrency bảo vệ tài nguyên |
| WAF/bot screening | Chặn mẫu tấn công hoặc nguồn lưu lượng phổ biến | Input validation, an toàn parser, truy vấn tham số hóa, output handling |
| Kích thước request | Limit sớm theo route, header, body | Kiểm tra size sau giải nén/parse và giới hạn từng field/mảng |
| Schema | Có thể kiểm tra cấu trúc chung đơn giản | Kiểm tra schema đúng operation và các quy tắc nghiệp vụ |
| BOLA/BFLA | Chặn route/role rộng khi biết đủ | Quyết định trên tài nguyên, tenant, quan hệ, trạng thái, field |
| Idempotency | Có thể giới hạn replay/throttle theo key | Ghi nhận hiệu ứng nghiệp vụ nguyên tử, trả kết quả lặp an toàn |
| Timeout | Timeout cho hop đến upstream | Deadline và cancellation/transaction phù hợp |
| Caching | Điều phối cache theo headers/quyền | Quy định dữ liệu nào có thể cache và invalidation |
| Errors/telemetry | Chuẩn hóa lỗi hạ tầng và request ID | Lỗi nghiệp vụ có cấu trúc, audit, bảo mật dữ liệu |
| Service-to-service | Có thể cung cấp chính sách ingress chung | Xác thực caller, audience và quyền operation downstream |

**Không nên đọc bảng như một quy định “chỉ gateway làm X, chỉ service làm Y”.** Nhiều kiểm soát cần **phòng vệ nhiều lớp**, nhưng trách nhiệm chính và nguồn sự thật phải được chỉ định để không có khoảng trống.

## 4. Xác thực ở gateway không thay phân quyền ở service

Gateway có thể kiểm tra token:

~~~text
signature valid
issuer trusted
audience = orders-api
not expired
scope includes orders:write
~~~

Nhưng Orders Service mới có thể biết:

~~~text
order.customerId == caller.customerId ?
order.tenantId == caller.authorizedTenantId ?
order.status cho phép hủy ?
caller có được thay đổi amount hoặc address ?
order có đang bị hold/phê duyệt đặc biệt ?
~~~

Ví dụ request:

~~~http
DELETE /v1/orders/ord_901 HTTP/1.1
Authorization: Bearer <token-cua-org_a>
~~~

Dù `ord_901` là ID có cú pháp hợp lệ và token có `orders:write`, nếu đơn thuộc `org_b` thì backend phải từ chối. Đây là vấn đề **Broken Object Level Authorization (BOLA)**, không thể giải quyết bằng cách chỉ kiểm tra chữ ký JWT.

### Quyết định quyền được tạo từ dữ kiện nào?

~~~text
authorize(
  principal = authenticated user/client/workload,
  operation = "order.cancel",
  resource = ord_901,
  context = tenant + ownership + state + policy
)
~~~

Thông tin resource phải được lấy từ nguồn đáng tin. Không lấy `tenantId` trong request body rồi mặc định đó là tenant được cấp quyền.

### Kiến trúc có thể phân chia xác thực theo hai cách

- **Gateway kiểm tra token; backend tin context đã được bảo vệ:** cần bảo đảm không bypass gateway và không giả mạo context.
- **Gateway kiểm tra thô; backend tự xác minh token:** tạo lớp xác thực bổ sung nhưng cần nhất quán issuer/audience/clock/key rotation, tránh cấu hình lệch nhau.

Không mặc định “backend lúc nào cũng phải decode lại JWT” nếu backend nhận một **internal principal assertion** được thiết kế an toàn; cũng không mặc định gateway đã xác thực thì mọi backend đều được phép bỏ qua việc xác minh nguồn request.

## 5. Phân quyền theo operation, tài nguyên và field

Một endpoint:

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{
  "deliveryNote": "Giao buổi chiều",
  "totalAmountMinor": 1
}
~~~

Gateway có thể biết route `PATCH /orders/{id}` và scope `orders:write`. Nhưng nó thường không đủ dữ liệu để xác định caller chỉ được sửa `deliveryNote`, không được sửa giá tiền.

Dịch vụ phải:

1. Tải tài nguyên trong phạm vi tenant hợp lệ.
2. Phân quyền operation theo role/scope/relationship.
3. Xác định các **field được phép ghi** theo action.
4. Kiểm tra state/version tại thời điểm cập nhật.
5. Dùng DTO/allowlist để tránh mass assignment.
6. Ghi audit và trả lỗi đúng ngữ nghĩa.

Không tự map toàn bộ body vào entity và coi đó là cập nhật hợp lệ vì request đã vượt qua gateway. Những field như `tenantId`, `approvedBy`, `internalMarginMinor` hoặc `ownerId` cần chính sách ghi rõ ràng.

### Một API có thể vừa cần BFLA vừa cần BOLA

- **BFLA:** một user thường gọi được chức năng xuất toàn bộ dữ liệu quản trị.
- **BOLA:** user được gọi chức năng đọc đơn, nhưng đọc được ID thuộc tổ chức khác.

Gateway có thể chặn nhiều hành vi BFLA theo route/scope, song backend phải kiểm tra chức năng cụ thể và tài nguyên; đặc biệt với các endpoint tổng hợp, batch, export và bulk operations.

## 6. Tầng kiểm tra input: từ byte đến ngữ nghĩa nghiệp vụ

Một pipeline hữu ích:

~~~mermaid
flowchart TD
    A["Raw HTTP request"] --> B["HTTP framing/header limits ở edge"]
    B --> C["Route, method, token, coarse limits"]
    C --> D["Content-Type, body size, parser safety"]
    D --> E["Schema + type + field allowlist"]
    E --> F["Business constraints + resource auth"]
    F --> G["Atomic side effect hoặc safe read"]
~~~

Các bước có thể chạy ở lớp khác nhau hoặc theo thứ tự kỹ thuật được tối ưu hóa. Tuy nhiên **mỗi trách nhiệm phải có nơi thực thi thực sự**.

### Gateway phù hợp với giới hạn chung

- Header quá lớn, số header quá nhiều.
- Body vượt giới hạn của endpoint.
- Content type ngoài tập cho phép ở một số route.
- Method/path không được công bố.
- Request rate hoặc connection count quá lớn.
- Mẫu payload được WAF đánh giá nguy hiểm.

### Dịch vụ hiểu dữ liệu sau khi parse

- `quantity` phải là số nguyên dương.
- `sku` có thực trong danh mục và thuộc kho được phép không.
- `currency` có khớp nguồn tiền của đơn không.
- `customerId` có thuộc tenant của caller không.
- `paymentMethodId` có quyền dùng cho giao dịch này không.
- Một request có thể lặp ý định nghiệp vụ không.

**Một JSON hợp lệ về cú pháp không đồng nghĩa hợp lệ về nghiệp vụ hoặc an toàn để thực thi.**

## 7. WAF là bộ lọc hữu ích, không phải bằng chứng dữ liệu an toàn

**Web Application Firewall (WAF)** có thể giúp chặn những mẫu tấn công phổ biến, bot hoặc lưu lượng có hành vi bất thường ở tầng HTTP. Nhưng WAF không biết tất cả bối cảnh nghiệp vụ:

~~~json
{
  "customerId": "cus_999",
  "shippingAddressId": "addr_885"
}
~~~

Body này không có cú pháp nguy hiểm. Tuy nhiên nếu các ID thuộc user khác, nó vẫn là một request vượt quyền. WAF khó quyết định điều đó nếu không truy cập nguồn dữ liệu quyền.

### Tránh hai cực đoan

**Sai 1:** “Đã có WAF nên backend có thể ghép SQL trực tiếp, không cần validation.”  
**Sai 2:** “Backend có validation rồi nên gateway không cần giới hạn request hoặc lưu lượng.”

Cách đúng là kết hợp:

- WAF/edge lọc sớm những pattern phổ biến và giới hạn bề mặt tấn công.
- Backend parse bằng thư viện an toàn, validate schema và nghiệp vụ, dùng truy vấn tham số hóa và escape output theo ngữ cảnh.
- Dịch vụ phát hiện những hành vi lạm dụng cần kiến thức tài nguyên; gateway xử lý lưu lượng ở quy mô lớn.

### SQL injection và output handling thuộc trách nhiệm ứng dụng

Sai:

~~~python
# Ví dụ sai: không được dùng
sql = "SELECT * FROM orders WHERE id = '" + order_id + "'"
~~~

Tốt hơn:

~~~python
# Mã minh họa; cú pháp bind phụ thuộc driver.
sql = "SELECT * FROM orders WHERE id = :order_id AND tenant_id = :tenant_id"
params = {"order_id": order_id, "tenant_id": authorized_tenant}
~~~

Gateway không thể bảo đảm mọi biến thể query được xây an toàn trong service. Tương tự, việc escape HTML, chống injection ở template và không thực thi dữ liệu không tin cậy phải được thực hiện đúng ở nơi dùng dữ liệu.

## 8. Giới hạn kích thước: edge và service đo những thứ khác nhau

Gateway có thể giới hạn request body theo số **byte trên đường truyền**. Nhưng service còn phải nghĩ đến kích thước **sau giải nén và parse**.

Ví dụ:

~~~http
POST /v1/import-jobs HTTP/1.1
Content-Type: application/json
Content-Encoding: gzip

<compressed-data>
~~~

Một payload nén nhỏ có thể giải ra lượng dữ liệu lớn. Một JSON có kích thước vừa phải vẫn có thể chứa **mảng hàng triệu phần tử**, cấu trúc lồng rất sâu hoặc chuỗi khó xử lý.

### Phân công hợp lý

| Rủi ro | Edge/gateway | Service |
| --- | --- | --- |
| Body truyền lớn | Giới hạn bytes/request, ngắt sớm | Có giới hạn bổ sung |
| Header lớn | Giới hạn kích thước/số lượng | Không tin metadata bất thường |
| Giải nén phình to | Có thể giới hạn nếu gateway giải nén | Phải giới hạn output sau giải nén nơi xử lý |
| JSON nested quá sâu | Có thể có JSON parser policy | Giới hạn parser depth/array count |
| Field `quantity=10^100` | Không phải luôn phát hiện | Giới hạn kiểu, khoảng giá trị, overflow |
| Batch chứa 100.000 operations | Gateway biết kích thước thô | Service giới hạn số item và chi phí |
| Multipart/file upload | Có thể giới hạn stream | Kiểm tra file type, scan, storage và quyền |

Không tăng giới hạn gateway lên “vô hạn” để sửa một use case import lớn. Có thể thiết kế **upload theo từng phần, presigned upload có quyền hẹp hoặc job bất đồng bộ** với hạn mức được công bố.

### HTTP status hữu ích

- `413 Content Too Large`: payload vượt giới hạn đã áp.
- `431 Request Header Fields Too Large`: header quá lớn theo ngữ nghĩa tương ứng.
- `415 Unsupported Media Type`: media type request không được hỗ trợ.
- `400 Bad Request` hoặc `422 Unprocessable Content`: lỗi cú pháp/validation theo contract.

Status trả về cần phản ánh **thực tế lỗi**; gateway không nên đổi mọi vấn đề thành `500`.

## 9. Rate limiting ở gateway và quota nghiệp vụ ở service

**Rate limiting** thường hạn chế số request trong một khoảng thời gian hoặc tốc độ/burst. **Quota nghiệp vụ** hạn chế một lượng giá trị hoặc quyền được tiêu thụ, chẳng hạn số lần export dữ liệu, số đơn, tổng tiền hoàn hoặc lượng hàng được giữ.

| Khái niệm | Ví dụ | Nơi có dữ kiện cần thiết |
| --- | --- | --- |
| IP-level rate limit | Tối đa X request/giây theo nguồn | Gateway/edge |
| OAuth client rate limit | X request/phút theo client | Gateway sau khi xác thực |
| User/tenant rate limit | Giới hạn theo principal/tổ chức | Gateway hoặc service tùy kiến trúc |
| Concurrent request cap | Giới hạn request đang xử lý | Gateway và service để bảo vệ downstream |
| Business quota | Tối đa N lần xuất dữ liệu/ngày | Service nghiệp vụ/quota owner |
| Financial limit | Hoàn tối đa một số tiền được duyệt | Payment/Policy Service |
| Resource budget | Một batch tối đa 500 item | Service xử lý operation |

Một request có thể **qua được rate limit** nhưng vẫn **vượt quota nghiệp vụ**.

~~~http
POST /v1/refunds HTTP/1.1
Authorization: Bearer <token-hop-le>
Content-Type: application/json

{
  "paymentId": "pay_517",
  "amountMinor": 90000000
}
~~~

Gateway có thể thấy đây là request hợp lệ về tốc độ; Payment Service mới biết hạn mức hoàn tiền, số tiền còn hoàn được và điều kiện phê duyệt.

### Giới hạn key theo IP không đủ cho mọi API

- Nhiều người dùng có thể chung IP sau NAT.
- Một caller có thể thay IP hoặc dùng mạng phân tán.
- Client app có thể phục vụ hàng nghìn end user.
- Một user trong nhiều tenant có thể có quota theo hợp đồng khác nhau.

Do đó, khi có principal đáng tin, rate key nên được thiết kế theo **client/user/tenant/route** phù hợp mục tiêu. IP vẫn có thể là tín hiệu bổ sung chống lạm dụng trước xác thực, không nên là danh tính nghiệp vụ duy nhất.

## 10. Thiết kế `429` và `Retry-After` nhất quán

Ví dụ gateway chặn vượt tốc độ:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/rate-limit-exceeded",
  "title": "Đã vượt giới hạn yêu cầu",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED"
}
~~~

- `429` thông báo quá nhiều request theo chính sách giới hạn.
- `Retry-After` **có thể** cho biết khi nào nên thử lại; đây không phải header bắt buộc trong mọi `429`.
- Giá trị `30` trong ví dụ biểu thị 30 giây. HTTP cũng cho phép định dạng ngày hợp lệ theo ngữ nghĩa header.
- Problem Details body là cách trình bày thêm, không thay thế HTTP status/header.

### Không gộp mọi giới hạn vào một mã mơ hồ

Một quota “mỗi khách chỉ được tạo hai yêu cầu xuất trong ngày” có thể được thiết kế theo dạng `429` hoặc lỗi giới hạn nghiệp vụ riêng với một status phù hợp đã công bố. Quan trọng là client phải phân biệt:

1. Giảm tốc độ rồi thử lại có ích không?
2. Phải đợi sang chu kỳ quota?
3. Cần nâng hạn mức hoặc xin quyền?
4. Có nên giữ nguyên idempotency key khi retry?
5. Có thể tra cứu một job đã được tạo trước đó không?

Nếu nhiều tầng có thể trả `429`, cần đồng bộ định nghĩa `type`/`code` và header để client không gặp hai hợp đồng trái ngược nhau.

## 11. Giới hạn phân tán phải có semantics thống nhất

Khi gateway có nhiều instance:

~~~text
Gateway A: quota count = 80
Gateway B: quota count = 10
Gateway C: quota count = 15
~~~

Nếu mỗi instance tự đếm mà không có chính sách phân tán, caller có thể gửi request qua nhiều node và vượt mức dự kiến.

Các lựa chọn kiến trúc:

- Bộ đếm tập trung hoặc phân tán với đặc tính nhất quán phù hợp.
- Token bucket/leaky bucket hoặc thuật toán tương ứng theo contract.
- Hạn mức “best effort” ở edge để bảo vệ tài nguyên, quota chắc chắn tại service sở hữu nghiệp vụ.
- Ưu tiên riêng cho request quan trọng; bảo vệ khỏi starvation.
- Chính sách khi kho lưu counter không sẵn sàng: chặn, giới hạn mềm hoặc chuyển sang chế độ bảo vệ.

Không có một mức consistency duy nhất đúng cho mọi loại giới hạn. **Chống DDoS** có thể chấp nhận giới hạn xấp xỉ trên nhiều edge; **quota tiêu thụ tiền/quyền** có thể cần nguyên tử hoặc cơ chế đối soát chặt hơn.

### “Fail open” không thể là mặc định cho mọi thứ

Nếu dịch vụ kiểm tra quota gặp lỗi, việc tự động cho phép mọi thanh toán vượt mức có thể nghiêm trọng. Ngược lại, với một limit bảo vệ mềm dành cho đọc dữ liệu công khai, hệ thống có thể chọn chính sách dự phòng khác để giữ tính sẵn sàng.

Cần xác định **fail-open/fail-closed theo kiểm soát, mức rủi ro và quyền hạn**; không ghi “nếu policy service lỗi thì skip authorization” chỉ vì muốn tránh `503`.

## 12. Gateway route policy và method-level permission

Một API có thể công bố:

~~~text
GET    /v1/orders/{id}                → orders:read
PATCH  /v1/orders/{id}                → orders:write
POST   /v1/orders/{id}/confirmations  → orders:confirm
POST   /v1/refunds                    → refunds:create
~~~

Gateway có thể chặn những method/path không tồn tại và thiếu scope ở mức route. Nhưng nên coi đây là **coarse-grained authorization**.

Dịch vụ cần kiểm tra:

- Người dùng được xem `ord_517` hay không?
- Chỉ được sửa `deliveryNote` hay còn được sửa số tiền?
- Đơn đang `draft` hay `fulfilled`?
- Có yêu cầu người duyệt khác người tạo không?
- Hạn mức tiền/nghiệp vụ đã bị tiêu thụ chưa?

### Không nhầm `OPTIONS` với quyền CRUD

`OPTIONS` thường được dùng trong CORS preflight. Cho phép preflight hợp lệ **không cấp quyền** cho request `PATCH` thực tế. Gateway có thể xử lý preflight theo chính sách CORS, nhưng API vẫn phải kiểm tra xác thực/phân quyền khi request thật tới.

### `HEAD` và `GET`

Nếu API hỗ trợ `HEAD`, response không có body nhưng vẫn có thể làm lộ sự tồn tại tài nguyên qua status/header. Không được bỏ kiểm tra quyền chỉ vì `HEAD` không trả JSON.

## 13. CORS và CSRF: hai vấn đề khác nhau

**CORS** là cơ chế của trình duyệt giới hạn việc JavaScript ở một origin truy cập response từ origin khác, theo header server. Nó **không phải hệ thống xác thực** và không ngăn tất cả client ngoài trình duyệt gọi API.

Gateway có thể quản lý chính sách CORS chung:

~~~http
Access-Control-Allow-Origin: https://sales.example.com
Vary: Origin
~~~

Nếu cho credential cross-origin, phải hiểu yêu cầu của trình duyệt và tránh cấu hình phản chiếu origin tùy ý. Không dùng `Access-Control-Allow-Origin: *` cùng cơ chế credential cần header cho phép credentials; đó không phải cách kiểm soát truy cập user.

**CSRF** là nguy cơ trình duyệt tự gửi credential theo môi trường (như cookie) trong một request bị khởi tạo từ ngữ cảnh ngoài ý muốn. Cần lựa chọn biện pháp phù hợp:

- Cookie `SameSite`/`Secure`/`HttpOnly` theo use case.
- CSRF token hoặc xác minh Origin/Referer đáng tin khi phù hợp.
- Kiểm soát method và side effects, không làm thay đổi dữ liệu qua GET.
- Thiết kế session và authorization độc lập.

Một API chỉ dùng bearer token được JavaScript chủ động đặt trong header có mô hình CSRF khác API dùng cookie tự gửi; **không suy ra mọi API đều cần cùng một biện pháp**. Gateway có thể kiểm tra một số tín hiệu, nhưng service vẫn cần bảo vệ operation nghiệp vụ và không nhầm CORS với phân quyền.

## 14. HTTP parsing và canonicalization phải thống nhất qua các tầng

Gateway và backend có thể dùng thư viện HTTP/parser khác nhau. Nếu hiểu khác về path, percent-encoding, header lặp, transfer framing hoặc nội dung nén, một request có thể vượt kiểm tra ở gateway nhưng được backend hiểu theo nghĩa khác.

Những rủi ro cần cân nhắc ở mức thiết kế:

- Đường dẫn có percent-encoding, slash được mã hóa, dot segments.
- Query parameter trùng tên hoặc khác cách parse.
- Header trùng lặp, kích thước và quy tắc gom giá trị.
- Cách diễn giải `Content-Length` và `Transfer-Encoding` giữa proxy/backends.
- Host/authority khi chọn upstream.
- Ký tự Unicode và normalization khi dùng làm identifier.
- Content type bị công bố một kiểu nhưng parser thực tế xử lý kiểu khác.

### Hợp đồng normalization

Một route có thể áp dụng chuẩn hóa URI ở gateway, nhưng backend phải biết **danh tính tài nguyên sau khi giải mã**. Không dùng sự khác biệt parser làm cách bỏ qua scope, tenant hoặc policy.

Ví dụ hai đường dẫn:

~~~text
/v1/users/caf%C3%A9
/v1/users/cafe%CC%81
~~~

có thể tương đương chuẩn tắc sau Unicode NFC theo chính sách username, nhưng HTTP path không tự bảo đảm chúng là cùng tài nguyên. Nếu API dùng username trong URI, cần định nghĩa normalization và canonical identity, không để gateway tự lựa chọn khác backend.

### Không xử lý lỗi parser bằng cách tự đoán

Gateway nên từ chối thông điệp HTTP nhập nhằng hoặc không hợp lệ theo stack/giao thức đã chọn. Đồng thời cần cấu hình backend–proxy nhất quán để giảm rủi ro **request smuggling/desynchronization**. Đây là vấn đề cấu hình/protocol ở nhiều tầng, không thể sửa bằng một regex trong body JSON.

## 15. mTLS và service-to-service: bảo vệ cả hop nội bộ

Ngoài việc bảo vệ public edge, các kết nối bên trong hệ thống cũng cần trust model.

~~~mermaid
flowchart LR
    G["API Gateway"] -->|"mTLS / private authenticated channel"| O["Orders Service"]
    O -->|"workload identity + scoped token"| I["Inventory Service"]
    I --> D[("Inventory DB")]
~~~

Một số kiến trúc dùng mTLS qua service mesh; kiến trúc khác dùng token dành cho từng API hoặc kết hợp cả hai.

Phân biệt:

- **Transport identity:** peer kết nối được xác thực theo chứng chỉ/cơ chế mạng.
- **API principal:** token/context dành cho resource server.
- **Business authorization:** caller được làm operation trên resource/tenant cụ thể.

mTLS không tự chứng minh người dùng ban đầu có quyền với đơn hàng. Ngược lại, token có scope phù hợp không tự bảo đảm kết nối tới service nội bộ được bảo vệ.

### Không forward token sai audience

Nếu client token dành cho `orders-api`:

~~~json
{
  "aud": "orders-api",
  "scope": "orders:confirm"
}
~~~

Orders Service không nên forward token đó đến Inventory rồi yêu cầu Inventory chấp nhận. Dịch vụ phía sau cần credential được cấp cho **Inventory API**, hoặc một cơ chế delegation/token exchange được chính sách hỗ trợ khi thực sự cần quyền người dùng.

### Bypass gateway là lỗ hổng nghiêm trọng

Nếu Orders Service chỉ tin header `X-Authenticated-User` do gateway thêm nhưng một port backend lại truy cập được trực tiếp, attacker có thể đi vòng qua điểm xác thực. Cần bảo vệ ingress nội bộ, xác minh danh tính peer, mạng, workload và context; kiểm thử đường bypass.

## 16. Chống replay và idempotency: gateway chỉ thấy request, service biết hiệu ứng

Một request tạo thanh toán có thể được gửi lặp vì client retry sau timeout. Gateway có thể thấy hai HTTP message giống nhau, nhưng thường không đủ thông tin để biết:

- Lần đầu đã commit transaction chưa?
- Một idempotency key thuộc user/tenant/operation nào?
- Payload giống nhau nhưng có khác **ý định nghiệp vụ** không?
- Đã tạo đơn hoặc hoàn tiền rồi chưa?
- Side effect qua database/queue/external payment provider có hoàn tất không?

### Ví dụ request ghi có idempotency key

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: order-7821

{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-RED-01","quantity":2}]
}
~~~

Gateway có thể áp rate limit hoặc chặn lặp bất thường, nhưng **Orders Service/operation owner** phải thực thi chính sách chống xử lý trùng tại nơi lưu effect.

Một giải pháp cần xác định:

1. Key có phạm vi theo principal, tenant và operation nào?
2. Key giống nhau + payload tương đương sẽ trả kết quả gì?
3. Key giống nhau + payload khác nhau bị xử lý ra sao?
4. Có transaction/unique constraint để ngăn race conditions không?
5. TTL, retry budget và đối soát sau timeout là gì?
6. Nếu tác động qua bên thứ ba, idempotency/compensation được đảm bảo đến đâu?

### Không tin `504` nghĩa là chưa có đơn

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders Service
    participant D as Database
    C->>G: POST /orders + key=order-7821
    G->>O: Forward request
    O->>D: Ghi ord_517
    D-->>O: COMMIT thành công
    Note over G: Timeout upstream
    G-->>C: 504 Gateway Timeout
    C->>G: Retry cùng key/payload
    G->>O: Forward theo budget
    O-->>G: Trả kết quả idempotent
    G-->>C: Kết quả theo hợp đồng
~~~

Gateway biết **chờ quá hạn**, không nhất thiết biết liệu transaction ở backend đã commit. Đây là lý do không gửi logic “nếu 504 thì tự tạo lại bằng key mới” vào SDK.

## 17. Deadline và timeout cần truyền xuyên tầng

Giả sử:

~~~text
Client deadline: 5 giây
Gateway timeout: 4 giây
Orders Service downstream timeout: 10 giây
Inventory Service: có thể chạy 8 giây
~~~

Khi gateway đã trả timeout, backend vẫn có thể đang giữ tài nguyên xử lý, gây lãng phí và áp lực tải. Một thiết kế tốt cần **ngân sách thời gian chung và deadline phù hợp với operation**.

| Thành phần | Trách nhiệm |
| --- | --- |
| Client | Chọn deadline theo trải nghiệm và xử lý timeout như kết quả chưa biết khi có ghi |
| Gateway | Thiết lập giới hạn hop, chặn hung request, trả lỗi hạ tầng phù hợp |
| Service | Tính thời gian còn lại, đặt timeout cho DB/downstream và có cancellation khi an toàn |
| Downstream | Tôn trọng thời hạn nhận được từ context đáng tin; không chạy vô hạn |
| Workflow dài | Dùng job bất đồng bộ nếu không thể hoàn tất trong ngân sách request |

Một deadline có thể được mang trong ngữ cảnh nội bộ đã xác minh thay vì tin một header `X-Deadline` do Internet client tự khai báo. **Không để client nâng giới hạn server tùy ý**.

### Phân biệt các lỗi

- `408 Request Timeout`: server không nhận được request hoàn chỉnh trong thời gian cho phép theo ngữ nghĩa HTTP.
- `504 Gateway Timeout`: gateway/proxy không nhận upstream response kịp thời.
- `503 Service Unavailable`: dịch vụ tạm không đáp ứng, ví dụ quá tải hoặc bảo trì.
- Client socket timeout: có thể **không có HTTP response/status nào**.

Không gắn mọi timeout thành `500 Internal Server Error`; client cần biết nguyên nhân và mức độ chắc chắn để retry/đối soát.

## 18. Backpressure và circuit breaker: ai bảo vệ downstream?

Một request thành công qua gateway có thể khiến backend fan-out tới năm hệ thống và tiêu thụ nhiều tài nguyên hơn một request thông thường.

~~~text
1 client request
→ Orders Service
→ Inventory + Pricing + Promotion + Payment + Fraud
→ Nhiều database/queue
~~~

Gateway có thể hạn chế request/giây ở tổng thể, nhưng backend hiểu **fan-out và chi phí thực**. Vì vậy cần:

- Concurrency limit theo operation hoặc resource tốn kém.
- Queue bound và backpressure.
- Timeout cho từng downstream, deadline tổng.
- Circuit breaker khi dependency liên tục lỗi.
- Bulkhead/isolation để operation chậm không chiếm hết tài nguyên của operation quan trọng.
- Load shedding có điều kiện khi hệ thống quá tải.
- Retry có **exponential backoff/jitter** và ngân sách số lần thử.

### Retry storm do nhiều tầng cùng retry

Nếu client retry 3 lần, gateway retry 3 lần và backend retry 3 lần, một thất bại ban đầu có thể tạo rất nhiều attempt ở downstream. Chính sách nên quy định **tầng nào được phép retry, với loại request nào và trong ngân sách chung**.

Không retry tự động thao tác ghi không idempotent chỉ vì status thuộc nhóm `5xx`. Khi dùng circuit breaker, việc từ chối sớm có thể bảo vệ dịch vụ nhưng cần phản hồi và telemetry phù hợp.

## 19. Caching: gateway có thể làm rò dữ liệu dù backend đúng

Gateway/CDN có thể cache response:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <token-usr_17>
~~~

Nếu response cho `usr_17` bị dùng lại cho `usr_91` vì cache key chỉ dựa trên URI, backend đã làm đúng authorization vẫn có thể bị lộ dữ liệu.

### Phân công trách nhiệm

**Dịch vụ nghiệp vụ** quyết định:

- Dữ liệu này có thể cache không?
- Có phụ thuộc user, tenant, role, locale, content negotiation không?
- Thời hạn stale nào chấp nhận được?
- Có cần invalidation khi đơn đổi trạng thái/quyền không?

**Gateway/cache layer** phải thực thi:

- Header `Cache-Control` và quy tắc cache HTTP.
- Cách tách cache theo ngữ cảnh phù hợp nếu hỗ trợ response riêng tư.
- Không tự chia sẻ response đã xác thực khi chưa đủ điều kiện.
- Không cache body lỗi hoặc dữ liệu nhạy cảm trái policy.

Ví dụ API dữ liệu riêng tư có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_517",
  "status": "confirmed"
}
~~~

`no-store` biểu thị không lưu response trong cache tuân thủ quy tắc, phù hợp một số dữ liệu nhạy cảm. Không cần áp máy móc cho mọi endpoint công khai. Trong kiến trúc có `Authorization`, cần hiểu quy tắc shared cache của HTTP thay vì chỉ bỏ header và kỳ vọng cache hoạt động an toàn.

## 20. Những header do proxy bổ sung phải có quy tắc nguồn gốc

Gateway thường thêm:

~~~text
X-Request-Id
X-Forwarded-For
X-Forwarded-Proto
Forwarded
X-Authenticated-Subject
X-Authenticated-Tenant
~~~

Đây là những **tên ví dụ**, không phải tất cả là tiêu chuẩn bắt buộc. Nhiều header có thể do client tự gửi nếu gateway không kiểm soát.

### Cần quy định

- Header nào được phép từ Internet?
- Header nào phải strip/overwrite tại edge?
- Chuỗi proxy nào được tin khi suy ra client IP?
- Request ID từ client có được giữ hay server tạo mới?
- Định dạng context, dấu xác thực và phiên bản của context là gì?
- Backend có được dùng context để phân quyền không hay chỉ dùng cho telemetry?
- Nếu thiếu header, backend fail-closed hay tự xác minh bằng credential khác?

Đặc biệt, **request ID và trace ID không phải bằng chứng quyền**. Chúng phục vụ quan sát; không thay thế user/session/workload identity.

### IP từ forwarded header không thể tự thành chứng cứ

Một caller có thể tự gửi `X-Forwarded-For`. Nếu áp chính sách “chỉ IP văn phòng được export” dựa vào header chưa xác minh, attacker có thể khai báo tùy ý. Phải biết trusted proxy chain, địa chỉ peer thực và chính sách chấp nhận header.

## 21. Bảo vệ upload, URL và tích hợp ngoài

Một số API nhận input khiến backend **chủ động gọi mạng hoặc xử lý file**, điều mà gateway khó đánh giá đầy đủ.

### Server-side request forgery (SSRF)

Ví dụ yêu cầu nhập tài liệu:

~~~json
{
  "documentUrl": "https://files.partner.example/document.pdf"
}
~~~

Nếu backend tự fetch URL, cần:

- Quy tắc scheme/host/port được phép.
- Chống truy cập metadata service, mạng nội bộ và địa chỉ không được phép.
- Xử lý redirect sau khi xác minh đích.
- Giới hạn kích thước, loại nội dung và thời gian tải.
- Cấu hình egress network và DNS resolution phù hợp.
- Không đưa credential nội bộ vào request tới host do client chọn.
- Audit và rate limit theo caller/operation.

Gateway có thể validate schema của `documentUrl` nhưng thường **không chứng minh đích cuối cùng sau DNS/redirect** là an toàn. Service chủ động fetch phải bảo vệ egress của chính mình.

### File upload

Ví dụ một file được upload lên `POST /v1/attachments`. Gateway giới hạn body; service cần kiểm tra:

- Kiểu file thực tế, không chỉ extension hoặc `Content-Type` do client khai báo.
- Kích thước sau giải nén và số entry trong archive.
- Quét nội dung theo mức rủi ro, vùng lưu tạm cách ly.
- Không thực thi, không mở như code/template.
- Tên file và đường dẫn lưu không gây path traversal.
- Quyền tải xuống theo tenant/resource.
- Lifecycle/xóa file và quota lưu trữ.

### Webhook inbound

Khi đối tác gửi webhook vào API:

- Gateway có thể giới hạn IP/tốc độ/body và bảo vệ TLS.
- Handler cần **xác minh chữ ký webhook/credential theo hợp đồng**, xét timestamp/nonce hoặc replay protection nếu có, parse payload và phân quyền sự kiện.
- Đặt idempotency cho event ID để tránh xử lý lặp.
- Không tin `eventType=payment.completed` chỉ vì string đó xuất hiện trong JSON.

Chữ ký webhook có thể yêu cầu xác minh **raw request body** theo quy tắc bên phát hành; nếu gateway tự chuẩn hóa body trước khi kiểm tra hoặc forward, chữ ký có thể không còn khớp. Hãy định nghĩa rõ nơi xác minh và dữ liệu được ký.

## 22. Chuẩn hóa lỗi: ai trả status và body?

Client có thể nhận lỗi từ ba nguồn:

1. **Edge/gateway** từ chối request trước backend.
2. **Backend service** từ chối do validation, quyền hoặc business rule.
3. **Proxy/gateway** không nhận được phản hồi upstream sau khi đã forward.

Một hợp đồng tốt giúp client phân biệt mà không phải biết toàn bộ topology nội bộ.

| Tình huống | Nguồn thường phát hiện | HTTP status thường phù hợp |
| --- | --- | --- |
| Token thiếu/không hợp lệ | Gateway hoặc service | `401` với `WWW-Authenticate` |
| Thiếu quyền trên tài nguyên | Service | `403` hoặc `404` che giấu theo policy |
| Route/method không hỗ trợ | Gateway/backend theo route | `404`/`405`, `405` có `Allow` |
| Body quá lớn | Gateway hoặc service | `413` |
| Media type không hỗ trợ | Gateway hoặc service | `415` |
| Schema/đầu vào sai | Service hoặc gateway hỗ trợ schema | `400`/`422` theo contract |
| Xung đột trạng thái đơn | Service | `409` |
| Rate limit | Gateway/service tùy key | `429`, `Retry-After` nếu có |
| Dịch vụ tạm không sẵn sàng | Service/gateway | `503` |
| Gateway chờ upstream quá hạn | Gateway | `504` |
| Lỗi HTTP parsing/framing | Edge/gateway | `400` hoặc lỗi thích hợp |

### Problem Details giúp thống nhất biểu diễn

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
X-Request-Id: req_88b

{
  "type": "https://api.example.com/problems/access-denied",
  "title": "Không có quyền thực hiện thao tác",
  "status": 403,
  "code": "INSUFFICIENT_OBJECT_PERMISSION"
}
~~~

Trong ví dụ, `type/title/status` thuộc mô hình Problem Details, còn `code` là **extension** do API định nghĩa. Mã lỗi trong body không được mâu thuẫn với HTTP status.

### Không hứa mọi lỗi đều là JSON nếu gateway không làm được

Trong thực tế, WAF hoặc load balancer có thể trả HTML, text hay đóng kết nối khi quá tải. Nếu API công bố mọi lỗi đi qua public endpoint đều là `application/problem+json`, cần cấu hình/kiểm thử tất cả các thành phần có thể phát lỗi, không chỉ backend.

Client vẫn nên có fallback theo **HTTP status thực nhận** khi body không đúng schema hoặc không có response HTTP.

## 23. Bảo mật thông tin trong error response và log

Lỗi có thể tự biến thành kênh rò dữ liệu:

~~~json
{
  "status": 403,
  "detail": "Order ord_901 belongs to org_b and customer victim@example.com"
}
~~~

Nếu caller không được xem `ord_901`, thông tin trên không nên xuất hiện. Gateway có thể bảo vệ lỗi chung, nhưng **backend hiểu dữ liệu nào là bí mật theo đối tượng/tenant**.

### Ghi log đủ để điều tra nhưng không giữ credential

Nên ưu tiên:

~~~json
{
  "requestId": "req_88b",
  "route": "POST /v1/orders",
  "principalKind": "partner-application",
  "tenantRef": "org_a",
  "decision": "deny",
  "reasonCode": "INSUFFICIENT_OBJECT_PERMISSION",
  "origin": "orders-service"
}
~~~

Không ghi nguyên:

- Bearer token, API key, client secret, cookie/session.
- Password, OTP, chữ ký webhook.
- Toàn bộ body chứa số điện thoại/địa chỉ/thông tin thanh toán nếu không cần.
- Raw `Authorization` header hoặc signed URL với secret.
- Stack trace/SQL có thể lộ nội bộ trong response client.

Khi logging phải dùng ID tối thiểu để điều tra, vẫn phải có quyền truy cập và retention cho log, không mặc định correlation ID không liên quan cá nhân.

### Phân biệt trace và kết quả quyền

Một trace ID giúp tìm nhiều span; nó **không cấp quyền** đọc log. Một audit event về permission phải ghi chủ thể, operation, resource/tenant và quyết định theo nguồn đáng tin, khác với một metric count của gateway.

## 24. Quản lý secret và credential: gateway không thể bảo vệ hộ toàn bộ

Gateway có thể dùng certificate, khóa token verification, credential kết nối upstream hoặc API key routing. Service có thể dùng database password, key gọi thanh toán hoặc chứng chỉ workload.

Mỗi chủ sở hữu cần quản lý:

- Nguồn lưu giữ secret an toàn, phân quyền lấy secret.
- Vòng đời cấp phát, rotation, expiry/revocation.
- Không commit vào repository hoặc image build.
- Không hiển thị trong debug endpoint hoặc metrics.
- Key rollover không làm gián đoạn đột ngột xác thực hợp lệ.
- Chỉ cấp quyền tối thiểu cho hệ thống nhận secret.

Nếu Orders Service gọi Payment API, **không để gateway public giữ toàn bộ credential thanh toán chỉ vì “mọi bảo mật tập trung ở gateway”** trừ khi kiến trúc chính thức giao trách nhiệm đó và bảo vệ đường dùng rõ ràng. Không có lý do để một thành phần cầm tất cả bí mật trong hệ thống nếu chỉ cần một phần.

## 25. Bảo vệ webhook, queue và tác vụ bất đồng bộ

Gateway là điểm vào HTTP, nhưng **message queue không phải HTTP gateway**. Nếu một lệnh tạo đơn được đưa vào queue để xử lý sau, consumer vẫn phải bảo vệ ngữ cảnh.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders API
    participant Q as Queue
    participant W as Fulfillment Worker
    C->>G: POST /orders + token + key
    G->>O: Request đã qua edge checks
    O->>O: Object auth + business validation
    O->>Q: Publish job/event được ghi nhận
    O-->>C: 202 Accepted / job ID
    Q->>W: Giao message (có thể lặp)
    W->>W: Xác thực nguồn + idempotency + resource check
    W-->>Q: Ack khi xử lý phù hợp
~~~

Các điểm cần nhớ:

- Producer phải có quyền tạo job/event.
- Message không phải nguồn sự thật tuyệt đối chỉ vì đến từ queue nội bộ.
- Consumer phải xử lý **delivery lặp**, message cũ, sai schema, sai version và tenant mismatch.
- Không lưu access token user dài hạn trong message nếu không có thiết kế bảo mật phù hợp.
- Worker dùng workload identity riêng cho downstream.
- Nếu quyền thay đổi giữa enqueue và execution, cần chính sách **thời điểm đánh giá quyền**.
- Không công bố `202 Accepted` là công việc đã hoàn tất.

Đây là một ví dụ trách nhiệm ngoài gateway: **khả năng chống lạm dụng và phân quyền phải đi theo luồng dữ liệu**, không dừng ở HTTP edge.

## 26. Thiết kế một “hợp đồng bảo vệ” cho endpoint

Một endpoint nên có bảng chính sách có thể kiểm chứng:

| Thuộc tính | Ví dụ với `POST /v1/orders` |
| --- | --- |
| Entry points | Chỉ qua public gateway đã định nghĩa |
| TLS | HTTPS ở edge; hop nội bộ được bảo vệ |
| Authentication | Bearer token/partner credential hợp lệ theo profile |
| Audience | `orders-api` |
| Coarse scope | `orders:create` |
| Authorization | Caller được tạo đơn trong tenant/customer hợp lệ |
| Content-Type | `application/json` |
| Byte limit | Ví dụ 256 KiB request body |
| Parsed limit | Ví dụ tối đa 100 dòng hàng |
| Rate limit | Ví dụ hạn theo client/tenant, burst rõ |
| Business quota | Theo hợp đồng đối tác và hạn mức tạo đơn |
| Idempotency | Hỗ trợ key theo tenant/client/operation |
| Deadline | Theo ngân sách đã công bố |
| Error contract | `400/401/403/409/413/415/422/429/503/504` |
| Audit/log | Request ID, principal đã xác minh, operation, result |
| Fallback | Không hoàn tất đúng hạn → đối soát theo key |

Các con số giới hạn trên chỉ là **ví dụ thiết kế**; không phải tham số chung cho mọi API. Hợp đồng phải được hiệu chỉnh theo tải thực tế, giới hạn backend, độ nhạy dữ liệu và cam kết với đối tác.

### Vì sao cần ghi rõ chủ sở hữu?

Nếu một request hợp lệ về byte nhưng vượt 100 items:

- Gateway có thể không biết giới hạn item nếu không parse.
- Orders Service phải trả lỗi validation như đã công bố.

Nếu IP bị chặn trước khi backend:

- Orders Service không có log request này.
- Gateway phải cung cấp telemetry và khả năng đối soát.

Nếu caller dùng ID đơn của tenant khác:

- Gateway có thể không biết quyền đối tượng.
- Orders Service phải từ chối, dù gateway đã ghi “authenticated”.

## 27. Ví dụ middleware minh họa: trust context và object authorization

Mã giả Python nhằm nhấn mạnh **phân lớp kiểm tra**:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Principal:
    subject_id: str
    tenant_id: str
    scopes: frozenset[str]
    source: str

def trusted_principal(request) -> Principal:
    """
    Giả định deployment đã bảo vệ backend ingress.
    Hàm bên dưới phải lấy principal từ cơ chế đã xác minh:
    verified token hoặc internal assertion đã bảo vệ;
    KHÔNG đọc X-User-Id tự khai báo rồi coi là đáng tin.
    """
    ctx = request.verified_identity_context
    if ctx is None or ctx.audience != "orders-api":
        raise AuthenticationError()
    return Principal(
        subject_id=ctx.subject_id,
        tenant_id=ctx.tenant_id,
        scopes=frozenset(ctx.scopes),
        source=ctx.trusted_source,
    )

def can_cancel_order(principal: Principal, order) -> bool:
    if "orders:cancel" not in principal.scopes:
        return False
    if order.tenant_id != principal.tenant_id:
        return False
    if order.status not in {"draft", "confirmed"}:
        return False
    if not order.can_be_cancelled_by(principal.subject_id):
        return False
    return True

def cancel_order(request, order_repository):
    principal = trusted_principal(request)
    order_id = request.path_params["orderId"]

    # Tìm trong phạm vi đã xác minh, không chỉ theo ID do client gửi.
    order = order_repository.find_for_tenant(
        tenant_id=principal.tenant_id,
        order_id=order_id,
    )
    if order is None:
        raise NotFoundOrConcealedError()

    if not can_cancel_order(principal, order):
        raise ForbiddenError()

    # Operation thực còn cần transaction/concurrency/idempotency,
    # chính sách kiểm tra trạng thái gần lúc commit và audit.
    return order_repository.cancel_conditionally(
        tenant_id=principal.tenant_id,
        order_id=order_id,
        expected_version=order.version,
    )
~~~

Đây là **mã giả giáo dục, không chạy trực tiếp được**: các exception, context, repository và hàm `can_be_cancelled_by` chưa được triển khai. Nó cố ý không thay thế thư viện auth/authorization production.

### Những gì gateway vẫn phải làm trước đó

- TLS và HTTP request validity.
- Route/method, limits và coarse token policy theo thiết kế.
- Strip/overwrite identity headers từ client.
- Gắn request/correlation ID và forward context một cách bảo vệ.
- Chặn request quá tải hoặc không được phục vụ.

### Những gì service không được bỏ qua

- Resource lookup theo tenant và quyền.
- Quy tắc state/relationship/field.
- Concurrency/idempotency cho side effect.
- Bảo mật dữ liệu response và audit.

Không nên viết `if request.headers["X-User-Id"] == order.ownerId` khi header là dữ liệu từ vùng không tin cậy.

## 28. Ví dụ OpenAPI: thể hiện những kiểm soát quan sát được

Một trích đoạn OpenAPI 3.0.3:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT

paths:
  /v1/orders:
    post:
      summary: Tạo đơn hàng
      description: >
        Yêu cầu token dành cho Orders API.
        Resource server kiểm tra quyền trên tenant/customer và
        quy tắc nghiệp vụ; gateway giới hạn lưu lượng và body.
        Request hỗ trợ Idempotency-Key theo contract riêng.
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: false
          schema:
            type: string
            maxLength: 128
          description: >
            Khóa chống tạo trùng theo principal/tenant/operation.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [customerId, items]
              properties:
                customerId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  maxItems: 100
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        '201':
          description: Đơn đã được tạo
        '400':
          description: Request sai cú pháp/định dạng
        '401':
          description: Chưa xác thực hợp lệ
        '403':
          description: Không có quyền trên đối tượng
        '409':
          description: Xung đột/idempotency theo contract
        '413':
          description: Body vượt giới hạn
        '415':
          description: Media type không hỗ trợ
        '422':
          description: Nội dung không thỏa quy tắc nghiệp vụ
        '429':
          description: Vượt tốc độ/hạn mức được công bố
        '503':
          description: Tạm không thể phục vụ
        '504':
          description: Gateway chờ upstream quá hạn
~~~

Đây là **trích đoạn minh họa**, chưa có full response schema, Problem Details, mô hình scope OAuth, cấu hình WAF hay các giá trị giới hạn thật. OpenAPI mô tả hợp đồng ở lớp API; **nó không tự thiết lập gateway policy hoặc code authorization**.

Nếu dùng `bearerFormat: JWT`, đó chỉ là gợi ý về định dạng token trong tài liệu; service vẫn phải kiểm tra token theo issuer/profile/audience. Không được suy ra “mọi Bearer token đều là JWT” cho tất cả hệ thống.

## 29. Một case study: API tạo đơn cho đối tác B2B

**Bối cảnh:** Partner ERP kết nối Orders API trong phạm vi `org_a`. Hệ thống đôi khi bị bot gửi nhiều request; một số client hợp lệ gửi batch lớn; backend phải gọi Inventory để giữ hàng. Yêu cầu là bảo vệ khỏi lạm dụng mà không làm rơi giao dịch hợp lệ hoặc mở quyền chéo tenant.

### Quyết định kiến trúc

**Gateway sở hữu:**

- TLS công khai và route allowlist.
- Authentication theo profile của partner, audience và scope thô.
- IP/client/tenant rate limit được thiết kế đúng khi đã có principal.
- Giới hạn header/body; reject request framing không hợp lệ.
- CORS nếu endpoint dành cho trình duyệt và có nhu cầu.
- WAF/bot screening theo risk policy.
- Correlation ID và lỗi hạ tầng có cấu trúc theo khả năng.

**Orders Service sở hữu:**

- Kiểm tra khách hàng và đơn thuộc `org_a`.
- Schema, số item, số lượng dương và nghiệp vụ sản phẩm.
- Quota số đơn/đối tác và quyền tài nguyên.
- Idempotency theo ý định tạo đơn, transaction và outbox.
- Quyết định thứ tự gọi Inventory và rollback/compensation.
- Lỗi business `409/422/403` và audit.
- Giới hạn fan-out, deadline, backpressure và hiệu ứng bên ngoài.

**Inventory Service sở hữu:**

- Xác thực `orders-api` hoặc token dành cho Inventory.
- Quyền giữ hàng trong kho/tenant theo hợp đồng.
- Kiểm tra tồn kho và cập nhật nguyên tử.
- Idempotency cho lời gọi giữ hàng và bảo vệ khỏi replay.
- Telemetry nguyên nhân thiếu hàng/quá tải.

### Luồng happy path và lỗi

~~~mermaid
sequenceDiagram
    participant P as Partner ERP
    participant G as API Gateway
    participant O as Orders Service
    participant I as Inventory Service
    P->>G: POST /orders + token + key
    G->>G: TLS/auth/route/rate/body checks
    G->>O: Principal context đã bảo vệ + request
    O->>O: Validate + tenant/object auth + quota
    O->>I: Reserve stock bằng scoped credential
    I->>I: Workload auth + inventory policy
    I-->>O: Reservation result
    O->>O: Ghi order idempotently
    O-->>G: 201 Created
    G-->>P: 201 Created
~~~

Nếu token sai, gateway có thể trả `401` và service không thấy request. Nếu `customerId` thuộc `org_b`, Orders Service trả `403`/`404` theo chính sách. Nếu quá tốc độ, gateway trả `429`. Nếu tồn kho không đủ, Orders Service trả một lỗi nghiệp vụ có type/code nhất quán. Nếu gateway `504` sau khi backend commit, đối tác đối soát bằng idempotency key.

### Cần kiểm chứng bằng hai nguồn telemetry

- Gateway: request bị chặn/giới hạn, route, client ID, upstream latency.
- Orders/Inventory: quyết định quyền, quota nghiệp vụ, trạng thái reservation và transaction.

Không dùng một dashboard duy nhất chỉ đếm `2xx` tại gateway để kết luận mọi đơn đã được xử lý đúng.

## 30. Ma trận kiểm thử phân định trách nhiệm

Một bộ contract/integration test nên có cả request bị chặn ở edge và request **qua edge nhưng phải bị backend từ chối**.

| Test | Tầng phát hiện mong đợi | Điều cần xác minh |
| --- | --- | --- |
| Không có token | Gateway hoặc auth owner | `401` và challenge thích hợp |
| Token sai audience | Gateway/service theo mô hình | Không được dùng token cho API khác |
| Token hợp lệ, order ID tenant khác | Orders Service | `403`/`404`, không rò dữ liệu |
| User có `orders:write` nhưng sửa field nhạy cảm | Orders Service | Field-level deny |
| Method/route không công bố | Gateway/backend routing | Status/header đúng |
| Body vượt byte limit | Gateway hoặc first body reader | `413`, không làm backend quá tải |
| JSON nested sâu sau giải nén | Backend parser | Bị giới hạn, không crash |
| Dữ liệu `quantity=0` | Orders Service | Validation error đúng field |
| Request tốc độ quá cao | Gateway | `429`/`Retry-After` khi có |
| Request trong tốc độ nhưng vượt quota ngày | Orders Service | Quota deny theo hợp đồng |
| Nhiều gateway node | Distributed limiter | Giới hạn không bị vượt không kiểm soát |
| Gateway mất kho counter | Gateway policy | Hành vi fallback đúng |
| Client giả mạo `X-User-Id` | Gateway/backend boundary | Không được mạo danh |
| Gọi trực tiếp backend ngoài gateway | Network/service ingress | Không bypass auth |
| Token Orders dùng gọi Inventory | Inventory | Sai audience bị từ chối |
| 504 sau Orders commit | Gateway và Orders | Không tạo trùng khi retry cùng key |
| Retry storm nhiều tầng | Gateway/service | Attempt budget được tôn trọng |
| Cache cùng URI, user khác | Gateway/cache | Không lộ response của người trước |
| SSRF URL trỏ vào network nội bộ | Import service/egress | Bị chặn theo chính sách |
| Webhook sai chữ ký | Webhook handler | Không xử lý sự kiện |
| Queue giao lại message | Consumer | Không nhân đôi tác động |
| Lỗi WAF trả HTML | SDK/client | Fallback an toàn |
| Lỗi 401 thiếu `WWW-Authenticate` | Error contract | Phát hiện cấu hình thiếu |
| Gateway đổi cách parse encoded path | End-to-end | Không vượt quyền/route |
| Auth policy service tạm lỗi | Gateway/service | Fail mode đúng mức rủi ro |
| Bulk export trả nhiều tenant | Business service | Lọc quyền trước phân trang/export |
| Secret trong log | Telemetry pipeline | Redaction và retention phù hợp |

### Test qua public endpoint và cả service ingress

Unit test của Orders Service không phát hiện cấu hình WAF, cache hoặc gateway strip header sai. Test trực tiếp gateway cũng không chứng minh backend kiểm tra object ID. Cần kiểm thử:

1. Đường đi ngoài Internet theo route chính thức.
2. Đường đi bên trong giữa gateway và service, gồm xác thực peer/context.
3. Tình huống service-to-service với audience và quyền khác nhau.
4. Đường lỗi: gateway timeout, service timeout, quá tải, policy service tạm lỗi.
5. Sai dữ liệu/tenant ngay cả khi token đã được xác thực.
6. Mức tải và độ trễ khi bật kiểm soát thực tế.

Không chạy thử nghiệm tấn công gây quá tải trên production nếu chưa có môi trường/quy trình phù hợp. Dùng fixture và tải có giới hạn theo phương án kiểm thử được phê duyệt.

## 31. Observability: thống nhất nghĩa của các chỉ số

Một hệ thống phòng vệ nhiều lớp cần trả lời:

- Bao nhiêu request bị từ chối **trước backend**?
- Bao nhiêu request đến backend nhưng thất bại vì **quyền tài nguyên**?
- Các route nào thường bị `429`?
- Có bao nhiêu request `504` nhưng transaction đã commit?
- Tỷ lệ CPU/DB/queue khi các limit được kích hoạt?
- Có client nào nhận `403` tăng đột biến sau thay đổi policy?
- Có service nào truy cập được bằng đường bypass?
- Có sự khác biệt giữa WAF false positive và lỗi validation thật?

### Các loại event không thể đồng nhất

| Event | Tầng | Cách diễn giải |
| --- | --- | --- |
| `edge.rate_limited` | Gateway | Không vào backend do limit |
| `edge.waf_blocked` | WAF | Bị chặn theo rule/risk signal |
| `auth.token_invalid` | Auth layer | Credential không hợp lệ |
| `orders.object_access_denied` | Orders | Token có thể hợp lệ nhưng thiếu quyền tài nguyên |
| `orders.validation_failed` | Orders | Body/logic không hợp lệ |
| `orders.duplicate_key_replayed` | Orders | Lặp idempotency key đã được xử lý |
| `gateway.upstream_timeout` | Gateway | Hết thời gian chờ; kết quả backend có thể chưa biết |

Không tạo dashboard “security incidents” chỉ bằng tổng số `4xx` mà không phân biệt `400` do lỗi tích hợp hợp lệ và `403` do truy cập trái quyền.

### Dữ liệu telemetry cũng cần privacy

Lưu route template thay vì path chứa PII khi có thể. Tránh đưa token, full URL có query secret, body nhạy cảm hoặc nhãn metric cardinality quá lớn. Khi cần đối soát, dùng request ID và audit phù hợp, có quyền truy cập/retention.

## 32. Thay đổi một tầng có thể phá hợp đồng toàn hệ thống

Các thay đổi tưởng như “chỉ ở gateway” có thể ảnh hưởng client và dịch vụ:

- Đổi body limit làm request hợp lệ trước đây nhận `413`.
- Thêm WAF rule có false positive với mã SKU hoặc dữ liệu Unicode.
- Đổi cách strip header làm backend mất context xác thực.
- Đổi CORS policy khiến browser không đọc response được.
- Giảm timeout làm các thao tác ghi lâu nhận `504` nhiều hơn.
- Thay rate limit key từ client sang IP làm nhiều người qua NAT bị chặn.
- Bật cache cho route riêng tư gây rò dữ liệu.
- Thêm transform URI làm thay đổi route hoặc signature verification.
- Đổi JWT issuer/audience policy làm token cũ không còn được chấp nhận.

Các thay đổi trong service cũng có thể ảnh hưởng gateway:

- Thêm endpoint mới nhưng quên đăng ký route/scope/rate policy.
- Đổi request size sau parse mà edge không biết.
- Thêm batch operation tốn tài nguyên nhưng giữ cùng rate limit đọc.
- Đổi cấu trúc lỗi trong backend làm gateway error handler chuyển sai `Content-Type`.
- Thay service name hoặc mTLS identity mà chưa cập nhật upstream policy.

### Quy trình thay đổi đề xuất

1. Cập nhật **bảng trách nhiệm** và endpoint contract trước khi deploy.
2. Thêm test bảo vệ ở đúng tầng.
3. Kiểm tra backward compatibility với SDK/client cũ.
4. Thử trên staging với gateway/WAF/mTLS/cache thực tế.
5. Canary/rollout theo tỷ lệ để đo false positive, latency và lỗi quyền.
6. Có rollback phù hợp nhưng không tạm mở lỗ hổng bảo mật nghiêm trọng chỉ để giữ lưu lượng.
7. Đồng bộ log/correlation để biết request bị chặn ở đâu.

Không quản lý bảo mật gateway và business service như hai danh mục thay đổi tách biệt hoàn toàn.

## 33. Những nhầm lẫn phổ biến

| Nhầm lẫn | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Có gateway thì backend không cần authorization” | Gateway không biết mọi object/state | Service kiểm tra quyền tài nguyên |
| “Có WAF là input đã an toàn” | WAF không kiểm tra hết SQL/SSRF/business logic | Defense in depth, safe coding |
| “Backend đã bảo mật thì gateway không cần rate limit” | Backend vẫn chịu tải xấu | Edge limits và backpressure |
| “Token có scope là đọc được mọi record” | Scope không chứng minh tenant/relationship | Object-level authorization |
| “Header X-User-Id là từ gateway” | Client có thể tự gửi | Strip/overwrite và verified context |
| “Service nội bộ không cần auth” | Lateral movement/bypass có thể xảy ra | Workload identity và least privilege |
| “mTLS đã cấp quyền người dùng” | mTLS chỉ chứng thực peer theo cấu hình | Business authz riêng |
| “CORS là access control cho mọi client” | CORS là quy tắc đọc response của browser | Authentication/authorization thật |
| “Chỉ giới hạn body nén là đủ” | Giải nén có thể phình to | Limit sau giải nén/parse |
| “IP là identity của user” | NAT/proxy và thay IP | Key limit theo principal khi có thể |
| “Rate limit là quota tiền” | Rate và business value khác nhau | Quota tại chủ sở hữu nghiệp vụ |
| “`429` luôn có Retry-After” | Header tùy trường hợp | Client fallback/backoff |
| “Gateway retry mọi 5xx” | Có thể nhân side effect và storm | Retry budget/idempotency |
| “`504` nghĩa backend chưa ghi” | Commit có thể đã xảy ra | Đối soát và same-key retry |
| “Lưu idempotency key ở gateway là đủ” | Gateway không sở hữu transaction | Operation owner xử lý nguyên tử |
| “Được cache response 200 của user” | Shared cache có thể lộ tenant | Cache policy và key bảo mật |
| “File upload kiểm tra extension là xong” | Nội dung có thể khác và phức tạp | Scanner, parser, quota và isolation |
| “Gateway biết URL import an toàn” | DNS/redirect/egress thuộc service fetch | Chống SSRF tại nơi gọi mạng |
| “Webhook có JSON hợp lệ tức nguồn đáng tin” | Ai cũng có thể gửi JSON | Xác minh chữ ký/credential |
| “Chỉ cần unit test từng service” | Bypass/header/cache/WAF nằm xuyên tầng | End-to-end security test |
| “Đổi gateway không phá API contract” | Limits, status và auth ảnh hưởng client | Quản lý compatibility |

## 34. Checklist trước khi đưa endpoint ra Internet

- [ ] Có sơ đồ đường đi từ Internet qua gateway đến service và downstream.
- [ ] Xác định trust boundaries và **điểm nào xác thực ngữ cảnh**.
- [ ] Backend không thể bị gọi vòng qua cơ chế bảo vệ bắt buộc.
- [ ] Gateway xóa/ghi đè identity headers do client tự khai báo.
- [ ] Token/context được xác minh issuer, audience, thời hạn, profile theo thiết kế.
- [ ] Service kiểm tra object, tenant, relationship và field-level permissions.
- [ ] Có route/method allowlist và request framing/header/body limits.
- [ ] Schema và validation nghiệp vụ nằm tại nơi sở hữu operation.
- [ ] WAF/bot rules được hiệu chỉnh, không thay safe parsing/SQL parameterization.
- [ ] Giới hạn sau giải nén/parse, batch items, file size và parser depth.
- [ ] Rate limit theo IP/client/user/tenant phù hợp, có cơ chế phân tán và fallback rõ.
- [ ] Business quota/concurrency không dựa duy nhất vào số request.
- [ ] `429`, `Retry-After` và các lỗi `401/403/413/415/422/503/504` có contract nhất quán.
- [ ] `401` có challenge `WWW-Authenticate` phù hợp; `405` có `Allow`.
- [ ] CORS và CSRF được xử lý theo đúng mô hình browser/credential.
- [ ] HTTP parsing/URI normalization nhất quán qua gateway/proxy/backend.
- [ ] Hop nội bộ có workload identity/mTLS/token audience phù hợp.
- [ ] Service-to-service tuân thủ least privilege, không forward token sai audience.
- [ ] Timeout/deadline được phối hợp và có retry budget/backpressure.
- [ ] Ghi dữ liệu bằng idempotency key/transaction, không giả định `504` là rollback.
- [ ] Cache không phục vụ response riêng tư chéo user/tenant.
- [ ] Import URL/file upload được kiểm tra tại nơi fetch/parse, chống SSRF.
- [ ] Webhook/queue có xác thực nguồn, replay handling và consumer idempotency.
- [ ] Không log token, secret hoặc dữ liệu cá nhân không cần thiết.
- [ ] Có audit/correlation giải thích ai chặn request, vì sao và ở tầng nào.
- [ ] Contract tests chạy qua public endpoint và kiểm tra đường bypass.
- [ ] Gateway policy và service code được review cùng nhau khi thay route/limit/identity.

## 35. Tự luyện theo tình huống

**Tình huống A — Token hợp lệ, sai tenant.**

Gateway xác minh JWT và scope `orders:read`, chuyển request `GET /orders/ord_901` tới backend. `ord_901` thuộc `org_b` nhưng user thuộc `org_a`. Ai phải chặn?

**Gợi ý:** Orders Service hoặc policy engine có đủ ngữ cảnh tài nguyên phải chặn; gateway có thể làm kiểm tra thô nhưng không thay object authorization.

**Tình huống B — Giả mạo header.**

Client Internet thêm `X-Authenticated-User: admin`, gateway forward nguyên header, backend cho phép hành động quản trị. Ranh giới hỏng ở đâu?

**Gợi ý:** Gateway không strip/overwrite header và backend tin dữ liệu chưa chứng thực; cần mô hình verified context và kiểm thử bypass.

**Tình huống C — Upload nén.**

Gateway đặt body limit 1 MiB; client gửi file nén 100 KiB giải ra nhiều gigabyte. Tầng nào chịu trách nhiệm?

**Gợi ý:** Gateway có thể chặn theo kích thước nhận, nhưng service/processor giải nén phải giới hạn kích thước output, số item và tài nguyên.

**Tình huống D — Quota nghiệp vụ.**

Một client gửi đúng 5 request/phút theo rate limit, nhưng mỗi request xin hoàn tiền lớn vượt hạn mức ký kết. Tại sao gateway rate limit chưa đủ?

**Gợi ý:** Request rate và business quota khác nhau; Payment Service phải kiểm tra số tiền, lịch sử hoàn và quyền duyệt.

**Tình huống E — Timeout sau commit.**

Gateway trả `504`, backend đã tạo đơn. Client retry với key mới. Rủi ro?

**Gợi ý:** Tạo trùng. Service cần idempotency nguyên tử và cách đối soát; gateway không thể chứng minh rollback.

**Tình huống F — Direct service call.**

Orders Service chỉ tin `X-User-Id` từ gateway nhưng pod có ingress trực tiếp trong mạng khác. Bảo vệ nào còn thiếu?

**Gợi ý:** Giới hạn network/service ingress và xác thực peer/context; không để route bypass gateway làm giả principal.

**Tình huống G — Cache.**

Backend trả đúng dữ liệu theo quyền cho `usr_17`, nhưng gateway cache theo URI rồi trả cho `usr_91`. Lỗi ở đâu?

**Gợi ý:** Cache policy/keys không xét auth/tenant; backend đúng không đủ khi một lớp trung gian phát tán response riêng tư.

**Tình huống H — Webhook.**

Một JSON event `payment.completed` gửi tới public endpoint có đúng schema; gateway cho qua. Có được cập nhật đơn ngay không?

**Gợi ý:** Chưa. Webhook handler phải xác minh nguồn/chữ ký, replay và trạng thái nghiệp vụ.

**Tình huống I — WAF false positive.**

Sau khi bật WAF rule mới, nhiều khách hàng không tạo được đơn vì mã sản phẩm có ký tự lạ. Sửa bằng cách tắt toàn bộ WAF có hợp lý?

**Gợi ý:** Không nhất thiết. Cần đo rule, cân bằng false positive/negative, giới hạn theo route và điều chỉnh dựa trên traffic hợp lệ, không xóa mọi kiểm soát.

**Tình huống J — Retry storm.**

Client, gateway và Orders Service đều retry 3 lần khi Inventory quá tải. Có rủi ro gì?

**Gợi ý:** Số attempt tăng theo nhiều tầng, có thể khuếch đại tải. Quy định tầng retry và ngân sách chung, backoff/jitter/circuit breaker.

**Tình huống K — CORS.**

Frontend từ origin không được phép không đọc được response, nhưng công cụ dòng lệnh vẫn gọi được API. Có chứng minh API bị lỗi auth không?

**Gợi ý:** Không. CORS là cơ chế trình duyệt; kiểm soát truy cập phải dựa trên authentication/authorization thực tế.

**Tình huống L — SQL injection.**

Gateway có WAF, backend ghép `orderId` vào SQL string. Có thể bỏ parameter binding không?

**Gợi ý:** Không. Service cần truy vấn tham số hóa; WAF không thể chứng minh mọi trường hợp input an toàn.

## Ghi nhớ

**Gateway bảo vệ ranh giới vào, nhưng không sở hữu toàn bộ ý nghĩa nghiệp vụ.** Nó thường chịu trách nhiệm cho TLS/HTTP ingress, route, coarse authentication, WAF, giới hạn header/body/tốc độ và lỗi hạ tầng. **Dịch vụ thực thi nghiệp vụ** phải bảo vệ tài nguyên thực tế: tenant, permission, trạng thái, validation, quota, transaction, idempotency, dữ liệu response và những lời gọi downstream.

Đừng suy ra request đã an toàn chỉ vì “đi qua gateway”, hoặc bắt backend giải quyết mọi vấn đề chống DDoS chỉ vì “service mới hiểu nghiệp vụ”. Hãy xác định **trust boundary**, chủ sở hữu mỗi kiểm soát, nguồn ngữ cảnh đáng tin, chính sách lỗi và kiểm thử xuyên tầng. Khi nhiều lớp phối hợp chặt chẽ, hệ thống vừa chống lạm dụng tốt hơn, vừa giảm sai lệch giữa HTTP contract, bảo mật, độ tin cậy và trải nghiệm tích hợp.
