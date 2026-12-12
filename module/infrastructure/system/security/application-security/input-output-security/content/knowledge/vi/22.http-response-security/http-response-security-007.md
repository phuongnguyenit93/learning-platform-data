# Xử lý lỗi thống nhất giữa JSON và HTML

Trong module SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, response lỗi là một phần của boundary bảo mật. Cùng một lỗi nghiệp vụ có thể được trả về cho browser dưới dạng HTML hoặc cho client API dưới dạng JSON. Nếu mỗi route tự xây response theo cách riêng, ứng dụng dễ để lộ stack trace, đường dẫn nội bộ, câu truy vấn, token hoặc dữ liệu người dùng; đồng thời có thể tạo XSS khi thông báo lỗi phản chiếu input vào HTML.

Thiết kế tốt bắt đầu từ một mô hình lỗi nội bộ thống nhất, sau đó chuyển mô hình đó thành representation phù hợp với client và route. HTML và JSON có thể khác cấu trúc trình bày nhưng cần giữ nhất quán về HTTP status, mã lỗi ổn định, quyền hiển thị thông tin và chính sách bảo mật. Nội dung hiển thị cho người dùng phải được tạo từ thông tin đã được chọn lọc; không đưa trực tiếp exception, request body hoặc giá trị không tin cậy vào response.

Bài học trình bày cách phân loại lỗi, thương lượng representation, xây error contract cho JSON và HTML, xử lý validation/authentication/authorization, bảo vệ response khỏi XSS và rò rỉ dữ liệu, cùng cách kiểm thử để các route không vô tình trả lỗi theo định dạng hoặc mức chi tiết sai.

## 1. Vì sao cần một chính sách lỗi thống nhất

Một ứng dụng thường có nhiều loại client:

- Browser điều hướng đến trang, gửi form hoặc tải tài nguyên HTML.
- Mobile app và frontend SPA gọi API, mong đợi JSON.
- Service nội bộ gọi API máy-máy.
- Webhook hoặc integration client nhận response tự động.
- Reverse proxy, gateway hoặc load balancer có thể tự tạo response lỗi.

Nếu controller và middleware tự xử lý exception, một lỗi có thể tạo ra các response khác nhau: route này trả status 400 kèm JSON, route khác trả trang HTML với status 200, route khác lại trả stack trace. Sự khác biệt không có chủ đích làm client khó xử lý, che khuất lỗi vận hành và tạo thêm bề mặt rò rỉ.

Một chính sách thống nhất cần bảo đảm:

1. **Phân loại lỗi một lần:** exception hoặc kết quả nghiệp vụ được ánh xạ thành loại lỗi nội bộ có kiểm soát.
2. **Giữ semantics HTTP:** status code phản ánh đúng loại kết quả, không dùng 200 cho lỗi.
3. **Chọn representation đúng:** HTML cho browser route phù hợp, JSON cho API client phù hợp.
4. **Giới hạn thông tin:** chỉ gửi mã lỗi và thông điệp công khai; chi tiết nội bộ ở log có kiểm soát.
5. **Encode theo sink:** HTML template dùng auto-escaping; JSON dùng serializer; client render field JSON bằng DOM API an toàn.
6. **Đồng nhất header:** Content-Type, Cache-Control, nosniff và các header liên quan được áp dụng cho cả success/error theo chính sách.
7. **Có thể quan sát:** log nội bộ có correlation ID và error category, không ghi secret hoặc toàn bộ payload.

“Thống nhất” nghĩa là dùng cùng chính sách và mô hình lỗi. Nó không có nghĩa HTML và JSON phải có cùng cấu trúc body.

## 2. Phân biệt lỗi nội bộ và response công khai

Không nên dùng exception message làm nội dung response trực tiếp. Exception thường chứa dữ liệu dành cho developer hoặc vận hành, ví dụ tên bảng, câu SQL, filesystem path, hostname, tên class, stack trace, ID nội bộ, token hoặc input gây lỗi.

Hãy tách ba lớp:

| Lớp | Mục đích | Ví dụ |
|---|---|---|
| Internal failure | Giữ nguyên nguyên nhân kỹ thuật để chẩn đoán | Database timeout, constraint violation, parser exception |
| Public error model | Mô tả loại lỗi theo hợp đồng sản phẩm/API | VALIDATION_FAILED, RESOURCE_NOT_FOUND |
| Client representation | Hiển thị thông tin an toàn theo HTML hoặc JSON | Trang “Thông tin chưa hợp lệ” hoặc JSON problem response |

Ví dụ, database có thể ném exception chứa tên constraint và giá trị bị trùng. Public error model chỉ cần mã DUPLICATE_RESOURCE và thông báo tổng quát như “Thông tin này đã được sử dụng”. Log nội bộ có thể ghi exception class, stack trace và correlation ID theo quyền truy cập và chính sách retention. Không đưa exception nguyên bản vào detail, HTML template hoặc header.

Một mô hình lỗi nội bộ có thể có các field:

- category: nhóm lỗi do ứng dụng định nghĩa.
- httpStatus: status code được ánh xạ.
- publicCode: mã ổn định cho client.
- publicMessageKey: key localization hoặc thông điệp công khai.
- safeFieldErrors: danh sách lỗi field đã lọc theo schema.
- correlationId: ID tra cứu log.
- cause: exception nội bộ, chỉ dùng trong server.
- retryable: thông tin retry nếu hợp đồng cần.

Không đưa cause, stack trace hoặc object request đầy đủ vào serializer response.

## 3. HTTP status là một phần của error contract

Status code cần nhất quán giữa HTML và JSON. Client có thể dựa vào status để quyết định hiển thị lỗi, yêu cầu đăng nhập lại, sửa form hoặc thử lại.

| Tình huống | Status thường phù hợp | Ghi chú |
|---|---:|---|
| Request không parse được hoặc cú pháp sai | 400 | Ví dụ JSON malformed hoặc query không hợp lệ |
| Chưa xác thực | 401 | Có thể cần challenge theo cơ chế authentication |
| Đã xác thực nhưng không được phép | 403 | Có thể dùng 404 nếu policy cần che sự tồn tại của resource |
| Resource không tồn tại | 404 | Không tiết lộ resource thuộc tenant khác |
| Method không hỗ trợ | 405 | Trả Allow phù hợp |
| Conflict trạng thái hoặc bản ghi trùng | 409 | Dùng khi request xung đột với trạng thái hiện tại |
| Validation nghiệp vụ thất bại | 400 hoặc 422 | Chọn theo API contract và giữ nhất quán |
| Request quá lớn | 413 | Không phản chiếu body |
| Media type request không hỗ trợ | 415 | Khác với Accept response negotiation |
| Không có representation được chấp nhận | 406 | Khi server không thể đáp ứng Accept theo hợp đồng |
| Rate limit | 429 | Có thể kèm Retry-After theo policy |
| Lỗi server không dự kiến | 500 | Nội dung công khai phải tổng quát |
| Service phụ thuộc tạm thời không sẵn sàng | 503 | Chỉ hướng dẫn retry khi phù hợp |

Không trả 200 rồi đặt success=false cho một request thất bại nếu hợp đồng HTTP xác định đó là lỗi. Điều này làm proxy, monitoring, cache và client xử lý sai. Ngược lại, không dùng 500 cho mọi lỗi validation hoặc authentication; status phải phản ánh semantics đã thống nhất.

Một số hệ thống chọn 400 thay vì 422 cho validation; điều quan trọng là quy ước được ghi trong API contract, áp dụng nhất quán và có test.

## 4. Chọn HTML hay JSON bằng route và Accept

Response representation cần được xác định theo hợp đồng endpoint và yêu cầu của client. Một chiến lược thông dụng:

- Route API versioned hoặc prefix /api/ trả JSON theo contract.
- Route browser page trả HTML.
- Endpoint có hỗ trợ nhiều representation dùng header Accept và content negotiation.
- Form submission của browser thường trả lại HTML form với lỗi được trình bày; một SPA gọi endpoint API sẽ nhận JSON.
- Không chọn định dạng chỉ dựa vào User-Agent hoặc việc request có body JSON.

