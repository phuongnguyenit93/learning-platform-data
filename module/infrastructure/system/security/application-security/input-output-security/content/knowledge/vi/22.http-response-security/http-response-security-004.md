# Không phản chiếu input vào header mà không kiểm tra

HTTP response header là metadata mà server gửi trước phần body để điều khiển cách trình duyệt, proxy, cache và client diễn giải response. Header có thể quyết định chuyển hướng, loại nội dung, chính sách bảo mật, cookie, cache hoặc quyền truy cập cross-origin. Khi ứng dụng phản chiếu dữ liệu do người dùng cung cấp vào header mà không kiểm tra, dữ liệu có thể làm thay đổi cấu trúc response hoặc hành vi của các thành phần nhận response.

Rủi ro điển hình là **HTTP response header injection**: dữ liệu đầu vào chứa ký tự điều khiển như CR hoặc LF làm xuất hiện ranh giới header mới, ghi đè hoặc thêm field ngoài ý muốn. Trong những hệ thống hoặc đường xử lý không an toàn, điều này có thể dẫn tới response splitting, cache poisoning, open redirect, đặt cookie ngoài dự kiến, làm sai Content-Type hoặc vô hiệu hóa một phần kiểm soát bảo mật.

Nguyên tắc là giữ tên header và cấu trúc response cố định trong mã ứng dụng. Chỉ đưa giá trị đã được kiểm tra theo đúng field vào API header của framework/server. Với các field có định dạng riêng như Location, Content-Disposition, Access-Control-Allow-Origin hoặc Set-Cookie, dùng parser, serializer hoặc API chuyên dụng; không nối chuỗi tùy ý.

## Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích cách CR/LF và control character gây HTTP response header injection.
- Phân biệt header name, header value và response body.
- Nhận diện các header nhạy cảm khi phản chiếu dữ liệu người dùng.
- Dùng API framework để đặt header với tên cố định và giá trị đã kiểm tra.
- Xử lý an toàn Location, Content-Disposition, CORS và cookie.
- Hiểu rủi ro của header lặp, proxy, cache và khác biệt parser giữa các tầng.
- Thiết kế kiểm thử cho CR/LF, ký tự điều khiển, Unicode, giá trị quá dài và input đã percent-decode.

## 1. Header là cấu trúc của response

Một HTTP response có dạng khái quát:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: 7f2a...

{"status":"ok"}
~~~

Phần trước dòng trống là status line và header fields. Phần sau dòng trống là body. CRLF được dùng để phân tách các dòng header theo cú pháp HTTP/1.1. Một giá trị header được kiểm soát bởi client không được phép tạo thêm dòng hoặc thay đổi ranh giới giữa header và body.

Một header field có cấu trúc tên và giá trị:

~~~text
Field-Name: field-value
~~~

Tên field xác định ngữ nghĩa. Giá trị có quy tắc riêng theo từng field. Ví dụ:

| Header | Vai trò | Rủi ro nếu phản chiếu input |
|---|---|---|
| Location | Chuyển hướng client | Open redirect hoặc URL ngoài policy |
| Set-Cookie | Tạo/cập nhật cookie | Đặt cookie ngoài ý muốn hoặc thay đổi thuộc tính cookie |
| Content-Type | Khai báo kiểu body | MIME confusion hoặc sai cách trình duyệt xử lý |
| Content-Disposition | Inline/download và tên file | Header injection hoặc tên file gây hiểu nhầm |
| Access-Control-Allow-Origin | Cho phép origin đọc response | Mở quyền CORS cho origin không tin cậy |
| Cache-Control | Điều khiển cache | Cache lưu response nhạy cảm ngoài ý muốn |
| Content-Security-Policy | Giới hạn nội dung được tải/thực thi | Làm yếu hoặc ghi đè chính sách bảo vệ |
| X-Frame-Options / frame-ancestors | Kiểm soát framing | Giảm bảo vệ chống clickjacking |
| Vary | Chọn biến thể response trong cache | Cache key sai hoặc rò rỉ giữa người dùng |

