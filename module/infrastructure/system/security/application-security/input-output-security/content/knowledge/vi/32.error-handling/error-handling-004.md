# Không phản chiếu nguyên input trong error response

Error response là dữ liệu đi ra khỏi ứng dụng và có thể được hiển thị, ghi log, chuyển tiếp hoặc xử lý tự động bởi một hệ thống khác. Vì vậy, thông báo lỗi cũng phải tuân theo quy tắc bảo vệ dữ liệu đầu ra. Khi ứng dụng đưa nguyên input vào thông báo lỗi, kẻ gửi request có thể điều khiển nội dung xuất hiện trong trình duyệt, log, dashboard, terminal hoặc API response.

Trong module bảo mật dữ liệu vào/ra, nguyên tắc này áp dụng cho mọi ranh giới tiếp nhận và phản hồi: request HTTP, message từ producer, dữ liệu biểu mẫu, tên tệp, tham số truy vấn, header và nội dung JSON. Hãy trả về mã lỗi ổn định cùng thông tin đủ để client sửa request; giữ dữ liệu chẩn đoán ở kênh nội bộ có kiểm soát. Không dùng chuỗi do người gửi cung cấp làm thông báo lỗi công khai.

## 1. Vì sao phản chiếu input trong lỗi nguy hiểm

Một lỗi validation thường có vẻ vô hại nếu chỉ nối giá trị không hợp lệ vào câu thông báo. Ví dụ, ứng dụng trả về:

~~~text
Giá trị không hợp lệ: <img src=x onerror=alert(1)>
~~~

Nếu frontend đưa thông báo này vào DOM bằng cơ chế diễn giải HTML, nội dung lỗi có thể trở thành reflected XSS. Việc response được đóng gói trong JSON không loại bỏ rủi ro: client có thể đọc trường **detail** rồi gán vào **innerHTML**. Dữ liệu đi qua JSON vẫn cần được xử lý an toàn ở điểm hiển thị cuối cùng.

Phản chiếu input còn gây ra những vấn đề khác:

- **Rò rỉ bí mật:** lỗi có thể lặp lại access token, cookie, mật khẩu, API key, thông tin cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm mà người dùng gửi nhầm.
- **Rò rỉ cấu trúc nội bộ:** thông báo từ database, parser, hệ điều hành hoặc thư viện có thể để lộ tên bảng, câu SQL, đường dẫn tuyệt đối, tên máy chủ, phiên bản phần mềm, stack trace và cấu hình.
- **Log injection:** input chứa CR/LF hoặc ký tự điều khiển có thể tạo dòng log giả, làm sai lệch sự kiện hoặc đánh lừa người vận hành.
- **Header injection:** nếu chuỗi lỗi được đưa vào header như **X-Error-Message** hoặc **Location** mà không có kiểm soát, ký tự xuống dòng có thể làm sai cấu trúc response ở những ngăn xếp xử lý không an toàn.
- **XSS ở công cụ vận hành:** dashboard, trang quản trị, giao diện dead-letter queue và công cụ hỗ trợ có thể hiển thị thông báo lỗi. Một giá trị nguy hiểm được lưu lại rồi hiển thị sau đó vẫn có thể gây stored XSS.
- **Từ chối dịch vụ và làm nhiễu:** input rất dài hoặc có cấu trúc lồng sâu làm response lỗi lớn, tăng chi phí serialize, lưu trữ và hiển thị.
- **Tiết lộ thông tin qua khác biệt lỗi:** nội dung lỗi quá chi tiết có thể giúp dò tìm tài khoản, tài nguyên, trường dữ liệu hoặc trạng thái xử lý nội bộ.

Không cần input phải là mã tấn công. Một tên tệp có chứa thông tin cá nhân, một chuỗi tìm kiếm dài hoặc payload bị lỗi định dạng cũng có thể bị lưu vào log và xuất hiện ở nơi người gửi không dự kiến.

## 2. Thiết kế hai lớp thông tin lỗi

Tách rõ thông tin dành cho client và thông tin dành cho đội vận hành.