Content-Type mô tả format của request body; Accept mô tả representation client muốn nhận. Hai header này có mục đích khác nhau. Request gửi JSON không có nghĩa response lỗi bắt buộc là JSON; quyết định phải theo hợp đồng endpoint và Accept.

Với endpoint đa representation, server cần:

1. Parse Accept theo media range và quality value, bao gồm wildcard.
2. Chọn một media type server thực sự hỗ trợ.
3. Áp dụng cùng logic cho success và error response.
4. Gửi Vary: Accept nếu representation được cache phụ thuộc Accept.
5. Trả 406 nếu không có representation nào được chấp nhận, theo hợp đồng.
6. Có fallback tối thiểu an toàn nếu lỗi xảy ra trong chính quá trình negotiation hoặc renderer.

Không nên dùng một phép kiểm tra chuỗi đơn giản kiểu Accept.includes("json") làm parser hoàn chỉnh. Cần xử lý q=0, wildcard, media type cụ thể và thứ tự ưu tiên. Với API route cố định JSON, không cần negotiation phức tạp; hãy công bố rõ response media type.

Ví dụ quyết định representation ở mức khái niệm:

```text
if route is an API route with a fixed JSON contract:
    representation = JSON
else if route is a browser page:
    representation = HTML
else:
    representation = negotiate(Accept, supportedRepresentations)

if no representation is acceptable:
    return 406 using the safest supported fallback contract
```

Không dùng query parameter do người dùng gửi như format=html để ghi đè policy ở một route nhạy cảm nếu điều đó làm thay đổi cách encode, cache hoặc quyền hiển thị.

## 5. Xây public error model trước khi render

Một mô hình lỗi công khai nên nhỏ, có schema rõ và không phụ thuộc exception class. Ví dụ:

```json
{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Request validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "detail": "Một hoặc nhiều trường chưa hợp lệ.",
  "instance": "/api/profile",
  "correlationId": "req-7f31",
  "errors": [
    {
      "field": "displayName",
      "code": "TOO_LONG",
      "message": "Tên hiển thị vượt quá độ dài cho phép."
    }
  ]
}
```

Ví dụ minh họa cấu trúc theo tinh thần Problem Details cho HTTP APIs. type, title, status, detail và instance có ý nghĩa công khai; code, correlationId và errors là extension do API contract định nghĩa. Không đưa stack trace, tên exception, SQL, nội dung header nhạy cảm hoặc giá trị input thô vào các field này.

Nguyên tắc cho public error model:

- Field names và error codes phải được chọn từ schema/allowlist server-side.
- message phải là thông điệp công khai, không lấy nguyên văn từ exception hoặc validator có thể chứa input.
- Không trả lại toàn bộ giá trị sai để client “biết nó sai ở đâu”; thường chỉ cần field và code.
- Giới hạn số lỗi, độ dài từng message và kích thước body.
- Dùng correlation ID không chứa secret, không nhúng user ID/email/token vào ID.
- Tránh expose tên class, tên bảng, tên constraint, filesystem path, hostname hoặc phiên bản thư viện.
- Localization chỉ thay message hiển thị, không thay mã lỗi ổn định mà client dùng để xử lý.

Nếu dùng application/problem+json, đặt đúng Content-Type. Nếu API có envelope riêng, định nghĩa rõ version và không trộn nhiều format tùy route.

## 6. Render cùng public error model thành JSON

JSON response phải được tạo bằng serializer chuẩn, không nối chuỗi JSON thủ công. Serializer đảm bảo cấu trúc JSON hợp lệ và xử lý quote, backslash, control characters theo grammar JSON.

Ví dụ TypeScript minh họa:

```typescript
type PublicFieldError = {
  field: "displayName" | "email";
  code: "REQUIRED" | "TOO_LONG" | "INVALID_FORMAT";
  message: string;
};

type PublicError = {
  code: string;
  title: string;
  detail: string;
  correlationId: string;
  errors?: PublicFieldError[];
};

function sendJsonError(
  response: Response,
  status: number,
  error: PublicError
): void {
  response.status(status);
  response.setHeader("Content-Type", "application/problem+json; charset=utf-8");
  response.setHeader("Cache-Control", "no-store");
  response.setHeader("X-Content-Type-Options", "nosniff");
  response.end(JSON.stringify({
    type: "about:blank",
    title: error.title,
    status,
    code: error.code,
    detail: error.detail,
    correlationId: error.correlationId,
    errors: error.errors ?? []
  }));
}
```

