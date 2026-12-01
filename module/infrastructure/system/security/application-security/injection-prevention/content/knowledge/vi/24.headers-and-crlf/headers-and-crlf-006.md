# Set-Cookie injection

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của HTTP response header `Set-Cookie` và phân biệt nó với request header `Cookie`; hiểu vì sao **giá trị từ người dùng không được trở thành cú pháp header hoặc thuộc tính cookie**.
- Nhận diện hai nhóm lỗi thường được gọi chung là **Set-Cookie injection**: **CRLF/HTTP response splitting** và **cookie attribute/value injection** khi ghép header thủ công.
- Phân biệt các phần của cookie: `name=value`, `Domain`, `Path`, `Expires/Max-Age`, `Secure`, `HttpOnly`, `SameSite` và các cơ chế prefix như `__Host-`.
- Đánh giá rủi ro **cookie tossing**, trùng tên cookie, **session fixation**, mở rộng phạm vi cookie sang subdomain, ghi đè preference hoặc thao túng trạng thái đăng nhập.
- Thiết kế API thiết lập cookie với **tên và thuộc tính cố định phía server**, giá trị theo schema hoặc token sinh bởi server, sử dụng serializer của framework thay vì tự nối HTTP header.
- Nhận biết giới hạn của `HttpOnly`, `Secure`, `SameSite`, cookie prefixes, CSRF protection và các cơ chế hardening của HTTP server.
- Viết kiểm thử cho dấu `;`, `=`, CR/LF, percent encoding, Unicode, nhiều `Set-Cookie` headers, trùng tên cookie, domain/path, proxy và browser.

Bài nằm trong chương **Header và CRLF** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module khảo sát injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi (SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection). Với bài này, ranh giới cần giữ là **dữ liệu ứng dụng → cú pháp HTTP response header → cú pháp Set-Cookie mà trình duyệt diễn giải**. Bảo vệ một parser không đồng nghĩa parser tiếp theo đã an toàn.

## 1. HTTP cookie đi và về như thế nào?

Cookie thường được thiết lập bằng **response**:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Set-Cookie: __Host-session=opaqueRandomToken; Path=/; Secure; HttpOnly; SameSite=Lax

<html>...</html>
~~~

Ở request sau, nếu trình duyệt áp dụng các điều kiện cookie, nó có thể gửi:

~~~http
GET /account HTTP/1.1
Host: app.example
Cookie: __Host-session=opaqueRandomToken
~~~

Hai header khác nhau:

| Header | Chiều | Vai trò |
| --- | --- | --- |
| **`Set-Cookie`** | Server → browser | Yêu cầu browser tạo, cập nhật hoặc xóa cookie với các thuộc tính |
| **`Cookie`** | Browser → server | Gửi các cặp tên/giá trị cookie phù hợp với request, thường **không** chứa `Secure`, `HttpOnly`, `Domain`, `Path` |
| **`Authorization`** | Client → server | Một cơ chế xác thực khác; không tự thay cookie/session policy |

Điều cần ghi nhớ: server không được tin `Cookie` request như bằng chứng định danh hợp lệ; client có thể tự gửi header hoặc chỉnh cookie. Token phiên cần được **xác minh phía server**, có thời hạn, gắn trạng thái/quyền phù hợp.

## 2. Cú pháp cơ bản của `Set-Cookie`

Một header thường có cấu trúc:

~~~http
Set-Cookie: name=value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Gồm:

1. **Tên cookie**: `name` — mã định danh cookie, cần tuân quy tắc token/grammar của HTTP cookie.
2. **Giá trị cookie**: `value` — dữ liệu hoặc token, phải được serialize theo quy tắc cookie; không phải một chuỗi tùy ý được gắn trực tiếp vào header.
3. **Thuộc tính** sau dấu `;`: `Path`, `Domain`, `Max-Age`, `Expires`, `Secure`, `HttpOnly`, `SameSite`, và những thuộc tính mới theo hỗ trợ của browser.
4. **Cơ chế browser** quyết định có chấp nhận, lưu, gửi hoặc từ chối cookie theo origin/scheme, chính sách riêng tư, version và các thuộc tính.

Ví dụ:

~~~http
Set-Cookie: theme=dark; Path=/; Secure; SameSite=Lax
~~~

`theme` là **tên**, `dark` là **giá trị**, còn `Path=/` và `Secure` là **policy do server đặt**. Nếu người dùng chỉ được chọn giá trị theme, họ **không được quyết định thuộc tính** hay tạo cookie thứ hai.

## 3. Định nghĩa Set-Cookie injection

**Set-Cookie injection** là trường hợp dữ liệu không tin cậy được đưa vào chỗ mà HTTP server, reverse proxy hoặc user agent **diễn giải nó như cú pháp của header/cookie** ngoài ý định.

Có hai nhóm cần phân biệt:

| Nhóm | Ranh giới bị phá | Ví dụ về lỗi thiết kế |
| --- | --- | --- |
| **CRLF / HTTP response splitting** | Dữ liệu thành **ranh giới HTTP header** | Cho raw CR/LF vào chuỗi header trên stack không chặn |
| **Cookie attribute injection** | Dữ liệu thành **dấu phân cách/thuộc tính cookie** | Ghép raw cookie value có dấu `;` vào `Set-Cookie` |
| Cookie name/selection abuse | User điều khiển tên/loại cookie | Input quyết định ghi `session` thay vì `theme` |
| Cookie scope abuse | User điều khiển `Domain`/`Path` | Tự mở rộng cookie sang các subdomain/route |
| Cookie tossing/collision | Cookie trùng tên, nhiều scope | Server đọc nhầm cookie không đáng tin |
| Session fixation | Client khiến server chấp nhận ID phiên biết trước | Đăng nhập mà không đổi session ID |

Những vấn đề này có thể xuất hiện riêng hoặc đồng thời. **Không phải mọi cookie có dấu chấm phẩy đều tạo response splitting**, và **không phải mọi cookie tossing đều bắt nguồn từ CRLF**.

## 4. Trust boundary từ input đến browser

~~~mermaid
flowchart TD
  U["HTTP/query/form/JSON/DB/CMS/AI"] --> V["Parse + validate schema"]
  V --> A["Authorize action và tài nguyên"]
  A --> C["Cookie name/value/policy do server quyết định"]
  C --> S["Framework cookie serializer"]
  S --> H["Response headers"]
  H --> B["Browser cookie parser/storage"]
  B --> R["Request Cookie header lần sau"]
  R --> P["Server parse + verify token/authorization"]
  U -. "Không ghép raw data" .-> X["Raw Set-Cookie string builder"]
  X -. "Có thể làm data thành cú pháp" .-> H
~~~

Các câu hỏi review:

1. **Ai được đặt tên cookie?** Thường phải do ứng dụng quyết định.
2. **Ai được đặt giá trị?** Preference có thể nhận enum từ user; session ID phải được server sinh và quản lý.
3. **Ai chọn thuộc tính?** `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite` là security policy, không được nhận raw từ request.
4. **Header được tạo bằng cách nào?** Dùng API framework có serializer/validation thay vì ghép chuỗi.
5. **Cookie được server đọc như thế nào?** Cần xử lý cookie trùng tên, xác minh token và kiểm tra authorization.
6. **Có thành phần trung gian không?** Proxy/edge/cache có thể thay đổi cách serialize hoặc chuyển HTTP phiên bản.