| Kênh | Mục đích | Nội dung phù hợp |
|---|---|---|
| Error response công khai | Giúp client hiểu request bị từ chối và biết cách sửa | HTTP status, mã lỗi ổn định, thông điệp chung, tên trường đã biết, mã lỗi theo trường, request ID |
| Log và hệ thống chẩn đoán nội bộ | Hỗ trợ điều tra, khắc phục và theo dõi | Request ID, route template, loại lỗi, mã lỗi, producer/service đã xác thực, stack trace được kiểm soát khi cần |
| Dữ liệu thô phục vụ điều tra đặc biệt | Phân tích sự cố hoặc bằng chứng theo quy trình được phê duyệt | Chỉ thu thập khi có lý do rõ ràng, giới hạn quyền truy cập và thời gian lưu, che hoặc loại bỏ bí mật |

Không chuyển nguyên exception hoặc bản sao request từ kênh nội bộ sang response công khai. Cũng không mặc định rằng log nội bộ có thể lưu mọi input: log thường được sao chép sang nhiều hệ thống, có nhiều người truy cập và thời gian lưu dài. Hãy ghi các thuộc tính tối thiểu cần thiết.

Một error response tốt thường trả lời ba câu hỏi: request thất bại ở mức nào, client có thể làm gì tiếp theo, và cần cung cấp mã nào khi liên hệ hỗ trợ. Nó không cần lặp lại nội dung đầu vào đã gây lỗi.

Ví dụ response JSON an toàn:

~~~json
{
  "type": "about:blank",
  "title": "Request validation failed",
  "status": 422,
  "code": "INVALID_REQUEST",
  "requestId": "req_7Kp4m2Qx",
  "errors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT",
      "message": "Email address has an invalid format."
    }
  ]
}
~~~

Các trường **code**, **field** và **message** được tạo từ danh sách do ứng dụng định nghĩa. **requestId** được sinh ở phía server. Response không chứa giá trị email mà client đã gửi, không chứa exception message và không chứa stack trace. Nếu dùng định dạng Problem Details cho HTTP API, có thể áp dụng các trường chuẩn như **type**, **title**, **status**, **detail** và **instance**; các trường mở rộng cũng phải được tạo từ dữ liệu đã kiểm soát. Không đưa input thô vào **detail** hoặc **instance**.

## 3. Chọn mức độ chi tiết theo loại lỗi

Client cần thông tin đủ để hành động, nhưng mức độ chi tiết phải phù hợp với loại lỗi và ranh giới tin cậy.

| Tình huống | Response phù hợp | Tránh trả về |
|---|---|---|
| Sai cú pháp JSON | **400 INVALID_JSON** với thông báo request body không phải JSON hợp lệ | Đoạn JSON bị lỗi, parser exception hoặc vị trí chứa nội dung bí mật |
| Validation thất bại | **422 INVALID_REQUEST** và danh sách trường đã biết cùng mã lỗi | Giá trị không hợp lệ, toàn bộ object hoặc quy tắc nội bộ nhạy cảm |
| Thiếu xác thực | **401 AUTHENTICATION_REQUIRED** | Token đã nhận, cookie, chi tiết xác minh chữ ký |
| Không đủ quyền | **403 FORBIDDEN** hoặc response chung theo chính sách | Tên role nội bộ, policy expression, dữ liệu của tài nguyên khác |
| Không tìm thấy tài nguyên | **404 NOT_FOUND** theo chính sách công bố | Truy vấn database, đường dẫn lưu trữ, thông tin giúp dò tài nguyên riêng tư |
| File không được chấp nhận | **415 UNSUPPORTED_MEDIA_TYPE** hoặc **422 FILE_REJECTED** | Đường dẫn tạm, tên file do client gửi nếu không cần thiết, kết quả scanner nhạy cảm |
| Quá giới hạn | **413 PAYLOAD_TOO_LARGE** hoặc **429 TOO_MANY_REQUESTS** | Kích thước nội bộ, ngưỡng bảo vệ nhạy cảm hoặc trạng thái hạ tầng |
| Lỗi không dự kiến | **500 INTERNAL_ERROR** với request ID | Stack trace, câu SQL, exception message, biến môi trường hoặc cấu hình |

Mã HTTP cần phản ánh đúng ý nghĩa giao thức. Không biến mọi lỗi thành **200 OK** kèm trường **success=false**, vì client, proxy và hệ thống giám sát sẽ khó xử lý đúng. Cũng không trả **500** cho mọi lỗi validation: lỗi do client gửi thường cần status 4xx và mã lỗi ổn định.

Đối với xác thực và phân quyền, cân nhắc việc hai response khác nhau có làm lộ sự tồn tại của tài khoản hoặc tài nguyên hay không. Ví dụ, trong luồng khôi phục mật khẩu, thông báo chung có thể phù hợp hơn việc xác nhận email có đăng ký hay không. Quyết định này phải nhất quán với chính sách bảo vệ dữ liệu của dịch vụ.