Đây là ví dụ minh họa; API thực tế nên dùng framework response object và serializer đã được kiểm chứng. TypeScript union giới hạn field/code giúp giảm lỗi lập trình, nhưng dữ liệu đầu vào vẫn cần được xác thực trước khi tạo PublicError.

JSON encoding chỉ bảo vệ JSON document. Nếu frontend nhận detail hoặc message rồi gán vào innerHTML, lỗi XSS vẫn xuất hiện ở client. Client nên dùng textContent, framework text interpolation hoặc component hiển thị text. Không dùng JSON serialization như một cách thay thế HTML output encoding.

## 7. Render cùng public error model thành HTML

HTML response nên dùng template do ứng dụng kiểm soát và auto-escaping được bật. Thông báo, correlation ID và field error được truyền dưới dạng model; template hiển thị chúng trong text node hoặc attribute context đúng.

Ví dụ template:

```html
<main>
  <h1>{{ error.title }}</h1>
  <p>{{ error.detail }}</p>

  {% if error.errors %}
    <ul>
      {% for item in error.errors %}
        <li>
          <strong>{{ item.fieldLabel }}</strong>
          <span>{{ item.message }}</span>
        </li>
      {% endfor %}
    </ul>
  {% endif %}

  <p>Mã tham chiếu: {{ error.correlationId }}</p>
</main>
```

Cú pháp minh họa kiểu template engine; tên biến phải đến từ public error model đã kiểm soát. Không dùng safe, raw, unescaped output hoặc helper tạo HTML từ message. Nếu cần rich content trong trang lỗi, nội dung đó phải là template tĩnh do ứng dụng quản lý, không phải exception message.

Với form validation, giữ lại những giá trị đã được xác nhận có thể hiển thị an toàn theo policy; không phản chiếu mật khẩu, token, dữ liệu thanh toán hoặc trường bí mật. Nếu cần hiển thị giá trị nhập sai để người dùng sửa, đưa raw value vào template auto-escaping đúng context và giới hạn độ dài. Không tái sử dụng HTML-encoded value đã lưu ở tầng service.

HTML error page cần có Content-Type text/html; charset=utf-8. Không trả một HTML page dưới Content-Type JSON hoặc ngược lại; browser có thể sniff và xử lý theo cách ngoài dự kiến.

## 8. Validation errors cho HTML form và JSON API

Cùng một lỗi domain có thể có hai cách trình bày.

| Thuộc tính | HTML form | JSON API |
|---|---|---|
| Representation | Trang form có summary và lỗi từng field | Object lỗi theo schema |
| Status | Thường 400 hoặc 422 theo contract | 400 hoặc 422 theo API contract |
| Field identity | Label hiển thị và liên kết tới input | Field key ổn định |
| Message | Ngôn ngữ hướng người dùng | Message công khai hoặc code để client dịch |
| Giá trị đã nhập | Chỉ giữ field được phép, render auto-escaped | Chỉ trả nếu contract cần và field không nhạy cảm |
| Điều hướng | Có thể render lại form hoặc redirect theo pattern đã định | Client tự xử lý response |

Không để mỗi controller tự tạo message khác nhau cho cùng một lỗi. Validation layer nên trả structured field errors có code; presentation layer chọn label và locale phù hợp.

Ví dụ, lỗi email sai format nên có code INVALID_FORMAT. HTML page có thể hiển thị “Địa chỉ email chưa đúng định dạng”; API có thể trả code ổn định để mobile client tự dịch. Không để validator nhúng giá trị email nguyên bản vào message nếu nó có thể chứa control character hoặc nội dung nhạy cảm.

Nếu có nhiều lỗi, giới hạn số lượng và tránh trả toàn bộ cấu trúc nội bộ của validator. Field name do server định nghĩa; không dùng key tùy ý từ request làm tên thuộc tính trong template hoặc JSON mà chưa xác minh theo schema.

## 9. Authentication và authorization errors

