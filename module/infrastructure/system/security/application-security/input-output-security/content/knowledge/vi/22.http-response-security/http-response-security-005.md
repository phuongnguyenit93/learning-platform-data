# Response splitting và CRLF injection

HTTP response gồm status line, header section, dòng trống phân cách và message body. Nếu ứng dụng đưa dữ liệu không tin cậy vào header response bằng cách nối chuỗi, ký tự xuống dòng có thể làm thay đổi ranh giới giữa các field hoặc giữa header và body. Lỗi này thường được gọi là CRLF injection; khi attacker có thể tạo thêm response header hoặc chia một response thành nhiều phần theo cách parser tiếp theo hiểu sai, đó là response splitting.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **HTTP response security** và giải thích cách ngăn dữ liệu không tin cậy thay đổi cấu trúc response. Trọng tâm là kiểm soát header value, dùng API/framework đúng cách, kiểm tra URL và cookie theo semantics riêng, đồng bộ proxy với origin, đồng thời kiểm thử response thực tế trên wire. HTTP header không phải HTML, JavaScript hay URL component; không có một encoder chung thay thế cho validation và API tạo header an toàn.

## 1. CRLF là gì và vì sao có thể thay đổi response?

CR (Carriage Return, U+000D) và LF (Line Feed, U+000A) là hai ký tự điều khiển thường dùng để kết thúc dòng. Trong HTTP/1.1, mỗi dòng status/header được phân cách bằng CRLF; một CRLF rỗng kết thúc header section và bắt đầu body.

Một response HTTP/1.1 có cấu trúc khái quát:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Cache-Control: no-store

Nội dung phản hồi
~~~

Nếu một giá trị động được nối trực tiếp vào header và chứa CR hoặc LF, parser có thể xem phần sau là một field line mới hoặc kết thúc header section sớm. Khi đó, dữ liệu được cho là giá trị của một header lại có thể thay đổi cấu trúc response.

Percent-encoding có thể biểu diễn CR và LF dưới dạng %0D và %0A. Nếu ứng dụng decode dữ liệu trước khi đưa vào header, các byte điều khiển này có thể xuất hiện sau bước decode. Vì vậy, kiểm tra chỉ trên chuỗi thô là chưa đủ khi pipeline có bước URL/form decoding.

**Quy tắc cốt lõi: dữ liệu không tin cậy không được phép tạo CR hoặc LF trong giá trị header.** Dùng API response header của framework/server, giữ tên header cố định, kiểm tra giá trị theo semantics của field và để HTTP stack chịu trách nhiệm serialize response.

## 2. Response splitting và các tác động bảo mật

Response splitting xảy ra khi dữ liệu đầu vào làm thay đổi ranh giới response mà client hoặc intermediary nhìn thấy. Tùy giao thức, server, proxy và cache, hậu quả có thể gồm:

- **Header injection:** thêm field như Location, Set-Cookie hoặc Cache-Control ngoài ý định.
- **Response splitting:** làm parser hiểu phần dữ liệu còn lại như một phần response khác hoặc một response mới.
- **Cache poisoning:** intermediary cache lưu nội dung hoặc metadata không tương ứng với request dự kiến, sau đó phục vụ cho người dùng khác.
- **Open redirect hoặc điều hướng sai:** dữ liệu chèn vào Location làm thay đổi đích điều hướng.
- **Cookie injection:** tạo hoặc làm thay đổi cookie mà browser lưu, ảnh hưởng session hoặc trạng thái người dùng.
- **Content-type confusion:** thay đổi Content-Type hoặc các header liên quan khiến browser diễn giải body khác dự kiến.
- **Log/monitoring confusion:** hệ thống ghi log response line hoặc header bị chia dòng, làm sai lệch điều tra và cảnh báo.

Khả năng khai thác phụ thuộc stack. Nhiều HTTP server và framework hiện đại từ chối CR/LF trong header value, nhưng lớp ứng dụng vẫn có thể tạo response raw, dùng thư viện cũ, chuyển tiếp header qua proxy hoặc ghi dữ liệu ra một giao thức khác. Không được suy luận rằng một API hiện tại chặn CRLF thì mọi code path và mọi intermediary đều an toàn.

