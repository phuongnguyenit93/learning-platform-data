# Validate header value trước khi tạo response

HTTP response header là metadata điều khiển cách client, proxy, cache và trình duyệt xử lý response. Nếu ứng dụng đưa dữ liệu không tin cậy vào header mà không kiểm tra, ký tự xuống dòng có thể làm tách một header thành nhiều dòng hoặc tạo header mới. Lỗi này thường được gọi là HTTP response splitting hoặc header injection. Ngay cả khi framework hiện đại từ chối một số ký tự nguy hiểm, ứng dụng vẫn cần xác định header nào được phép tạo và giá trị nào hợp lệ với từng header.

Trong kiểm soát dữ liệu không tin cậy, validate header value phải diễn ra trước khi gọi API tạo response. Hãy giữ tên header cố định, chọn giá trị từ allowlist khi có thể, kiểm tra grammar riêng của từng header và dùng API chuyên dụng cho cookie, URL hoặc Content-Disposition. Một chuỗi không chứa CR/LF vẫn có thể nguy hiểm về mặt ngữ nghĩa nếu nó đặt redirect đến host lạ, phản chiếu Origin tùy ý hoặc thay đổi chính sách cache.

## 1. Header injection và response splitting

HTTP header được truyền dưới dạng các dòng metadata trước phần body. Kết thúc mỗi dòng header là CRLF (`\r\n`); một dòng trống phân tách header section với body. Nếu dữ liệu do người dùng kiểm soát được nối trực tiếp vào giá trị header và chứa ký tự phân cách dòng, dữ liệu có thể làm thay đổi cấu trúc response.

Ví dụ thiết kế không an toàn:

~~~js
app.get('/download', (req, res) => {
  const filename = req.query.name;
  res.setHeader('Content-Disposition', `attachment; filename="${filename}"`);
  res.send(fileBytes);
});
~~~

Nếu `filename` chứa CR/LF, hoặc dấu nháy và cú pháp tham số không được xử lý đúng, giá trị có thể làm hỏng cấu trúc header. Tùy server, framework, proxy và client, hậu quả có thể bao gồm:

- Thêm header ngoài dự kiến, chẳng hạn header điều khiển cache hoặc cookie.
- Tạo response splitting, làm phần dữ liệu sau CRLF bị hiểu thành header hoặc response khác.
- Đầu độc cache dùng chung nếu response bị phân tách hoặc cache key/metadata bị thay đổi.
- Chèn hoặc thay đổi cookie, ảnh hưởng phiên đăng nhập hoặc trạng thái người dùng.
- Tạo redirect đến đích không mong muốn nếu giá trị `Location` không được kiểm tra.
- Làm sai lệch log, monitoring hoặc cách proxy diễn giải response.

Không phải mọi header injection đều tạo được một response thứ hai trong mọi giao thức hoặc server. Tuy nhiên, chỉ cần giá trị làm sai metadata hoặc thay đổi hành vi của client đã là lỗi bảo mật và tính toàn vẹn response.

## 2. Dữ liệu nào có thể đi vào response header?

Nguồn dữ liệu không tin cậy thường không nằm ngay trong handler tạo response. Nó có thể đến từ:

- Query parameter hoặc path parameter, ví dụ tên file, tên báo cáo hoặc URL quay lại.
- Field trong form, profile, tenant setting hoặc nội dung do người dùng lưu.
- Filename và metadata của file upload.
- Giá trị từ database, cache, message queue hoặc search index.
- Header request như `Origin`, `Referer`, `User-Agent` hoặc `X-Forwarded-*`.
- Dữ liệu từ upstream service, webhook hoặc hệ thống đối tác.
- Tên hiển thị, ngôn ngữ, locale hoặc cấu hình do tenant quản lý.

Dữ liệu không trở nên đáng tin chỉ vì đã được lưu trong database hoặc nhận từ một service nội bộ. Hãy coi mọi giá trị có nguồn gốc ngoài ranh giới tin cậy là không tin cậy cho đến khi được xác thực theo mục đích sử dụng.

## 3. Phân biệt header name và header value