401 và 403 cần xử lý nhất quán nhưng không tiết lộ chi tiết không cần thiết.

- Với browser route, người dùng chưa đăng nhập có thể được chuyển đến trang đăng nhập bằng redirect đã kiểm soát. Redirect cần giữ đường quay lại theo allowlist nội bộ, không nhận URL return tùy ý.
- Với API, trả 401 theo contract và challenge phù hợp với cơ chế xác thực; không trả HTML login page cho client đang yêu cầu JSON.
- Với người dùng đã xác thực nhưng không đủ quyền, trả 403 hoặc 404 theo chính sách bảo vệ sự tồn tại của resource.
- Không tiết lộ resource thuộc tenant khác chỉ qua thông điệp “đã tồn tại nhưng bạn không được xem”.
- Không phân biệt chi tiết tài khoản tồn tại/không tồn tại trong luồng đăng nhập hoặc khôi phục mật khẩu nếu điều đó tạo account enumeration.
- Không đưa token, cookie, Authorization header hoặc session ID vào error body, redirect URL hay log không được bảo vệ.

Nếu redirect browser về login, trang login vẫn cần HTML auto-escaping và không hiển thị exception. Với API, error body vẫn là JSON ngay cả khi token hết hạn. Content negotiation không được vô tình biến lỗi authentication thành HTML page có thể bị client parse sai.

## 10. Lỗi 404, 405 và thông tin về resource

Trang 404 HTML và response 404 JSON cần dùng cùng chính sách về sự tồn tại của resource. Không phản chiếu đường dẫn tùy ý vào heading hoặc message mà không escape; đường dẫn có thể chứa ký tự điều khiển hoặc dữ liệu nhạy cảm.

- Trả message tổng quát như “Không tìm thấy tài nguyên”.
- Không đưa filesystem path hoặc route mapping nội bộ vào response.
- Với multi-tenant system, xác minh tenant scope trước khi xác định resource có tồn tại công khai hay không.
- Trả Allow cho 405 theo method thực sự được hỗ trợ.
- Không liệt kê endpoint nội bộ hoặc tên controller trong trang lỗi.
- Giữ correlation ID để support tra cứu log thay vì cung cấp stack trace cho client.

Nếu cần hiển thị slug hoặc tên resource trong HTML, dùng template auto-escaping và giới hạn độ dài. Với JSON, serializer xử lý cấu trúc nhưng client vẫn phải render field theo sink an toàn.

## 11. Lỗi server và dependency failure

500/503 là nơi dễ rò rỉ thông tin nhất vì exception gốc thường giàu chi tiết. Public response nên giữ thông điệp tổng quát và correlation ID.

Ví dụ:

```json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "detail": "Đã xảy ra lỗi. Vui lòng thử lại sau.",
  "correlationId": "req-7f31"
}
```

Không trả:

- Stack trace hoặc call stack.
- SQL query, parameter hoặc tên database object.
- Absolute path, file name nội bộ, source code hoặc template path.
- Hostname, private IP, connection string, secret hoặc token.
- Exception message từ thư viện bên thứ ba.
- Request body, cookie hoặc authorization header.
- Chi tiết cấu hình, environment variable hoặc phiên bản runtime không cần thiết.

Với dependency timeout, có thể trả 503 nếu service thực sự tạm thời không sẵn sàng. Chỉ trả Retry-After nếu có chính sách retry rõ và thời gian đó có ý nghĩa. Không khuyến khích client retry vô hạn với lỗi validation hoặc lỗi nghiệp vụ cố định.

Không biến mọi exception thành cùng một status nếu điều đó làm mất semantics quan trọng; hãy ánh xạ exception đã biết sang loại public error phù hợp. Exception không nhận diện được mới dùng fallback 500.

## 12. Error handler không được tạo thêm lỗi bảo mật

Centralized error handler là một phần của ứng dụng và cần được kiểm soát như endpoint bình thường.