## 3. Nguồn dữ liệu thường đi vào response header

Các header response thường được tạo từ dữ liệu request, database hoặc dịch vụ khác:

| Header hoặc vị trí | Nguồn dữ liệu có thể gặp | Rủi ro |
|---|---|---|
| Location | Query parameter, route state, URL do người dùng chọn | CRLF injection, open redirect, scheme không được phép. |
| Set-Cookie | Session metadata, tên/value cookie, domain/path | Cookie injection hoặc thuộc tính cookie bị thay đổi. |
| Content-Disposition | Tên tệp upload hoặc tên tải xuống do người dùng cung cấp | Chèn field, làm hỏng filename hoặc thay đổi cách trình duyệt xử lý tệp. |
| Custom X-* header | Tenant, user label, tracing hoặc dữ liệu tích hợp | Tạo field mới hoặc ghi đè metadata. |
| Content-Type | Loại nội dung do client hoặc storage metadata khai báo | Browser diễn giải body theo loại nội dung sai. |
| Link / Refresh | URL do ứng dụng hoặc người dùng cung cấp | Điều hướng hoặc preload ngoài policy. |
| Server-Timing / tracing | Tên và mô tả span từ input | Field value injection, log/monitoring pollution. |

Ngay cả dữ liệu đã lưu trong database cũng có thể bắt nguồn từ người dùng. Không coi dữ liệu persisted là trusted khi dùng để tạo header.

## 4. Không nối chuỗi để tạo raw response

Mẫu code nguy hiểm là tự xây dựng status line hoặc header block:

~~~js
// Không an toàn: tự nối dữ liệu vào HTTP response text.
const rawResponse =
  "HTTP/1.1 302 Found\r\n" +
  "Location: " + destination + "\r\n" +
  "Content-Length: 0\r\n\r\n";
~~~

Khi destination có CR/LF sau decode hoặc biến đổi, cấu trúc response có thể bị thay đổi. Không tự tạo response HTTP bằng cách ghép chuỗi, trừ khi đang triển khai một HTTP stack chuyên dụng đã được review và tuân thủ đầy đủ giao thức.

Trong ứng dụng thông thường, dùng API của framework/server:

~~~js
res.status(302);
res.setHeader("Location", validatedLocation);
res.end();
~~~

API này giúp server quản lý serialization và từ chối một số giá trị header không hợp lệ. Tuy nhiên, nó không thay thế policy của ứng dụng: validatedLocation vẫn phải được parse, kiểm tra scheme/origin và kiểm tra CR/LF theo hợp đồng của field. Không dựa hoàn toàn vào exception của framework như lớp validation duy nhất.

## 5. Kiểm tra CR/LF và ký tự điều khiển đúng cách

Với dữ liệu được dùng trong header value, tối thiểu phải từ chối CR và LF. Có thể áp dụng policy chặt hơn với các control character khác tùy field và thư viện. HTTP field value có quy tắc riêng; một số trường hợp cho phép HTAB trong phần whitespace, nhưng ứng dụng không nên tự cho phép control character nếu không có nhu cầu rõ ràng.

Ví dụ validator đơn giản cho giá trị header do ứng dụng kiểm soát:

~~~js
function requireSafeHeaderValue(value) {
  if (typeof value !== "string") {
    throw new TypeError("Header value phải là chuỗi");
  }

  if (/[\r\n]/.test(value)) {
    throw new TypeError("Header value không được chứa CR hoặc LF");
  }

  // Policy minh họa: từ chối các C0 control và DEL.
  if (/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/.test(value)) {
    throw new TypeError("Header value chứa control character không được phép");
  }

  return value;
}
~~~

Đây là ví dụ policy cho ứng dụng, không phải parser HTTP tổng quát. Một số field có grammar cho phép HTAB ở vị trí whitespace; regex trên giữ HTAB nhưng từ chối các control khác. Cần kiểm tra quy tắc của field cụ thể và API server. Không xóa CR/LF rồi tiếp tục sử dụng nếu việc xóa có thể làm thay đổi semantics; từ chối thường rõ ràng hơn.

### 5.1. Decode trước khi kiểm tra khi hợp đồng yêu cầu decode