Tên header phải do ứng dụng quyết định. Không nhận header name từ query, form, JSON hoặc metadata không tin cậy rồi truyền thẳng vào response.

## 2. CR/LF và response header injection

CR là carriage return (U+000D); LF là line feed (U+000A). Trong HTTP/1.1, CRLF đánh dấu kết thúc một dòng. Nếu input có thể đưa CR hoặc LF vào một giá trị header, một số server, proxy hoặc thư viện cũ có thể diễn giải phần tiếp theo thành header field mới hoặc dữ liệu sau ranh giới header.

Ví dụ minh họa dữ liệu độc hại:

~~~text
download-name = report.txt
                 + CRLF
                 + Set-Cookie: injected=value
~~~

Nếu ứng dụng nối trực tiếp chuỗi này vào Content-Disposition, kết quả có thể bị diễn giải như hai field khác nhau thay vì một filename. Server hiện đại thường từ chối CR/LF trong header value, nhưng không nên dựa vào hành vi từ chối của một thư viện hoặc một proxy cụ thể làm biện pháp bảo vệ duy nhất.

### Response splitting

Response splitting là tình huống input tạo thêm ranh giới dòng hoặc header, và trong một số điều kiện có thể tạo thêm phần response mà client hoặc intermediary diễn giải riêng. Khả năng khai thác phụ thuộc server, giao thức, proxy, cách tái sử dụng kết nối và cách response được đóng khung.

Tác động có thể gồm:

- Thêm hoặc làm sai header.
- Thay đổi Location để chuyển hướng người dùng.
- Đặt cookie ngoài ý muốn.
- Làm sai Content-Type hoặc cache directive.
- Đưa response giả vào cache dùng chung.
- Gây sai lệch cách proxy và backend hiểu response.

Không phải mọi hệ thống hiện đại đều cho phép response splitting theo cùng cách; nhiều thư viện đã từ chối CR/LF. Tuy vậy, phản chiếu input vào header vẫn cần được kiểm soát vì field value có thể vi phạm grammar riêng, bị diễn giải khác nhau hoặc tạo hành vi ngoài policy ngay cả khi không thể tạo header mới.

### Vì sao chỉ xóa CR/LF là chưa đủ

Không nên âm thầm xóa CR và LF rồi sử dụng phần còn lại cho mọi field. Việc xóa có thể biến hai giá trị khác nhau thành một, làm sai tên file hoặc thay đổi nội dung mà người dùng định cung cấp. Với header nhạy cảm, hãy từ chối giá trị không hợp lệ và ghi nhận lỗi an toàn.

Cũng không nên chỉ kiểm tra chuỗi thô trước khi decode. Dữ liệu có thể chứa percent-encoding hoặc dạng escape được parser chuyển thành CR/LF sau đó. Kiểm tra phải diễn ra trên giá trị thực tế sau khi parser của giao thức xử lý đúng lớp encoding.

## 3. Không để input quyết định header name

Tên header là một phần cấu trúc response. Tránh các mẫu sau:

~~~javascript
// Không an toàn: client quyết định tên field response
response.setHeader(request.query.headerName, request.query.headerValue);
~~~

Một người gửi có thể chọn field có quyền năng khác với tính năng ban đầu, ví dụ Location, Set-Cookie, Content-Security-Policy hoặc Access-Control-Allow-Origin.

Nếu sản phẩm cần cho phép cấu hình một số metadata, nhận một lựa chọn nghiệp vụ rồi ánh xạ qua allowlist:

~~~javascript
const headerPolicies = new Map([
  ["download", setDownloadHeaders],
  ["privateNoCache", setPrivateNoCacheHeaders]
]);

const applyPolicy = headerPolicies.get(requestedMode);

if (!applyPolicy) {
  throw new Error("Unsupported response mode");
}

applyPolicy(response, validatedData);
~~~

