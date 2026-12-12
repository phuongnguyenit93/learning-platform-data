# Audit input và query error mà không lộ câu lệnh

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **Output cho database**. Phạm vi này thiết kế kiểm soát dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu qua log, API, shell.

Audit đầu vào và lỗi truy vấn database giúp đội vận hành phát hiện hành vi bất thường, hiểu lỗi nghiệp vụ và điều tra sự cố. Tuy nhiên, exception từ database hoặc ORM thường chứa câu lệnh SQL, giá trị tham số, tên bảng/cột, constraint, đường dẫn nội bộ hoặc chi tiết kết nối. Nếu ghi nguyên exception vào log hoặc trả nó cho client, ứng dụng có thể làm lộ cấu trúc dữ liệu, thông tin cá nhân, token hoặc bí mật vận hành.

Mục tiêu là ghi đủ thông tin để trả lời **ai thực hiện hành động nào, trên loại dữ liệu nào, kết quả ra sao và cần tra cứu bằng mã nào**, mà không ghi câu lệnh SQL hay giá trị nhạy cảm. Hãy dùng event có cấu trúc, operation ID tĩnh, mã lỗi đã phân loại, correlation ID và metadata tối thiểu. Tách thông báo client khỏi chẩn đoán nội bộ; không serialize toàn bộ đối tượng exception hoặc request.

## 1. Vì sao cần audit input và query error?

Audit giúp nhận biết các tình huống như:

- Một API liên tục nhận input sai định dạng hoặc vượt giới hạn.
- Một tài khoản thử truy cập object không thuộc quyền của mình.
- Một thao tác cập nhật thường xuyên gặp conflict hoặc vi phạm ràng buộc.
- Một truy vấn timeout, kết nối database mất ổn định hoặc pool cạn.
- Một luồng tích hợp gửi payload sai phiên bản hoặc sai schema.
- Một pattern bất thường có thể gợi ý dò quét, lạm dụng endpoint hoặc thử injection.

Audit không đồng nghĩa ghi lại toàn bộ request và toàn bộ SQL. Mỗi event cần có mục đích rõ ràng: bảo mật, vận hành, kiểm toán nghiệp vụ hay chẩn đoán hiệu năng. Chỉ thu thập trường cần thiết cho mục đích đó, xác định người được phép đọc và thời hạn lưu.

Hai loại sự kiện nên được phân biệt:

| Loại event | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Input audit | Input có đáp ứng hợp đồng và chính sách không? | Field accountId sai kiểu, pageSize vượt giới hạn |
| Query outcome/error | Thao tác dữ liệu có thành công không và lỗi thuộc nhóm nào? | profile.lookup timeout, invoice.create conflict |

Không ghi một event “input invalid” rồi coi đó là bằng chứng đã có SQL injection. Validation failure có thể đến từ lỗi người dùng, client cũ hoặc bug tích hợp. Phân loại theo rule cụ thể và tránh kết luận ý đồ attacker chỉ từ một giá trị không hợp lệ.

## 2. Những gì không nên xuất hiện trong log hoặc response

Database driver và ORM có thể cung cấp nhiều thuộc tính hữu ích cho developer nhưng không phù hợp để ghi nguyên trạng vào log có phạm vi rộng hoặc response công khai.

| Dữ liệu | Rủi ro khi lộ | Cách xử lý |
|---|---|---|
| Câu lệnh SQL đầy đủ | Lộ schema, tên bảng/cột, logic nghiệp vụ và cấu trúc truy vấn | Dùng operation ID hoặc query name đã định nghĩa |
| Giá trị bind parameter | Có thể chứa email, số điện thoại, token, dữ liệu tài chính hoặc nội dung người dùng | Không log giá trị; chỉ ghi metadata cần thiết |
| Exception message/detail/hint | Có thể chứa SQL, input, tên constraint hoặc thông tin nội bộ | Phân loại bằng mã lỗi và ánh xạ sang reason code |
| Tên database, host, port, connection string | Lộ topology, tài khoản và bí mật kết nối | Không đưa vào event; quản lý secret riêng |
| Tên bảng, cột, constraint | Hỗ trợ suy đoán schema và logic nội bộ | Chỉ dùng metadata đã duyệt nếu thực sự cần |
| Stack trace | Có thể chứa query, file path, class, tham số hoặc dữ liệu | Giữ trong hệ thống chẩn đoán hạn chế sau redaction |
| Toàn bộ request/body | Có thể chứa password, cookie, token và dữ liệu cá nhân | Ghi field đã allowlist và metadata tối thiểu |
| SQL hoặc exception trong HTTP response | Cho người gọi biết cấu trúc nội bộ và chi tiết triển khai | Trả mã lỗi ổn định cùng correlation ID |