Nếu một giá trị đến từ query parameter, form hoặc URL component, xác định framework đã decode hay chưa. URLSearchParams thường trả về query value đã decode theo form semantics; không decode lần hai một cách tự động. Nếu ứng dụng tự nhận một encoded component, decode đúng một lần bằng decoder strict, xử lý lỗi malformed encoding rồi mới kiểm tra CR/LF.

~~~js
function decodeAndValidateHeaderInput(rawValue) {
  let decoded;
  try {
    decoded = decodeURIComponent(rawValue);
  } catch {
    throw new TypeError("Giá trị mã hóa không hợp lệ");
  }
  return requireSafeHeaderValue(decoded);
}
~~~

Hàm này chỉ phù hợp khi rawValue thật sự là một URL component chưa được decode. Không áp dụng cho giá trị đã parse bởi framework hoặc cho toàn bộ URL. Double decoding có thể biến chuỗi phần trăm còn lại thành CR/LF ở tầng sau; pipeline phải có một chủ sở hữu decode và không decode lại sau khi policy đã chạy.

### 5.2. Không thay CRLF bằng chuỗi rỗng như một biện pháp chung

Một số code cố loại bỏ CR và LF bằng replace rồi tiếp tục. Cách này có thể tạo giá trị khác với input mà người dùng gửi, làm thay đổi tên tệp, URL hoặc identifier. Nó cũng không giải quyết các vấn đề về encoding, parser khác biệt hay ký tự điều khiển khác.

Đối với header value, nên từ chối input chứa CR/LF và trả lỗi validation ổn định. Nếu nghiệp vụ cần biểu diễn xuống dòng, không dùng HTTP header cho nội dung đó; đưa nội dung vào response body với content type và output encoding phù hợp.

## 6. Xử lý từng loại header theo semantics riêng

Không phải mọi header đều chỉ cần kiểm tra CR/LF. Giá trị phải được kiểm tra theo mục đích của field.

### 6.1. Location và redirect

Location chứa URI reference. Nếu URL đến từ người dùng, cần parse bằng URL API, áp dụng allowlist scheme/origin/host và chỉ sau đó đặt vào response header. Kiểm tra CR/LF ngăn header injection; URL policy ngăn open redirect hoặc scheme không được phép.

~~~js
function validateRedirectTarget(rawTarget, requestOrigin) {
  const target = new URL(rawTarget, requestOrigin);
  const allowedOrigins = new Set([requestOrigin]);

  if (target.protocol !== "https:") {
    throw new Error("Chỉ cho phép HTTPS");
  }
  if (!allowedOrigins.has(target.origin)) {
    throw new Error("Đích redirect không được phép");
  }
  if (target.username !== "" || target.password !== "") {
    throw new Error("Không cho phép userinfo");
  }

  return target.href;
}

const locationValue = validateRedirectTarget(userProvidedTarget, req.protocol + "://" + req.get("host"));
res.setHeader("Location", requireSafeHeaderValue(locationValue));
~~~

Ví dụ này minh họa policy cùng origin và HTTPS. Trong production, không dựng trusted origin từ Host header tùy ý; lấy origin từ cấu hình tin cậy hoặc từ proxy đã được xác thực và cấu hình đúng. Nếu ứng dụng cho phép nhiều đích, dùng allowlist chính xác. Không dùng startsWith hoặc substring để kiểm tra hostname.

### 6.2. Set-Cookie

Cookie có cú pháp và thuộc tính riêng. Không tự ghép chuỗi Set-Cookie từ input:

~~~js
// Tránh tự tạo cookie header bằng nối chuỗi.
res.setHeader(
  "Set-Cookie",
  "session=" + sessionValue + "; Path=/; HttpOnly; Secure"
);
~~~

Ưu tiên cookie API của framework hoặc thư viện chuyên dụng để encode cookie value và cấu hình thuộc tính:

~~~js
res.cookie("session", sessionValue, {
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  path: "/"
});
~~~

Tên cookie và giá trị vẫn phải tuân thủ cookie grammar; không cho người dùng kiểm soát tên hoặc thuộc tính cookie. Các thuộc tính như Domain, Path, SameSite, Secure và HttpOnly nên được quyết định bởi ứng dụng. Khi tạo nhiều cookie, giữ mỗi Set-Cookie thành một field riêng; không gộp chúng bằng dấu phẩy.

