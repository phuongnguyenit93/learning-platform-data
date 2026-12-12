# Chống JSON hijacking và response bị thông dịch sai

## Mục tiêu

JSON là định dạng trao đổi dữ liệu phổ biến giữa trình duyệt và máy chủ. Một response JSON vẫn có thể gặp rủi ro nếu endpoint trả dữ liệu nhạy cảm trong điều kiện xác thực không phù hợp, nếu response bị trình duyệt hoặc client diễn giải như JavaScript/HTML, hoặc nếu ứng dụng dùng cơ chế thực thi nội dung thay cho parser JSON. JSON hijacking là nhóm kỹ thuật lợi dụng cách trình duyệt tải và xử lý response để tìm cách truy cập dữ liệu JSON từ một origin khác. Response bị thông dịch sai còn có thể dẫn đến XSS, lộ dữ liệu hoặc lỗi xử lý khó phát hiện.

Sau bài học này, bạn có thể:

- Giải thích JSON hijacking và giới hạn của same-origin policy.
- Cấu hình response JSON với content type chính xác và chống MIME sniffing.
- Dùng cách tạo và parse JSON an toàn, tránh JSONP, `eval` và thực thi dữ liệu.
- Kết hợp xác thực, authorization, CORS, cookie và biện pháp chống CSRF theo đúng mục đích.
- Kiểm thử response bị trả sai MIME type, bị diễn giải thành script hoặc chứa dữ liệu không được phép.

## 1. JSON hijacking là gì?

JSON hijacking là cách khai thác hành vi tải nội dung từ một website khác, thường qua phần tử HTML như `<script>`, để cố truy cập dữ liệu JSON mà người dùng đã đăng nhập có quyền xem. Trong các trình duyệt và kỹ thuật lịch sử, một endpoint trả JSON có cấu trúc tương thích với JavaScript — đặc biệt là mảng ở cấp cao nhất — có thể bị tải như script. Một số kỹ thuật cũ lợi dụng việc thực thi mảng hoặc hành vi truy cập phần tử để làm lộ dữ liệu.

Same-origin policy (SOP) giới hạn việc một trang đọc dữ liệu từ origin khác thông qua các API trình duyệt. Tuy nhiên, SOP không có nghĩa là trình duyệt không thể gửi request hoặc tải mọi loại tài nguyên từ origin khác. Ví dụ, trang có thể tham chiếu một tài nguyên bằng `<script src="...">`; trình duyệt có thể tải và xử lý tài nguyên đó theo quy tắc của script, dù trang gọi không được phép đọc response như một đối tượng response thông thường.

Một kịch bản rủi ro có thể gồm:

1. Người dùng đăng nhập vào ứng dụng và trình duyệt có cookie phiên hợp lệ.
2. Người dùng mở một trang do kẻ tấn công kiểm soát trong cùng trình duyệt.
3. Trang đó cố tải endpoint JSON của ứng dụng bằng cơ chế nhúng tài nguyên cross-origin.
4. Nếu endpoint cho phép request có cookie và response có thể bị diễn giải như script theo điều kiện của trình duyệt, dữ liệu có thể bị truy cập qua một kỹ thuật khai thác phù hợp.

Các trình duyệt hiện đại đã bổ sung nhiều biện pháp giảm thiểu các kỹ thuật JSON hijacking lịch sử. Khả năng khai thác phụ thuộc cấu trúc response, cơ chế xác thực, trình duyệt và các biện pháp bảo vệ đang bật. Không nên cho rằng mọi endpoint JSON đều có thể bị hijack, nhưng cũng không nên dựa vào hành vi của một phiên bản trình duyệt cụ thể để bảo vệ dữ liệu.

## 2. Phân biệt JSON hijacking, CSRF, CORS và MIME confusion

Các khái niệm này có liên quan nhưng giải quyết những vấn đề khác nhau:

| Khái niệm | Vấn đề chính | Biện pháp liên quan |
| --- | --- | --- |
| JSON hijacking | Trang khác tìm cách khiến trình duyệt tải/diễn giải response JSON được bảo vệ bằng phiên đăng nhập | Response không thực thi, chống XSSI phù hợp, xác thực và kiểm soát truy cập |
| CSRF | Website khác khiến trình duyệt gửi request gây thay đổi trạng thái với thông tin xác thực tự động đính kèm | CSRF token, SameSite cookie, kiểm tra Origin/Referer và Fetch Metadata |
| CORS | Chính sách cho phép JavaScript ở origin khác đọc response qua các API như `fetch` | Allowlist origin, giới hạn credentials và method/header cần thiết |
| MIME confusion/sniffing | Trình duyệt hoặc client diễn giải nội dung theo loại dữ liệu khác với loại máy chủ dự định | `Content-Type` chính xác, `X-Content-Type-Options: nosniff`, parser đúng định dạng |
| XSS | Dữ liệu không tin cậy được diễn giải thành HTML/JavaScript thực thi trong trang | Output encoding theo ngữ cảnh, sanitizer khi cần và API DOM an toàn |

Không dùng một biện pháp thay thế tất cả các biện pháp còn lại. CORS không phải cơ chế chống CSRF tổng quát; CORS chủ yếu kiểm soát việc JavaScript ở origin khác được đọc response. SameSite cookie có thể giảm một số request cross-site mang cookie nhưng không thay thế authorization. `nosniff` không sửa một endpoint trả sai dữ liệu hoặc cho phép truy cập trái quyền.

## 3. Trả JSON đúng content type

### 3.1. Dùng `application/json`

Response JSON cần khai báo content type phù hợp, thường là:

```http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
```

`Content-Type` cho client biết body là JSON. `X-Content-Type-Options: nosniff` yêu cầu trình duyệt không tự suy đoán loại nội dung trong những ngữ cảnh được hỗ trợ, giúp giảm nguy cơ response bị diễn giải như một loại tài nguyên khác.

Không trả JSON API với các loại content type như `text/html`, `text/plain` hoặc `application/javascript` chỉ vì body có thể đọc được dưới dạng văn bản. Đặc biệt, không khai báo response JSON là JavaScript để tiện nhúng vào `<script>`.

### 3.2. Không dựa vào phần mở rộng hoặc nội dung để đoán loại response

Đường dẫn kết thúc bằng `.json` không tự bảo đảm response có MIME type đúng. Tương tự, một body trông giống JSON không có nghĩa trình duyệt hoặc client sẽ xử lý nó như JSON. Hãy cấu hình header ở server/framework cho đúng endpoint và xác nhận qua kiểm thử tích hợp.

Không dùng `Content-Type` do client gửi để quyết định cách trả response. Server phải xác định response type theo route và hợp đồng API. Nếu một endpoint có thể trả nhiều định dạng, mỗi nhánh phải đặt header đúng với body thực tế.

### 3.3. Xử lý lỗi cũng phải có content type nhất quán

Một lỗi phổ biến là endpoint bình thường trả JSON nhưng khi exception xảy ra lại trả trang HTML của reverse proxy hoặc framework. Client vẫn gọi `response.json()` và gặp lỗi parse, hoặc code khác vô tình đưa HTML lỗi vào DOM.

Hãy định nghĩa error response theo hợp đồng API, ví dụ JSON object có mã lỗi và thông tin phù hợp:

```json
{
  "error": {
    "code": "invalid_request",
    "message": "Request không hợp lệ"
  }
}
```

Không trả stack trace, đường dẫn nội bộ, câu truy vấn, token hoặc dữ liệu nhạy cảm trong error response. Nếu gateway hoặc proxy tạo trang lỗi riêng, cấu hình để client có thể phân biệt response đó và không coi nó là JSON hợp lệ.

## 4. Tạo và parse JSON an toàn

### 4.1. Dùng serializer chuẩn

Không tự nối chuỗi để tạo JSON. Dùng serializer của framework hoặc thư viện chuẩn để xử lý dấu nháy, dấu gạch chéo ngược, ký tự điều khiển, Unicode, số và giá trị null:

```javascript
const payload = {
  displayName: user.displayName,
  active: user.active
};

res.status(200);
res.type("application/json; charset=utf-8");
res.set("X-Content-Type-Options", "nosniff");
res.send(JSON.stringify(payload));
```

Đây là ví dụ minh họa theo phong cách Express. Trong framework thực tế, ưu tiên API JSON response có sẵn để framework serialize và đặt header nhất quán. Không ghép dấu nháy quanh giá trị và không thay JSON serializer bằng HTML escaping.

### 4.2. Dùng JSON parser, không dùng `eval`

Ở phía client, parse JSON bằng parser dành riêng cho JSON:

```javascript
const response = await fetch("/api/profile", {
  credentials: "same-origin",
  headers: { "Accept": "application/json" }
});

const contentType = response.headers.get("content-type") || "";
if (!contentType.toLowerCase().startsWith("application/json")) {
  throw new Error("Unexpected response content type");
}

if (!response.ok) {
  throw new Error("API request failed");
}

const profile = await response.json();
```

`response.json()` parse body thành dữ liệu theo quy tắc JSON. Không dùng `eval(responseText)`, `Function(responseText)` hoặc chèn body vào `<script>` để biến JSON thành JavaScript. JSON chỉ là dữ liệu; nó không cần và không nên được thực thi.

Sau khi parse, các giá trị vẫn là dữ liệu không tin cậy. Khi đưa chúng vào DOM, dùng `textContent` hoặc template auto-escape; khi tạo URL, parse và kiểm tra URL; khi dùng với SQL, bind tham số. Parse JSON thành công không đồng nghĩa nội dung hợp lệ về nghiệp vụ hoặc an toàn ở output sink khác.

## 5. Chống XSSI và response có thể bị diễn giải như script

### 5.1. XSSI là gì?

Cross-Site Script Inclusion (XSSI) là nhóm vấn đề liên quan tới việc trang ở origin khác nhúng tài nguyên script từ ứng dụng. Nếu endpoint trả nội dung có thể được diễn giải như JavaScript, trang ngoài có thể lợi dụng cơ chế tải script và các đặc tính của runtime để tìm cách truy cập dữ liệu. XSSI thường được thảo luận cùng JSON hijacking, nhưng phạm vi rộng hơn vì có thể liên quan tới các response script hoặc dữ liệu được nhúng.

Một kỹ thuật phòng vệ là thêm tiền tố chống XSSI vào response JSON nhạy cảm, ví dụ:

```text
)]}',
{"account":{"displayName":"Example"}}
```

Tiền tố này làm response không còn là cú pháp JavaScript/JSON có thể được nhúng và thực thi trực tiếp như script theo cách thông thường. Client API đáng tin cậy sẽ loại bỏ chính xác tiền tố đã định nghĩa rồi mới chuyển phần còn lại cho JSON parser. Không được loại bỏ tiền tố tùy ý hoặc áp dụng bước này cho response không thuộc hợp đồng.

### 5.2. Khi nào dùng prefix?

Prefix chống XSSI có thể hữu ích với API trả dữ liệu nhạy cảm cho trình duyệt, đặc biệt khi cần phòng vệ nhiều lớp trước kỹ thuật nhúng script. Nó cần được triển khai nhất quán ở server và client, có tài liệu rõ ràng và được kiểm thử. Nếu framework hoặc hệ thống API đã có cơ chế chống XSSI, hãy dùng theo hướng dẫn của nền tảng.

Không coi prefix là thay thế cho xác thực hoặc authorization. Một người dùng không có quyền vẫn không được nhận dữ liệu; người dùng có quyền vẫn cần nhận response qua endpoint đúng chính sách. Prefix cũng không bảo vệ các endpoint khác trả dữ liệu dưới dạng JavaScript hoặc JSONP.

### 5.3. JSON object wrapper và top-level array

Một số hệ thống bọc dữ liệu trong object cấp cao nhất thay vì trả array trực tiếp:

```json
{
  "data": [
    { "id": 1, "name": "Example" }
  ]
}
```

Wrapper object có thể giảm khả năng response bị dùng như một biểu thức array trong một số kỹ thuật lịch sử. Tuy nhiên, không nên coi wrapper là biện pháp chống hijacking duy nhất hoặc bảo đảm an toàn tuyệt đối trên mọi trình duyệt. Hãy kết hợp content type chính xác, `nosniff`, xác thực/authorization, kiểm soát CORS và prefix chống XSSI khi phù hợp.

## 6. Không dùng JSONP cho dữ liệu nhạy cảm

JSONP (JSON with Padding) trả dữ liệu dưới dạng lời gọi hàm JavaScript, ví dụ:

```javascript
callback({ "name": "Example" });
```

Trình duyệt có thể tải response JSONP qua `<script src="...">` và thực thi callback. Cơ chế này được dùng trước khi CORS phổ biến, nhưng nó biến dữ liệu response thành mã JavaScript và cho phép origin nhúng script nhận dữ liệu. Không dùng JSONP cho dữ liệu cá nhân, thông tin tài khoản hoặc response cần bảo vệ theo phiên đăng nhập.

Ưu tiên `fetch`/XMLHttpRequest với JSON và cấu hình CORS rõ ràng nếu thực sự cần truy cập cross-origin. Nếu hệ thống cũ vẫn hỗ trợ JSONP, hãy loại bỏ hoặc giới hạn nghiêm ngặt endpoint, không trả dữ liệu nhạy cảm, không cho callback tùy ý và lập kế hoạch chuyển sang API JSON chuẩn.

## 7. Xác thực, authorization và cookie

JSON hijacking không thể được giải quyết chỉ bằng header. Endpoint phải kiểm tra người gọi có quyền nhận dữ liệu cụ thể hay không:

- Yêu cầu xác thực cho dữ liệu riêng tư.
- Kiểm tra quyền đối với từng đối tượng và phạm vi tenant; không chỉ kiểm tra người dùng đã đăng nhập.
- Chỉ trả các trường API được phép; tránh serialize toàn bộ đối tượng nội bộ.
- Không dựa vào việc URL khó đoán hoặc ID ngẫu nhiên để thay authorization.
- Dùng cookie phiên có `Secure`, `HttpOnly` và cấu hình `SameSite` phù hợp với luồng ứng dụng.

`HttpOnly` ngăn JavaScript đọc cookie qua API như `document.cookie`, nhưng trình duyệt vẫn có thể tự gửi cookie trong những request phù hợp. `SameSite` kiểm soát một số cách cookie được gửi trong ngữ cảnh cross-site; `Lax` hoặc `Strict` thường giảm việc gửi cookie trong các tình huống cross-site, còn `None` cần `Secure` và phải có lý do nghiệp vụ. Cần kiểm thử luồng đăng nhập, callback và tích hợp trước khi chọn chính sách.

Đừng xem `SameSite` là thay thế cho authorization hoặc CSRF protection. Nó là một lớp giảm rủi ro dựa trên cách trình duyệt gửi cookie.

## 8. CORS và kiểm soát truy cập cross-origin

CORS cho phép server chỉ định origin nào được JavaScript đọc response. Nếu API không cần truy cập cross-origin, không bật CORS rộng. Nếu cần, chỉ cho phép các origin được tin cậy và những method/header thực sự cần.

Ví dụ response cho một origin được cho phép:

```http
Access-Control-Allow-Origin: https://portal.example
Access-Control-Allow-Credentials: true
Vary: Origin
```

Khi dùng credentials, không đặt `Access-Control-Allow-Origin: *`. Phải phản hồi bằng origin cụ thể đã được xác thực qua allowlist và cân nhắc `Vary: Origin` khi response thay đổi theo Origin. Không phản chiếu giá trị `Origin` bất kỳ từ request mà không kiểm tra.