Đặc biệt, không log trực tiếp đối tượng error, exception, request, body hoặc ORM query object nếu chưa kiểm soát serializer. Logger có thể tự động gọi toJSON(), serialize các thuộc tính lồng nhau hoặc đính kèm stack trace. Một dòng log trông ngắn vẫn có thể chứa SQL hoặc tham số ở trường phụ.

## 3. Thiết kế event audit có cấu trúc

Dùng schema event thống nhất với tên trường cố định. Ví dụ:

~~~json
{
  "event": "input.validation.failed",
  "timestamp": "2026-12-12T10:15:30Z",
  "requestId": "req-opaque-id",
  "actorRef": "user-ref-opaque",
  "operation": "profile.update",
  "inputSource": "json_body",
  "field": "displayName",
  "reasonCode": "STRING_TOO_LONG",
  "observedLength": 9000,
  "outcome": "rejected"
}
~~~

Các trường trên là ví dụ minh họa; ID phải được tạo hoặc lấy từ context đáng tin cậy của server. Không lấy actorRef, operation hoặc reasonCode trực tiếp từ payload người dùng. field nên là tên field trong schema đã biết, không phải một key tùy ý từ request.

Một event query failure có thể có dạng:

~~~json
{
  "event": "database.operation.failed",
  "timestamp": "2026-12-12T10:15:31Z",
  "requestId": "req-opaque-id",
  "operation": "profile.lookup.v1",
  "databaseRole": "primary",
  "errorClass": "QUERY_TIMEOUT",
  "sqlStateClass": "08",
  "durationMs": 3000,
  "retryable": true,
  "outcome": "failed"
}
~~~

Không đưa sql, query, parameters, detail, hint, constraint, table, column hoặc connectionString vào event. sqlStateClass chỉ là nhóm mã đã được chọn; cần xác minh mã lỗi từ driver trước khi phân loại. Không đưa toàn bộ exception vào field error.

Event nên được phát ở một lớp có thể kiểm soát schema và redaction. Dùng logger structured JSON thay vì nối chuỗi tự do. Tên event, operation ID và reason code nên là giá trị tĩnh trong code hoặc registry đã duyệt, giúp tìm kiếm và tổng hợp mà không cần lưu nội dung truy vấn.

## 4. Audit input mà không lưu raw value

Khi validation thất bại, phần lớn trường hợp không cần ghi giá trị gốc. Thông tin hữu ích thường là:

- Endpoint hoặc operation ID.
- Nguồn input: path, query, header, cookie, JSON body, upload hoặc message.
- Tên field đã biết trong schema.
- Rule bị vi phạm: sai kiểu, ngoài miền, thiếu trường, quá dài, vượt kích thước hoặc không đúng enum.
- Độ dài, kiểu dữ liệu, số phần tử hoặc kích thước payload, nếu các metadata đó không nhạy cảm.
- Kết quả: từ chối, yêu cầu xác thực lại, rate-limit hoặc chuyển quarantine.
- Request ID và actor reference đã được kiểm soát.

Ví dụ:

~~~js
function auditInvalidInput(logger, context, issue) {
  logger.warn({
    event: "input.validation.failed",
    requestId: context.requestId,
    actorRef: context.actorRef,
    operation: "profile.update",
    field: issue.fieldName,
    reasonCode: issue.reasonCode,
    observedLength: issue.observedLength,
    outcome: "rejected"
  }, "Input rejected by validation");
}
~~~

issue.fieldName và issue.reasonCode phải đến từ validator/schema do ứng dụng định nghĩa. Không đưa issue.value, request.body hoặc exception của validator vào event. Nếu cần thống kê pattern lặp lại, dùng reason code, kích thước, loại dữ liệu và tần suất thay vì lưu raw payload.

Không phải lúc nào cũng cần actor ID. Với endpoint công khai hoặc trước xác thực, dùng request ID và metadata nguồn phù hợp; tránh tạo dấu vết định danh quá mức. IP address cũng có thể là dữ liệu cá nhân: chỉ thu thập khi có mục đích, giới hạn quyền truy cập và thời hạn lưu.

## 5. Khi nào cần fingerprint của input?