### 6.3. Content-Disposition và tên tệp

Tên tệp tải xuống thường được đặt trong Content-Disposition. Không nối filename thô vào header vì tên tệp có thể chứa quote, CR/LF, dấu phân cách hoặc ký tự Unicode. Dùng thư viện tạo Content-Disposition theo RFC 6266/RFC 8187 hoặc API framework đã hỗ trợ filename* UTF-8 và fallback phù hợp.

Tên tệp nên được kiểm tra theo nghiệp vụ: giới hạn độ dài, từ chối separator/path, control character và tên đặc biệt; không dùng tên tệp do client gửi làm đường dẫn lưu trữ. Encoder cho filename không giống HTML attribute encoder hoặc URL query encoder.

### 6.4. Custom header và tracing

Tên custom header phải do ứng dụng định nghĩa cố định. Không lấy tên header từ request parameter hoặc dữ liệu tenant. Giá trị cần giới hạn độ dài, loại bỏ hoặc từ chối control character theo policy, và không chứa bí mật nếu không cần.

Với tracing metadata, dùng thư viện instrumentation thay vì tự nối trace ID hoặc span description vào raw header. Xác thực định dạng ID và giới hạn kích thước; tránh đưa nội dung người dùng vào baggage nếu không có giới hạn và chính sách bảo mật.

## 7. HTTP/1.1, HTTP/2 và HTTP/3

### 7.1. HTTP/1.1

HTTP/1.1 biểu diễn header dưới dạng các dòng văn bản kết thúc bằng CRLF. Đây là nơi CRLF injection và response splitting thường được mô tả trực tiếp. Nếu raw response chứa CR/LF trong giá trị không được kiểm soát, parser có thể diễn giải thành ranh giới field hoặc message.

HTTP server hiện đại thường kiểm tra header value trước khi serialize. Tuy nhiên, code dùng raw socket, thư viện cũ, reverse proxy hoặc gateway có thể có hành vi khác. Kiểm thử cần xác định response trên wire và cách intermediary parse nó.

### 7.2. HTTP/2 và HTTP/3

HTTP/2 và HTTP/3 truyền header dưới dạng field section nhị phân, không dùng dòng CRLF để phân tách field trên wire như HTTP/1.1. Điều này thay đổi hình thức khai thác trực tiếp nhưng không loại bỏ nhu cầu kiểm tra giá trị header. API có thể chuyển đổi request/response giữa HTTP/2/3 và HTTP/1.1; intermediary có thể serialize field thành HTTP/1.1 ở hop khác.

Vì vậy:

- Vẫn từ chối CR/LF trong giá trị header theo policy ứng dụng và API server.
- Dùng API header chuẩn, không tự tạo block protocol.
- Kiểm tra gateway/proxy khi chuyển đổi giữa HTTP versions.
- Xác minh response sau chuyển đổi không tạo field hoặc message nhập nhằng.
- Không coi việc chạy HTTP/2/3 ở edge là lý do bỏ validation nếu origin hoặc downstream dùng HTTP/1.1.

## 8. Phân biệt response splitting với request smuggling

Hai vấn đề có liên quan vì đều có thể khai thác khác biệt parser hoặc ranh giới message, nhưng không giống nhau:

| Vấn đề | Hướng dữ liệu | Trọng tâm |
|---|---|---|
| Response splitting / CRLF injection | Dữ liệu ảnh hưởng response server gửi về client/intermediary | Chèn hoặc thay đổi response header, status/body boundary. |
| Request smuggling | Request được diễn giải khác nhau giữa proxy và origin | Không thống nhất ranh giới request body hoặc message framing. |
| Log injection | Dữ liệu làm thay đổi cấu trúc dòng log | Làm sai lệch log, cảnh báo hoặc điều tra. |

Một response splitting bug có thể ảnh hưởng cache hoặc browser; request smuggling thường liên quan đến cách các tầng parse request. Không dùng thuật ngữ thay thế cho nhau trong ticket hoặc báo cáo. Cả hai đều cần kiểm thử qua toàn bộ proxy chain.