## 5. CRLF: hai byte có ý nghĩa phân tách HTTP/1.x

Trong HTTP/1.x, CR và LF thường xuất hiện dưới dạng cặp:

~~~text
CR = carriage return = \r = byte 0x0D
LF = line feed       = \n = byte 0x0A
CRLF                  = \r\n
~~~

Một dòng header về mặt truyền tải kết thúc bằng CRLF. Nếu ứng dụng trên một stack có lỗi cho phép raw CR/LF do người dùng cung cấp được ghi vào giá trị header, dữ liệu ấy có thể bị hiểu như **dòng header mới** hoặc ranh giới khác trong response.

Minh họa bằng chuỗi escaped, **không phải khẳng định mọi framework sẽ phát ra response này**:

~~~text
Expected:
  Set-Cookie: preference=blue; Path=/

Untrusted value:
  blue\r\nX-Demo: extra

Nếu stack yếu kém cho phép raw CRLF trong header:
  Set-Cookie: preference=blue
  X-Demo: extra
  ...
~~~

Đây là dạng **HTTP response splitting/header injection**. Modern HTTP frameworks thường **từ chối CR/LF hoặc header values không hợp lệ**; những hành vi đó cần được xác minh trên phiên bản và cả chuỗi proxy/HTTP gateway.

## 6. CRLF injection khác dấu chấm phẩy trong cookie

Một raw input:

~~~text
blue; Path=/; SameSite=None
~~~

không nhất thiết tạo **header line mới**. Tuy nhiên, nếu được ghép vào chuỗi:

~~~text
Set-Cookie: preference=blue; Path=/; SameSite=None
~~~

thì phần sau dấu `;` có thể được browser parse như **cookie attributes**. Đây là **cookie attribute injection** trong một serializer thiết kế sai.

Trong khi đó:

~~~text
blue\r\nSet-Cookie: other=1
~~~

nhằm tác động **ranh giới dòng header** ở HTTP/1.x. Một hệ thống có thể chống CRLF tốt nhưng vẫn gặp lỗi chấp nhận thuộc tính cookie không mong muốn nếu tự nối raw value.

**Tách kiểm thử:** Test CR/LF là một nhóm; test `;`, dấu nháy, `=` và cookie delimiters là nhóm khác. Không suy rằng chặn CRLF đã giải quyết toàn bộ Set-Cookie injection.

## 7. Anti-pattern: tự nối `Set-Cookie` từ raw input

Ví dụ Node.js **cố ý không an toàn về thiết kế**:

~~~js
app.post("/preferences", (req, res) => {
  const rawTheme = req.body.theme;

  // KHÔNG NÊN: rawTheme bị ghép vào syntax Set-Cookie.
  const header = "theme=" + rawTheme +
    "; Path=/; Secure; SameSite=Lax";

  res.setHeader("Set-Cookie", header);
  res.sendStatus(204);
});
~~~

Nếu `rawTheme` không phải enum, người gửi có thể đưa chuỗi chứa dấu phân cách cookie; nếu chứa CR/LF, một runtime hiện đại có thể ném lỗi trước khi gửi header, còn stack yếu kém có thể có response splitting.

Vấn đề chính không nằm ở tên API `setHeader` đơn lẻ: ứng dụng đã tạo **ngôn ngữ Set-Cookie bằng phép nối string từ dữ liệu không tin cậy**.

Hướng đúng cho preference chỉ có ba lựa chọn:

~~~js
const THEMES = new Set(["light", "dark", "system"]);

app.post("/preferences", (req, res) => {
  const theme = req.body?.theme;
  if (typeof theme !== "string" || !THEMES.has(theme)) {
    return res.sendStatus(400);
  }

  res.cookie("theme", theme, {
    httpOnly: false,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: 30 * 24 * 60 * 60 * 1000
  });

  return res.sendStatus(204);
});
~~~

`res.cookie` là API cookie của Express, với option `maxAge` được tính bằng **milliseconds** trong API này. Trong production cần cân nhắc CSRF, authentication/authorization để sửa preference và cách vận hành HTTPS. Tên cookie và options được **server cố định**, chỉ value enum đến từ client.

## 8. Vì sao serializer quan trọng?

Một cookie serializer phù hợp có thể:

- Kiểm tra tên cookie theo grammar được hỗ trợ.
- Encode hoặc từ chối cookie value không phù hợp.
- Biểu diễn `Max-Age`, `Expires` và các flags theo cấu trúc.
- Hỗ trợ header output an toàn hơn là phép nối tùy ý.
- Kết hợp với HTTP response API từ chối CR/LF/control characters trong header values.

Tuy nhiên, **serializer không xác minh nghiệp vụ**:

- Token phiên có phải do server tạo và còn hợp lệ không?
- Client có được phép thay một cookie tên `admin` không?
- `Domain` có phù hợp cấu hình origin không?
- `SameSite=None` có thật sự cần thiết không?
- Cookie value có chứa PII/secret không nên lưu ở browser không?
- Server có đọc nhầm cookie trùng tên không?

**Thiết kế đúng:** Serializer bảo vệ **ngữ pháp**, còn validation, policy và authorization bảo vệ **ý nghĩa**.

## 9. Cookie name phải đến từ allowlist

Một API không nên cho client gửi:

~~~json
{
  "cookieName": "__Host-session",
  "cookieValue": "user-chosen"
}
~~~

rồi tạo header cho bất kỳ name/value nào.

Tên cookie có thể xác định **vai trò bảo mật**. Việc cho người dùng chọn tên sẽ biến một chức năng lưu preference thành khả năng ghi đè hoặc tạo cookie không mong muốn.

Cách đúng:

~~~js
const PREFERENCE_COOKIE = "theme";
const THEMES = new Set(["light", "dark", "system"]);

function acceptTheme(input) {
  if (typeof input !== "string" || !THEMES.has(input)) {
    throw new Error("Unsupported theme");
  }
  return input;
}
~~~

Trong mô hình này, client gửi **giá trị nghiệp vụ** `dark`, server quyết định cookie `theme` và toàn bộ attributes.

Nếu sản phẩm có nhiều cookie theo loại feature, dùng **mapping hằng số** từ một action đã được authorize sang cookie name do code quản lý; không dùng cookie name tùy ý từ request.

## 10. Cookie value cần schema hoặc nguồn sinh đáng tin

Không phải cookie nào cũng có cùng loại value:

| Loại cookie | Nguồn value | Policy |
| --- | --- | --- |
| Session token | Cryptographically secure server-generated token | Opaque, không do client quyết định |
| Theme | Enum từ user | Allowlist `light/dark/system` |
| Locale | Enum/bộ mã ngôn ngữ được duyệt | Không cho raw ký tự điều khiển |
| A/B assignment | Tính từ server | Không tin client tự sửa experiment group |
| CSRF-related state | Token/ngữ cảnh phiên theo thiết kế | Không dùng thay server-side verification |
| Analytics preference | Value theo policy/consent | Tôn trọng consent, privacy, expiry |

Một value như `"dark; Domain=example.com"` không phải theme hợp lệ. Dùng enum validation sẽ loại bỏ cả rủi ro injection lẫn sai nghiệp vụ.