Một số điều tra cần biết liệu nhiều event có chứa cùng một giá trị mà không lưu giá trị đó. Có thể dùng keyed HMAC với secret do hệ thống quản lý, nhưng chỉ khi có nhu cầu được phê duyệt:

- HMAC khó bị dò ngược hơn hash không khóa đối với các giá trị có entropy thấp.
- Không dùng hash thuần của email, số điện thoại, mã định danh hoặc giá trị dễ đoán.
- Không dùng fingerprint làm bằng chứng danh tính hoặc làm khóa authorization.
- Giới hạn quyền đọc fingerprint, retention và phạm vi correlation.
- Xoay khóa định kỳ; khi đổi khóa, fingerprint mới sẽ không còn so sánh trực tiếp với fingerprint cũ nếu không có kế hoạch chuyển tiếp.

Trong đa số trường hợp, reason code và metadata kích thước là đủ. Fingerprint không phải mặc định và không nên được thêm chỉ vì logger có thể lưu một trường hash.

## 6. Phân loại query error thay vì ghi exception thô

Lỗi database nên được chuyển thành một tập reason code ổn định. Ví dụ:

| Nhóm lỗi nội bộ | Ý nghĩa vận hành | Mã event gợi ý |
|---|---|---|
| Validation/parse input | Input không đáp ứng schema trước khi query | INPUT_INVALID |
| Unique conflict | Bản ghi vi phạm tính duy nhất | DATA_CONFLICT |
| Foreign key/reference conflict | Tham chiếu không tồn tại hoặc không thể xóa/cập nhật | REFERENCE_CONFLICT |
| Data conversion/range | Giá trị không chuyển đổi được hoặc vượt miền | DATA_CONSTRAINT |
| Query timeout | Thao tác vượt deadline | QUERY_TIMEOUT |
| Connection unavailable | Không lấy được kết nối hoặc DB không sẵn sàng | DB_UNAVAILABLE |
| Permission/configuration | Tài khoản DB hoặc cấu hình không đáp ứng | DB_CONFIGURATION_ERROR |
| Unknown database error | Không đủ dữ kiện để phân loại | DB_OPERATION_FAILED |

Mã cụ thể phụ thuộc driver và database. Ví dụ SQLSTATE có thể được dùng để phân nhóm nếu driver cung cấp trường code đáng tin cậy, nhưng không nên giả định mọi hệ quản trị có cùng mã hoặc cùng ngữ nghĩa. Viết adapter riêng cho database/driver đang dùng và test mapping bằng lỗi đã kiểm soát.

Không chuyển nguyên văn message từ database thành reasonCode. Message có thể thay đổi theo phiên bản, ngôn ngữ, schema hoặc chứa dữ liệu truy vấn. Reason code phải là enum do ứng dụng định nghĩa.

## 7. Ví dụ xử lý query error an toàn trong Node.js

Ví dụ sau dùng operation ID tĩnh và chỉ lấy những thuộc tính đã được chọn. Query và tham số chỉ được truyền cho driver, không đưa vào logger:

~~~js
async function findProfile(db, logger, context, profileId) {
  const startedAt = Date.now();
  const operation = "profile.lookup.v1";

  try {
    return await db.query({
      name: operation,
      text: "SELECT id, display_name FROM profile WHERE id = $1",
      values: [profileId]
    });
  } catch (error) {
    const classification = classifyDatabaseError(error);

    logger.error({
      event: "database.operation.failed",
      requestId: context.requestId,
      operation,
      errorClass: classification.reasonCode,
      sqlStateClass: classification.sqlStateClass,
      durationMs: Date.now() - startedAt,
      retryable: classification.retryable,
      outcome: "failed"
    }, "Database operation failed");

    throw new AppError("PROFILE_LOOKUP_FAILED", {
      statusCode: classification.publicStatus
    });
  }
}
~~~

classifyDatabaseError phải đọc có chọn lọc mã lỗi do driver cung cấp, không serialize đối tượng error. Ví dụ không ghi error.message, error.stack, error.query, error.parameters, error.detail hoặc toàn bộ error vào log. AppError chỉ mang mã lỗi và status đã ánh xạ; middleware HTTP tạo response công khai riêng.

Query trong ví dụ dùng bind parameter $1; không nối profileId vào SQL. Parameterized query là kiểm soát chống SQL injection, còn audit an toàn là kiểm soát tránh rò rỉ khi có lỗi. Hai việc cần được triển khai đồng thời.

## 8. Không log câu lệnh SQL để thay thế operation ID