## 9. Logging và response metadata

Header value có thể chứa token, cookie, email, URL có query nhạy cảm hoặc dữ liệu cá nhân. Khi log response header:

- Redact Authorization, Set-Cookie, Cookie và token.
- Không ghi raw CR/LF hoặc control character như thể chúng là dòng log mới; dùng structured logger và escape dữ liệu theo format log.
- Giới hạn độ dài trường log và tổng event size.
- Ghi loại header và trạng thái validation thay vì toàn bộ giá trị nếu không cần.
- Không để exception chứa raw input được tự động ghi đầy đủ vào log.

Log injection khác response splitting nhưng có thể cùng bắt nguồn từ một giá trị chứa CR/LF. Kiểm soát tại boundary và encode khi xuất log giúp giữ cấu trúc log, còn header API bảo vệ response.

## 10. Xử lý lỗi an toàn

Nếu header value không hợp lệ:

1. Từ chối thao tác tạo response header.
2. Trả lỗi theo hợp đồng ứng dụng, không phản chiếu raw input vào header lỗi hoặc response body mà không encode.
3. Không fallback sang cách nối raw response.
4. Ghi log metadata đã redact, gồm route, loại field và loại validation thất bại.
5. Đảm bảo không có một phần response header đã được gửi trước khi lỗi được phát hiện nếu framework cho phép kiểm tra trước khi commit headers.

Khi headers đã được gửi xuống socket, server không thể sửa response đã commit. Vì vậy, validate và chuẩn bị toàn bộ header động trước khi bắt đầu streaming body. Nếu phát hiện lỗi sau khi headers đã commit, kết thúc response/stream theo API server; không cố chèn một response thứ hai vào cùng connection.

## 11. Kiểm thử CRLF injection và response splitting

Kiểm thử phải xác minh header do server thực sự phát ra và cách client/proxy parse response. Chỉ kiểm tra hàm validator trả về false là chưa đủ; có thể có một call site khác bỏ qua validator hoặc dùng API raw.

### 11.1. Test vector

Trong môi trường test cô lập, tạo các giá trị có:

- CR riêng, LF riêng và CRLF.
- Percent-encoded CR/LF ở nguồn URL hoặc form nếu code path decode dữ liệu.
- Double-encoded sequence để xác minh không có tầng decode thêm.
- CR/LF nằm đầu, giữa và cuối chuỗi.
- Quote, tab và control character khác theo policy của field.
- Unicode và tên tệp dài.
- URL tuyệt đối, URL tương đối, scheme lạ và hostname gần giống.

Không gửi thử nghiệm response splitting lên dịch vụ production hoặc hệ thống dùng chung. Dùng dữ liệu giả và browser/client test trong môi trường cô lập, không chứa session hoặc thông tin thật.

### 11.2. Ma trận kiểm thử

| Khu vực | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Header validator | CR, LF, CRLF trong giá trị | Bị từ chối trước khi set header. |
| Decode pipeline | %0D%0A và double-encoded variants | Decode đúng một lần theo hợp đồng; policy chạy trên giá trị đã decode. |
| Raw response | Header động từ query/database | Không xuất hiện field line ngoài danh sách dự kiến. |
| Location | Scheme lạ, external origin, userinfo và CRLF | Chỉ đích được allowlist được chấp nhận. |
| Set-Cookie | Cookie name/value có delimiter hoặc control | Cookie API xử lý đúng; không tạo thuộc tính hoặc field mới. |
| Content-Disposition | Filename có quote, Unicode, separator và CRLF | Header hợp lệ; filename không thể tạo field khác hoặc path traversal. |
| Custom header | Tên header động, value quá dài hoặc control | Tên cố định; giá trị sai bị từ chối. |
| HTTP/1.1 | Response thực tế trên wire | Header/body boundary đúng; không có response bị chia ngoài ý muốn. |
| HTTP/2/3 conversion | Response qua gateway downgrade sang HTTP/1.1 | Không xuất hiện CRLF hoặc field ambiguity sau chuyển đổi. |
| Proxy/cache | Response qua CDN/reverse proxy và cache test | Không cache nội dung hoặc metadata sai request. |
| Streaming | Lỗi header trước và sau khi commit | Không chèn response thứ hai; stream kết thúc theo server API. |
| Logging | Input chứa CR/LF và secret | Log giữ cấu trúc, redact secret và giới hạn kích thước. |