## 4. Tạo thông báo lỗi từ mã và quy tắc đã định nghĩa

Không lấy trực tiếp các trường sau từ input hoặc exception để tạo response:

- Giá trị không hợp lệ, chuỗi tìm kiếm, tên header, tên tệp hoặc đoạn payload.
- **exception.message**, **str(error)**, parser diagnostic hoặc thông báo từ driver database.
- Đường dẫn file, câu lệnh SQL, lệnh shell, URL nội bộ hoặc tên bucket.
- Stack trace, tên lớp nội bộ, tên bảng, hostname, địa chỉ IP hạ tầng hoặc cấu hình.
- Token, cookie, authorization header, session ID, mật khẩu hoặc dữ liệu cá nhân.

Thay vào đó, ánh xạ lỗi nội bộ sang mã công khai và thông điệp được định nghĩa trước. Một validator có thể biết rằng trường email sai định dạng, nhưng response chỉ cần nói trường **email** có định dạng không hợp lệ. Nếu client cần phân biệt nhiều loại lỗi, dùng mã như **REQUIRED**, **INVALID_FORMAT**, **OUT_OF_RANGE** hoặc **UNSUPPORTED_VALUE**; không cần trả lại giá trị gây lỗi.

Với tên trường không được schema nhận diện, đừng phản chiếu tên khóa tùy ý. Có thể trả lỗi chung cho **body** hoặc **request**, hoặc chỉ đưa vào response những đường dẫn đã nằm trong allowlist của schema. Giới hạn số lỗi trả về để payload không bị phình lớn khi request chứa hàng nghìn trường sai.

Thông điệp công khai nên ổn định, ngắn và có thể bản địa hóa. Client có thể dựa vào mã lỗi để hiển thị nội dung phù hợp theo ngôn ngữ. Không để client phải phân tích câu chữ tự do hoặc nội dung exception để quyết định luồng xử lý.

## 5. Ví dụ middleware xử lý lỗi API

Đoạn JavaScript sau minh họa cách ánh xạ lỗi validation và lỗi không dự kiến sang response công khai. Các mã trường và mã validation phải đến từ schema do ứng dụng kiểm soát.

~~~javascript
const PUBLIC_VALIDATION_CODES = new Set([
  "REQUIRED",
  "INVALID_FORMAT",
  "OUT_OF_RANGE",
  "UNSUPPORTED_VALUE"
]);

function toPublicValidationErrors(issues) {
  return issues.slice(0, 20).map((issue) => {
    // Chỉ trả đường dẫn trường đã được schema công nhận.
    const field = knownSchemaPath(issue.path) || "body";
    const code = PUBLIC_VALIDATION_CODES.has(issue.publicCode)
      ? issue.publicCode
      : "INVALID_VALUE";

    return {
      field,
      code
    };
  });
}

function apiErrorHandler(err, req, res, next) {
  // requestId được middleware tin cậy sinh ở phía server.
  const requestId = req.context.requestId;
  const isValidationError = err instanceof RequestValidationError;

  const status = isValidationError ? 422 : 500;
  const code = isValidationError
    ? "INVALID_REQUEST"
    : "INTERNAL_ERROR";

  // Ghi metadata tối thiểu; không ghi request body hoặc err.message.
  logger.error({
    requestId,
    route: req.route ? req.route.path : "unmatched",
    method: req.method,
    errorClass: classifyErrorForLogs(err),
    code
  }, "request failed");

  const body = isValidationError
    ? {
        type: "about:blank",
        title: "Request validation failed",
        status,
        code,
        requestId,
        errors: toPublicValidationErrors(err.issues)
      }
    : {
        type: "about:blank",
        title: "Internal Server Error",
        status,
        code,
        requestId
      };

  res
    .status(status)
    .type("application/problem+json")
    .json(body);
}
~~~

Một số điều cần giữ đúng khi triển khai:

- **req.context.requestId** phải do server hoặc gateway đáng tin cậy tạo và kiểm tra. Không sao chép một header tùy ý thành request ID nếu chưa có quy tắc định dạng, độ dài và chống giả mạo.
- **knownSchemaPath** chỉ trả tên trường cố định đã biết. Không trả nguyên **issue.path**, nhất là khi đường dẫn có thể chứa khóa do client tự đặt.
- **issue.publicCode** phải được ánh xạ qua danh sách cho phép. Không đưa **issue.message**, **issue.input** hoặc object lỗi nguyên bản vào response.
- Logger trong ví dụ không nhận toàn bộ **err**. Nếu cần stack trace để điều tra lỗi bất ngờ, hãy gửi nó qua sink nội bộ có phân quyền, chính sách che bí mật và thời hạn lưu phù hợp.
- Không gửi exception message hoặc stack trace trong header response. Response body dùng serializer JSON của framework, không nối chuỗi thủ công.

Đây là ví dụ minh họa; cấu trúc middleware, kiểu lỗi và API logger cần được điều chỉnh theo framework thực tế. Nguyên tắc không đổi: chỉ các trường đã được ứng dụng kiểm soát mới được xuất hiện trong response.

## 6. Output encoding vẫn cần thiết sau khi đã tạo lỗi an toàn

Một thông điệp do ứng dụng định nghĩa vẫn có thể được đặt vào sai ngữ cảnh. Output encoding phải được thực hiện tại nơi dữ liệu được đưa ra, vì mỗi ngữ cảnh có quy tắc cú pháp riêng.

| Nơi hiển thị hoặc sử dụng | Cách xử lý |
|---|---|
| JSON API | Dùng JSON serializer của framework; không nối chuỗi để tạo JSON |
| HTML text hoặc attribute | Dùng template auto-escaping hoặc HTML encoding đúng ngữ cảnh |
| JavaScript | Tránh nhúng thông báo lỗi vào mã script; truyền dữ liệu bằng JSON an toàn và cập nhật DOM qua API phù hợp |
| URL hoặc redirect | Không đưa chuỗi lỗi vào URL; parse và allowlist đích redirect nếu có yêu cầu điều hướng |
| HTTP header | Chỉ dùng giá trị có định dạng được kiểm soát; không cho input hoặc exception text tạo header |
| SQL | Dùng parameterized query; không ghép thông báo lỗi hoặc input vào câu lệnh |
| Shell | Không đưa thông báo lỗi hoặc input vào shell command; dùng API truyền đối số cố định nếu thực sự cần chạy tiến trình |
| Log và terminal | Dùng structured logging, giới hạn độ dài và xử lý ký tự điều khiển theo định dạng đích |

| Kỹ thuật | Vai trò ở ranh giới request và error response |
|---|---|
| Input validation | Kiểm tra kiểu, độ dài, định dạng và quy tắc nghiệp vụ trước khi xử lý. Lỗi chỉ nên chỉ ra trường đã biết và mã quy tắc; không cần trả lại giá trị thất bại. |
| Canonicalization | Chuyển dữ liệu về dạng biểu diễn thống nhất theo quy tắc của protocol trước khi so sánh hoặc kiểm tra. Tránh giải mã nhiều lần và từ chối biểu diễn mơ hồ. |
| Sanitization | Biến đổi dữ liệu cho một mục đích cụ thể, chẳng hạn loại ký tự điều khiển khỏi trường log nếu chính sách cho phép. Không coi sanitization là bảo đảm chuỗi an toàn trong mọi ngữ cảnh. |
| Output encoding | Mã hóa dữ liệu tại điểm xuất theo cú pháp của đích: JSON serializer cho JSON, HTML encoding cho HTML text/attribute, và API phù hợp cho DOM. |

Validation, canonicalization và sanitization xử lý dữ liệu ở các giai đoạn khác nhau; chúng không thay thế output encoding. Một giá trị đã qua validation vẫn có thể chứa ký tự có ý nghĩa đặc biệt trong HTML hoặc JavaScript. Với error response, cách an toàn nhất là không đưa input thô vào thông điệp; nếu một nhãn trường đã được cho phép cần hiển thị, vẫn phải encode nó ở nơi tiêu thụ. JSON serializer bảo vệ cấu trúc JSON, nhưng frontend vẫn phải render chuỗi như text thay vì HTML.


Ví dụ frontend nên hiển thị nội dung lỗi bằng text:

~~~javascript
const message = responseBody.title || "Request failed";
document.querySelector("#error-message").textContent = message;
~~~

Không dùng **innerHTML** để đưa thông báo lỗi từ API vào trang:

~~~javascript
// Không an toàn: chuỗi response bị diễn giải như HTML.
document.querySelector("#error-message").innerHTML = responseBody.detail;
~~~