Trong ví dụ, client chỉ chọn một policy đã được ứng dụng định nghĩa. Các hàm policy tự đặt tên header và giá trị tương ứng. Không dùng object tùy ý từ client để lặp qua key rồi gọi setHeader.

Ngay cả khi tên header đến từ cấu hình database hoặc CMS, cần xem nguồn cấu hình đó có được kiểm soát và review hay không. Dữ liệu lưu trữ không tự động trở thành cấu hình đáng tin.

## 4. Kiểm tra giá trị theo từng header field

Không có một validator chung phù hợp với mọi header. Mỗi field có grammar, semantics và tác động riêng.

Một quy trình an toàn thường gồm:

1. Parse và decode input theo định dạng nguồn.
2. Xác định field cụ thể mà ứng dụng cần đặt.
3. Validate kiểu dữ liệu, độ dài, character set và grammar của field đó.
4. Canonicalize nếu field có quy tắc chuẩn hóa.
5. Dùng API framework/server để đặt field.
6. Để framework serialize response; không tự tạo raw header block.
7. Kiểm thử response cuối cùng qua cả proxy/gateway và client.

### Control character

Với dữ liệu do người dùng kiểm soát, chính sách thường nên từ chối CR, LF, NUL, DEL và các control character không được field cho phép. HTTP field value có quy tắc riêng; một số field có thể cho phép HTAB trong grammar nhất định, nhưng không nên tự giả định. Hãy theo chuẩn của field và API được dùng.

Ví dụ validator hẹp cho một custom header chỉ chấp nhận chữ, số, dấu gạch ngang và dấu gạch dưới:

~~~javascript
function validateCorrelationLabel(value) {
  if (
    typeof value !== "string" ||
    value.length < 1 ||
    value.length > 64 ||
    !/^[A-Za-z0-9_-]+$/.test(value)
  ) {
    throw new Error("Invalid correlation label");
  }

  return value;
}

response.setHeader(
  "X-Correlation-Label",
  validateCorrelationLabel(input.label)
);
~~~

Đây là grammar ví dụ cho một custom label, không phải validator tổng quát cho mọi header. Nếu cần Unicode hoặc dấu cách, hãy định nghĩa chính xác tập ký tự được phép và cách serialize.

### Không tin header value vì nó là string

Một chuỗi có thể chứa ký tự không hợp lệ, URL ngoài policy, tên file có separator, hoặc giá trị quá dài. Kiểm tra kiểu string chỉ là bước đầu. Cần kiểm tra nội dung theo field.

Không sử dụng HTML escaping, JavaScript escaping hoặc URL encoding như cách làm sạch header value. Những phép biến đổi đó dành cho ngữ cảnh khác và không bảo đảm tuân thủ grammar của HTTP field.

## 5. Location: kiểm soát redirect đích

Location thường được dùng trong response 3xx hoặc một số response khác để chỉ URL đích. Nếu phản chiếu một URL do người dùng gửi mà không kiểm tra, endpoint có thể trở thành open redirect. Người dùng có thể bị đưa tới trang giả mạo sau khi tin tưởng domain ứng dụng.

Không dùng cách kiểm tra chuỗi như:

~~~text
if returnUrl contains "trusted.example":
    set Location to returnUrl
~~~

Tên miền tin cậy có thể xuất hiện trong userinfo, path hoặc query trong khi host thực tế là một domain khác.

### Parse và kiểm tra URL

Nếu chỉ cho phép redirect cùng origin:

~~~javascript
function validateReturnUrl(inputUrl, applicationOrigin) {
  const base = new URL(applicationOrigin);
  const target = new URL(inputUrl, base);

  if (
    target.origin !== base.origin ||
    target.username !== "" ||
    target.password !== ""
  ) {
    throw new Error("Redirect target is not allowed");
  }

  return target.href;
}

response.setHeader(
  "Location",
  validateReturnUrl(input.returnUrl, configuredApplicationOrigin)
);
~~~