Khi cần biết query nào thất bại, dùng tên thao tác ổn định, phiên bản hoặc ID trong registry:

| Không nên ghi | Nên ghi |
|---|---|
| Toàn bộ SQL text | profile.lookup.v1 |
| Query đã nội suy giá trị tham số | invoice.create.v2 |
| Tên bảng/cột từ exception | operation=invoice.create.v2, errorClass=DATA_CONFLICT |
| SQL kèm toàn bộ parameter array | parameterCount=2, parameterTypes=["uuid","integer"] nếu thực sự cần |
| Exception message đầy đủ | Reason code, SQLSTATE class đã phân loại, duration |

Tên operation phải tĩnh, không chứa user input. Nếu cần phân biệt phiên bản query sau khi triển khai, tăng version trong operation ID hoặc dùng statement ID do ứng dụng quản lý.

Một số hệ thống telemetry tạo query fingerprint từ SQL để nhóm truy vấn tương tự. Nếu sử dụng, cấu hình để không thu thập statement text hoặc parameter values; xác minh cách agent xử lý literal, comment, prepared statement và lỗi. Fingerprint có thể vẫn tiết lộ pattern/schema nếu được liên kết với metadata khác, nên giới hạn quyền truy cập.

## 9. Query parameter, dynamic identifier và input validation

Parameterized query tách giá trị dữ liệu khỏi cú pháp SQL:

~~~js
await db.query(
  "SELECT id FROM orders WHERE customer_id = $1 AND status = $2",
  [customerId, orderStatus]
);
~~~

Không xây dựng query bằng template string với input:

~~~js
// Không an toàn: input có thể thay đổi cấu trúc SQL.
const sql = "SELECT id FROM orders WHERE customer_id = '" + customerId + "'";
~~~

Bind parameter thường chỉ áp dụng cho value, không áp dụng trực tiếp cho tên bảng, tên cột, từ khóa ORDER BY hoặc hướng sort. Nếu input được dùng để chọn identifier, ánh xạ một lựa chọn enum sang danh sách identifier cố định:

~~~js
const sortColumns = {
  newest: "created_at",
  amount: "total_amount"
};

const sortColumn = sortColumns[requestedSort];
if (!sortColumn) {
  throw new AppError("INVALID_SORT_FIELD", { statusCode: 400 });
}

const sql = "SELECT id, total_amount FROM orders ORDER BY " +
  sortColumn + " DESC";
~~~

Ví dụ này chỉ nối identifier đã chọn từ map cố định; mọi giá trị dữ liệu khác vẫn cần bind parameter. Validation input giúp giữ hợp đồng nghiệp vụ, nhưng không thay thế parameterization. Audit nên ghi reasonCode=INVALID_SORT_FIELD, không ghi chuỗi requestedSort nếu nó có thể chứa dữ liệu không tin cậy.

## 10. Ánh xạ query error thành response công khai

Client cần biết thao tác thất bại ở mức đủ để xử lý, không cần biết SQL hoặc cấu trúc database. Ví dụ:

| Tình huống | Response có thể dùng | Nội dung an toàn |
|---|---|---|
| Input sai định dạng | 400 hoặc 422 | Mã lỗi và field/reason đã allowlist |
| Conflict nghiệp vụ | 409 | RESOURCE_CONFLICT hoặc thông báo nghiệp vụ đã duyệt |
| Tài nguyên không tồn tại | 404 nếu chính sách không tiết lộ sự tồn tại | RESOURCE_NOT_FOUND |
| DB tạm thời không sẵn sàng | 503 | SERVICE_TEMPORARILY_UNAVAILABLE và retry guidance phù hợp |
| Lỗi không dự kiến | 500 | INTERNAL_ERROR cùng correlation ID |

Không trả:

- SQL statement hoặc query parameters.
- Tên database, schema, table, column hoặc constraint.
- Database host, connection string hoặc account.
- Exception message, stack trace, file path hoặc nội dung request.
- Chi tiết xác nhận một bản ghi nhạy cảm tồn tại nếu điều đó vượt quá quyền của caller.

Thông báo lỗi nghiệp vụ cũng cần tránh enumeration. Ví dụ, khi tra cứu tài khoản, phản hồi “tài khoản không tồn tại” có thể tiết lộ sự tồn tại của tài khoản; cân nhắc thông báo chung tùy luồng và threat model.

Ví dụ response:

~~~json
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "Không thể hoàn tất yêu cầu.",
    "requestId": "req-opaque-id"
  }
}
~~~