Ngay cả khi backend hiện chỉ gửi thông điệp tĩnh, frontend vẫn nên dùng API hiển thị text. Điều này giữ ranh giới an toàn nếu response thay đổi hoặc một dịch vụ khác trả về nội dung không đáng tin cậy trong tương lai.

JSON encoding không phải HTML encoding. Một chuỗi được serialize đúng JSON có thể trở nên nguy hiểm khi frontend đọc nó rồi chèn vào HTML. Tương tự, URL encoding không thay thế kiểm tra scheme/host, và HTML escaping không làm một lệnh shell trở nên an toàn.

## 7. Xử lý lỗi liên quan đến tệp và parser

Tệp tải lên thường chứa nhiều dữ liệu do người dùng kiểm soát: tên file, phần mở rộng, MIME type, nội dung, metadata trong tài liệu và đường dẫn được khai báo. Không phản chiếu các giá trị này trong error response.

Ví dụ, thay vì trả về:

~~~text
Không thể mở C:\uploads\customer\secret-report.xlsx: parser failed at ...
~~~

hãy trả về thông điệp ổn định:

~~~json
{
  "status": 422,
  "code": "FILE_REJECTED",
  "message": "The uploaded file could not be processed.",
  "requestId": "req_7Kp4m2Qx"
}
~~~

Ở phía server:

- Sinh tên lưu trữ riêng; không dùng tên file client làm đường dẫn vật lý.
- Kiểm tra kích thước, loại nội dung thực tế, chữ ký định dạng và cấu trúc trước khi xử lý.
- Giới hạn thời gian, bộ nhớ, số trang, số mục và độ sâu giải nén.
- Không trả đường dẫn tạm, tên thư mục nội bộ, thông báo scanner hoặc parser exception cho client.
- Nếu cần cho người dùng biết file nào bị từ chối, chỉ hiển thị nhãn an toàn đã được kiểm tra và mã hóa ở giao diện. Cân nhắc không hiển thị tên gốc nếu tên có thể chứa dữ liệu nhạy cảm.
- Ghi nhận mã lỗi, request ID và loại xử lý trong log. Tránh lưu nội dung file hoặc metadata nhạy cảm nếu không cần thiết.

Với lỗi giải mã JSON, XML, archive hoặc định dạng tài liệu, không trả lại đoạn dữ liệu lỗi. Parser diagnostic có thể chứa một phần payload hoặc thông tin nội bộ. Hãy ánh xạ về mã như **INVALID_JSON**, **UNSUPPORTED_DOCUMENT** hoặc **FILE_REJECTED**.

## 8. Log lỗi mà không sao chép bí mật

Log cần giúp nối các sự kiện thuộc cùng một request và xác định thành phần gây lỗi. Request ID do server sinh là cầu nối phù hợp giữa response và log. Client có thể gửi request ID riêng để hỗ trợ tracing, nhưng server không nên tin nó làm định danh duy nhất hoặc cho phép nó thay thế ID nội bộ.

Một log sự kiện có cấu trúc có thể ghi:

~~~json
{
  "event": "request_failed",
  "requestId": "req_7Kp4m2Qx",
  "route": "/v1/accounts/{accountId}",
  "method": "POST",
  "status": 422,
  "errorCode": "INVALID_REQUEST",
  "errorClass": "RequestValidationError"
}
~~~

Ưu tiên ghi route template thay vì URL đầy đủ để tránh lưu query string có token hoặc dữ liệu cá nhân. Không ghi Authorization, Cookie, request body, mật khẩu, access token, session ID hoặc giá trị trường nhạy cảm. Tránh dùng input tùy ý làm tên metric hoặc label vì có thể gây cardinality bùng nổ.

Nếu cần chẩn đoán một trường cụ thể, ghi tên trường từ schema, mã quy tắc thất bại và loại dữ liệu ở mức tổng quát. Chỉ thu thập giá trị mẫu khi có phê duyệt và lý do rõ ràng; phải giới hạn, che dữ liệu và kiểm soát truy cập. Hash thông thường không luôn đủ để bảo vệ dữ liệu có miền giá trị nhỏ hoặc dễ đoán.

Khi log chuỗi do bên ngoài cung cấp là thật sự cần thiết, hãy giới hạn độ dài, escape ký tự điều khiển theo định dạng log và dùng serializer có cấu trúc. Việc escape log không biến dữ liệu thành đáng tin cậy cho HTML dashboard; giao diện đọc log vẫn phải output-encode đúng ngữ cảnh.