Ví dụ này dùng base URL từ cấu hình server, không lấy base từ request không tin cậy. Nếu tính năng cần redirect tới đối tác, so sánh origin đã parse với allowlist canonical gồm scheme, host và port. Từ chối userinfo và scheme ngoài policy.

Nếu chỉ cần redirect nội bộ, cách đơn giản hơn là nhận một route key như account hoặc order-history rồi ánh xạ tới path cố định. Không cần nhận URL tùy ý.

### Header Location vẫn cần API đúng

Sau khi URL được xác thực, đặt nó qua API header của framework. Không nối CR/LF hoặc tạo raw response. Kiểm tra response cuối cùng để bảo đảm framework không thêm hoặc ghi đè Location từ một middleware khác.

## 6. Content-Disposition và tên file

Content-Disposition thường điều khiển trình duyệt hiển thị nội dung inline hay tải xuống, đồng thời có thể cung cấp filename. Tên file có thể đến từ upload, database hoặc dữ liệu người dùng. Không ghép tên file thô vào header:

~~~text
Content-Disposition: attachment; filename="USER_FILENAME"
~~~

Một tên file có thể chứa dấu nháy, dấu chấm phẩy, backslash, slash, CR/LF, ký tự điều khiển hoặc Unicode. Chỉ HTML-escape hoặc đặt thêm dấu nháy không bảo đảm tạo được header hợp lệ.

### Dùng helper chuyên dụng

Ưu tiên API của framework hoặc thư viện tuân thủ định dạng Content-Disposition và quy tắc filename/filename*. Helper nên xử lý:

- Quoting và escaping theo grammar parameter.
- Unicode filename theo cơ chế chuẩn, thường có filename* với encoding phù hợp.
- ASCII fallback nếu client cũ cần.
- Loại bỏ hoặc từ chối CR/LF và control character.
- Giới hạn độ dài.
- Không cho tên file quyết định path lưu trữ.

Ví dụ pseudocode:

~~~text
safeDownloadName = validateDisplayFilename(upload.originalName)

response.setContentDisposition(
    type = "attachment",
    filename = safeDownloadName
)
~~~

Tên helper tùy framework. Cần xác minh nó thực hiện encoding theo chuẩn Content-Disposition và không chỉ nối chuỗi. Nếu framework không có helper, dùng thư viện chuyên dụng đã được kiểm thử; không tự phát minh serializer header.

### Tách tên hiển thị khỏi storage key

Tên file người dùng cung cấp chỉ nên là metadata hiển thị. Tệp nên được lưu bằng storage key do server tạo, ngoài web root hoặc trong object storage với quyền truy cập được kiểm soát. Không dùng filename làm filesystem path.

Kiểm tra phần mở rộng và loại nội dung theo policy upload riêng; tên file trong header không chứng minh nội dung file an toàn. Tránh các ký tự dễ gây nhầm lẫn như bidi control hoặc dấu phân cách đường dẫn trong tên hiển thị; nếu giữ Unicode hợp lệ, hiển thị và encode bằng helper phù hợp.

## 7. Set-Cookie: không phản chiếu dữ liệu người dùng

Set-Cookie có cấu trúc riêng gồm cookie name, value và các attribute như Path, Domain, Secure, HttpOnly, SameSite, Max-Age hoặc Expires. Không tạo Set-Cookie bằng cách nối chuỗi từ input:

~~~text
Set-Cookie: session=USER_VALUE; Path=/; Secure; HttpOnly
~~~

Nếu input chứa dấu phân cách hoặc control character, nó có thể làm sai cấu trúc cookie hoặc bị server từ chối. Quan trọng hơn, không cho client quyết định tên cookie, Domain, Path, SameSite, Secure hoặc HttpOnly của session bảo mật.

Dùng cookie API của framework và cấu hình cố định:

~~~javascript
response.cookie("__Host-session", serverGeneratedSessionId, {
  path: "/",
  secure: true,
  httpOnly: true,
  sameSite: "lax"
});
~~~

serverGeneratedSessionId phải do server tạo từ nguồn ngẫu nhiên mật mã và được tra cứu/kiểm soát phía server. Không lấy session ID từ request body để đặt lại cookie. Nếu cần cookie tùy chỉnh cho sở thích người dùng, tách nó khỏi cookie xác thực và chỉ cho phép giá trị/thuộc tính trong schema hẹp.

## 8. CORS và Access-Control-Allow-Origin

Một lỗi phổ biến là phản chiếu nguyên Origin request vào Access-Control-Allow-Origin:

~~~javascript
// Không an toàn nếu không kiểm tra Origin
response.setHeader(
  "Access-Control-Allow-Origin",
  request.headers.origin
);
~~~

Origin là input từ request. Nếu server phản chiếu bất kỳ origin nào và kết hợp với Access-Control-Allow-Credentials, một website không tin cậy có thể được phép đọc response chứa dữ liệu xác thực theo quy tắc CORS.

### Allowlist origin chính xác

Parse hoặc chuẩn hóa Origin theo định dạng origin, rồi so sánh với allowlist do server quản lý:

~~~javascript
const allowedOrigins = new Set([
  "https://portal.example.com",
  "https://admin.example.com"
]);

function parseSerializedOrigin(value) {
  if (typeof value !== "string" || value === "null") {
    return null;
  }

  let parsed;
  try {
    parsed = new URL(value);
  } catch {
    return null;
  }

  if (
    parsed.origin !== value ||
    parsed.username !== "" ||
    parsed.password !== "" ||
    parsed.pathname !== "/" ||
    parsed.search !== "" ||
    parsed.hash !== ""
  ) {
    return null;
  }

  return parsed.origin;
}

const origin = parseSerializedOrigin(request.headers.origin);
response.setHeader("Vary", "Origin");

if (origin && allowedOrigins.has(origin)) {
  response.setHeader("Access-Control-Allow-Origin", origin);
  response.setHeader("Access-Control-Allow-Credentials", "true");
}
~~~

Ví dụ chỉ chấp nhận một serialized origin duy nhất, từ chối giá trị opaque null và giá trị có path/query/fragment/userinfo; danh sách allowlist đã canonicalize theo cùng quy tắc. Vary được đặt ngay cả khi origin không được phép vì response CORS phụ thuộc vào Origin. Trong triển khai thực tế, nếu middleware đã đặt Vary, hãy merge token Origin thay vì ghi đè các giá trị Vary khác. Không dùng wildcard hoặc suffix match tùy tiện. Origin gồm scheme, host và port; subdomain không tự động được tin cậy chỉ vì cùng domain gốc.

Nếu response thay đổi theo Origin, Vary: Origin giúp cache phân biệt biến thể theo origin. Cấu hình cache cũng cần bảo đảm response có credential không bị chia sẻ sai giữa người dùng. CORS không phải authorization; API vẫn phải xác thực và kiểm tra quyền.

## 9. Header tùy chỉnh và metadata từ request

Một số hệ thống muốn phản chiếu request ID, trace label hoặc correlation metadata vào response. Đây có thể là nhu cầu hợp lệ, nhưng cần giới hạn rõ:

- Tên response header phải cố định.
- Giá trị phải có schema nhỏ, giới hạn độ dài và character set.
- Nếu request ID do client gửi, xem nó là untrusted correlation input; có thể tạo request ID mới ở gateway/server.
- Không phản chiếu Authorization, Cookie, X-Forwarded-For hoặc header nội bộ.
- Không sao chép toàn bộ request headers sang response.
- Không phản chiếu header ảnh hưởng tới cache, CORS, CSP hoặc cookie.
- Ghi log correlation ID dưới dạng field có cấu trúc; không dùng header để lưu bí mật.

Ví dụ:

~~~javascript
const requestId = generateServerRequestId();