Correlation ID cho phép support tra cứu event nội bộ có kiểm soát. Không dùng ID có thể đoán để thay thế authorization hoặc cho phép caller xem log.

## 11. Không để logging và APM tự thu thập SQL

Ngay cả khi code ứng dụng không ghi query, dữ liệu vẫn có thể bị thu thập bởi:

- ORM debug mode hoặc query logger.
- Database driver debug output.
- APM agent và distributed tracing instrumentation.
- Error reporter tự serialize exception.
- Reverse proxy hoặc API gateway ghi request/response body.
- Console log trong container được chuyển tới hệ thống tập trung.
- Công cụ phân tích hiệu năng lưu statement text và parameter values.

Rà soát cấu hình toàn pipeline. Tắt thu thập SQL/parameter mặc định nếu không cần; nếu cần telemetry, chỉ cho phép operation name, duration, row count, query fingerprint hoặc metadata đã duyệt. Kiểm tra cả lỗi phát sinh trước khi logger redaction chạy và các field lồng trong exception.

Redaction nên được thực hiện ở nhiều lớp: trước khi phát event, tại logger/collector và tại giao diện truy cập. Nhưng không dựa vào redaction như lý do để gửi toàn bộ secret vào pipeline. Cách tốt nhất là không thu thập trường nhạy cảm ngay từ đầu.

## 12. Log injection và dữ liệu do người dùng kiểm soát

Input không tin cậy có thể chứa CR/LF, ký tự điều khiển, chuỗi rất dài hoặc nội dung giả mạo cấu trúc log. Nếu logger ghi chuỗi tự do, attacker có thể tạo dòng giả, làm hỏng parser hoặc tăng chi phí lưu trữ.

Biện pháp:

- Dùng structured logging với key cố định và serializer JSON chuẩn.
- Không dùng input để tạo tên field, tên event hoặc log level.
- Không nối input trực tiếp vào câu log.
- Nếu thật sự cần ghi một giá trị, giới hạn độ dài, loại bỏ/escape control character và áp dụng redaction theo loại dữ liệu.
- Không ghi raw SQL, raw request body, password, cookie, token hoặc parameter nhạy cảm.
- Giới hạn tần suất event cho input sai lặp lại; giữ counter/aggregate để tránh log flood.

Structured logging giúp phân tách field nhưng không tự loại bỏ dữ liệu nhạy cảm. Một JSON event có trường rawInput vẫn là rò rỉ nếu trường đó chứa token hoặc thông tin cá nhân.

## 13. Quyền truy cập, retention và tính toàn vẹn của audit

Audit log có thể chứa actor reference, IP, operation, thời điểm và trạng thái truy vấn. Đây vẫn là dữ liệu cần bảo vệ.

- Chỉ cấp quyền đọc log theo vai trò; developer không mặc nhiên cần quyền xem toàn bộ audit production.
- Mã hóa khi truyền và lưu theo chính sách nền tảng.
- Thiết lập retention theo mục đích, nghĩa vụ và mức độ nhạy cảm; tự động xóa khi hết hạn.
- Ghi nhận truy cập/export log và bảo vệ khỏi sửa hoặc xóa trái phép.
- Đồng bộ thời gian hệ thống và dùng timestamp có timezone.
- Phân biệt audit phục vụ bảo mật/tuân thủ với debug telemetry có retention ngắn hơn.
- Tránh đưa log vào cùng database đang gặp sự cố nếu điều đó có thể làm mất bằng chứng; dùng pipeline/queue có độ bền phù hợp.

Không lưu log vô thời hạn chỉ vì có thể hữu ích cho điều tra. Thu thập quá mức làm tăng tác động khi log bị truy cập trái phép.

## 14. Sai lầm thường gặp