Với value tùy ý hơn, dùng **serializer của framework**; không tự quyết định “escape mỗi dấu chấm phẩy là đủ”. Trường hợp cần lưu cấu trúc, ưu tiên server-side state hoặc serializer có schema rõ, bảo đảm cookie size không vượt giới hạn browser/proxy.

## 11. Semicolon injection: giá trị bị hiểu thành attributes

Giả sử ứng dụng cố ý cho client nhập raw value:

~~~js
// KHÔNG NÊN: người dùng có thể đưa cookie grammar vào value.
const header = "theme=" + req.query.theme +
  "; Path=/; Secure; SameSite=Lax";
~~~

Input:

~~~text
dark; Path=/; SameSite=None
~~~

có thể tạo chuỗi header chứa **nhiều attributes**, thay vì một value thuần text. Cách browser phân giải thuộc tính lặp, thứ tự và phiên bản có thể khác; **không nên dựa vào một thứ tự cụ thể** để “chứng minh” khai thác thành công.

Bài học là **raw data đã được trộn vào grammar của Set-Cookie**. Cách xử lý:

1. Không để client chọn attributes.
2. Với theme, chỉ chấp nhận enum.
3. Dùng `res.cookie`/`set_cookie` hoặc serializer tương đương.
4. Kiểm response header thực tế và behavior browser qua test.

## 12. Dấu `=`, dấu nháy, khoảng trắng và Unicode

Cookie value có tập ký tự được phép khác với JSON string hay HTML text. Những dữ liệu chứa:

~~~text
a=b
dark mode
"dark"
Xin chào
blue; Path=/
~~~

cần được xử lý theo **cookie serializer và hợp đồng field**.

Điều nên tránh:

- Truyền Unicode tùy ý trực tiếp vào raw HTTP header.
- Thay một vài ký tự bằng regex rồi tự nối header.
- Tự decode percent-encoded value sau khi đã validate.
- Lưu JSON object raw vào cookie mà không có serializer và size limit.
- Dùng cookie value làm SQL/HTML/JS source ở nơi khác.

Nếu một giá trị cần giữ nguyên Unicode, serializer có thể dùng **percent-encoding hoặc một representation được hỗ trợ**, nhưng đây không phải một URL encoder cho toàn bộ Set-Cookie string. Browser và backend phải thống nhất encode/decode **đúng một hợp đồng**.

## 13. Cookie domain: host-only và Domain-scoped

Cookie không có `Domain` thường là **host-only cookie**, được gửi cho host đã đặt cookie, theo các quy tắc browser.

Ví dụ:

~~~http
Set-Cookie: session=token; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Cookie có `Domain=example.com` có thể được áp dụng cho **domain và các subdomain phù hợp**, tùy quy tắc tiếp nhận cookie:

~~~http
Set-Cookie: preference=dark; Domain=example.com; Path=/; Secure
~~~

| Cấu hình | Phạm vi khái quát | Rủi ro |
| --- | --- | --- |
| Không có `Domain` | Host đã đặt cookie | Phạm vi hẹp hơn, thường phù hợp session |
| `Domain=example.com` | Có thể bao gồm nhiều subdomain | Tăng bề mặt bị ảnh hưởng từ sibling subdomain |
| `Domain` không hợp lệ với host đang đặt | Browser có thể từ chối | Không thể dùng tùy ý để đặt cookie cho unrelated domain |
| `Domain` đến từ query user | Không có chính sách scope đáng tin | Người dùng ảnh hưởng cookie scope ngoài mục đích |

Dấu chấm đầu trong `Domain=.example.com` về cơ bản không tạo một security boundary đặc biệt trong các browser hiện đại; không dùng nó làm biện pháp bảo vệ.

**Chỉ cấu hình `Domain` khi có nhu cầu cụ thể.** Đối với session của một host, thường nên dùng host-only cookie và prefix phù hợp.

## 14. Path là quy tắc gửi cookie, không phải access-control boundary

Cookie có thể có:

~~~http
Set-Cookie: theme=dark; Path=/settings; Secure
~~~

Khi đó browser xem path để quyết định gửi cookie với những request phù hợp. Nhưng **Path không nên được coi là cách cô lập các ứng dụng không đáng tin cậy cùng host**.

Vì sao?

- Script cùng origin có thể tương tác với nhiều tài nguyên cùng origin, tùy các bảo vệ khác.
- Cookie có thể có **tên trùng** nhưng các path khác nhau.
- Server nhận `Cookie` request thường không được cung cấp attributes `Path`/`Domain` của từng cặp.
- Một request có thể mang nhiều cookie cùng tên, gây nhầm lẫn nếu parser hoặc ứng dụng giả định thứ tự.

Cho session token quan trọng, dùng phạm vi tối thiểu theo kiến trúc và tránh trùng tên; không trao quyền riêng chỉ vì cookie có `Path=/admin`.

## 15. Cookie tossing và collision

**Cookie tossing** là nhóm tình huống attacker có khả năng đặt một cookie thuộc scope mà browser gửi tới ứng dụng mục tiêu, dẫn tới **cookie trùng tên hoặc giá trị được ứng dụng hiểu nhầm**.

Ví dụ kiến trúc:

~~~text
app.example            ← ứng dụng chính
untrusted.example      ← sibling subdomain không đáng tin cậy
                        (cùng parent example khi thuộc policy tương ứng)
~~~

Nếu một sibling subdomain được phép đặt cookie `Domain=example.com`, cookie đó có thể được gửi tới `app.example` theo quy tắc browser. Nếu nó dùng **cùng name** với cookie mà ứng dụng chính đọc, server có thể nhìn thấy nhiều cặp cùng tên.

Ví dụ request minh họa:

~~~http
Cookie: session=VALUE_A; session=VALUE_B
~~~

**Không dựa vào việc A hay B đứng trước.** Browser và server cookie parsers có thể có hành vi thứ tự hoặc chọn giá trị khác nhau; chuẩn cũng không khuyến nghị server dựa vào thứ tự khi gặp cùng tên.

Biện pháp giảm rủi ro:

1. Session dùng **host-only cookie**, cân nhắc `__Host-` prefix.
2. Không chia sẻ tên session giữa các ứng dụng cùng domain nếu không cần.
3. Kiểm server cookie parser khi gặp **duplicate names**, fail closed hoặc có policy rõ.
4. Session token luôn được xác minh; không coi token từ client là thông tin định danh đã được tin.
5. Tách các ứng dụng không đáng tin sang origin/domain riêng theo threat model.
6. Dùng test browser thật cho Domain/Path và cookie prefixes.

## 16. Session fixation: khi người dùng bị gắn ID phiên biết trước

Session fixation khác CRLF injection, nhưng có thể trở nên liên quan nếu cookie bị **ghi đè hoặc trùng tên**.

Mô hình rủi ro:

~~~text
Attacker khiến browser có session ID đã biết
    ↓
Người dùng đăng nhập
    ↓
Server tiếp tục dùng session ID cũ
    ↓
Attacker có thể sử dụng ID biết trước nếu các điều kiện khác cho phép
~~~

Phòng vệ:

- **Không** nhận session ID tự do từ request rồi ghi vào `Set-Cookie`.
- Server sinh session ID ngẫu nhiên đủ mạnh, gắn trạng thái phiên phía server.
- **Rotate/regenerate session ID khi đăng nhập hoặc tăng privilege**.
- Invalidate phiên cũ khi phù hợp; logout xóa browser cookie và hủy server-side session.
- Dùng host-only/`__Host-`, Secure và HttpOnly cho session cookie.
- Không cho sibling subdomain tạo session cookie tương đương scope.
- Kiểm parser duplicate cookies và session store behavior.

Cookie flags hỗ trợ giảm rủi ro, nhưng **không thay session lifecycle và server-side validation**.

## 17. Secure, HttpOnly, SameSite: ba mục đích khác nhau

| Thuộc tính | Mục đích chính | Không tự ngăn được |
| --- | --- | --- |
| **`Secure`** | Browser chỉ gửi cookie qua kênh đáp ứng yêu cầu secure transport theo cơ chế hỗ trợ | Lỗi backend authorization, XSS cùng origin, cookie name collision |
| **`HttpOnly`** | Hạn chế JavaScript truy cập cookie qua `document.cookie` | XSS gửi request với quyền của người dùng, CSRF, server-side session misuse |
| **`SameSite=Lax`** | Hạn chế gửi cookie trong một số ngữ cảnh cross-site, hỗ trợ giảm CSRF | Mọi CSRF, same-site subdomain abuse, injection của raw Set-Cookie |
| **`SameSite=Strict`** | Hạn chế cross-site hơn Lax | Mọi cross-origin/same-site rủi ro, lỗi quyền |
| **`SameSite=None`** | Cho phép gửi trong ngữ cảnh cross-site theo policy của browser | Không phải lựa chọn mặc định; đòi Secure trong các browser hỗ trợ hiện đại |

**SameSite là khái niệm về site, không đồng nhất với origin.** Các subdomain có thể khác origin nhưng cùng site theo quy tắc schemeful site. Vì vậy SameSite không thay origin isolation hoặc CSRF tokens cho những thao tác nhạy cảm.

Một session cookie thường có:

~~~http
Set-Cookie: __Host-session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Đây là cấu hình **tham khảo**, không phải chính sách universal. Một số luồng đăng nhập/cross-site embed cần điều chỉnh SameSite với phân tích CSRF và browser privacy restrictions.

## 18. Cookie prefixes: `__Secure-` và `__Host-`

Browser hỗ trợ cookie name prefixes có thể áp đặt điều kiện đối với những tên đặc biệt:

| Prefix | Điều kiện khái quát | Ý nghĩa |
| --- | --- | --- |
| **`__Secure-`** | Cookie được đặt từ secure origin và có `Secure` | Giảm việc cấu hình cookie không secure |
| **`__Host-`** | Secure origin, `Secure`, `Path=/`, **không có `Domain`** | Ràng buộc cookie với host và path gốc |
| Tên cookie thường | Không có prefix constraints | Cần tự đảm bảo policy/không collision |

Ví dụ phù hợp:

~~~http
Set-Cookie: __Host-session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Ví dụ không đáp ứng điều kiện `__Host-`:

~~~http
Set-Cookie: __Host-session=opaque; Domain=example.com; Path=/; Secure
~~~

Các browser thực thi prefix semantics có thể **từ chối cookie sai điều kiện**. Prefix không thay xác minh phiên, CSRF mitigation, XSS protection hoặc security boundary nếu chính host tin cậy đã bị chiếm quyền.

## 19. Vì sao `__Host-` giúp giảm cookie tossing?

Giả sử ứng dụng chính ở `app.example` dùng:

~~~http
Set-Cookie: __Host-session=serverGenerated; Path=/; Secure; HttpOnly
~~~

Vì tên bắt đầu bằng `__Host-`, browser hỗ trợ prefix sẽ yêu cầu cookie **không có `Domain`**. Một sibling subdomain không thể dùng `Domain=example.com` để tạo cookie `__Host-session` có scope parent domain. Cookie có cùng tên do sibling tự đặt host-only sẽ chỉ áp dụng cho host của sibling đó.

Điều này **giảm một đường cookie tossing liên quan Domain**.

Nhưng cần lưu ý:

- Tính năng dựa vào browser hỗ trợ và thực thi prefix.
- Không chống server tự đặt cookie sai business logic hoặc bị khai thác XSS ở host chính.
- Không thay việc server xử lý duplicate cookie names và kiểm session token.
- Với những dịch vụ không thể dùng prefix, cần thiết kế scope/cookie names phù hợp và kiểm thử browser.

## 20. Max-Age, Expires và xóa cookie

Cookie có thể có lifetime:

~~~http
Set-Cookie: theme=dark; Max-Age=2592000; Path=/; Secure; SameSite=Lax
~~~

Các điểm đáng chú ý:

- `Max-Age` được biểu diễn bằng **số giây** trong cú pháp Set-Cookie, nhưng **API framework có thể dùng đơn vị khác**. Ví dụ Express `res.cookie` dùng `maxAge` theo milliseconds.
- `Expires` dùng định dạng ngày HTTP; chuỗi ngày có thể chứa dấu phẩy.
- Trong browser hỗ trợ, `Max-Age` thường được ưu tiên khi cả hai được cung cấp.
- Không nhận thời hạn tùy ý từ client; hạn sống session phải do server policy quyết định.
- Session token hết hạn ở browser **không thay** thời hạn xác minh phía server.

Khi xóa cookie, cần dùng **cùng tên và scope Domain/Path** tương ứng với cookie đã đặt, kèm expiration phù hợp. Chỉ xóa cookie trong browser không tự hủy server session; logout cần invalidation phía server theo thiết kế.

## 21. Nhiều Set-Cookie: không gộp header bằng dấu phẩy

HTTP responses có thể có nhiều cookies:

~~~http
Set-Cookie: theme=dark; Path=/; Secure
Set-Cookie: locale=vi; Path=/; Secure
~~~

**Không tự gộp thành một header theo cách thông thường dùng dấu phẩy**:

~~~http
Set-Cookie: theme=dark; Path=/, locale=vi; Path=/
~~~

Vì `Set-Cookie` có cú pháp và xử lý đặc biệt; chẳng hạn `Expires` chứa dấu phẩy trong ngày:

~~~http
Set-Cookie: theme=dark; Expires=Wed, 21 Oct 2037 07:28:00 GMT; Path=/
~~~

Do đó, các lớp proxy, HTTP library hoặc code middleware cần **giữ các Set-Cookie field values riêng biệt**, không fold/join tùy tiện.

Trong Express, gọi `res.cookie` nhiều lần để framework quản lý kết quả. Trong các HTTP APIs dùng headers array, phải sử dụng API **append/add** đúng cách khi muốn thêm cookie, tránh ghi đè cookie trước.

## 22. Không nhận `Domain` và `Path` từ client

Một API như sau là thiết kế rủi ro:

~~~json
{
  "cookieName": "session",
  "value": "xyz",
  "domain": "example.com",
  "path": "/"
}
~~~

Nếu server dùng toàn bộ fields để tạo Set-Cookie, caller đang được quyền cấu hình cookie scope và thậm chí cookie nhận dạng.

Thay vào đó:

- `Domain` phải là **hằng số cấu hình tin cậy** hoặc bỏ qua để tạo host-only cookie.
- `Path` phải do ứng dụng chọn dựa trên loại cookie, không lấy raw từ query.
- `Secure`/`HttpOnly`/`SameSite` phải do security policy quyết định.
- Với nhiều tenants/domain tùy chỉnh, xác thực mapping domain ↔ tenant trên server và có quy trình quản lý domain/chứng chỉ; không nhận `Domain` tự do.
- Chỉ nhận các giá trị nghiệp vụ hẹp như `theme` hoặc `locale` và validate enum.

## 23. Express: session cookie với tên/policy cố định

Ví dụ Node.js/Express:

~~~js
function issueSessionCookie(res, sessionId) {
  if (typeof sessionId !== "string" ||
      !/^[A-Za-z0-9_-]{32,128}$/.test(sessionId)) {
    throw new Error("Invalid server session token");
  }

  res.cookie("__Host-session", sessionId, {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: 2 * 60 * 60 * 1000
    // KHÔNG truyền domain.
  });
}
~~~

Gọi sau khi server đã tạo session token bằng **cryptographically secure RNG** hoặc cơ chế session store phù hợp:

~~~js
app.post("/login", async (req, res, next) => {
  try {
    const user = await authenticateCredentials(req.body);
    const sessionId = await sessions.createAndRotate(user.id);

    issueSessionCookie(res, sessionId);
    return res.sendStatus(204);
  } catch (error) {
    next(error);
  }
});
~~~

Các hàm `authenticateCredentials` và `sessions.createAndRotate` là **pseudocode nghiệp vụ**, không được tự coi đã triển khai đầy đủ xác thực/MFA/rate limiting. Cookie được đặt với `Secure` cần chạy trên HTTPS phù hợp.

**Không đưa input password, username hay user-supplied session ID vào cookie session.** Server quyết định token, lifetime và scope.

## 24. Flask: dùng `Response.set_cookie`

Trong Flask:

~~~python
from flask import make_response, jsonify

def make_login_response(session_token: str):
    # session_token đến từ session manager phía server;
    # không dùng chuỗi do client tự chọn.
    response = make_response(jsonify({"ok": True}), 200)

    response.set_cookie(
        key="__Host-session",
        value=session_token,
        max_age=2 * 60 * 60,   # seconds
        secure=True,
        httponly=True,
        samesite="Lax",
        path="/"
        # Không truyền domain.
    )

    return response
~~~

Điểm kiểm soát:

- Cookie name cố định; không lấy từ form/query.
- `domain` bị bỏ qua để giữ host-only.
- `secure`, `httponly`, `samesite` là policy.
- `max_age` trong API này sử dụng seconds hoặc giá trị được framework hỗ trợ, không copy đơn vị milliseconds của Express.
- Giá trị token do server tạo và phải được verify/rotate/invalidate đúng cách.

Nếu cookie là preference thay vì session, chọn HttpOnly theo nhu cầu JavaScript và threat model; **không đổi flags bằng cách nhận options raw từ client**.

## 25. Java/Spring: dùng Cookie builder

Ví dụ Spring Framework với `ResponseCookie`:

~~~java
import java.time.Duration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;

public ResponseEntity<Void> loginResponse(String serverSessionToken) {
    // serverSessionToken do session manager tạo và xác minh định dạng.
    ResponseCookie cookie = ResponseCookie
        .from("__Host-session", serverSessionToken)
        .httpOnly(true)
        .secure(true)
        .sameSite("Lax")
        .path("/")
        .maxAge(Duration.ofHours(2))
        .build();

    return ResponseEntity.noContent()
        .header(HttpHeaders.SET_COOKIE, cookie.toString())
        .build();
}
~~~

Mục đích là **builder/serializer tạo Set-Cookie từ cấu trúc**. Đoạn mã dùng một cookie và không có input raw cho name/domain/path. Nếu trả **nhiều** cookie, dùng API thêm nhiều header values, tránh nối chúng bằng dấu phẩy.

Cần xác minh behavior của dependency Spring và servlet container đang chạy; không mặc định mọi version có cùng validation flags hoặc cookie prefix support.

## 26. Vì sao không dùng `encodeURIComponent` cho cả Set-Cookie?

Một số người cố sửa như sau:

~~~js
// SAI VỀ MỤC TIÊU: encode cả header làm mất cấu trúc header.
const encodedHeader = encodeURIComponent(
  "theme=dark; Path=/; Secure"
);
~~~

Nó sẽ mã hóa cả dấu `=`, `;` và spaces thuộc **cookie grammar**, khiến chuỗi không còn là header theo cấu trúc mong muốn.

Mục tiêu thực sự là:

1. Server chọn tên cookie và attributes.
2. Input chỉ có vai trò **cookie value** với schema rõ.
3. Serializer encode/validate **value** theo cookie grammar.
4. HTTP response API ghi header theo cách đúng.
5. Browser lưu cookie nếu policy cho phép.

Nếu library encode value bằng percent-encoding, việc đó khác với URL percent-encoding một whole header string. Không tự decode value nhiều lần khi đọc lại.

## 27. Đọc lại cookie: request Cookie header cũng không đáng tin

Tại request tiếp theo:

~~~http
Cookie: theme=dark; __Host-session=opaque
~~~

Server cần phân biệt:

- Preference `theme`: parse và validate enum khi sử dụng; đừng coi browser luôn giữ giá trị do server từng đặt.
- Session `__Host-session`: verify token/server-side record, expiry, revocation, user/account status.
- Các cookie lạ: bỏ qua hoặc ghi log có giới hạn, không coi là configuration.
- Cookie trùng tên: cần parser behavior/policy rõ, đặc biệt với session.
- Không tự suy ra `Secure/HttpOnly/SameSite/Domain/Path` từ request Cookie header vì **các attributes này không được gửi lại dưới dạng cặp kèm value**.

**Không đặt logic admin như `if (cookies.admin === "true")`** nếu giá trị không được ký/verify và gắn với server authorization.

## 28. Signed cookie và encrypted cookie không thay schema/quyền

Một số framework cho phép ký cookie hoặc mã hóa dữ liệu cookie.

- **Chữ ký** có thể giúp phát hiện client sửa nội dung nếu secret/algorithm và implementation đúng; không tự giữ bí mật value.
- **Mã hóa xác thực** có thể bảo vệ nội dung tùy design; vẫn cần quản lý key, expiry và replay.
- Cả hai **không ngăn raw header injection** nếu code tự nối input vào Set-Cookie trước khi serializer.
- Cookie có chữ ký vẫn có thể được browser gửi tới sai scope nếu `Domain/Path` cấu hình sai.
- Người dùng vẫn không được cấp quyền chỉ bởi một field “role=admin” nếu backend không xác minh chính sách hiện tại.

Nếu chỉ cần state trên server, một session token opaque thường giảm nguy cơ client-side data tampering và tiết lộ thông tin.

## 29. Cookie injection và XSS/CSRF có quan hệ nhưng khác nhau

