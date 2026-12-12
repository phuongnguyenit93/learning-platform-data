# Version hóa contract và validation rule

API contract mô tả hình dạng request/response, kiểu dữ liệu, ý nghĩa field, quy tắc validation, lỗi có thể trả về và các cam kết tương thích giữa producer với consumer. Khi API thay đổi, một field mới, một giới hạn độ dài mới hoặc một quy tắc enum mới có thể ảnh hưởng đến client đang chạy phiên bản cũ. Nếu chỉ đổi validation trong code mà không quản lý contract version, cùng một request có thể được chấp nhận ở môi trường này nhưng bị từ chối ở môi trường khác, hoặc một client có thể gửi dữ liệu theo giả định cũ.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **Dữ liệu API** và tập trung vào cách version hóa contract cùng validation rule. Mục tiêu là giữ hợp đồng dữ liệu rõ ràng theo từng phiên bản, phân loại thay đổi tương thích và breaking change, chọn phiên bản một cách tường minh, duy trì validation phù hợp với phiên bản được yêu cầu, và kiểm thử consumer cũ lẫn mới. Versioning không phải cách bỏ qua validation: mọi phiên bản vẫn phải áp dụng quy tắc an toàn, authorization và giới hạn tài nguyên.

## 1. API contract gồm những gì?

Contract không chỉ là tên endpoint hoặc JSON schema. Nó là thỏa thuận đầy đủ giữa client và server:

- Đường dẫn, HTTP method, query/path parameter và header được hỗ trợ.
- Request body: field bắt buộc, tùy chọn, nullable, kiểu dữ liệu, format và giới hạn.
- Response body: field, kiểu, semantics, nullability và các trạng thái có thể xuất hiện.
- Quy tắc validation: miền giá trị, độ dài, precision, enum, pattern và quan hệ giữa các field.
- Quy tắc canonicalization: trim, Unicode normalization, case handling, date/time, URL và biểu diễn số.
- Quy tắc authorization: field nào client được phép gửi, xem hoặc thay đổi theo actor/resource.
- Error contract: mã lỗi, cấu trúc lỗi, cách chỉ ra field không hợp lệ và retry behavior.
- Semantics vận hành: pagination, ordering, idempotency, rate limit, timeout và giới hạn payload.
- Cam kết tương thích, deprecation và thời gian hỗ trợ.

Ví dụ, field quantity có thể là integer từ 1 đến 100. Nếu phiên bản sau cho phép tới 500, thay đổi này có thể mở rộng hành vi hợp lệ. Nếu phiên bản sau chỉ cho phép tới 50, một client đang gửi 75 sẽ bị lỗi dù JSON vẫn đúng schema cơ bản. Cả hai đều là thay đổi contract và cần được quản lý, công bố và kiểm thử.

## 2. Vì sao phải version hóa cả contract lẫn validation rule?

Nếu chỉ version endpoint nhưng dùng chung một validation rule thay đổi theo thời gian, client cũ có thể nhận hành vi mới mà không biết. Ngược lại, nếu schema có version nhưng business validation vẫn dùng một rule global mới, contract version cũ không còn được giữ đúng.

Version hóa cần bao phủ ít nhất:

1. **Wire contract:** request/response shape và cách chọn phiên bản.
2. **Validation schema:** field, type, required/optional, nullable, range, length và enum.
3. **Business rules:** các ràng buộc nghiệp vụ có ảnh hưởng đến việc request được chấp nhận.
4. **Serialization behavior:** tên field, định dạng ngày giờ, số, enum và cách biểu diễn null.
5. **Error behavior:** mã lỗi và cấu trúc phản hồi validation.

Không phải mọi thay đổi nội bộ đều cần tăng API major version. Nhưng thay đổi làm client hợp lệ trước đây bị từ chối, làm response đổi nghĩa hoặc làm client hiểu sai dữ liệu phải được xem xét như thay đổi contract.

## 3. Phân loại thay đổi tương thích và breaking change

Phân loại thay đổi trước khi triển khai giúp quyết định có cần phiên bản mới, migration hay deprecation:

| Thay đổi | Khả năng tương thích | Lý do và cách xử lý |
|---|---|---|
| Thêm response field tùy chọn | Thường tương thích với client bỏ qua field lạ | Cần kiểm tra client có parser strict hoặc generated model không. |
| Thêm request field tùy chọn | Có thể tương thích nếu server cũ bỏ qua field lạ theo contract | Nếu server cũ từ chối unknown field, đây có thể là breaking change. |
| Thêm enum value trong response | Có thể phá client dùng exhaustive switch | Công bố trước và kiểm tra consumer có xử lý unknown value không. |
| Thêm enum value trong request | Thường cần server hỗ trợ trước khi client gửi | Không gửi giá trị mới tới server chưa nhận biết. |
| Đổi field optional thành required | Breaking change | Client cũ có thể không gửi field. |
| Đổi nullable thành non-nullable | Breaking change | Client cũ có thể gửi null hoặc dựa vào null response. |
| Đổi kiểu field hoặc format | Breaking change | Parser và logic client có thể diễn giải khác. |
| Giảm max length, max value hoặc precision | Có thể breaking change | Request trước đây hợp lệ có thể bị từ chối. |
| Thay đổi default hoặc ý nghĩa khi field vắng mặt | Có thể breaking change | Cùng payload có thể tạo kết quả khác. |
| Đổi mã lỗi hoặc error shape | Có thể breaking change | Client có thể phụ thuộc vào mã và cấu trúc lỗi. |
| Thay đổi canonicalization | Có thể breaking change hoặc security-sensitive | Giá trị sau chuẩn hóa có thể đổi, ảnh hưởng lookup và chữ ký. |
| Thắt chặt validation | Thường có nguy cơ breaking | Cần đo dữ liệu hiện tại, phân loại và version hóa nếu client cũ bị ảnh hưởng. |

Tính tương thích phụ thuộc consumer thực tế. Một thay đổi thường được xem là additive vẫn có thể phá client nếu client dùng generated enum exhaustive, từ chối unknown properties hoặc so sánh response byte-for-byte. Không dựa vào tên “non-breaking” mà bỏ qua consumer contract test.

## 4. Chọn chiến lược API versioning

Có nhiều cách đưa version vào request. Chọn một cách nhất quán, dễ quan sát và được gateway/documentation hỗ trợ.

| Cách chọn phiên bản | Ví dụ | Ưu điểm | Điều cần cân nhắc |
|---|---|---|---|
| URI path | /api/v1/orders | Dễ quan sát, cache và route rõ ràng. | Có thể tạo nhiều route; cần kế hoạch chuyển client. |
| Custom/version header | API-Version: 2 | URL không đổi; có thể tách version khỏi resource path. | Cache phải vary theo header; log và gateway cần ghi nhận version. |
| Media type parameter | Accept: application/vnd.example.order+json;version=2 | Gắn version với representation. | Cấu hình content negotiation phức tạp hơn. |
| Query parameter | ?api-version=2 | Dễ thử nghiệm và tích hợp một số nền tảng. | Version có thể xuất hiện trong URL/log/cache key; phải quy định precedence. |

Không nên cho phép client gửi nhiều nguồn version cùng lúc mà không có quy tắc precedence. Nếu URL path chỉ ra v1 nhưng header chỉ ra v2, server phải từ chối hoặc áp dụng một quy tắc được công bố rõ; không để gateway và application chọn khác nhau.

Version phải được xác định trước khi parse theo schema cụ thể. Ghi nhận version đã chọn trong request context để tất cả middleware, validator, handler và serializer dùng cùng một giá trị. Không để một tầng validate theo v1 rồi handler xử lý theo v2.

### 4.1. Ví dụ route version trong API

~~~text
GET /api/v1/orders/{orderId}
GET /api/v2/orders/{orderId}
~~~

Hai route có thể dùng chung domain service nhưng có adapter riêng cho contract:

~~~text
HTTP v1 request -> v1 schema validation -> v1 adapter ----+
                                                          +-> domain service
HTTP v2 request -> v2 schema validation -> v2 adapter ----+
                                                          |
HTTP response <- v1 response mapper <--------------------+
HTTP response <- v2 response mapper <--------------------+
~~~

Không nhân đôi toàn bộ business logic chỉ vì version API khác nhau. Tách lớp adapter, validation và serialization theo contract; domain service dùng model nội bộ ổn định. Tuy nhiên, không ép hai contract vào cùng một validator nếu rule thực sự khác nhau. Adapter phải chuyển đổi rõ ràng và không làm mất ý nghĩa dữ liệu.

## 5. Version hóa validation schema