Tên header và giá trị header có quy tắc khác nhau. Header name phải theo cú pháp token của HTTP; không để người dùng chọn tên header tùy ý. Header name nên là hằng số trong code hoặc một lựa chọn enum đã được định nghĩa.

Không làm như sau:

~~~js
res.setHeader(req.query.headerName, req.query.headerValue);
~~~

Thay vào đó, chọn tên header cố định:

~~~js
const responseHeaders = {
  'X-Report-Format': 'csv',
  'Cache-Control': 'private, no-store'
};

for (const [name, value] of Object.entries(responseHeaders)) {
  res.setHeader(name, value);
}
~~~

Ví dụ trên dùng tên và giá trị do ứng dụng kiểm soát. Nếu giá trị có nguồn động, cần validation riêng trước khi đưa vào object. Không dùng object chứa key do người dùng cung cấp để gọi `setHeader`.

HTTP field value cũng có grammar. CR (`\r`) và LF (`\n`) không được xuất hiện bên trong field value. Các control character khác cũng nên bị từ chối đối với dữ liệu ứng dụng thông thường; nếu một header có quy tắc riêng, dùng parser/serializer chuyên dụng thay vì tự chèn ký tự điều khiển.

## 4. Reject CR/LF và control characters trước khi set header

Với giá trị văn bản thông thường, kiểm tra CR, LF, NUL và các control character trước khi truyền cho framework. Nên từ chối input vi phạm thay vì xóa CR/LF rồi tiếp tục, vì việc sửa âm thầm có thể tạo giá trị khác với điều người dùng gửi và che giấu lỗi ở tầng gọi.

Ví dụ Node.js:

~~~js
function validatePlainHeaderValue(value, maxBytes = 1024) {
  if (typeof value !== 'string') {
    throw new TypeError('Header value must be a string');
  }

  // Từ chối toàn bộ C0 controls và DEL, gồm CR, LF và TAB.
  if (/[\x00-\x1F\x7F]/.test(value)) {
    throw new Error('Header value contains control characters');
  }

  if (Buffer.byteLength(value, 'utf8') > maxBytes) {
    throw new Error('Header value is too long');
  }

  return value;
}

const label = validatePlainHeaderValue(userProvidedLabel, 120);
res.setHeader('X-Display-Label', label);
~~~

Đây là validator cho header văn bản tùy chỉnh với chính sách bảo thủ. Nó không phải validator dùng chung cho mọi header: `Location`, `Content-Disposition`, `Set-Cookie`, `Cache-Control` và CORS cần kiểm tra ngữ nghĩa riêng. Với dữ liệu Unicode, hãy xác định cách biểu diễn được header hỗ trợ; không tự đưa Unicode thô vào một header yêu cầu định dạng ASCII.

Node.js và nhiều framework hiện đại tự từ chối một số ký tự không hợp lệ trong header. Đó là lớp bảo vệ cuối, không thay thế validation ở ứng dụng. Việc dựa vào exception của runtime có thể tạo lỗi 500, log nhiễu hoặc hành vi khác nhau khi đổi framework/proxy.

## 5. Validate theo từng loại header

Không tồn tại một hàm escape duy nhất biến mọi chuỗi thành giá trị an toàn cho mọi header. Cần xác định mục đích của header và áp dụng grammar tương ứng:

| Header | Rủi ro chính | Kiểm soát phù hợp |
|---|---|---|
| `Location` | Redirect đến scheme/host/port không được phép | Parse URL, allowlist origin hoặc chỉ cho local path cùng origin |
| `Content-Disposition` | Filename làm hỏng cú pháp tham số hoặc gây path confusion | Dùng thư viện tạo header; kiểm soát filename và RFC 8187 cho Unicode |
| `Set-Cookie` | Chèn delimiter/attribute hoặc thay đổi phạm vi cookie | Dùng cookie API; kiểm soát name/value và thuộc tính cố định |
| `Content-Type` | Media type/parameter không mong muốn hoặc response sniffing | Chọn từ cấu hình server; không phản chiếu input |
| `Cache-Control` | Thay đổi chính sách cache | Dùng directive cố định hoặc enum cấu hình |
| CORS headers | Cho phép origin không tin cậy đọc response | So khớp Origin với allowlist chính xác |
| Security headers | Làm yếu CSP, HSTS hoặc chính sách bảo vệ | Giá trị do ứng dụng cấu hình; không nhận từ client |
| Header tùy chỉnh | CR/LF, control char hoặc định dạng sai | Tên cố định, grammar hẹp, giới hạn byte |