- Error handler phải hoạt động ngay cả khi database, cache hoặc localization service đang lỗi.
- Không gọi dependency dễ lỗi chỉ để tạo thông báo fallback.
- Không render template động từ dữ liệu exception.
- Không serialize object exception trực tiếp.
- Không để exception thứ hai trong error handler làm lộ debug page mặc định.
- Nếu response header/body đã được gửi, không cố ghi thêm một error document thứ hai; ghi log và kết thúc connection theo framework.
- Với streaming response, xử lý lỗi sau khi headers commit theo protocol của stream; không giả vờ có thể đổi status đã gửi.
- Giới hạn kích thước danh sách lỗi và message.
- Dùng renderer fallback tối giản, có sẵn và không phụ thuộc vào nội dung request.

Nếu error page template bị lỗi, fallback có thể là HTML tĩnh tối giản cho browser route hoặc JSON tối giản cho API route. Fallback phải giữ đúng Content-Type và status nếu headers chưa commit.

## 13. Header bảo mật cho response lỗi

Response lỗi cần nhận header bảo mật như response bình thường. Không để error path bỏ qua middleware header.

| Header/chính sách | Vai trò |
|---|---|
| Content-Type | Khai báo chính xác HTML hoặc JSON media type |
| X-Content-Type-Options: nosniff | Giảm nguy cơ browser diễn giải sai media type |
| Cache-Control: no-store | Tránh lưu response có thể chứa dữ liệu xác thực/nhạy cảm |
| Vary: Accept | Báo cache representation phụ thuộc Accept |
| CSP | Hạn chế nguồn nội dung và hành vi script theo policy của ứng dụng |
| Referrer-Policy | Giới hạn thông tin referrer bị gửi ra ngoài |
| CORS headers | Áp dụng đúng origin/credentials policy cho API response lỗi |

CSP cần tương thích với trang lỗi; tránh thêm inline script hoặc style tùy tiện chỉ để hiển thị thông báo. Nếu API dùng CORS, preflight và error response cần có header nhất quán để browser client đọc được response theo policy. Không dùng Access-Control-Allow-Origin: * cùng credentials.

Không phải mọi header đều cần giống nhau cho mọi endpoint; policy phải được cấu hình theo route và loại dữ liệu. Nhưng exception path không được trở thành lối đi vòng qua security headers.

## 14. Content-Type, charset và content sniffing

Luôn trả đúng media type:

- HTML: text/html; charset=utf-8.
- JSON: application/json; charset=utf-8 hoặc application/problem+json; charset=utf-8 cho Problem Details.
- Không dùng text/plain cho JSON chỉ vì body nhìn giống text.
- Không trả HTML error page với Content-Type application/json.
- Không trả JSON string trong text/html rồi dựa vào browser tự đoán.

Dùng UTF-8 nhất quán. Nếu request có encoding không hỗ trợ, trả lỗi request theo contract và không cố decode bytes bằng charset khác để “cứu” dữ liệu. nosniff hỗ trợ browser tuân theo Content-Type; nó không thay thế việc đặt đúng header.

Nếu response có Vary: Accept, đảm bảo cache layer thực sự tôn trọng header này. Với lỗi chứa thông tin cá nhân hoặc trạng thái tài khoản, ưu tiên Cache-Control: no-store.

## 15. Logging, correlation ID và dữ liệu nhạy cảm

Response công khai nên có correlation ID ngẫu nhiên hoặc khó đoán để support có thể tìm log nội bộ. ID không nên chứa email, user ID tuần tự, session ID hoặc token. Client có thể gửi một request ID nhưng server cần xác thực format/độ dài hoặc tạo ID mới; không tin một chuỗi tùy ý từ header rồi ghi trực tiếp vào log.

Log nội bộ nên structured:

```json
{
  "event": "http_request_failed",
  "correlationId": "req-7f31",
  "route": "profile.update",
  "status": 422,
  "errorCode": "VALIDATION_FAILED",
  "exceptionType": "ValidationException"
}
```

Với lỗi server, có thể ghi stack trace vào log có kiểm soát quyền truy cập. Không đưa stack trace vào response. Tránh ghi request body, cookie, authorization header, mật khẩu, API key, payment data hoặc toàn bộ giá trị người dùng gửi.