## 9. Kiểm thử để chứng minh input không bị phản chiếu

Kiểm thử error response phải kiểm tra cả body, header, log và giao diện tiêu thụ lỗi. Chỉ kiểm tra HTTP status là chưa đủ.

Dùng các giá trị kiểm thử có dấu nhận diện duy nhất, ví dụ **REFLECT_TEST_8f2c**, để xác minh chúng không xuất hiện ngoài nơi được phép. Bộ kiểm thử nên bao gồm:

- Chuỗi có dấu nháy, dấu ngoặc, thẻ HTML, thuộc tính sự kiện và chuỗi giống JavaScript.
- CR, LF, tab, ký tự điều khiển, Unicode bất thường và chuỗi rất dài.
- JSON sai cú pháp, khóa không biết, cấu trúc lồng sâu, kiểu dữ liệu sai và trường lặp.
- Tên file, MIME type, đường dẫn giả, archive lỗi và tài liệu có metadata bất thường.
- Token, cookie hoặc chuỗi giống mật khẩu đặt trong các trường kiểm thử để kiểm tra cơ chế che dữ liệu.
- Lỗi từ database, filesystem, parser, HTTP client và tiến trình con để bảo đảm exception message không lọt ra response.
- Request không xác thực, không đủ quyền và tài nguyên không tồn tại để kiểm tra response không làm lộ thông tin nhạy cảm.

Các tiêu chí kiểm thử cụ thể:

1. Response công khai chỉ chứa status, mã lỗi, thông điệp tĩnh và trường metadata đã được cho phép.
2. Không có giá trị input, exception message, stack trace, câu SQL, đường dẫn nội bộ hoặc bí mật trong response body và header.
3. Request ID được server sinh, có định dạng và độ dài giới hạn, xuất hiện nhất quán trong response và log.
4. Số lượng validation issue và kích thước response có giới hạn.
5. Log không chứa token, cookie, mật khẩu hoặc body nhạy cảm; ký tự điều khiển không thể tạo dòng log giả.
6. Frontend hiển thị error text bằng API an toàn, không diễn giải nó như HTML hoặc JavaScript.
7. Lỗi không dự kiến trả response chung với status phù hợp; thông tin chẩn đoán chỉ nằm trong hệ thống nội bộ được kiểm soát.

Nên có kiểm thử hồi quy cho từng endpoint và từng loại lỗi. Một thay đổi nhỏ như thêm **err.message** vào response hoặc chuyển từ **textContent** sang **innerHTML** có thể phá vỡ ranh giới an toàn.

## 10. Checklist trước khi phát hành API

- [ ] Error response được xem là output không tin cậy và có chính sách thiết kế riêng.
- [ ] Không phản chiếu nguyên input, header, tên file, payload hoặc exception message.
- [ ] Mã lỗi công khai ổn định; thông điệp được định nghĩa trước và không chứa dữ liệu nhạy cảm.
- [ ] Tên trường trong validation response lấy từ schema/allowlist, không lấy từ khóa tùy ý của request.
- [ ] Lỗi không dự kiến trả thông điệp chung; stack trace và chi tiết hạ tầng chỉ ở kênh nội bộ có kiểm soát.
- [ ] Request ID được tạo ở phía server và dùng để liên kết response với log.
- [ ] Response JSON được serialize bằng thư viện; frontend dùng text API hoặc cơ chế render an toàn.
- [ ] HTML, JavaScript, URL, header, SQL, shell và log được xử lý theo đúng ngữ cảnh.
- [ ] Lỗi xử lý tệp không để lộ đường dẫn, metadata hoặc diagnostic của parser/scanner.
- [ ] Log được giới hạn, che bí mật, chống log injection và không dùng input làm metric label.
- [ ] Có kiểm thử chuỗi tấn công, input dài, Unicode, lỗi parser và lỗi từ dependency.
- [ ] Có kiểm thử xác nhận giá trị nhận diện không bị phản chiếu vào response hoặc log.

Nguyên tắc cần duy trì ở mọi endpoint là: **client nhận mã lỗi và hướng dẫn an toàn; hệ thống nội bộ nhận thông tin chẩn đoán tối thiểu cần thiết**. Khi error response không sao chép input thô, ứng dụng giảm nguy cơ XSS, injection qua hệ thống phụ và rò rỉ dữ liệu, đồng thời vẫn giúp client sửa request và đội vận hành truy vết sự cố bằng request ID.