## 6. Location: chống header injection và open redirect

Header `Location` thường được dùng cho response redirect. Chỉ loại bỏ CR/LF là chưa đủ: một URL hoàn toàn hợp lệ vẫn có thể trỏ đến website lừa đảo hoặc scheme không được phép.

Nếu chỉ chuyển hướng nội bộ, ưu tiên route key hoặc local path cùng origin. Parse bằng URL API với base origin cố định do ứng dụng cấu hình, từ chối protocol-relative URL và xác nhận origin cuối cùng vẫn là origin ứng dụng.

Ví dụ:

~~~js
const APP_ORIGIN = 'https://app.example.com';

function validateLocalRedirect(raw) {
  if (typeof raw !== 'string' || !raw.startsWith('/') || raw.startsWith('//')) {
    throw new Error('Only local root-relative paths are allowed');
  }

  if (/[\x00-\x1F\x7F]/.test(raw) || raw.includes(String.fromCharCode(92))) {
    throw new Error('Invalid redirect characters');
  }

  const base = new URL(APP_ORIGIN);
  const target = new URL(raw, base);
  if (target.origin !== base.origin || target.username || target.password) {
    throw new Error('Redirect must remain on the application origin');
  }

  return target.pathname + target.search + target.hash;
}

app.get('/continue', (req, res) => {
  try {
    return res.redirect(303, validateLocalRedirect(req.query.next));
  } catch {
    return res.redirect(303, '/');
  }
});
~~~

Ví dụ dùng base origin cố định, không lấy từ `Host` hoặc `X-Forwarded-Host` chưa được xác thực. Nếu cần redirect ra website đối tác, parse URL rồi allowlist chính xác scheme, hostname và port; không dùng prefix hoặc substring matching.

## 7. Content-Disposition và filename

`Content-Disposition` thường dùng để yêu cầu trình duyệt hiển thị hoặc tải xuống tài nguyên. Filename có thể đến từ upload, tên báo cáo hoặc dữ liệu người dùng. Không ghép filename trực tiếp vào chuỗi header vì filename có thể chứa dấu nháy, dấu chấm phẩy, ký tự điều khiển hoặc ký tự Unicode.

Một số lưu ý:

- Dùng thư viện chuyên dụng để tạo `Content-Disposition`, chẳng hạn package `content-disposition` trong Node.js.
- Không dùng filename do client gửi làm đường dẫn filesystem; tạo storage name riêng do server sinh.
- Loại bỏ path component theo quy tắc của nền tảng và giới hạn độ dài filename hiển thị.
- Dùng tham số `filename*` theo RFC 8187 khi cần biểu diễn Unicode; không tự percent-encode toàn bộ header.
- Nếu cần hỗ trợ client cũ, thư viện có thể tạo thêm `filename` fallback ASCII; kiểm tra hành vi thư viện và client mục tiêu.
- Đừng coi filename là nguồn xác định Content-Type thực của file.

Ví dụ với thư viện `content-disposition`:

~~~js
import contentDisposition from 'content-disposition';

const downloadName = validateDownloadName(userRequestedName);
res.setHeader(
  'Content-Disposition',
  contentDisposition(downloadName, { type: 'attachment' })
);
~~~

`validateDownloadName` cần kiểm tra kiểu, độ dài, control characters và quy tắc tên tệp của sản phẩm. Thư viện đảm nhiệm serialization của header parameter; vẫn cần giới hạn tên, kiểm tra quyền truy cập file và dùng storage path do server quản lý.

## 8. Set-Cookie: dùng API cookie thay vì nối chuỗi