CORS không phải authorization: nó không quyết định người dùng có quyền xem bản ghi. CORS cũng không ngăn mọi request cross-origin được gửi; nó chủ yếu quyết định script ở origin khác có thể đọc response qua cơ chế bị CORS kiểm soát hay không. Một form hoặc một số request đơn giản vẫn có thể gửi tới server, vì vậy thao tác thay đổi trạng thái cần CSRF protection riêng.

## 9. Chống CSRF cho API dùng cookie

Nếu endpoint thay đổi trạng thái và dùng cookie phiên, hãy áp dụng CSRF protection phù hợp. Các biện pháp thường phối hợp:

- CSRF token gắn với phiên hoặc cơ chế token được framework hỗ trợ.
- Kiểm tra `Origin` và, khi cần, `Referer` theo allowlist origin chính xác.
- Dùng Fetch Metadata như `Sec-Fetch-Site` để nhận diện request cross-site và áp dụng chính sách phù hợp.
- Cấu hình `SameSite` cho cookie phiên.
- Không dùng `GET` cho thao tác thay đổi trạng thái.
- Yêu cầu custom header hoặc content type không đơn giản khi phù hợp, nhưng không coi riêng điều này là đủ nếu endpoint chấp nhận các dạng request khác.

Custom header có thể khiến request cross-origin cần preflight CORS, nhưng server phải cấu hình CORS đúng và không cho phép origin tùy ý. CSRF token vẫn là lựa chọn phổ biến và rõ ràng với ứng dụng dùng cookie. JSON hijacking tập trung vào việc đọc/diễn giải response; CSRF tập trung vào việc giả mạo request có tác động. Một API có thể cần cả hai nhóm biện pháp.

## 10. Tránh response bị diễn giải sai

Các tình huống sau cần được rà soát:

| Tình huống | Rủi ro | Cách xử lý |
| --- | --- | --- |
| JSON trả với `text/html` | Trình duyệt có thể xử lý như HTML trong một số ngữ cảnh | Đặt `application/json`; dùng `nosniff` |
| JSON trả với JavaScript MIME type | Có thể bị tải như script trong cơ chế nhúng phù hợp | Không dùng MIME type script; cân nhắc XSSI prefix |
| API trả HTML error page | Client mong JSON có thể parse sai hoặc đưa HTML vào DOM | Chuẩn hóa error response và kiểm tra status/content type |
| Client dùng `eval` để parse | JSON trở thành mã có thể thực thi | Dùng JSON parser chuẩn |
| JSONP callback | Response được thực thi như script tại origin nhúng | Loại bỏ JSONP cho dữ liệu nhạy cảm |
| Proxy thay đổi content type | Response không còn đúng hợp đồng API | Kiểm tra header tại biên và trong integration test |
| API trả toàn bộ ORM object | Lộ trường nội bộ hoặc bí mật | Dùng response DTO/schema allowlist |

`X-Content-Type-Options: nosniff` là lớp bảo vệ hữu ích, nhưng không thay thế việc đặt `Content-Type` chính xác. Nó cũng không làm cho nội dung HTML độc hại an toàn nếu endpoint được chủ động phục vụ dưới `text/html`.

## 11. Ví dụ thiết kế endpoint JSON an toàn

Giả sử endpoint `/api/profile` trả thông tin hồ sơ riêng tư. Một thiết kế phù hợp có thể gồm:

**Server:**

```text
authenticate session
authorize current user to read the requested profile
select only fields allowed by the profile response schema
serialize using the framework JSON serializer
set Content-Type: application/json; charset=utf-8
set X-Content-Type-Options: nosniff
optionally prepend the documented XSSI prefix for sensitive browser APIs
return the response
```

**Client:**

```javascript
const response = await fetch("/api/profile", {
  credentials: "same-origin",
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Unable to load profile");
}

const type = response.headers.get("content-type") || "";
if (!type.toLowerCase().startsWith("application/json")) {
  throw new Error("Unexpected response type");
}

const body = await response.text();
const jsonText = removeExactDocumentedXssiPrefix(body);
const profile = JSON.parse(jsonText);
document.querySelector("#profile-name").textContent = profile.displayName;
```