| Vấn đề | Parser/ranh giới | Bảo vệ ưu tiên |
| --- | --- | --- |
| **Set-Cookie attribute injection** | Data thành thuộc tính cookie | Structured cookie API, fixed policy, value schema |
| **CRLF header injection** | Data thành dòng HTTP header mới | Reject CR/LF, framework headers, proxy normalization |
| **Session fixation/cookie tossing** | Browser/server chọn cookie và session sai | Host-only/`__Host-`, token rotation, duplicate policy |
| **XSS** | Data thành HTML/JS ở browser | Output encoding/safe DOM, CSP bổ sung |
| **CSRF** | Browser gửi credential trong cross-site request | SameSite + CSRF tokens + Origin checks tùy flow |
| **Authorization failure** | Caller truy cập dữ liệu/hành động ngoài quyền | Server-side permissions |
| **Open redirect** | Destination URL do input quyết định | URL scheme/origin/route allowlist |

`HttpOnly` hạn chế JavaScript đọc cookie, nhưng nếu website bị XSS, script có thể vẫn thực hiện request với quyền session trong browser. `SameSite` giúp giảm một số request cross-site, nhưng không hoàn toàn thay **CSRF protection** hoặc kiểm quyền phía server.

## 30. HTTP/1.1, HTTP/2, HTTP/3 và reverse proxy

CRLF có vai trò ranh giới dòng trong **HTTP/1.x text serialization**. HTTP/2 và HTTP/3 sử dụng những biểu diễn header khác, nên không nên mô tả “thêm CRLF sẽ luôn tạo header mới” như một kết luận chung.

Tuy nhiên hệ thống thực có thể đi qua:

~~~text
Browser HTTP/2
  → CDN/edge
  → reverse proxy HTTP/1.1
  → application framework
  → servlet/HTTP adapter
~~~

Các điểm cần test:

- Framework từ chối CR/LF/control characters trong header value không?
- Proxy có tự rewrite, merge hoặc reserialize `Set-Cookie` không?
- HTTP/2 → HTTP/1.x gateway xử lý malformed values thế nào?
- Headers có bị **fold/join bằng dấu phẩy** không?
- Caching layer có cache Set-Cookie hoặc response chứa private state ngoài ý định không?
- Response headers có bị custom middleware thay đổi sau serializer không?

**Không tự kết luận “HTTP/2 thì không cần review CRLF”.** Hãy xem chuỗi hạ tầng và phụ thuộc thực, nhưng tránh nói một dạng payload chắc chắn có tác dụng trên mọi server.

## 31. Cache, CDN và phạm vi cookie

Cookie injection có thể trở nên nghiêm trọng hơn nếu response/caching policy sai:

- Response cá nhân hóa hoặc Set-Cookie bị lưu vào cache shared.
- CDN không loại trừ cookie/session response khỏi caching theo policy.
- Nhiều tenants dùng cùng cache key hoặc thiếu phân biệt user/session.
- Reverse proxy làm thay đổi hoặc giữ lại header Set-Cookie không mong muốn.
- Browser nhận cookie của một account/tenant khác qua cached response.

Những kiểm soát:

1. Xác định response nào là private và cấu hình `Cache-Control` phù hợp.
2. Không cache nội dung chứa session-specific Set-Cookie trong shared cache nếu không có thiết kế được kiểm chứng.
3. Kiểm CDN behavior về Set-Cookie, cache key, cookies và header forwarding.
4. Không đưa token vào query hoặc log nếu không cần.
5. Test với hai tài khoản/tenant và cache warming khác nhau.

Đây là **cache/authorization boundary**, không tự được giải quyết bằng escaping cookie value.

## 32. Không gửi Set-Cookie vào log hoặc error response tùy tiện

Cookie header có thể chứa session ID hoặc preference. Dùng logging phù hợp:

- **Không log raw session tokens, Set-Cookie hoặc Cookie headers** trong telemetry mặc định.
- Redact token và giới hạn kích thước input trước khi ghi log.
- Không trả stack trace chứa header values về browser.
- Nếu muốn debug cookie, log **cookie name và policy state** (Secure/HttpOnly/SameSite) mà không log value.
- Không echo raw cookie value từ request vào error response hoặc debug page.
- Với proxy observability, kiểm xem header redaction có áp dụng cả upstream/downstream log không.

Một session token đủ mạnh vẫn có thể bị lộ nếu log hoặc tracing giữ nguyên giá trị.

## 33. Unit test: enum value và cố định security policy

Một cách test phòng vệ tại tầng business:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const THEMES = new Set(["light", "dark", "system"]);

function validateTheme(input) {
  if (typeof input !== "string" || !THEMES.has(input)) {
    throw new Error("Unsupported theme");
  }
  return input;
}

test("nhận theme enum hợp lệ", () => {
  assert.equal(validateTheme("dark"), "dark");
});

test("từ chối chuỗi giống cookie syntax", () => {
  for (const value of [
    "dark; Path=/",
    "dark; SameSite=None",
    "dark; Domain=example.com",
    "dark\r\nX-Demo: extra",
    "dark\nmore",
    "dark=light",
    "dark,other=1",
    "dark mode",
    "%0d%0aSet-Cookie:%20other=1"
  ]) {
    assert.throws(() => validateTheme(value));
  }
});

test("từ chối type không phải string", () => {
  for (const value of [null, 123, {}, [], true]) {
    assert.throws(() => validateTheme(value));
  }
});
~~~

Test này chứng minh **input enum được khóa**, nhưng chưa kiểm response serializer đã tạo header đúng. Với user input có thể chứa raw text, cần cookie value encoding/size tests theo serializer thật.

## 34. Integration test: kiểm Set-Cookie ở response

Một test HTTP cấp API nên kiểm:

1. Cookie name đúng literal `theme` hoặc `__Host-session`.
2. `Path`, `Secure`, `HttpOnly`, `SameSite` phù hợp policy của từng loại cookie.
3. Cookie session **không có Domain** khi áp host-only/`__Host-`.
4. User-supplied semicolon không thể tạo thêm attributes.
5. User-supplied CR/LF không làm xuất hiện header `X-Demo` hoặc cookie thứ hai.
6. Multiple Set-Cookie values không bị gộp bằng dấu phẩy.
7. Không có duplicate session cookie ngoài ý định.
8. Cookie không bị đặt từ response khi validation thất bại.
9. Max-Age/Expires dùng đơn vị/thời hạn đúng.
10. Logout xóa cookie với đúng name/scope và hủy session server-side.

Pseudocode test với Express/Supertest:

~~~js
const request = require("supertest");