Mỗi API version nên có schema được xác định rõ và bất biến theo version. Ví dụ, v1 cho phép description dài tối đa 200 ký tự, trong khi v2 cho phép tối đa 500. Không sửa schema v1 để dùng giới hạn mới nếu cam kết là giữ v1 hoạt động như trước.

Ví dụ minh họa JSON Schema:

~~~json
{
  "$id": "https://schemas.example.com/orders/create-v1.json",
  "type": "object",
  "additionalProperties": false,
  "required": ["productId", "quantity"],
  "properties": {
    "productId": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "description": {
      "type": "string",
      "maxLength": 200
    }
  }
}
~~~

Schema này là ví dụ cho request v1. Một schema v2 có thể nới giới hạn description hoặc quantity theo quyết định sản phẩm, nhưng phải có identifier/version riêng. Không đổi nội dung schema đã công bố tại cùng một URL hoặc cùng một version mà không có quản lý thay đổi.

### 5.1. Required, optional, null và default

Các trạng thái này cần được định nghĩa riêng:

- **Missing:** client không gửi property.
- **Null:** client gửi property với giá trị JSON null.
- **Empty:** client gửi giá trị rỗng, ví dụ chuỗi rỗng hoặc array rỗng.
- **Default:** server áp dụng giá trị mặc định theo contract khi điều kiện được định nghĩa xảy ra.

Không tự động coi missing, null và empty là tương đương. Một version có thể định nghĩa missing là dùng default nhưng null là lỗi; version khác có thể cho phép null để xóa giá trị. Nếu thay đổi semantics này, phải đánh giá compatibility và tạo version/rule mới khi cần.

### 5.2. Unknown field và forward compatibility

Schema có thể từ chối field không biết bằng additionalProperties false hoặc bỏ qua field lạ theo contract. Hai lựa chọn có trade-off:

- Từ chối field lạ giúp phát hiện typo, giảm mass assignment và giữ request contract chặt.
- Bỏ qua field lạ có thể giúp client mới gửi thêm field tới server cũ mà không làm request thất bại, nhưng chỉ an toàn nếu server không vô tình bind hoặc merge field đó vào model nội bộ.

Không dùng “ignore unknown fields” như một cách bỏ qua kiểm soát mass assignment. Hãy parse vào DTO có allowlist field rõ ràng, chỉ map các field được phép và không bind trực tiếp JSON vào entity/config object. Nếu một field mới có ảnh hưởng đến quyền hoặc hành vi, cần server version hỗ trợ trước khi client gửi field đó.

## 6. Version hóa business validation rule

JSON Schema kiểm tra cấu trúc và một phần constraint, nhưng nhiều quy tắc nằm ở business layer:

- Trạng thái đơn hàng có được phép chuyển từ trạng thái hiện tại không.
- Ngày kết thúc có sau ngày bắt đầu không.
- Tổng số item có nằm trong hạn mức tenant không.
- Actor có quyền sửa field này trong trạng thái hiện tại không.
- Một identifier có thuộc resource và tenant đang xử lý không.
- Giá trị tiền tệ có đúng currency, precision và range theo sản phẩm không.

Nếu business rule thay đổi theo API version, version phải được truyền tường minh vào adapter/domain policy hoặc được chuyển đổi thành một command có semantics rõ. Không dùng global feature flag làm thay đổi âm thầm cách v1 validate request đang chạy.

Không phải mọi business rule đều nên được đóng băng theo API version. Quy tắc pháp lý, quyền truy cập hoặc chính sách bảo vệ dữ liệu có thể cần áp dụng ngay cho mọi version vì yêu cầu bảo mật hoặc tuân thủ. Trong trường hợp đó, ghi rõ rule là policy toàn hệ thống và có thể làm request cũ bị từ chối; version API không được dùng để né authorization hoặc safety control.

### 6.1. Phân loại rule theo phạm vi

| Loại rule | Ví dụ | Cách quản lý |
|---|---|---|
| Contract rule | Field required, type, enum, maxLength | Gắn với schema/API version. |
| Business rule | Trạng thái đơn hàng, giới hạn theo gói dịch vụ | Version hóa nếu semantics API thay đổi; giữ domain invariant rõ ràng. |
| Security invariant | Actor phải có quyền, tenant isolation, không mass assignment | Áp dụng cho mọi version; không cho client chọn để bỏ qua. |
| Resource limit | Body bytes, array count, depth, timeout | Có thể cấu hình theo endpoint/version nhưng phải có hard ceiling an toàn. |
| Serialization rule | Date format, decimal precision, null output | Gắn với response contract version. |
| Compatibility adapter | Mapping field cũ sang model mới | Test round-trip và giữ mapping trong thời gian hỗ trợ. |