| Sai lầm | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| logger.error(error) hoặc serialize toàn exception | Có thể chứa SQL, parameter, detail và stack trace | Chọn lọc reason code, SQLSTATE class và duration |
| Ghi raw request để audit input | Có thể chứa token, password và dữ liệu cá nhân | Ghi field/rule/length và request ID |
| Trả error.message cho client | Database có thể lộ schema, câu lệnh hoặc constraint | Map sang mã lỗi công khai |
| Ghi query text thay vì operation ID | Lộ logic truy vấn và tên schema | Dùng tên thao tác tĩnh, version hoặc statement ID |
| Chỉ redaction ở giao diện log | Dữ liệu gốc vẫn nằm trong collector/export | Không thu thập secret từ đầu, redaction nhiều lớp |
| Cho input quyết định log key/event | Có thể làm sai cấu trúc hoặc giả mạo event | Key/event tĩnh, structured logging |
| Chỉ audit validation failure | Bỏ sót timeout, conflict và lỗi DB | Ghi outcome query theo nhóm lỗi |
| Ghi mọi lỗi ở mức error | Log flood che khuất sự cố thật | Phân cấp severity, rate limit và aggregate |
| Dùng fingerprint hash thuần cho PII | Giá trị dễ đoán có thể bị dò ngược | Không fingerprint hoặc dùng keyed HMAC có phê duyệt |
| Bật ORM/APM SQL debug trong production | Query có thể bị thu thập ngoài logger ứng dụng | Rà soát driver, ORM, APM và collector |

## 15. Kiểm thử audit và query error

Kiểm thử cần chứng minh cả log nội bộ lẫn response công khai không chứa câu lệnh SQL, tham số nhạy cảm hoặc chi tiết database ngoài chính sách.

Ma trận kiểm thử:

| Tình huống | Kết quả mong đợi |
|---|---|
| Input sai kiểu/ngoài miền | Event có field, reason code, request ID; không có raw value |
| Input chứa CR/LF hoặc chuỗi dài | Event vẫn là một record hợp lệ; dữ liệu được giới hạn/escape |
| Query thành công | Có operation ID, duration và outcome nếu cần; không có SQL/parameter |
| Unique constraint conflict | Reason code conflict; không lộ constraint/table/message |
| Query timeout | Error class timeout, duration và retryability; response chung |
| Database unavailable | Event phân loại availability; không lộ host/connection string |
| SQL syntax/configuration error | Không log query hoặc error message thô; có mã chẩn đoán đã duyệt |
| Exception có parameter nhạy cảm | Không xuất hiện trong log, trace, APM hoặc response |
| ORM/APM debug bật | Kiểm tra cấu hình đảm bảo statement/parameter không bị thu thập trái chính sách |
| Lỗi không dự kiến | Response 500 có correlation ID; chi tiết nội bộ ở log hạn chế |
| Nhiều lỗi lặp lại | Rate limit/aggregate ngăn log flood |
| Người không có quyền tra log | Không thể đọc hoặc export audit event |

Trong test, dùng giá trị marker giả như TEST_SECRET_DO_NOT_LOG làm input/parameter và tìm marker trong log, trace, response và artifact telemetry. Xác nhận marker không xuất hiện. Có thể dùng query fixture gây lỗi có kiểm soát; không cố tình gây lỗi trên dữ liệu production hoặc ghi câu lệnh thật vào log để kiểm tra.

## 16. Checklist review

- [ ] Có mục đích và schema rõ cho input audit và query error event.
- [ ] Event dùng request/correlation ID và operation ID do server quản lý.
- [ ] Không ghi raw request, password, cookie, token hoặc parameter nhạy cảm.
- [ ] Không log SQL text, interpolated query hoặc toàn bộ exception object.
- [ ] Query error được map sang reason code và nhóm lỗi ổn định.
- [ ] SQLSTATE/driver code chỉ được dùng sau khi xác minh adapter và mapping.
- [ ] Client nhận mã lỗi chung, thông báo an toàn và correlation ID.
- [ ] Query dùng parameterized statement; identifier động được chọn từ allowlist.
- [ ] Logger dùng schema/key tĩnh và chống log injection/log flood.
- [ ] ORM, driver, APM, tracing, gateway và collector không tự thu thập SQL/parameter ngoài chính sách.
- [ ] Audit log có quyền truy cập, retention, mã hóa và kiểm soát export.
- [ ] Có test marker chứng minh secret/query không xuất hiện trong log, trace hoặc response.

## Kết luận

Audit input và query error cần hỗ trợ phát hiện, điều tra và vận hành mà không biến log hoặc response thành kênh rò rỉ database. Hãy ghi event có cấu trúc với request ID, operation ID tĩnh, field/rule, reason code, nhóm lỗi và thời gian xử lý; không ghi SQL text, parameter values hoặc serialize toàn bộ exception. Phân loại lỗi bằng adapter theo driver, trả mã lỗi công khai ổn định và giữ chi tiết nội bộ trong hệ thống có quyền truy cập, redaction và retention rõ ràng. Rà soát cả ORM, APM và collector, rồi kiểm thử bằng marker giả để chứng minh câu lệnh và dữ liệu nhạy cảm không lọt vào log hay response.