### 11.3. Regression test ở mọi call site

Tìm tất cả nơi set Location, Set-Cookie, Content-Disposition và custom header. Với mỗi nơi, xác minh:

- Tên header là hằng số hoặc allowlist.
- Giá trị được validate theo semantics của field.
- CR/LF không thể đi qua sau decode hoặc normalization.
- Framework API được dùng thay vì raw response serialization.
- Test bao phủ cả đường thành công, lỗi, redirect và response streaming.

Chạy regression test sau khi nâng cấp framework/server vì hành vi từ chối header invalid có thể thay đổi giữa phiên bản. Kiểm tra cả môi trường staging có proxy giống production.

## 12. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nối raw input vào response line | Có thể chèn field hoặc thay đổi ranh giới response. | Dùng API header của HTTP framework/server. |
| Chỉ kiểm tra CR/LF trước decode | Encoded CR/LF có thể xuất hiện sau decode. | Xác định decode boundary, decode đúng một lần rồi validate. |
| Decode nhiều lần | Có thể biến dữ liệu phần trăm thành control character ở tầng sau. | Một chủ sở hữu decode; không decode lại sau policy. |
| Xóa CR/LF rồi tiếp tục | Thay đổi dữ liệu và che giấu input không hợp lệ. | Từ chối theo policy của header value. |
| Tin framework tự chặn mọi trường hợp | Một raw API hoặc intermediary khác vẫn có thể có lỗi. | Validate ở ứng dụng và test end-to-end. |
| Dùng HTML encoding cho header | Encoder sai context, không giải quyết CRLF semantics. | Kiểm tra header grammar và dùng API chuyên dụng. |
| Tạo Set-Cookie bằng nối chuỗi | Delimiter hoặc attribute có thể bị thay đổi. | Dùng cookie API/thư viện chuyên dụng. |
| Dùng filename thô trong Content-Disposition | Header injection hoặc filename parsing sai. | Dùng builder theo RFC và validate filename. |
| Validate Location bằng prefix | Có thể chấp nhận hostname hoặc scheme không mong muốn. | Parse URL và allowlist origin chính xác. |
| Chỉ test origin trực tiếp | Bỏ sót hành vi proxy/cache hoặc protocol downgrade. | Kiểm thử qua toàn tuyến triển khai. |

## 13. Checklist thiết kế và review

1. Có nơi nào tự nối dữ liệu không tin cậy vào raw HTTP response không?
2. Tên header có cố định hoặc nằm trong allowlist do ứng dụng quản lý không?
3. Giá trị header có bị từ chối nếu chứa CR, LF hoặc control character không được phép không?
4. Nếu dữ liệu được percent-decode, validation có chạy sau đúng một lần decode không?
5. Có tầng downstream nào có thể decode hoặc normalize lại sau khi policy đã chạy không?
6. Location có được parse và kiểm tra scheme/origin/host bằng URL policy không?
7. Set-Cookie có dùng cookie API và thuộc tính do ứng dụng kiểm soát không?
8. Content-Disposition có dùng builder theo chuẩn và xử lý filename an toàn không?
9. Header động có được chuẩn bị và validate trước khi response headers commit không?
10. HTTP/2/3 downgrade hoặc proxy có được kiểm tra như một phần của pipeline không?
11. Log có escape CR/LF, redact secret và giới hạn kích thước không?
12. Regression test có kiểm tra raw response, browser/client, cache và mọi call site không?

Response splitting được ngăn chặn khi dữ liệu không thể thay đổi cấu trúc response. Hãy giữ tên header dưới quyền kiểm soát của ứng dụng, từ chối CR/LF trong giá trị, decode đúng tầng trước khi áp policy, và dùng API chuyên dụng cho redirect, cookie hay filename. Kiểm thử response thực tế qua proxy và protocol conversion để xác nhận không có field hoặc message ngoài dự kiến được tạo ra.