`Set-Cookie` có cú pháp riêng và mỗi cookie là một header riêng. Không ghép cookie thành một chuỗi tùy ý hoặc nối nhiều cookie bằng dấu phẩy như các header list thông thường.

Dùng API cookie của framework hoặc thư viện đã được kiểm chứng:

~~~js
res.cookie('session', sessionToken, {
  httpOnly: true,
  secure: true,
  sameSite: 'lax',
  path: '/',
  maxAge: 30 * 60 * 1000
});
~~~

Tên cookie, giá trị và thuộc tính phải được tạo theo chính sách server. Không cho người dùng quyết định `Domain`, `Path`, `SameSite`, `Secure` hoặc `HttpOnly` qua input tự do. Nếu cần domain theo tenant, chọn từ danh sách domain đã cấu hình và xác minh ranh giới domain; không phản chiếu Host header.

Cookie value phải tuân theo cookie-octet grammar hoặc được encode bằng API cookie. Tránh đặt dữ liệu nhạy cảm tùy ý trong cookie nếu không có bảo vệ phù hợp. Với session identifier, dùng token ngẫu nhiên đủ mạnh, không chứa thông tin cá nhân và có vòng đời được kiểm soát.

Nếu cần gửi nhiều cookie, gọi API cookie nhiều lần hoặc dùng API hỗ trợ mảng `Set-Cookie`. Không nối nhiều giá trị `Set-Cookie` bằng dấu phẩy; dấu phẩy có thể xuất hiện trong thuộc tính ngày hết hạn và không phải cách ghép an toàn.

## 9. CORS và các header lấy từ request

Một pattern nguy hiểm là phản chiếu nguyên `Origin` request vào `Access-Control-Allow-Origin`:

~~~js
// Không dùng cách phản chiếu tùy ý này.
res.setHeader('Access-Control-Allow-Origin', req.get('Origin'));
res.setHeader('Access-Control-Allow-Credentials', 'true');
~~~

Cách phù hợp là so khớp origin với allowlist cấu hình:

~~~js
const allowedOrigins = new Set([
  'https://app.example.com',
  'https://admin.example.com'
]);

const requestOrigin = req.get('Origin');
if (requestOrigin && allowedOrigins.has(requestOrigin)) {
  res.setHeader('Access-Control-Allow-Origin', requestOrigin);
  res.setHeader('Access-Control-Allow-Credentials', 'true');
  res.setHeader('Vary', 'Origin');
}
~~~

Trong thực tế, dùng CORS middleware có cấu hình allowlist, parse origin đúng chuẩn và xử lý preflight nhất quán. Không phản chiếu origin không được phép; không dùng `*` cùng credentials. `Origin` là dữ liệu request, không phải bằng chứng client đáng tin.

Các header `X-Forwarded-Host`, `X-Forwarded-Proto` và `Forwarded` cũng chỉ nên được tin khi request đến từ proxy được cấu hình rõ. Nếu dùng chúng để tạo absolute URL hoặc redirect, thiết lập trusted proxy chính xác và kiểm tra host theo allowlist.

## 10. Content-Type, Cache-Control và security headers

Với `Content-Type`, ưu tiên giá trị do route hoặc serializer quyết định. Không phản chiếu một `Content-Type` tùy ý từ request hoặc filename. Khi trả JSON, dùng JSON serializer và media type đã định nghĩa; khi trả file, xác định loại nội dung bằng quy trình server-side phù hợp.

Với `Cache-Control`, dùng directive do ứng dụng chọn theo loại response, ví dụ `private, no-store` cho dữ liệu nhạy cảm. Không cho input điều khiển directive như `public`, `max-age` hoặc `no-store` nếu chưa có policy. Cache policy sai có thể khiến dữ liệu cá nhân được lưu ở shared cache.

Các security headers như `Content-Security-Policy`, `Strict-Transport-Security`, `X-Content-Type-Options`, `Referrer-Policy` và `Permissions-Policy` nên được tạo từ cấu hình ứng dụng. Không để request parameter hoặc nội dung database ghi đè chúng. Với CSP động có nonce, tạo nonce ngẫu nhiên phía server và dùng cùng nonce nhất quán cho response; không nhận nonce từ client.