response.setHeader("X-Request-Id", requestId);
logger.info({
  event: "response_sent",
  requestId,
  route: routeName
});
~~~

Nếu cần giữ client correlation ID, xác thực format và giới hạn độ dài, nhưng vẫn nên giữ server request ID riêng để điều tra. Không để client chọn tên field hoặc dùng giá trị correlation làm quyền truy cập.

## 10. Header lặp, proxy và khác biệt giữa các tầng

HTTP cho phép một số field xuất hiện nhiều lần hoặc được gộp theo quy tắc riêng. Một số field có semantics không thể gộp tùy ý. Proxy, gateway, web server và framework có thể chuẩn hóa hoặc xử lý duplicate header khác nhau.

Các lỗi có thể xuất hiện khi:

- Backend và proxy chọn giá trị đầu/cuối khác nhau.
- Một tầng gộp header bằng dấu phẩy trong khi field không hỗ trợ list semantics đó.
- Middleware thêm header sau khi handler đã đặt giá trị.
- Proxy viết lại Location hoặc Host dựa trên forwarded header không đáng tin.
- Cache sử dụng một bộ header để tạo key, còn backend dùng bộ khác để xử lý request.
- Header hop-by-hop bị chuyển tiếp sai qua proxy.

Không phản chiếu raw header từ request vào response. Không tự xử lý duplicate bằng cách chọn giá trị đầu/cuối nếu field nhạy cảm. Dùng API framework và cấu hình proxy nhất quán; với header chỉ được có một giá trị, từ chối request có nhiều giá trị hoặc dùng quy tắc rõ ràng tại ingress.

### Forwarded và X-Forwarded-*

Các header như Forwarded, X-Forwarded-Host, X-Forwarded-Proto và X-Forwarded-For có thể được proxy tin cậy thêm vào, nhưng client cũng có thể gửi giá trị giả nếu ingress không xóa hoặc ghi đè chúng. Chỉ tin các header này khi request đến từ proxy được cấu hình rõ và chuỗi proxy được xác định.

Không dùng forwarded host do client tự khai báo để tạo Location, absolute URL, cookie Domain hoặc CORS policy. Lấy external origin từ cấu hình hoặc trusted proxy metadata đã xác minh.

## 11. Cache và security header không được điều khiển bởi input

Một số header có thể ảnh hưởng rộng tới người dùng hoặc nhiều request:

- Cache-Control quyết định response có thể được lưu và tái sử dụng hay không.
- Vary ảnh hưởng tới cách cache phân biệt response variant.
- Content-Security-Policy quyết định nguồn script, style, image và các tài nguyên khác.
- Strict-Transport-Security ảnh hưởng tới việc browser sử dụng HTTPS cho domain.
- X-Content-Type-Options ảnh hưởng tới MIME sniffing.
- Referrer-Policy ảnh hưởng tới dữ liệu referrer được gửi.
- Permissions-Policy giới hạn một số tính năng trình duyệt.

Không để query parameter hoặc profile setting tùy ý ghi đè các header này. Nếu sản phẩm có lựa chọn privacy/cache, ánh xạ enum nghiệp vụ sang một tập header cố định. Chính sách bảo mật nên được cấu hình tập trung, review và kiểm thử; không xây dựng từ chuỗi người dùng.

Đối với response chứa dữ liệu cá nhân hoặc tài khoản, cân nhắc Cache-Control: no-store hoặc policy phù hợp. Không cho input quyết định response có được cache công khai hay không.

## 12. Encoding và canonicalization cho header

Header không phải HTML, JavaScript hay URL body. Không dùng HTML entity encoding, JavaScript string escaping hoặc encodeURIComponent để thay thế kiểm tra header field.

Một số giá trị header có grammar riêng:

- Location là URI-reference/URL theo ngữ cảnh redirect.
- Content-Disposition có token và parameter encoding riêng.
- Set-Cookie có quy tắc cookie-name, cookie-value và attribute riêng.
- Access-Control-Allow-Origin là origin hoặc wildcard theo CORS semantics.
- Cache-Control là directive list có grammar.
- Content-Type là media type với parameter.

Hãy parse dữ liệu thành cấu trúc có kiểu, kiểm tra policy, rồi dùng serializer/API đúng field. Canonicalization chỉ nên thực hiện khi chuẩn của field định nghĩa cách chuẩn hóa; không tự lowercase hoặc loại ký tự trên mọi giá trị.

Nếu cần truyền Unicode trong header, dùng cơ chế chuẩn mà field và thư viện hỗ trợ. Đối với filename, dùng Content-Disposition helper hỗ trợ filename*. Đối với custom header, xác định rõ encoding và tập ký tự; không tự giả định mọi client xử lý UTF-8 giống nhau.

## 13. Ví dụ endpoint tải file an toàn

Pseudocode:

~~~text
actor = authenticate(request)
fileRecord = loadFileWithinActorScope(request.route.fileId, actor)
authorize(actor, "download", fileRecord)

downloadName = validateDisplayFilename(fileRecord.originalName)
mediaType = determineMediaTypeFromTrustedMetadata(fileRecord)

response.setHeader("Content-Type", mediaType)
response.setHeader("X-Content-Type-Options", "nosniff")
response.setContentDisposition(
    type = "attachment",
    filename = downloadName
)
response.setHeader("Cache-Control", "private, no-store")

streamFileFromServerStorage(fileRecord.storageKey, response)
~~~

Các điểm quan trọng:

- Quyền tải file được kiểm tra trên actor và bản ghi.
- Tên hiển thị được validate theo policy filename.
- Content-Type lấy từ metadata đáng tin cậy hoặc kết quả kiểm tra nội dung, không chỉ từ extension client gửi.
- Content-Disposition được tạo bằng helper chuyên dụng.
- Cache policy do server quyết định.
- Storage key do server quản lý; filename không được dùng làm đường dẫn.
- Body được stream từ vùng lưu trữ được kiểm soát.

## 14. Kiểm thử response header injection

Kiểm thử nên xác minh cả response mà application tạo và response cuối cùng sau proxy/gateway. Không chỉ kiểm tra code có gọi một validator hay không.

### Bộ input cần thử

- CR và LF riêng lẻ, cùng chuỗi CRLF.
- Percent-encoded CR/LF sau khi parser decode.
- NUL, TAB, DEL và control character khác theo policy field.
- Dấu nháy, backslash, dấu chấm phẩy và dấu phẩy trong filename.
- Unicode, ký tự kết hợp, bidi control và chuỗi rất dài.
- URL với userinfo, scheme không được phép, port lạ, host giả mạo và URL tương đối.
- Origin không nằm trong allowlist và Origin có dạng bất thường.
- Header lặp hoặc giá trị nhiều dòng từ request.
- Giá trị null, missing, array hoặc object khi schema yêu cầu string.

### Kỳ vọng kiểm thử

- Request chứa CR/LF trong field nhạy cảm bị từ chối; không âm thầm loại bỏ rồi tiếp tục.
- Response không có header ngoài dự kiến.
- Header name không thể bị client thay đổi.
- Location chỉ trỏ tới origin/path được policy cho phép.
- Content-Disposition parse được bởi browser và filename không thể thay đổi cấu trúc header.
- Cookie phiên có đúng Secure, HttpOnly, SameSite, Path và prefix theo policy.
- CORS chỉ phản hồi origin trong allowlist; credential không được bật cho origin tùy ý.
- Cache/security header không bị input ghi đè.
- Proxy và backend cho cùng kết quả với header duplicate và forwarded metadata.
- Log không ghi token, cookie hoặc raw payload chứa control character.

### Kiểm thử hồi quy