Log injection cần được tính đến: newline, tab và control character trong field có thể tạo entry giả hoặc phá format log text. Dùng structured logger và formatter có escaping đúng; giới hạn độ dài field và redact secret trước khi ghi. Nếu log được hiển thị trên dashboard HTML, dashboard phải encode field theo HTML context. Việc log đã được JSON serialize không làm dữ liệu tự động an toàn khi hiển thị trong HTML.

## 16. Luồng xử lý lỗi tập trung

Một pipeline dễ kiểm soát có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Request vào] --> B[Route và authentication]
    B --> C[Handler / domain operation]
    C --> D{Kết quả}
    D -->|Thành công| E[Success response]
    D -->|Exception hoặc lỗi nghiệp vụ| F[Phân loại lỗi nội bộ]
    F --> G[Ánh xạ status và public error model]
    G --> H[Chọn representation theo route và Accept]
    H --> I{HTML hay JSON?}
    I -->|HTML| J[Template auto-escape]
    I -->|JSON| K[JSON serializer]
    J --> L[Security headers và no-store]
    K --> L
    L --> M[HTTP response]
    F --> N[Structured log + correlation ID]
```

Các trách nhiệm nên tách rõ:

- Exception mapper nhận exception/kết quả lỗi và tạo public error model.
- Representation selector xác định HTML/JSON theo route contract và Accept.
- HTML renderer dùng template cố định, auto-escaping.
- JSON renderer dùng serializer và schema đã định nghĩa.
- Security header middleware áp dụng cho cả success và error.
- Logger ghi thông tin nội bộ với correlation ID và redaction.
- Fallback renderer xử lý trường hợp error renderer chính thất bại.

Không để controller tự đọc exception rồi tự quyết định có trả stack trace hay không. Centralized handler giúp code review và test bao phủ dễ hơn.

## 17. Ví dụ thiết kế endpoint profile

Giả sử người dùng cập nhật hồ sơ qua browser form hoặc API.

**Browser flow:** người dùng gửi form HTML. Server parse request, xác thực CSRF và session, kiểm tra quyền, validate field. Nếu validation thất bại, server tạo PublicError có code VALIDATION_FAILED, trả status theo contract và render lại HTML form bằng template auto-escaping. Password/token không được đưa vào model render.

**API flow:** client gửi JSON tới /api/profile. Server parse JSON, xác thực token, kiểm tra quyền và validate domain. Nếu thất bại, cùng loại lỗi nội bộ được chuyển thành application/problem+json với status tương ứng. Client dùng code field để hiển thị thông báo; không lấy message đưa vào innerHTML.

**Unexpected failure:** nếu persistence layer lỗi, server log exception với correlation ID; browser nhận trang lỗi HTML tổng quát, API nhận JSON INTERNAL_ERROR. Cả hai response dùng status 500, Content-Type chính xác, no-store và security headers.

**Không phản chiếu input:** nếu display name quá dài, response chỉ nói field displayName vượt giới hạn. Không trả nguyên chuỗi dài vào response hoặc log. Nếu form cần giữ giá trị để người dùng sửa, chỉ giữ field không nhạy cảm, giới hạn kích thước và render qua auto-escaping.

## 18. Kiểm thử error response

Test cần bao phủ semantics, representation, escaping, header và thông tin rò rỉ.

### Status và contract

- Cùng một lỗi domain cho browser/API tạo status tương đương theo contract.
- Validation không trả 200.
- Authentication/authorization không bị nhầm với 500.
- Unknown exception trả 500 tổng quát.
- 405 có Allow header phù hợp.
- 429/503 chỉ có retry metadata khi policy cho phép.

### Content negotiation

- API route trả JSON khi Accept là application/json hoặc application/problem+json theo contract.
- Browser route trả HTML theo contract.
- Endpoint đa representation xử lý media range, wildcard và q-value.
- Accept không hỗ trợ dẫn tới 406 theo quy ước.
- Request Content-Type không bị dùng nhầm làm response Accept.
- Vary: Accept có mặt khi cache phụ thuộc representation.

### XSS và output encoding

- Error message có ký tự nhỏ hơn/lớn hơn, ampersand, dấu nháy, Unicode và newline vẫn hiển thị như text trong HTML.
- Không có raw/safe template path nhận exception message hoặc input.
- JSON response được parse thành object hợp lệ.
- Frontend hiển thị message bằng text API/framework interpolation; không dùng innerHTML.
- Field names và error codes chỉ thuộc allowlist.
- URL trong error page hoặc redirect được validate riêng.

### Rò rỉ thông tin

- Response không có stack trace, SQL, path, hostname, token, cookie hoặc secret.
- 404/403 không tiết lộ resource thuộc tenant khác.
- Login/recovery không làm lộ sự tồn tại của tài khoản.
- Correlation ID không chứa thông tin nhận dạng hoặc secret.
- Body lỗi bị giới hạn kích thước và không phản chiếu request body.

### Header và fallback

- Content-Type/charset chính xác cho HTML và JSON.
- X-Content-Type-Options là nosniff.
- Cache-Control no-store cho response nhạy cảm.
- CSP và CORS áp dụng đúng cho error path.
- Nếu template lỗi, fallback renderer vẫn trả body tối giản đúng media type.
- Nếu headers đã commit, handler không ghi thêm một response lỗi thứ hai.

## 19. Lỗi thiết kế thường gặp

- Dùng cùng một body cho mọi client rồi để browser tự đoán format.
- Chọn HTML/JSON bằng User-Agent hoặc Content-Type của request.
- Trả HTML login page cho API client yêu cầu JSON.
- Trả status 200 cho validation hoặc server error.
- Đưa exception message, stack trace hoặc SQL vào response.
- Phản chiếu input không tin cậy vào HTML error page.
- Dùng raw template output để hiển thị lỗi.
- JSON serialize xong rồi frontend gán message vào innerHTML.
- Không giới hạn số lượng/độ dài field errors.
- Để error handler bỏ qua security headers hoặc cache policy.
- Chỉ kiểm thử success response mà bỏ qua exception path.
- Ghi token, cookie hoặc request body nhạy cảm vào log.
- Cho error page redirect tới URL return do người dùng tùy ý cung cấp.
- Dùng một renderer phụ thuộc database/localization service có thể đang lỗi.
- Để proxy/gateway tạo error page không theo policy của ứng dụng.

## 20. Checklist thiết kế và vận hành

- [ ] Có một public error model độc lập với exception class.
- [ ] Exception và stack trace chỉ được dùng nội bộ; không serialize trực tiếp.
- [ ] Status code phản ánh đúng semantics và nhất quán giữa HTML/JSON.
- [ ] Representation được chọn theo route contract và Accept khi cần; không dựa vào User-Agent.
- [ ] Request Content-Type và response Accept được xử lý riêng.
- [ ] JSON dùng serializer và media type đúng; HTML dùng template cố định với auto-escaping.
- [ ] Validation errors dùng field/code allowlist và message công khai.
- [ ] Không phản chiếu input nhạy cảm, token, request body hoặc exception detail.
- [ ] Authentication/authorization/404 không tiết lộ trạng thái tài khoản hoặc tenant khác.
- [ ] Security headers, CSP, CORS, nosniff và cache policy áp dụng cả error path.
- [ ] Response nhạy cảm có Cache-Control no-store; representation phụ thuộc Accept có Vary.
- [ ] Correlation ID không chứa secret và được dùng để tra log.
- [ ] Log structured, có redaction, giới hạn độ dài và chống CR/LF injection.
- [ ] Error handler có fallback không phụ thuộc dịch vụ dễ lỗi.
- [ ] Có test status, negotiation, DOM escaping, JSON schema, header, leakage và renderer failure.
- [ ] API client render error message như text; không đưa JSON field vào raw HTML sink.

Xử lý lỗi thống nhất giữa JSON và HTML giúp client nhận đúng representation, còn ứng dụng giữ được một chính sách bảo mật nhất quán. Hãy phân loại lỗi thành public error model, ánh xạ status theo semantics, chọn HTML hoặc JSON theo route contract/Accept, rồi dùng template auto-escaping hoặc JSON serializer tương ứng. Giữ exception detail trong log nội bộ, giới hạn thông tin công khai, áp dụng security headers cho mọi error path và kiểm thử cả response lẫn cách browser/client sử dụng nó.