test("theme cookie chỉ nhận enum và giữ flags", async () => {
  const response = await request(app)
    .post("/preferences")
    .send({ theme: "dark" })
    .expect(204);

  const cookies = response.headers["set-cookie"] || [];
  assert.equal(cookies.length, 1);
  assert.match(cookies[0], /^theme=dark;/);
  assert.match(cookies[0], /;\s*Path=\//i);
  assert.match(cookies[0], /;\s*Secure/i);
  assert.match(cookies[0], /;\s*SameSite=Lax/i);
});

test("cookie attribute syntax trong input bị từ chối", async () => {
  const response = await request(app)
    .post("/preferences")
    .send({ theme: "dark; Domain=example.com" })
    .expect(400);

  assert.equal(
    (response.headers["set-cookie"] || []).length,
    0
  );
});
~~~

Ví dụ giả định `app` được cấu hình và test trên HTTPS-compatible environment; test client vẫn có thể quan sát header ngay cả khi browser sẽ không lưu Secure cookie trên HTTP test environment.

## 35. Browser test: Domain, Path, prefixes và duplicate names

Unit tests không mô phỏng đầy đủ cookie store của browser. Một browser-level test có thể dùng **các host test do nhóm kiểm soát**, HTTPS và profile cô lập:

~~~text
Host chính:       app.test.example
Sibling test:     sibling.test.example
Cookie session:   __Host-session
Cookie preference: theme
~~~

Kịch bản:

1. Ứng dụng chính đặt `__Host-session` với Secure, Path=/, không Domain.
2. Sibling cố đặt cookie với cùng tên và `Domain=test.example` — browser hỗ trợ prefix phải từ chối biến thể vi phạm prefix.
3. Sibling đặt cookie thông thường có `Domain=test.example`; quan sát request tới app host và duplicate name handling.
4. Kiểm `HttpOnly`: script trong document không đọc được token session qua `document.cookie`.
5. Kiểm `Secure`, `SameSite` ở các navigation/requests phù hợp.
6. Kiểm Path variants và thứ tự cookie được server parser xử lý.
7. Sau login, session ID đã được rotate; session cũ không còn hiệu lực.
8. Sau logout, browser cookie và server session đều bị vô hiệu hóa đúng cách.

**Không thử cookie tossing trên domain ngoài quyền quản lý**. Dùng môi trường được cấp phép và token giả.

## 36. Ma trận kiểm thử Set-Cookie injection

| Nhóm | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| Header CRLF | Value chứa `\r\n` | Không tạo response header mới |
| Header newline | Chỉ `\n` hoặc `\r` | Bị từ chối/serialize đúng, không splitting |
| Percent-encoded CRLF | `%0D%0A` trong input | Không bị decode rồi chèn vào header raw |
| Attribute delimiter | `dark; Domain=...` | Không thay Domain attribute |
| Attribute delimiter | `dark; SameSite=None` | Không thay SameSite policy |
| Cookie name | User tự yêu cầu `session` | Không được ghi cookie đó |
| Value type | Object/array/null | Từ chối theo schema |
| Unicode value | `Bình` | Validate/serialize đúng theo contract |
| Equals | `a=b` | Không phá cú pháp |
| Quotes | `"value"` | Không phá value/attribute boundary |
| Cookie size | Value quá dài | Từ chối theo giới hạn |
| Domain | Session không có Domain | Host-only |
| Path | Session `Path=/` | Đúng prefix policy |
| Prefix | `__Host-` thiếu Secure/Path | Browser từ chối cấu hình sai |
| Secure | HTTPS production | Không gửi qua kết nối không an toàn theo policy |
| HttpOnly | Session | Không đọc được qua document.cookie |
| SameSite | Strict/Lax/None | Phù hợp flow và CSRF policy |
| Multiple headers | Hai cookie trong một response | Hai Set-Cookie field values riêng |
| Duplicate names | Cookies khác Path/Domain | Parser có chính sách nhất quán |
| Session fixation | Login từ unauthenticated session | Regenerate ID |
| Logout | Xóa cookie + revoke token | Session cũ không được chấp nhận |
| Proxy | HTTP/2 ↔ HTTP/1.x gateway | Không sinh header ngoài ý định |
| Cache | Response riêng tư có Set-Cookie | Không rò qua shared cache |
| Multi-tenant | User A nhận cookie/token B | Không được xảy ra |
| Malformed input | Control chars, encoded delimiters | Fail closed |

Test phải kiểm **behavior**, không chỉ “không trả HTTP 500”.

## 37. Code review: lần theo source → header sink

Những điểm cần tìm:

| Mẫu code | Câu hỏi review |
| --- | --- |
| `setHeader("Set-Cookie", "name=" + value)` | Có raw input trong cookie grammar không? |
| `headers.append("Set-Cookie", rawString)` | String đó đến từ ai, đã serialize đúng chưa? |
| `res.cookie(req.query.name, ...)` | Client có quyền chọn cookie name không? |
| `res.cookie("session", req.body.sessionId)` | Session ID có do server sinh không? |
| `domain: req.body.domain` | Client có đang mở rộng cookie scope không? |
| `sameSite: req.body.sameSite` | Bảo vệ CSRF có bị chọn theo input không? |
| `path: req.query.path` | Scope có bị thay đổi tùy ý không? |
| `Max-Age: userValue` | Thời hạn đã validate kiểu/range chưa? |
| `Set-Cookie` nhiều giá trị bị `join(",")` | Có làm hỏng cú pháp với Expires không? |
| Cookie parser đọc `session` | Nếu hai cookie cùng tên thì sao? |
| Login không rotate ID | Session fixation có thể xảy ra không? |
| Client xem trạng thái admin từ cookie unsigned | Có thiếu server-side authorization không? |
| Proxy custom rewrite Set-Cookie | Có bảo toàn header separation/flags không? |
| Log toàn bộ response headers | Có lộ session token không? |

Điểm bắt đầu là **untrusted data**, nhưng cần theo tới **header serializer/browser cookie store** và **server cookie parser ở request kế tiếp**. Một lỗi có thể phát sinh ở một vòng sau khi cookie bị lưu hoặc trùng tên.

## 38. Sai lầm thường gặp

1. **“Đã chặn CRLF nên không thể có Set-Cookie injection.”** Dấu `;` vẫn có thể làm đổi attributes khi tự nối value vào header.
2. **“Node/Flask đã reject CRLF nên bỏ qua validation.”** Framework không thay schema, name, scope và session policy.
3. **“Cookie là dữ liệu từ server, nên Cookie request đáng tin.”** Client có thể tự gửi hoặc sửa Cookie header.
4. **“Thêm HttpOnly là chống XSS.”** HttpOnly giảm JS đọc cookie, không ngăn script độc hại gửi request cùng origin.
5. **“SameSite=Lax chặn mọi CSRF.”** SameSite có phạm vi site và ngoại lệ browser; còn cần CSRF/Origin checks theo flow.
6. **“Path=/admin cô lập phần admin.”** Path không phải access-control boundary.
7. **“Domain=.example.com an toàn hơn Domain=example.com.”** Dấu chấm đầu không là cơ chế bảo vệ.
8. **“Có Secure nên subdomain không thể ảnh hưởng cookie.”** Secure không kiểm cookie name collision hoặc Domain scope.
9. **“Browser sẽ luôn chọn cookie đầu tiên.”** Duplicate-name ordering không phải security contract.
10. **“Session ID lấy từ cookie có thể tái dùng sau login.”** Cần regenerate/rotate và invalidate khi đổi privilege.
11. **“Có thể gom mọi Set-Cookie bằng dấu phẩy.”** Set-Cookie là header đặc biệt, ngày Expires còn chứa dấu phẩy.
12. **“Percent-encode nguyên header là an toàn.”** Đã encode cả cú pháp header, sai mục tiêu.
13. **“Cookie value đã ký thì header injection không còn.”** Chữ ký bảo vệ integrity của value theo design, không thay header serialization.
14. **“Cookie prefix thay thế authorization.”** Prefix giới hạn scope theo browser, không quyết định quyền nghiệp vụ.
15. **“HTTP/2 không có CRLF nên hạ tầng không thể bị header injection.”** Gateway/proxy chuyển giao thức vẫn cần kiểm thử.
16. **“Chỉ test chuỗi header, không cần browser.”** Domain, Path, HttpOnly, SameSite, prefix và duplicate behavior cần test browser.
17. **“Xóa cookie là đủ logout.”** Server session/token còn hiệu lực có thể vẫn bị tái sử dụng.
18. **“Tất cả subdomain nội bộ đều cùng quyền.”** Một sibling subdomain bị compromise có thể ảnh hưởng scope chung.

## 39. Tình huống tự luyện

**Tình huống A — Theme bị ghép vào Set-Cookie.** Backend nhận raw `theme` và nối `Set-Cookie: theme=<input>; Path=/`.

*Phân tích:* Data đã được ghép thành cookie grammar. Dùng enum validation và cookie API của framework.

**Tình huống B — CRLF trong value.** Test gửi value chứa `\r\nX-Demo: extra`.

*Phân tích:* Trên stack yếu kém có thể gây response header splitting. Modern frameworks thường reject; cần test toàn bộ stack và không cho raw value vào header.

**Tình huống C — Không có CRLF nhưng có semicolon.** Input `dark; SameSite=None` được nối thủ công.

*Phân tích:* Đây là khả năng cookie attribute injection; chặn CRLF chưa giải quyết gốc rễ.

**Tình huống D — Admin chọn Domain.** Endpoint nội bộ nhận `domain` từ request để tạo cookie phiên.

*Phân tích:* User/admin content không đồng nghĩa quyền cấu hình cookie scope. Domain phải đến từ cấu hình tin cậy và mapping server-side.

**Tình huống E — Sibling subdomain đặt cookie session.** App và một widget có chung parent domain, server app đọc cookie trùng tên.

*Phân tích:* Có rủi ro cookie tossing/collision. Dùng host-only/`__Host-`, token validation, duplicate policy, origin separation khi cần.

**Tình huống F — Login không đổi session ID.** Người dùng chuyển từ anonymous sang authenticated nhưng giữ cùng ID.

*Phân tích:* Session fixation risk. Regenerate ID khi login hoặc privilege escalation, revoke old session.

**Tình huống G — HttpOnly được bật.** Team kết luận trang đã hết XSS.

*Phân tích:* Không. HttpOnly bảo vệ một phần truy cập cookie từ JS, không thay output encoding hoặc CSP/CSRF policy.

**Tình huống H — SameSite=None.** Widget cross-site cần cookie và developer tắt mọi CSRF kiểm tra.

*Phân tích:* SameSite=None không phải permission model; cần Secure, browser privacy constraints và CSRF/authorization theo flow.

**Tình huống I — Proxy gộp hai Set-Cookie.** Response có `Expires=Wed, ...` và middleware dùng `join(",")`.

*Phân tích:* Có thể làm hỏng header semantics. Giữ nhiều Set-Cookie values riêng biệt.

**Tình huống J — Logout chỉ xóa browser cookie.** Token phiên vẫn hợp lệ trên server.

*Phân tích:* Người giữ token cũ có thể tái sử dụng nếu không có revocation/expiry đúng. Logout phải xử lý server session lifecycle.

**Tình huống K — Client gửi `Cookie: admin=true`.** Backend tin đây là quyền admin.

*Phân tích:* Cookie request là dữ liệu client điều khiển. Quyền phải được xác minh từ session và backend policy.

**Tình huống L — Response có Set-Cookie bị shared cache.** Một user nhận session cookie của user khác sau cache hit.

*Phân tích:* Đây là cache isolation và session disclosure nghiêm trọng. Cần cache policy, variation và test multi-user.

## 40. Checklist cuối bài

- [ ] Đã phân biệt `Set-Cookie` response và `Cookie` request.
- [ ] Cookie name là **literal/allowlist phía server**, không lấy raw từ client.
- [ ] Cookie value có schema/enum hoặc token sinh bởi server, không là cú pháp do client tự định nghĩa.
- [ ] Không tự ghép raw input vào `Set-Cookie` header string.
- [ ] Dùng cookie serializer/API framework và HTTP header validation được duy trì.
- [ ] Kiểm CR, LF, CRLF, control chars, delimiter `;`, `=`, quotes và Unicode.
- [ ] Không decode percent-encoded user input rồi đưa thẳng vào header raw.
- [ ] Cookie attributes `Domain/Path/Secure/HttpOnly/SameSite/Max-Age/Expires` do server policy quyết định.
- [ ] Session cookie host-only khi phù hợp, cân nhắc `__Host-` với `Secure`, `Path=/`, không Domain.
- [ ] Không dùng Path như quyền tách các ứng dụng cùng origin.
- [ ] Đã đánh giá Domain scope và quyền của các sibling subdomains.
- [ ] Không có cookie tossing/duplicate-name ambiguity làm server đọc sai token.
- [ ] Session ID do server tạo đủ entropy, được rotate khi login/escalation và revoke khi logout.
- [ ] Server xác minh session token và authorization, không tin raw Cookie header.
- [ ] HttpOnly, Secure, SameSite được chọn theo flow và test trong browser.
- [ ] SameSite không thay CSRF protections/Origin checks cho tác vụ nhạy cảm.
- [ ] Nhiều Set-Cookie headers được giữ riêng, không gộp thành chuỗi dấu phẩy.
- [ ] Max-Age/Expires và đơn vị thời gian của từng framework được kiểm đúng.
- [ ] Cookie deletion dùng đúng name/Domain/Path và invalidation server-side.
- [ ] HTTP/1.x, HTTP/2/3 và proxy/gateway headers behavior được kiểm theo hạ tầng thực.
- [ ] Response chứa session cookie không bị cache sai qua CDN/shared cache.
- [ ] Log/tracing/error response không lộ giá trị session hoặc raw cookie headers.
- [ ] Có unit test schema và integration test headers thực.
- [ ] Có browser test `__Host-`, Domain/Path, SameSite, duplicate names và phiên đăng nhập.
- [ ] Test quyền cross-tenant/cross-user độc lập với cookie serialization.

## 41. Ghi nhớ

- **Set-Cookie injection** xảy ra khi data không tin cậy được diễn giải thành **cú pháp HTTP response header hoặc cookie attributes** thay vì chỉ là value.
- **CRLF response splitting** và **semicolon/attribute injection** là các ranh giới khác nhau: chặn một dạng không tự chặn dạng kia.
- Giải pháp chính là **cookie name/policy cố định, value schema hoặc server-generated token, serializer của framework và header validation**; không ghép raw Set-Cookie string.
- **Domain, Path và duplicate cookie names** có thể gây cookie tossing; host-only/`__Host-` giúp giảm một số rủi ro, nhưng **không thay session validation và authorization**.
- **Secure, HttpOnly, SameSite** giải quyết những mối đe dọa riêng; không một flag đơn lẻ thay XSS prevention, CSRF controls hoặc server-side access control.
- **Session fixation** cần quản lý vòng đời: rotate ID khi đăng nhập/thay quyền, invalidate khi logout và không tin client tự chọn session ID.
- Test cần bao phủ **header serializer, HTTP/proxy stack, browser cookie store, server cookie parser và session lifecycle**, không chỉ một chuỗi input.