Sau khi cập nhật framework, reverse proxy, web server hoặc thư viện HTTP, chạy lại test header. Hành vi từ chối control character và xử lý duplicate có thể thay đổi theo phiên bản. Kiểm tra response thực tế trên đường đi production-like, nhưng dùng dữ liệu giả và môi trường kiểm thử.

## 15. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Nối input vào header value | CR/LF có thể làm sai cấu trúc hoặc bị diễn giải khác | Từ chối control character và dùng API header |
| Nhận header name từ client | Có thể ghi đè Location, cookie, CORS hoặc CSP | Tên field cố định hoặc mapping allowlist |
| Chỉ lọc CR/LF trên chuỗi thô | Encoding có thể tạo control sau decode | Kiểm tra giá trị sau parse/decode |
| Xóa CR/LF rồi tiếp tục | Làm thay đổi dữ liệu và che giấu input lỗi | Reject giá trị không hợp lệ |
| Tự ghép Content-Disposition | Filename có grammar và encoding riêng | Dùng helper chuẩn hỗ trợ filename/filename* |
| Phản chiếu Origin tùy ý | Có thể mở CORS cho origin không tin cậy | Allowlist origin chính xác và Vary: Origin |
| Dùng input để tạo Set-Cookie | Có thể thay cookie name/value/attributes | Cookie API và thuộc tính do server cấu hình |
| Tin X-Forwarded-Host từ mọi request | Client có thể giả metadata proxy | Chỉ tin proxy được cấu hình và xác minh |
| Sao chép request header sang response | Có thể lộ credential hoặc tạo header nguy hiểm | Chỉ phản hồi field được chọn rõ ràng |
| Để input điều khiển CSP/Cache-Control | Có thể làm yếu bảo mật hoặc rò dữ liệu qua cache | Policy tập trung và enum allowlist |
| Chỉ test handler mà không test proxy | Tầng trung gian có thể biến đổi header | Test response cuối cùng qua toàn bộ stack |

## 16. Checklist thiết kế và code review

- [ ] Tên response header được cố định trong code hoặc mapping allowlist.
- [ ] Không phản chiếu raw request header hoặc toàn bộ metadata client vào response.
- [ ] Giá trị được parse/decode trước khi kiểm tra control character.
- [ ] CR/LF, NUL và control character không được field cho phép bị từ chối.
- [ ] Không âm thầm xóa CR/LF rồi dùng giá trị đã biến đổi.
- [ ] Mỗi header value được validate theo grammar và semantics của field cụ thể.
- [ ] Location được parse và kiểm tra scheme, origin, host, port và userinfo.
- [ ] Content-Disposition dùng helper chuẩn; filename tách khỏi storage path.
- [ ] Set-Cookie dùng cookie API; session cookie có flags theo policy.
- [ ] CORS dùng allowlist origin chính xác; response thay đổi theo Origin có Vary phù hợp.
- [ ] CSP, Cache-Control, HSTS và các security header do server quản lý.
- [ ] Forwarded/X-Forwarded-* chỉ được tin từ proxy được cấu hình.
- [ ] Header duplicate và khác biệt parser giữa proxy/backend có policy rõ.
- [ ] Header/body được serialize bởi framework; không tự dựng raw response.
- [ ] Log không chứa session ID, access token, cookie hoặc raw control character.
- [ ] Có test CR/LF, encoded input, filename, redirect, CORS, cookie, cache và proxy.

## Kết luận

Không phản chiếu input vào HTTP response header mà không kiểm tra vì header là cấu trúc điều khiển hành vi của browser, proxy và cache. Giữ tên field cố định, parse/decode input trước khi validate, từ chối CR/LF và control character không được phép, rồi dùng API chuyên dụng cho từng header như Location, Content-Disposition, Set-Cookie và CORS. Không để dữ liệu người dùng ghi đè CSP, cache hoặc security policy; không tin forwarded metadata từ proxy không xác thực. Kiểm tra response cuối cùng qua toàn bộ stack và giữ authorization, output encoding cùng quản lý session độc lập với việc serialize header.