## 7. Không để versioning trở thành đường bypass validation

Version cũ không có nghĩa là được phép nhận dữ liệu nguy hiểm. Mọi version vẫn phải:

- Từ chối malformed JSON, encoding không hợp lệ và payload vượt resource budget.
- Kiểm tra type, range và field allowlist theo contract version.
- Áp dụng authorization, tenant isolation và object-level access control.
- Dùng parameterized query, safe output encoding và API sink đúng context.
- Áp dụng giới hạn upload, path, header, string và collection phù hợp.
- Không cho client tự chọn một version cũ để bỏ qua rule bảo mật đã được áp dụng toàn hệ thống.

Nếu một validation rule cũ có lỗ hổng bảo mật, cần sửa tất cả version bị ảnh hưởng. Đây có thể là một thay đổi breaking với client đang gửi dữ liệu trước đây được chấp nhận; xử lý như security fix, công bố rõ và có migration/mitigation. Không giữ một lỗ hổng chỉ để duy trì backward compatibility.

Không cho phép version được chọn từ một header do client tự gửi mà gateway không xác minh hoặc ghi nhận. Version selection quyết định schema/adapter, không quyết định danh tính hay quyền của actor.

## 8. OpenAPI và schema registry

OpenAPI giúp mô tả contract HTTP: path, method, parameter, request body, response, status code và schema. Mỗi version nên có tài liệu hoặc nhóm operation rõ ràng, ví dụ tag/version server hoặc spec file riêng. Schema cần mô tả required, nullable, enum, format, length, range và response errors nhất quán với runtime validator.

Nguyên tắc:

- Dùng một nguồn định nghĩa hoặc quy trình sinh schema để tránh OpenAPI và runtime validation lệch nhau.
- Pin version của schema và validator trong build.
- Không sửa schema đã publish dưới cùng version một cách âm thầm.
- Ghi rõ semantics của missing/null/default và unknown fields.
- Tài liệu hóa error response, kể cả lỗi validation và authorization.
- Dùng compatibility checker trong CI để phát hiện thay đổi breaking.
- Lưu lịch sử thay đổi schema và người phê duyệt.

Một schema registry có thể giúp quản lý schema theo version và kiểm tra compatibility tự động. Tuy nhiên, compatibility mode của registry không thay thế review business/security rule. Một schema có thể tương thích về kiểu nhưng vẫn mở rộng quyền hoặc thay đổi semantics theo cách nguy hiểm.

## 9. Quy trình phát hành contract version mới

Một quy trình có kiểm soát có thể gồm:

1. **Đề xuất thay đổi:** mô tả field/rule hiện tại, behavior mới, lý do và consumer bị ảnh hưởng.
2. **Phân loại compatibility:** additive, behavior change hay breaking; kiểm tra request lẫn response.
3. **Thiết kế version:** quyết định dùng version hiện tại hay version mới theo policy của API.
4. **Cập nhật schema và tài liệu:** OpenAPI, JSON Schema, examples, error contract và migration guide.
5. **Triển khai server trước:** route/adapter/validator cho version mới phải sẵn sàng trước khi client gửi request mới.
6. **Contract testing:** kiểm tra client cũ, client mới, consumer/provider và gateway.
7. **Canary hoặc rollout theo tenant:** theo dõi lỗi validation, latency, payload distribution và behavior.
8. **Thông báo deprecation:** nêu ngày ngừng hỗ trợ, hướng dẫn nâng cấp và hỗ trợ chuyển đổi.
9. **Retire version cũ:** chỉ sau khi đo được mức sử dụng, xác nhận consumer đã di chuyển và đáp ứng chính sách hỗ trợ.

Không triển khai client mới trước khi server/gateway hỗ trợ version tương ứng nếu client có thể gửi field hoặc enum mới. Không xóa v1 chỉ vì v2 đã phát hành; phải có kế hoạch hỗ trợ và deprecation được công bố.

## 10. Deprecation và sunset

Deprecation thông báo một API version hoặc field sẽ ngừng hỗ trợ trong tương lai. Nó không đồng nghĩa endpoint đã bị tắt ngay. Chính sách nên chỉ rõ:

- Version hoặc operation bị deprecate.
- Lý do và tác động.
- Phiên bản thay thế.
- Hướng dẫn chuyển đổi cụ thể.
- Ngày dự kiến ngừng nhận request (sunset).
- Kênh hỗ trợ và cách yêu cầu ngoại lệ nếu sản phẩm cho phép.

Có thể dùng response header chuẩn như Deprecation và Sunset khi phù hợp với hạ tầng và client; đồng thời cập nhật documentation và developer portal. Không đưa ngày sunset chỉ trong release note mà không có thông báo ở API hoặc kênh giao tiếp đã cam kết.

Theo dõi usage theo version, tenant/client ID đã xác minh và operation. Không ghi token hoặc dữ liệu cá nhân để nhận diện consumer. Dữ liệu usage cần giúp biết client nào còn dùng v1 và mức độ sử dụng trước khi retire.

## 11. Versioning response và serialization

Contract response cũng cần được giữ ổn định. Thay đổi cách serialize có thể ảnh hưởng client ngay cả khi request schema không đổi:

- Field vắng mặt so với field có giá trị null.
- Number được trả dưới dạng JSON number hay string.
- Timestamp có timezone, precision và format nào.
- Enum có giá trị mới hoặc đổi tên không.
- Object lồng có được mở rộng không.
- Error response có cùng structure và code không.
- Pagination token có tương thích giữa version không.

Dùng response mapper riêng theo version nếu cần giữ representation cũ. Domain model không nên bị buộc phải mang tên field hoặc format của một API version cụ thể. Mapper phải tránh lộ field nội bộ mới được thêm vào domain object.

Khi thêm response field, client nên được thiết kế để bỏ qua field không biết nếu contract cho phép. Nhưng server vẫn phải bảo đảm không serialize internal property, secret hoặc field chỉ dành cho role khác. Response allowlist là lớp bảo vệ chống data exposure.

## 12. Contract test và validation regression

Kiểm thử phải xác nhận server thực hiện đúng contract của từng version, không chỉ xác nhận schema file hợp lệ:

| Nhóm test | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Version selection | Version hợp lệ, thiếu version, version không hỗ trợ | Chọn đúng schema/adapter hoặc trả lỗi rõ ràng. |
| Conflict | URI chỉ v1 nhưng header chỉ v2 | Từ chối hoặc áp dụng precedence đã công bố; mọi tầng thống nhất. |
| Required/optional | Thiếu field bắt buộc và thiếu field tùy chọn | Hành vi đúng schema của version. |
| Missing/null/empty | Property vắng mặt, null, chuỗi rỗng, array rỗng | Không bị gộp thành một trạng thái nếu contract phân biệt. |
| Range/length | Ngay dưới, đúng bằng và vượt max/min | Boundary được áp dụng đúng theo version. |
| Enum evolution | Giá trị cũ, giá trị mới và unknown value | Request/response xử lý theo contract; không bypass authorization. |
| Unknown fields | Field không khai báo hoặc field nội bộ | Từ chối hoặc bỏ qua theo contract, không mass assign. |
| Business rule | Quan hệ field, trạng thái và tenant quota | Rule tương ứng được áp dụng; security invariant vẫn giữ. |
| Serialization | Null, default, timestamp, decimal và enum output | Response đúng version, không lộ field nội bộ. |
| Error contract | Validation, authorization, not found và conflict | Error code/shape đúng và không rò rỉ chi tiết nội bộ. |
| Backward compatibility | Bộ request/response của client cũ chạy trên server mới | Không có thay đổi ngoài cam kết. |
| Forward compatibility | Client mới giao tiếp với server version được hỗ trợ | Unknown field/value được xử lý đúng hợp đồng. |
| Security regression | SQL-like input, oversized payload, unauthorized field | Mọi version vẫn áp dụng security controls. |
| Deprecation | Request tới version sắp sunset | Header/documentation và telemetry phản ánh đúng trạng thái. |

Nên dùng consumer-driven contract test cho các consumer quan trọng, provider verification trong CI và schema compatibility check khi mở pull request. Lưu fixture request/response đại diện cho từng version; không chỉ giữ một bộ test “latest” rồi bỏ quên version đang được hỗ trợ.

## 13. Observability và xử lý lỗi validation