Không tự tạo các hop-by-hop header như `Connection`, `Keep-Alive`, `Transfer-Encoding` hoặc `Upgrade` trong ứng dụng thông thường. Proxy và HTTP server chịu trách nhiệm quản lý framing/connection; HTTP/2 và HTTP/3 còn có các giới hạn riêng đối với header connection-specific.

## 11. Header value có Unicode và encoding riêng

Không phải header nào cũng chấp nhận Unicode thô. Một số API runtime giới hạn header value ở byte Latin-1 hoặc từ chối ký tự ngoài phạm vi; giao thức cũng định nghĩa cách biểu diễn tham số không phải ASCII.

Với filename hoặc tham số cần Unicode, dùng chuẩn phù hợp như RFC 8187 `filename*` thông qua thư viện tạo header. Không tự đưa UTF-8 bytes vào header string và không percent-encode toàn bộ giá trị nếu grammar chỉ cho phép encode một parameter.

Nếu một header ứng dụng chỉ cần identifier, mã trạng thái hoặc token, chọn allowlist ASCII hẹp như `[A-Za-z0-9._-]`. Nếu cần văn bản Unicode, xác định chuẩn header/parameter hỗ trợ và dùng serializer tương ứng. Giới hạn kích thước theo byte sau encoding, không chỉ đếm ký tự.

## 12. Kiểm tra ở đâu và phản hồi lỗi thế nào?

Validation nên diễn ra ngay trước khi tạo header, gần sink, để mọi đường code đều được bảo vệ. Có thể có validation sớm ở API boundary, nhưng đừng dựa vào một lần kiểm tra ở form hoặc database.

Một quy trình tốt:

1. Xác định header name cố định trong code hoặc enum.
2. Xác định nguồn và mục đích của value.
3. Chọn grammar/serializer dành riêng cho header đó.
4. Từ chối CR/LF, control characters và giá trị vượt giới hạn.
5. Kiểm tra ngữ nghĩa: URL origin, cookie attributes, cache directives hoặc CORS origin.
6. Tạo response bằng API framework; không tự nối raw HTTP response.
7. Xử lý lỗi validation thành response 4xx phù hợp hoặc dùng giá trị mặc định an toàn đã định nghĩa.
8. Ghi log mã lỗi và request ID, không log token hoặc toàn bộ giá trị nhạy cảm.

Nếu giá trị không hợp lệ, thường nên từ chối request hoặc bỏ qua tính năng tùy chọn theo một default rõ ràng. Không xóa CR/LF rồi dùng giá trị đã biến đổi nếu điều đó có thể đổi đích redirect, filename hoặc chính sách bảo mật.

Không trả lỗi parser/runtime thô cho client. Framework có thể ném `TypeError` khi set header không hợp lệ; bắt lỗi ở middleware phù hợp, phân loại thành lỗi client hoặc lỗi nội bộ theo nguồn dữ liệu và không làm lộ stack trace.

## 13. Lỗi triển khai thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| Nối input vào header string | CR/LF có thể tạo header injection | Từ chối control characters và dùng API header |
| Chỉ dựa vào framework từ chối CR/LF | Lỗi runtime, hành vi không nhất quán hoặc header sai ngữ nghĩa vẫn lọt | Validate tại ứng dụng và theo từng header |
| Xóa CR/LF rồi tiếp tục | Che giấu input sai và có thể tạo giá trị khác ý định | Reject input vi phạm |
| Cho client chọn header name | Có thể ghi đè header bảo mật hoặc tạo header ngoài dự kiến | Dùng tên header cố định/allowlist |
| Chỉ kiểm tra CR/LF cho Location | URL hợp lệ vẫn có thể là open redirect | Parse URL và allowlist scheme/origin/port |
| Tự nối Content-Disposition filename | Dấu nháy, semicolon và Unicode làm sai grammar | Dùng thư viện tạo header theo RFC |
| Nối nhiều Set-Cookie bằng dấu phẩy | Sai semantics và có thể làm hỏng cookie | Dùng cookie API/multiple Set-Cookie fields |
| Phản chiếu Origin vào CORS response | Cho phép origin không được phép đọc response | So khớp origin chính xác với allowlist |
| Dùng Host header để tạo link tuyệt đối | Host header injection tạo link độc hại | Dùng public origin từ cấu hình tin cậy |
| Cho input thay đổi CSP/Cache-Control | Làm yếu bảo vệ hoặc cache dữ liệu nhạy cảm | Dùng policy cố định hoặc enum cấu hình |