`removeExactDocumentedXssiPrefix` là hàm minh họa, chỉ loại bỏ đúng prefix đã quy định nếu prefix có mặt. Nếu API không dùng prefix, client có thể gọi `response.json()` trực tiếp. Không viết hàm loại bỏ tùy tiện các ký tự đầu response vì có thể che giấu response sai định dạng. Client vẫn phải xử lý lỗi mạng, status, content type và schema dữ liệu theo hợp đồng.

## 12. Kiểm thử JSON response và browser behavior

Kiểm thử cần quan sát cả body, header và cách trình duyệt xử lý response:

| Nhóm kiểm thử | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| Content type | Response thành công và lỗi | Đều có content type đúng với body |
| MIME sniffing | JSON response được tải ở các ngữ cảnh tài nguyên | Có `nosniff`; không bị diễn giải như HTML/script ngoài ý muốn |
| Serialization | Dấu nháy, backslash, newline, Unicode, null | JSON hợp lệ, round-trip đúng |
| Parsing | Body sai cú pháp hoặc HTML error page | Client từ chối rõ ràng, không dùng `eval` |
| XSSI prefix | Response có prefix được quy định | Client chỉ bỏ đúng prefix rồi parse JSON |
| Top-level shape | Array và object response | Tuân thủ hợp đồng; không dựa vào wrapper như lớp bảo vệ duy nhất |
| Authentication | Request không có phiên hoặc phiên hết hạn | Không trả dữ liệu riêng tư |
| Authorization | Người dùng yêu cầu hồ sơ ngoài phạm vi | Từ chối theo chính sách, không lộ dữ liệu |
| CORS | Origin được phép, không được phép và Origin giả mạo | Chỉ origin allowlist được đọc response |
| Credentials | Request cross-site và cookie SameSite | Cookie được gửi theo chính sách đã cấu hình |
| CSRF | Request thay đổi trạng thái từ origin ngoài | Bị chặn bởi token/Origin/Fetch Metadata policy |
| JSONP | Request có tham số callback | Không thực thi callback cho dữ liệu nhạy cảm |

Thử nghiệm trên các trình duyệt và phiên bản được hỗ trợ. Đặc biệt, kiểm tra response khi đi qua CDN, reverse proxy, API gateway và middleware xác thực vì các tầng này có thể thay header hoặc tạo error page khác với ứng dụng gốc.

## 13. Danh sách rà soát khi triển khai

- Endpoint JSON có trả `Content-Type: application/json` đúng với body không?
- Có đặt `X-Content-Type-Options: nosniff` cho response phù hợp không?
- JSON được tạo bằng serializer chuẩn và parse bằng JSON parser không?
- Có loại bỏ `eval`, `Function`, JSONP và cách nhúng dữ liệu thành script không?
- API nhạy cảm có xác thực và authorization theo từng đối tượng không?
- Có cân nhắc XSSI prefix hoặc wrapper object như lớp giảm thiểu bổ sung khi phù hợp không?
- CORS có allowlist origin cụ thể và xử lý credentials đúng không?
- Cookie phiên có `Secure`, `HttpOnly` và `SameSite` phù hợp không?
- Các endpoint thay đổi trạng thái có CSRF protection và không dùng GET không?
- Error response, proxy và gateway có giữ đúng content type không?
- Client có kiểm tra status, content type và xử lý JSON như dữ liệu không?
- Response schema có loại bỏ trường nội bộ và dữ liệu nhạy cảm không cần thiết không?

Chống JSON hijacking và response bị thông dịch sai cần nhiều lớp kiểm soát. Trả JSON đúng MIME type, ngăn sniffing, serialize/parse bằng API chuẩn, tránh JSONP và thực thi dữ liệu, đồng thời bảo vệ endpoint bằng authentication, authorization, CORS và CSRF đúng mục đích sẽ giúp dữ liệu được xử lý đúng như dữ liệu trong suốt vòng đời request.