Ghi nhận version được chọn, endpoint, loại validation thất bại, field path đã được làm sạch và kết quả xử lý. Không log toàn bộ request body, token hoặc dữ liệu nhạy cảm. Giới hạn độ dài field name/value trong log và tránh log injection.

Theo dõi:

- Tỷ lệ request theo API version và consumer.
- Tỷ lệ lỗi validation theo rule/schema version.
- Field thường bị thiếu hoặc vượt giới hạn.
- Unknown enum/field và lỗi version negotiation.
- Latency và resource usage theo version.
- Consumer còn dùng version deprecated.

Khi validation thất bại, trả error code ổn định và chỉ ra field/path theo contract. Không trả stack trace, schema nội bộ, SQL hoặc thông tin hệ thống. Nếu rule bảo mật từ chối request, không tiết lộ chi tiết có thể giúp attacker dò cấu hình hoặc quyền.

Không tự động nới validation chỉ vì tỷ lệ lỗi tăng sau deploy. Trước hết xác định client nào bị ảnh hưởng, dữ liệu có thực sự hợp lệ theo contract hay không, và lỗi do rollout, mapping hay client bug. Nếu cần thay đổi contract, thực hiện quy trình versioning thay vì thêm ngoại lệ âm thầm.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Sửa schema v1 tại chỗ | Client cũ nhận behavior mới mà không có version boundary. | Giữ schema bất biến hoặc phát hành version mới theo policy. |
| Version route nhưng dùng global validator mới | Request v1 có thể bị đánh giá theo rule v2. | Gắn validator và adapter với version đã chọn. |
| Chỉ version request, bỏ qua response | Client cũ có thể parse sai representation mới. | Quản lý request và response contract cùng nhau. |
| Coi mọi additive change là an toàn | Client strict có thể lỗi khi gặp field/enum mới. | Test consumer thực tế và tài liệu hóa unknown-field behavior. |
| Cho phép version cũ bỏ qua security fix | Tạo đường bypass bằng cách chọn version legacy. | Security invariant áp dụng cho mọi version. |
| Trộn missing, null và empty | Update semantics và default có thể thay đổi ngoài ý muốn. | Định nghĩa riêng từng trạng thái trong schema và business logic. |
| Bật unknown fields rồi bind vào entity | Mass assignment và thay đổi field ngoài contract. | DTO allowlist và mapping tường minh. |
| Cho client chọn version xung đột ở nhiều nơi | Gateway và app có thể validate khác schema. | Một nguồn version canonical, từ chối conflict. |
| Không theo dõi consumer cũ | Không biết khi nào có thể retire version. | Telemetry theo version/client và deprecation plan. |
| Xem schema compatibility là security review | Schema có thể hợp lệ nhưng business/security semantics sai. | Review validation, authorization và resource limits riêng. |

## 15. Checklist thiết kế và review

1. Contract đã mô tả request, response, error, nullability, defaults và validation limits chưa?
2. Thay đổi được phân loại tương thích hay breaking dựa trên consumer thực tế chưa?
3. Version được chọn từ một nguồn rõ ràng và conflict giữa URI/header/media type được xử lý chưa?
4. Schema và validator có được gắn với cùng version trong toàn pipeline không?
5. Missing, null, empty và default có semantics riêng, được tài liệu hóa và kiểm thử không?
6. Unknown field và enum có policy rõ; DTO có ngăn mass assignment không?
7. Business validation có phân biệt contract rule với security invariant áp dụng cho mọi version không?
8. Mọi version có giữ authorization, tenant isolation, output handling và resource limits không?
9. OpenAPI/JSON Schema, runtime validator và generated client có được đồng bộ trong CI không?
10. Response mapper có tránh lộ field nội bộ hoặc thay đổi representation ngoài contract không?
11. Deprecation/sunset có thông báo, telemetry và migration guide không?
12. Contract test có bao phủ consumer cũ/mới, boundary validation, version conflict và security regression không?

Version hóa API contract và validation rule giúp server thay đổi có kiểm soát mà không làm client mất ổn định. Hãy chọn version rõ ràng, giữ schema và adapter tương ứng, định nghĩa chính xác missing/null/default, phân loại breaking change và kiểm thử consumer cũ lẫn mới. Mọi version vẫn phải tuân thủ authorization, tenant isolation, output security và giới hạn tài nguyên; backward compatibility không phải lý do giữ lại một đường xử lý không an toàn.