## 14. Kiểm thử response header

Kiểm thử cần xác nhận cả việc từ chối giá trị không hợp lệ và việc tạo header đúng với giá trị hợp lệ. Đừng chỉ kiểm tra response status; hãy đọc header cuối cùng sau khi đi qua framework và proxy trong môi trường kiểm thử.

Các ca kiểm thử hữu ích:

- Giá trị chứa CR, LF, CRLF, NUL, TAB và DEL.
- Chuỗi rất dài, Unicode, ký tự ngoài Latin-1 và byte encoding không hợp lệ.
- Filename có dấu nháy, dấu chấm phẩy, dấu slash, backslash, dấu chấm cuối và ký tự Unicode.
- `Location` là local path hợp lệ, protocol-relative URL, URL absolute ngoài allowlist, userinfo và port khác.
- CORS Origin đúng allowlist, origin lạ, `null`, origin có port khác và header bị lặp.
- Cookie value có dấu phân cách, nhiều cookie, thuộc tính SameSite/Secure/HttpOnly và domain ngoài policy.
- Cache-Control và security headers không bị request parameter hoặc dữ liệu lưu trữ ghi đè.
- Kiểm tra proxy không ghép, chuẩn hóa hoặc diễn giải header khác với ứng dụng.

Với test CR/LF, xác minh ứng dụng từ chối input và không tạo thêm response header ngoài dự kiến. Không chỉ assert exception của framework; kiểm tra response thực tế và log không chứa dữ liệu điều khiển dòng.

## 15. Checklist triển khai

- [ ] Header name là hằng số hoặc enum do ứng dụng quản lý; không nhận tên header tùy ý từ client.
- [ ] Kiểm tra value trước khi gọi `setHeader`, `append`, `cookie` hoặc API tương đương.
- [ ] Từ chối CR, LF, NUL và control characters theo chính sách; không âm thầm xóa để tiếp tục.
- [ ] Đặt giới hạn độ dài theo byte cho từng header.
- [ ] Dùng grammar/serializer riêng cho `Location`, `Content-Disposition`, `Set-Cookie`, CORS và header tùy chỉnh.
- [ ] Với `Location`, parse URL và kiểm tra origin; ưu tiên route key hoặc local path cùng origin.
- [ ] Với filename, dùng thư viện Content-Disposition và tách storage filename khỏi display filename.
- [ ] Với cookie, dùng API cookie; đặt Secure, HttpOnly, SameSite, Path và Domain theo cấu hình.
- [ ] Với CORS, allowlist origin chính xác; không phản chiếu Origin tùy ý hoặc dùng wildcard cùng credentials.
- [ ] Giữ CSP, HSTS, Cache-Control và các security header trong cấu hình do server kiểm soát.
- [ ] Không tự quản lý hop-by-hop header hoặc HTTP framing trong application code.
- [ ] Kiểm thử CR/LF, control char, Unicode, header dài, URL lạ, filename đặc biệt, cookie và proxy behavior.
- [ ] Log lỗi validation và request ID có redaction; không ghi token, cookie hoặc credential.

Validate header value trước khi tạo response là kiểm soát tại điểm xuất dữ liệu. Hãy giữ header name cố định, từ chối CR/LF và control characters, sau đó kiểm tra grammar và ngữ nghĩa riêng của từng header. Dùng URL parser cho redirect, thư viện cho Content-Disposition, cookie API cho Set-Cookie và allowlist cho CORS. Cách làm này ngăn dữ liệu không tin cậy thay đổi cấu trúc hoặc chính sách của HTTP response.
