# Quy tắc truyền token

## 1. Vì sao truyền access token đúng cách là một yêu cầu bảo mật?

Trong OAuth 2.0, **access token** là credential mà OAuth client trình cho **Resource Server (RS)** để gọi API. Với loại **Bearer**, bên nắm giữ chuỗi token có thể thử sử dụng nó **mà không cần chứng minh một khóa mật mã riêng**. Vì vậy, **đường đi của token** từ Authorization Server (AS) qua client đến RS là một phần của ranh giới bảo mật.

Trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, token thường là **opaque access token**: RS không đọc trực tiếp claims từ chuỗi; thay vào đó RS dùng **token introspection** theo RFC 7662, hoặc cơ chế trạng thái đáng tin cậy đã thống nhất, để xác minh token còn hiệu lực, scope, audience và các ràng buộc.

Nhưng **opaque không có nghĩa an toàn khi bị lộ**. Một token ngẫu nhiên khó đoán vẫn là credential có thể bị lấy từ log, URL hoặc browser và sử dụng lại. Hệ thống an toàn phải tách rõ:

- **Phát hành:** AS xác thực grant/client, quyết định scope, audience, thời hạn và phát hành token.
- **Truyền:** Client gửi đúng token trên kênh phù hợp, không để lộ qua URL, log, redirect hoặc proxy.
- **Xác minh:** RS nhận token qua giao thức được hỗ trợ, xác minh trạng thái và metadata tin cậy.
- **Phân quyền:** RS kiểm tra đúng API đích, scope và quyền đối với dữ liệu cụ thể.
- **Vòng đời:** Token hết hạn, thu hồi, cache introspection và sự cố AS được xử lý an toàn.

**Quy tắc mặc định đối với HTTP API:** truyền access token bằng header **`Authorization: Bearer <access-token>` trên HTTPS**, chỉ một phương thức truyền token cho mỗi request; đừng đưa Bearer token vào URL.

Ví dụ:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_9Zx...illustrative-token
Accept: application/json
~~~

Token trong ví dụ là giá trị giả để minh họa. **Không** dùng ví dụ này như credential thật, không nhúng token production vào bài học, test fixture công khai hoặc ảnh chụp màn hình.

## 2. Bảy bất biến của quá trình truyền Bearer token

Một thiết kế vận chuyển an toàn cần giữ các điều kiện sau xuyên suốt client, mạng, gateway và RS:

| Bất biến | Lý do |
| --- | --- |
| **Đúng nơi nhận** | Không gửi token tới host, audience hoặc endpoint ngoài danh sách tin cậy |
| **Kênh bảo mật** | Dùng HTTPS/TLS và xác minh chứng chỉ để tránh bị nghe lén, sửa request |
| **Một nguồn credential/request** | Tránh xung đột giữa header, body và query gây token confusion |
| **Không rò rỉ ngoài dự kiến** | Redact token ở log, trace, monitoring, crash report, redirect và URL |
| **Không tự sửa token** | Access token là chuỗi opaque; không cắt prefix, parse claims hay đổi chữ hoa/thường |
| **Chỉ tin sau xác minh** | Header Bearer đúng cú pháp **không** chứng minh token active hoặc đủ quyền |
| **Thất bại thì không cấp quyền** | Khi introspection không khả dụng và không có cache tin cậy còn hạn, RS phải fail closed |

Những bất biến này **không phụ thuộc opaque hay JWT**. Một JWT Bearer access token cũng phải được vận chuyển và bảo vệ như Bearer credential; khác biệt chủ yếu nằm ở cách RS xác minh token.

## 3. RFC 6750 định nghĩa những cách truyền Bearer token nào?

**RFC 6750 — OAuth 2.0 Bearer Token Usage** mô tả ba phương thức truyền Bearer access token từ client tới Resource Server:

| Cách truyền | Ví dụ vị trí | Khuyến nghị |
| --- | --- | --- |
| **HTTP Authorization header** — §2.1 | `Authorization: Bearer <token>` | **Ưu tiên cho HTTP API** |
| **Form-encoded request body** — §2.2 | `access_token=<token>` trong body `application/x-www-form-urlencoded` | Chỉ dùng khi có lý do tương thích và đúng toàn bộ điều kiện của chuẩn |
| **URI query parameter** — §2.3 | `/resource?access_token=<token>` | **Không khuyến khích** vì URL dễ lộ credential |

RFC 6750 yêu cầu client **không được dùng nhiều hơn một phương thức truyền access token trong cùng một request**. Ví dụ, không gửi đồng thời header Bearer và query parameter `access_token`.

Không được diễn giải việc một phương thức được tiêu chuẩn mô tả là khuyến nghị sử dụng phương thức đó cho API mới. **Authorization header** phù hợp và an toàn hơn trong đa số thiết kế hiện đại.

### Dòng chảy minh họa

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant P as Reverse Proxy / Gateway
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>P: HTTPS + Authorization: Bearer opaque-token
    P->>P: TLS, routing, giới hạn header, redact log
    P->>RS: Chuyển credential qua hop tin cậy
    RS->>AS: Introspection qua HTTPS + xác thực RS
    AS-->>RS: active, scope, aud, iss, exp theo contract
    RS->>RS: Kiểm tra token, required scope, quyền bản ghi
    RS-->>C: 200 hoặc 401/403/503 phù hợp
~~~

Ở đây gateway không mặc nhiên thay thế trách nhiệm của RS. Nếu gateway xác minh và cấp assertion nội bộ thay RS, phải thiết kế rõ **ranh giới tin cậy giữa các hop**; không coi header `X-Authenticated-User` từ client là metadata tin cậy.

## 4. Cách ưu tiên: HTTP Authorization header

Một Bearer access token thường được trình trong request:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_G8a...random-reference
Accept: application/json
~~~

Với token response:

~~~json
{
  "access_token": "ot_G8a...random-reference",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
~~~

Client dùng đúng giá trị `access_token` mà AS phát hành và **token type** mà AS công bố. Không tự thêm `Bearer` vào **giá trị token lưu trong kho**; `Bearer` là tên scheme của header, không phải một phần access token.

Ví dụ ghép header:

~~~text
token_value = token_response.access_token
token_type  = token_response.token_type
require token_type matches supported Bearer scheme

headers["Authorization"] = "Bearer " + token_value
send_to_registered_https_resource_server(headers)
~~~

Đây là **mã giả**. Client thực tế nên sử dụng thư viện OAuth/HTTP phù hợp để quản lý token, HTTPS, redirect và lifecycle thay vì tự xây toàn bộ protocol.

### 4.1. Cú pháp Bearer credential

RFC 6750 §2.1 quy định cú pháp credential tương thích token dạng `b64token` với các ký tự được cho phép:

~~~text
credentials = "Bearer" 1*SP b64token
b64token    = 1*( ALPHA / DIGIT / "-" / "." / "_" / "~" / "+" / "/" ) *"="
~~~

Tên authentication scheme của HTTP là **không phân biệt chữ hoa/chữ thường** theo quy tắc HTTP; khi tạo request, nên dùng cách viết thông dụng `Bearer`. Giá trị **token** lại phải được giữ **nguyên vẹn**, không đổi chữ hoa/thường hay bỏ dấu `=` hoặc các ký tự khác.

**`b64token` trong ABNF không có nghĩa token bắt buộc chứa payload Base64 hay là JWT.** Nó mô tả những ký tự có thể mang trong header. Không coi cú pháp này là bằng chứng token hợp lệ.

### 4.2. Trích xuất một credential duy nhất

RS hoặc gateway nên dùng parser HTTP framework được bảo trì, có quy tắc xử lý rõ:

- Thiếu `Authorization` ở endpoint cần xác thực → yêu cầu Bearer credential.
- Header sai cú pháp, token rỗng hoặc độ dài quá giới hạn chính sách → từ chối.
- Nhiều header Authorization hoặc nhiều cách trình token gây nhập nhằng → từ chối theo quy tắc, không nối chuỗi bừa bãi.
- Không chấp nhận `Bearer null`, `Bearer undefined` hoặc chuỗi placeholder do client lỗi như token hợp lệ.
- Sau khi trích token, **phải** xác minh bằng AS/RS policy; không cấp quyền chỉ nhờ parse thành công.

Một giới hạn độ dài có thể ngăn request làm cạn tài nguyên, nhưng **không được ràng buộc vào format/prefix phiên bản cụ thể** nếu AS có thể đổi độ dài opaque token. Các giới hạn cần được thống nhất giữa AS, client, gateway và RS.

## 5. Cách truyền qua form-encoded body: điều kiện và giới hạn

RFC 6750 §2.2 cho phép truyền access token trong **HTTP request entity-body** ở các điều kiện hẹp, chẳng hạn:

~~~http
POST /legacy-api/lookup HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

access_token=<opaque-access-token>&order_id=123
~~~

Đây là **ví dụ tương thích**, **không phải cách đề xuất** cho API mới.

Các điều kiện chính của phương thức này theo RFC 6750:

1. Request body được mã hóa **`application/x-www-form-urlencoded`** và có một entity-body đơn phần (*single-part*).
2. Body tuân cú pháp form encoding liên quan và dùng ký tự ASCII trong biểu diễn truyền tải.
3. HTTP method phải có **ngữ nghĩa request body được xác định**; **không dùng phương thức body này với GET**.
4. **Không** sử dụng nếu client có thể dùng cách truyền qua `Authorization` header phù hợp; body method **SHOULD NOT** được dùng trừ khi cách header không khả dụng.
5. Chỉ dùng **một phương thức truyền token**: không đồng thời đặt Bearer token trong header hoặc URL query.

Không tự nhận JSON như sau là phương thức form-encoded được chuẩn hóa:

~~~json
{
  "access_token": "<opaque-access-token>",
  "order_id": "123"
}
~~~

Một API có thể định nghĩa định dạng JSON riêng, nhưng **đó không phải Bearer token transport form-encoded chuẩn của RFC 6750**. Bỏ token vào JSON body còn tạo nguy cơ rò rỉ qua request logging và middleware thu thập payload.

Nếu phải duy trì endpoint legacy dùng body, cần **đánh giá log/redaction, cache, tracing, request replay và chính sách chặn request đa nguồn**. Nên có kế hoạch chuyển sang header.

## 6. Cách truyền qua URL query: vì sao nên tránh?

Ví dụ **không khuyến nghị**:

~~~http
GET /api/orders/123?access_token=<opaque-access-token> HTTP/1.1
Host: api.example.com
~~~

URL thường được xử lý như **định danh tài nguyên có thể chia sẻ**, còn Bearer token là **bí mật cần kiểm soát**. Nếu token nằm trong query:

| Bề mặt | Cách token có thể lộ |
| --- | --- |
| **Browser** | History, bookmark, copy/paste, ảnh chụp màn hình |
| **Referrer** | Thông tin URL có thể bị chuyển tiếp theo referrer policy/redirect và ngữ cảnh truy cập |
| **Reverse proxy / CDN** | Access logs, cache key, request analytics |
| **Application logs / tracing** | URL nguyên bản thường được ghi theo request |
| **Monitoring / APM** | Tham số query có thể đi vào span attributes hoặc error reports |
| **Bên thứ ba** | URL được chia sẻ vào ticket, chat, tài liệu hoặc công cụ hỗ trợ |

RFC 6750 §2.3 mô tả query parameter vì nhu cầu tương thích, **đồng thời lưu ý phương thức này không được khuyến khích** do nhược điểm bảo mật. Nếu buộc dùng, client **SHOULD** gửi `Cache-Control: no-store` và server response thành công **SHOULD** dùng `Cache-Control: private` theo RFC 6750. Điều đó **không khử hết rủi ro log, history hoặc referrer**.

Ví dụ chỉ để nhận biết những header giảm tác động với API cũ:

~~~http
GET /legacy/resource?access_token=<opaque-access-token> HTTP/1.1
Host: api.example.com
Cache-Control: no-store
~~~

**Không nên triển khai mới phương thức query chỉ vì đã bổ sung Cache-Control.** Kế hoạch tốt hơn là hỗ trợ header Bearer, xóa token khỏi URL logging/telemetry và di trú client.

### 6.1. Không đưa token vào URL fragment để gọi API

URL fragment như `#access_token=...` **không phải cách truyền Bearer token tới RS qua HTTP request**, vì fragment thường không được gửi trong request HTTP tới server. Các luồng OAuth cũ từng dùng fragment trong redirect, nhưng không nên tự biến chúng thành phương thức gửi access token tới API.

Với ứng dụng browser mới, nên dùng Authorization Code + PKCE theo hướng dẫn bảo mật hiện đại thay vì phát access token trực tiếp trong URL redirect. Client phải tuân flow/response mode mà AS hỗ trợ và các biện pháp chống token leakage.

## 7. Mỗi HTTP request chỉ dùng một phương thức truyền access token

**RFC 6750 yêu cầu client không dùng nhiều hơn một phương thức truyền token trong mỗi request.** Các tổ hợp sai:

~~~http
GET /api/orders?access_token=<token-A> HTTP/1.1
Host: api.example.com
Authorization: Bearer <token-B>
~~~

Hoặc:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <token-A>
Content-Type: application/x-www-form-urlencoded

access_token=<token-B>&order_id=123
~~~

Kể cả `token-A` và `token-B` trùng nhau, request vẫn dùng **nhiều phương thức truyền**. Điều này có thể tạo khác biệt giữa gateway, proxy, middleware và backend:

- Gateway xác minh header Bearer nhưng backend dùng token trong query.
- Middleware ghi log body token nhưng SecurityFilter xử lý header khác.
- Một tầng xác định tenant theo token A, tầng khác xử lý tài nguyên dưới quyền token B.
- Một chuỗi header trùng lặp bị các thành phần HTTP nối/chuẩn hóa khác nhau.

**Chính sách an toàn của RS:** chỉ chấp nhận kênh Authorization header cho API mới; phát hiện/loại bỏ request nhiều nguồn hoặc kênh không được hỗ trợ, và trả `invalid_request` khi thích hợp. Không chọn ngẫu nhiên “token đầu tiên” rồi để tầng khác dùng token còn lại.

Đồng thời, không dùng các header tùy tiện `X-Access-Token`, `X-Token`, `X-Authorization` thay cho Bearer scheme nếu không có giao thức được tài liệu hóa và kiểm thử kỹ. Chúng có thể bị log hoặc xử lý không thống nhất.

## 8. HTTPS/TLS là điều kiện tiên quyết khi mang Bearer token

**Bearer token không tự chứng minh bên cầm token là chủ hợp pháp.** Nếu truyền trên HTTP plaintext, người đứng trên đường mạng có thể lấy và phát lại token.

~~~mermaid
flowchart LR
    C[Client giữ Bearer token] -->|HTTPS / TLS đã xác minh| GW[Trusted Gateway]
    GW -->|mTLS hoặc TLS/hop được bảo vệ| RS[Resource Server]
    RS -->|HTTPS / xác thực RS| AS[Authorization Server]
    AS -->|Quyết định introspection| RS
~~~

Các yêu cầu vận hành:

1. Chỉ gửi credential tới **HTTPS origin đã được client tin và cấu hình**, không tự suy ra origin từ token.
2. Xác minh **chứng chỉ máy chủ** và hostname; không tắt TLS verification để “sửa lỗi môi trường”.
3. Sử dụng phiên bản TLS và cipher suite đáp ứng chính sách bảo mật hiện hành; không dùng thiết lập lỗi thời từ ví dụ cũ của chuẩn.
4. Bảo vệ **mọi hop có credential**, kể cả sau TLS termination ở gateway, không chỉ chặng Internet.
5. Hạn chế quyền truy cập memory dumps, logs, proxy capture, debugging tools và hệ thống tracing có thể nhìn thấy token sau khi giải mã TLS.
6. Không dùng `http://` fallback khi gọi API hoặc introspection.

**TLS termination không xóa trách nhiệm bảo mật của mạng nội bộ.** Gateway hoặc service mesh có thể nhìn thấy Authorization header sau giải mã; cần bảo vệ đường downstream bằng mTLS/TLS hoặc cơ chế an toàn được kiểm chứng, RBAC service-to-service và giới hạn egress.

### 8.1. Redirect là điểm dễ làm rò token

Nếu client gửi Bearer token đến `https://api.example.com` và server trả redirect tới domain khác, HTTP library có thể có các hành vi khác nhau về việc **giữ, bỏ hoặc chuyển tiếp Authorization**.

Quy tắc an toàn:

- Không tự động **chuyển Bearer token qua redirect sang origin không tin cậy**.
- Ưu tiên gọi thẳng endpoint cuối cùng đã cấu hình và giảm redirect của protected API.
- Nếu cần follow redirect, chỉ làm trong **allowlist origin** và bảo đảm thư viện **không gửi credential tới host khác**.
- Không dùng 30x từ token endpoint hoặc resource endpoint để chuyển credential sang site lạ.
- Test cả chuyển hostname, HTTP↔HTTPS, thay đổi port, các status redirect và đường gọi qua gateway.

**Không dựa vào giả định mọi HTTP client tự loại Authorization khi cross-origin.** Hành vi có thể khác theo client, version và cách cấu hình; cần thử nghiệm và giới hạn rõ.

## 9. Proxy, gateway, load balancer và service mesh

Trong thực tế, Bearer token thường đi qua nhiều thành phần:

~~~text
Browser / Mobile / Backend Client
    -> WAF / Edge Gateway
    -> API Gateway / Load Balancer
    -> Reverse Proxy
    -> Resource Server
    -> Authorization Server (introspection)
~~~

Các thành phần này cần nhất quán về:

- **Forwarding:** chỉ chuyển credential đến service đúng audience/route; không gắn header Authorization vào request đến service thứ ba.
- **Header parsing:** giới hạn kích thước, tránh nhiều Authorization header, header injection hoặc request smuggling.
- **Logging:** redact `Authorization` (không chỉ một phần), query `access_token` và các header chứa secret.
- **Auth offload:** nếu gateway xác minh token thay RS, downstream phải **xác thực danh tính gateway** và từ chối assertion do client giả mạo.
- **TLS/mTLS:** bảo vệ credential khi đi qua các hop nội bộ.
- **Caching:** không để response riêng tư được shared cache phục vụ cho caller khác.
- **Routing:** audience và tenant/issuer phải được chọn từ cấu hình tin cậy, không từ metadata chưa xác minh.

### 9.1. Ví dụ header không được tin trực tiếp

~~~http
GET /internal/orders HTTP/1.1
Host: orders.internal
X-Authenticated-User: admin
X-Scopes: orders.write
~~~

Các header này **không phải bằng chứng OAuth**, nếu chúng có thể được client gửi thẳng. Chỉ khi có thiết kế gateway-authentication đáng tin cậy — ví dụ gateway loại bỏ header client, tự tạo assertion đã được ký hoặc gửi qua kênh xác thực nội bộ — RS mới được tiêu thụ chúng theo hợp đồng.

Nếu RS cũng cho phép truy cập trực tiếp bỏ qua gateway, phải bảo vệ **đường trực tiếp**; không mặc định mọi request đều đã đi qua bộ lọc ở gateway.

## 10. Truyền token từ browser: CORS, XSS và BFF

Một browser app dùng `fetch` có thể gửi Authorization header:

~~~javascript
async function getOrder(accessToken, orderId) {
  const response = await fetch(
    "https://api.example.com/orders/" + encodeURIComponent(orderId),
    {
      method: "GET",
      headers: {
        Authorization: "Bearer " + accessToken,
        Accept: "application/json"
      },
      redirect: "error"
    }
  );
  return response;
}
~~~

Đây là ví dụ **minh họa về truyền header**, không hướng dẫn lưu access token trực tiếp trong JavaScript theo mọi threat model. Trong ứng dụng thật, client cần quản lý vòng đời token, lỗi mạng, kiểm tra status và chính sách redirect/URL an toàn.

### 10.1. CORS không phải OAuth authentication

Với request cross-origin dùng Authorization header, trình duyệt thường phải thực hiện **CORS preflight** để kiểm tra policy server. CORS quyết định **JavaScript từ origin nào được phép đọc response và thực hiện những request được browser kiểm soát**, không thay cho kiểm tra token tại RS.

RS cần:

- Chỉ cho phép những **origin** đã đăng ký (khi dùng cross-origin browser app).
- Cấu hình `Access-Control-Allow-Headers` chứa `Authorization` khi muốn browser gửi header.
- Cấp chính sách method/header cần thiết, không bật mọi origin thiếu kiểm soát.
- Không tin rằng request bỏ qua browser/CORS sẽ bị chặn: backend client hoặc script có thể gọi API trực tiếp.

**CORS không phải cơ chế chống token bị lấy cắp**. Một kẻ đã có Bearer token có thể thử dùng client không chịu CORS browser để gọi API.

### 10.2. XSS và cách giữ token

Nếu JavaScript độc hại chạy trong origin của ứng dụng, nó có thể đọc token mà JavaScript hợp lệ đọc được hoặc thực hiện hành động thay người dùng trong ngữ cảnh đó.

Các biện pháp gồm:

- Chống XSS tại nguồn: escaping theo ngữ cảnh, tránh HTML injection, CSP phù hợp.
- Giảm quyền và tuổi thọ token; không đặt access token trong URL.
- Hạn chế thư viện bên thứ ba có quyền chạy trong origin.
- Cân nhắc **Backend For Frontend (BFF)** giữ access token ở backend thay vì trả token trực tiếp cho browser.

### 10.3. BFF và cookie không phải Bearer header từ browser

Trong mô hình BFF, browser có thể gửi một **session cookie** đến BFF, còn BFF gửi `Authorization: Bearer <token>` tới RS. Như vậy JavaScript phía browser không nhất thiết nhìn thấy Bearer access token.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as Backend For Frontend
    participant RS as Resource Server
    B->>F: HTTPS + session cookie
    F->>F: Xác minh session, CSRF policy
    F->>RS: HTTPS + Authorization: Bearer token
    RS-->>F: API response
    F-->>B: Data đã lọc theo quyền
~~~

**Cookie** lại chịu các vấn đề khác: CSRF, SameSite, Secure, HttpOnly, session fixation và cookie domain/scope. Một thiết kế BFF tốt xử lý cả CSRF/session security, không coi việc “đã ẩn Bearer token khỏi browser” là đủ.

## 11. Token được phát hành qua token endpoint khác token được sử dụng tại RS

Phân biệt các giao tiếp:

| Tương tác | Credential / thông tin được gửi | Mục đích |
| --- | --- | --- |
| **Client → AS token endpoint** | Authorization code + PKCE hoặc grant; client authentication khi cần | Xin access token |
| **AS → Client token response** | `access_token`, `token_type`, `expires_in`, `scope` khi phù hợp | Trả credential và metadata cấp phát |
| **Client → RS API** | `Authorization: Bearer <access_token>` | Trình access token để truy cập tài nguyên |
| **RS → AS introspection** | Access token trong `application/x-www-form-urlencoded` body + authentication của RS | AS xác minh trạng thái/metadata token |
| **Client → AS refresh endpoint** | Refresh token theo grant + client binding | Xin access token mới, không gửi refresh token tới RS |
| **Client được phép → AS revocation endpoint** | Token cần thu hồi theo RFC 7009 + xác thực nếu cần | Đề nghị AS vô hiệu token |

Điểm rất dễ nhầm: **RS gửi access token trong body khi gọi RFC 7662 introspection** là **giao thức introspection giữa RS và AS**, **không phải** lời khuyên để OAuth client gửi access token trong body của request tới resource endpoint. Hai giao thức có vai trò và quy tắc bảo vệ khác nhau.

### 11.1. Ví dụ AS trả Bearer token

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ot_Kg4...random-token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
~~~

Client không gửi `client_secret`, `refresh_token` hoặc `authorization_code` đến RS để thay access token. Đồng thời **không gửi access token tới endpoint AS không liên quan** chỉ vì token đang có sẵn trong bộ nhớ.

## 12. Không chuyển tiếp token sang API khác audience

Trong microservices:

~~~text
Browser -> API Gateway -> Orders API -> Payments API
~~~

AS cấp một access token với audience `https://api.example.com/orders`. Orders API có thể cần gọi Payments API để tính phí, nhưng **không được mặc định chuyển nguyên Bearer token Orders xuống Payments**.

Ví dụ tình huống sai:

~~~text
Incoming:
  Authorization: Bearer T-orders
  aud(T-orders) = Orders API

Orders -> Payments:
  Authorization: Bearer T-orders   # Sai audience cho Payments
~~~

Đường đi an toàn hơn:

1. Orders API xác thực và phân quyền request gốc.
2. Nếu có quyền gọi Payments, Orders dùng **client credentials riêng** hoặc **token exchange/delegation** theo chính sách AS để nhận token **dành cho Payments**.
3. Token downstream có audience Payments, scope tối thiểu và chủ thể/actor được ràng buộc theo hợp đồng.
4. Payments xác minh **chính token dành cho mình**, thay vì tin rằng Orders đã xác minh một token khác.

RFC 8693 mô tả **OAuth 2.0 Token Exchange** nếu hệ thống hỗ trợ. Token exchange **không mặc nhiên cho phép nâng quyền**; AS vẫn kiểm tra caller, grant, resource, scope và chính sách.

Nếu dùng gateway để forward đã kiểm soát, phải ghi rõ **ai là bên chịu trách nhiệm kiểm tra audience** ở mỗi hop. Không dùng “cùng một AS phát hành” để hợp thức hóa token có audience sai.

## 13. Những giao thức và tình huống truyền token khác

### 13.1. gRPC qua HTTP/2

Với gRPC, client có thể gửi access token trong **request metadata** tương ứng với HTTP Authorization header, nếu API và thư viện gRPC dùng giao thức Bearer đó:

~~~text
gRPC request metadata:
  authorization: Bearer <opaque-access-token>
~~~

HTTP/2 yêu cầu tên field ở dạng lowercase trên wire; điều này **không làm đổi token value**. Metadata có thể bị ghi vào gRPC interceptors hoặc distributed tracing; cần redact credential ở cả client và server interceptor.

RS gRPC vẫn phải kiểm tra token, scope, audience và chính sách nghiệp vụ cho từng RPC. **Không coi một kết nối TCP/TLS hoặc channel gRPC còn sống là quyền gọi mọi method**.

### 13.2. WebSocket từ browser

Browser WebSocket API thông thường **không cho JavaScript tùy ý thêm `Authorization` header trong handshake** như `fetch`. Đó không phải lý do để đưa Bearer access token dài hạn vào query string.

Một số thiết kế có thể cân nhắc:

- **Session cookie** cho WebSocket handshake với xác minh Origin, session/CSRF và policy phù hợp.
- **Short-lived, single-use connection ticket** được cấp qua một HTTPS API đã xác thực, ràng buộc với audience, origin/session và mục đích sử dụng; nếu đưa ticket vào URL, đánh giá rủi ro log và chỉ dùng trong cửa sổ rất ngắn.
- **Authentication message** sau khi thiết lập kênh WSS, với giới hạn thời gian chưa xác thực, hạn chế thao tác và không đưa access token vào log tin nhắn.

Đó là các **giao thức ứng dụng cần thiết kế riêng**, không phải phương thức truyền Bearer token qua HTTP resource request do RFC 6750 mặc định cung cấp. Dù chọn cách nào, không cho message nghiệp vụ nhạy cảm chạy trước khi xác minh và không bỏ qua revalidation/thu hồi cho kết nối tồn tại lâu.

### 13.3. Server-Sent Events và streaming

SSE thường dùng HTTP GET. Vì vậy cách gửi Bearer token trong **form body** không phù hợp, và đưa `access_token` vào query URL vẫn có rủi ro. Nếu browser API không thể thêm Authorization header theo cách ứng dụng cần, có thể dùng `fetch` streaming có header, BFF/session hoặc một thiết kế kết nối được đánh giá bảo mật.

Với stream tồn tại lâu, **token hết hạn trong lúc stream đang mở** cần quy tắc rõ: đóng và yêu cầu kết nối mới, xác minh lại định kỳ hoặc kết hợp chính sách phiên. Đừng coi xác thực thành công ở handshake là giấy phép vô hạn.

### 13.4. Không đưa token vào payload message queue

Khi xử lý bất đồng bộ qua queue, tránh sao chép nguyên Bearer token của người dùng vào message payload hoặc dead-letter queue để worker sử dụng hàng giờ sau. Token có thể hết hạn, sai audience, bị lộ trong hệ thống message hoặc bị replay.

Thay vào đó, worker thường nên dùng **service identity riêng**, hoặc một cơ chế delegation/token exchange có giới hạn và được AS cho phép. Message mang **business identifiers và authorization context được bảo vệ theo hợp đồng**, không là bản sao credential nhạy cảm không cần thiết.

## 14. HTTP caching: đừng để response của người dùng bị phục vụ sai người

Có **hai lớp cache khác nhau** cần phân biệt:

1. **HTTP response cache** ở browser, CDN, proxy hoặc gateway, có thể chứa dữ liệu riêng tư của API.
2. **Introspection result cache** tại RS, lưu quyết định xác minh token trong TTL giới hạn.

Hai lớp này không giải quyết cùng vấn đề.

### 14.1. Caching token response

OAuth 2.0 yêu cầu phản hồi token chứa credential nhạy cảm được bảo vệ, thường có:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"access_token":"<opaque-access-token>","token_type":"Bearer","expires_in":600}
~~~

Không để token response được browser/CDN/proxy cache và phục vụ cho người dùng khác. `Pragma: no-cache` chủ yếu phục vụ tương thích HTTP/1.0; `Cache-Control: no-store` thể hiện ý định không lưu response.

### 14.2. Caching resource response

Một API trả dữ liệu tài khoản qua Bearer authentication có thể dùng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"order_id":"123","status":"DRAFT"}
~~~

Tùy mức nhạy cảm và yêu cầu hiệu năng, tổ chức có thể chọn chính sách cache khác nhưng phải **chứng minh không lẫn dữ liệu giữa users/tenants/audiences**. Đừng nghĩ rằng có Authorization header thì mọi proxy, CDN hoặc custom cache đều tự cấu hình đúng.

Nếu có shared cache ở gateway, cache key và chính sách response phải xét **danh tính, quyền, tenant, audience và các yếu tố ảnh hưởng nội dung**. Trong nhiều API trả dữ liệu riêng tư, **không lưu shared cache** là phương án đơn giản và an toàn hơn.

### 14.3. Cache không biến token thành credential vĩnh viễn

Client giữ access token đến gần `expires_in` có thể sử dụng theo policy; RS lại chỉ được cache **kết quả xác minh** trong TTL riêng. Hai thời hạn này không được nhầm:

~~~text
access_token_lifetime = 600 seconds
introspection_positive_cache_ttl = 15 seconds
~~~

Một token sống 10 phút không có nghĩa RS được cache `active:true` trọn 10 phút. Revocation có thể đến trước khi token hết hạn. Khi TTL hết, RS cần xác minh lại hoặc fail closed nếu không có nguồn dữ liệu đáng tin.

## 15. Bearer challenge và phân loại lỗi HTTP theo RFC 6750

Resource Server có thể dùng **`WWW-Authenticate`** để thông báo scheme Bearer và lỗi liên quan. Cần phân biệt **không có token**, **request sai cách truyền**, **token không hợp lệ** và **token hợp lệ nhưng thiếu quyền**.

| Tình huống | Ý nghĩa | Phản hồi thường thích hợp |
| --- | --- | --- |
| Không có Bearer credential trên endpoint được bảo vệ | Chưa xác thực | HTTP 401, `WWW-Authenticate: Bearer` |
| Cùng request gửi token qua header và query/body | Sai cách trình credential | `invalid_request`, thường HTTP 400 |
| Header sai định dạng hoặc token rỗng | Request Bearer không hợp lệ | HTTP 400 hoặc 401 tùy lỗi và cách xử lý RFC |
| Token không tồn tại, hết hạn hoặc bị thu hồi | `invalid_token` | HTTP 401 |
| Token đang hoạt động nhưng sai audience hoặc issuer | Không được chấp nhận ở RS hiện tại | Thường HTTP 401 / `invalid_token` |
| Token hợp lệ nhưng không có scope cần thiết | `insufficient_scope` | HTTP 403 |
| Token đúng scope nhưng chủ thể không được phép trên bản ghi | Lỗi authorization nghiệp vụ | HTTP 403 hoặc 404 theo chính sách |
| Không thể introspect do AS timeout hoặc HTTP 5xx | **Lỗi xác minh hạ tầng** | Fail closed; có thể HTTP 503 |

Ví dụ HTTP challenge không có credential:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

Ví dụ token invalid:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
~~~

Ví dụ request dùng hai cách truyền token:

~~~http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
Cache-Control: no-store
~~~

**Không trả raw token hoặc metadata introspection nhạy cảm trong error message**. `realm`, `error_description` và `scope` nếu được dùng cần tránh tiết lộ danh tính/resource không thuộc quyền biết của caller.

### 15.1. Kết quả introspection HTTP 200 có thể là token inactive

Một request introspection **thành công về mặt HTTP** có thể trả:

~~~json
{"active": false}
~~~

RS phải từ chối token. Không lấy status HTTP 200 của introspection làm kết luận `authenticated=true`.

### 15.2. Không nhầm lỗi RS gọi AS với lỗi client gọi RS

Nếu AS trả HTTP 401 vì **RS dùng sai credential introspection**, nguyên nhân là **đường RS → AS**, không thể kết luận access token của client sai. RS vẫn không được cấp quyền, nhưng cần phân loại cảnh báo cấu hình/hạ tầng phù hợp thay vì trả thông điệp “người dùng nhập sai mật khẩu”.

## 16. Quá trình xác minh sau khi đã nhận Bearer token

Sau khi trích Bearer token, Resource Server cần thực hiện các bước độc lập với hình thức truyền:

~~~mermaid
flowchart TD
    A[Nhận HTTP request] --> H{Có đúng một Bearer credential hợp lệ cú pháp?}
    H -->|Không| BAD[401/400 theo lỗi Bearer]
    H -->|Có| T{Xác minh token qua AS hoặc cache còn hiệu lực?}
    T -->|AS lỗi; không có cache tin cậy| UNAVAILABLE[503 / fail closed]
    T -->|Có kết quả| ACTIVE{active là Boolean true?}
    ACTIVE -->|Không| INVALID[401 invalid_token]
    ACTIVE -->|Có| POLICY{Issuer, audience, exp, sender policy đúng?}
    POLICY -->|Không| INVALID
    POLICY -->|Có| SCOPE{Có required scope?}
    SCOPE -->|Không| DENIED[403 insufficient_scope]
    SCOPE -->|Có| ACL{Quyền trên dữ liệu hợp lệ?}
    ACL -->|Không| FORBIDDEN[403/404 theo policy]
    ACL -->|Có| OK[Xử lý request]
~~~

### 16.1. RS introspect opaque token

Theo RFC 7662, RS thường gửi **POST** tới endpoint tin cậy:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Đừng nhầm chỗ đặt token trong request introspection với request resource của client.** Tại introspection, RS theo **RFC 7662** gửi token cần kiểm tra trong form body, đồng thời xác thực chính RS với AS. Điều đó không thay đổi khuyến nghị client gửi Bearer token tới API qua Authorization header.

AS xác thực và **phân quyền caller introspection** để tránh biến endpoint thành công cụ dò token; request phải qua TLS và không tự chọn AS từ token text.

Response minh họa:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Theo RFC 7662, chỉ `active` là trường Boolean bắt buộc của một phản hồi introspection thành công. Các metadata như `scope`, `aud`, `iss`, `exp` là **tùy chọn theo chuẩn**, nhưng có thể **bắt buộc theo hợp đồng AS–RS**. RS không được đoán những giá trị thiếu từ tên scope, URL API hoặc prefix token.

### 16.2. Audience-aware introspection

AS có thể xác thực danh tính RS caller và **chỉ trả `active:true` cho token có audience của RS đó**. Đó là **một chính sách triển khai**, không phải bảo đảm mặc định của mọi AS theo RFC 7662.

Một hợp đồng chắc chắn có thể yêu cầu AS trả `aud` để RS tự so khớp. Nếu AS không trả `aud` nhưng đã bảo đảm audience theo RS caller, RS phải được cấu hình theo đúng hợp đồng và có test cross-audience. Nếu thiếu cả metadata và bảo đảm tương đương, phải từ chối token.

### 16.3. Không cấp quyền từ header tự khai báo

Client có thể gửi:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
X-Scope: orders.write
X-Username: admin
X-Audience: https://api.example.com/orders
~~~

Ba header `X-...` **không làm token có thêm quyền**. RS phải sử dụng scope/audience/subject đến từ nguồn đã xác minh. Ngay cả khi token hợp lệ và có `orders.read`, RS vẫn phải kiểm tra quyền của chủ thể đối với đơn 123.

## 17. Introspection caching và thu hồi: giới hạn quyết định còn tươi

Opaque reference token có thể tạo chi phí introspection trên mỗi request. Để giảm độ trễ, RS có thể cache **metadata đã xác minh**:

~~~text
max_positive_cache_ttl = 20 seconds
clock_margin = 2 seconds

if exp is provided:
    ttl = max(0, min(
        max_positive_cache_ttl,
        exp - now - clock_margin
    ))
else:
    ttl = policy_defined_short_ttl_or_zero

cache_key = (
    trusted_issuer,
    introspection_caller_identity,
    expected_audience,
    HMAC_SHA256(local_cache_key, opaque_token)
)
~~~

Nếu token còn **11 giây** mới hết hạn, TTL theo ví dụ tối đa **9 giây**. Các con số trên **không phải TTL bắt buộc theo RFC**.

Nguyên tắc cache:

- **Không cache kết quả tích cực vượt `exp`** hoặc vượt hạn do AS–RS quy định.
- **Không dùng kết quả cache chéo issuer/tenant/audience/RS caller**, nhất là khi AS lọc metadata theo caller.
- Token bị thu hồi tại AS có thể vẫn được RS chấp nhận trong cửa sổ cache tích cực còn hạn. Cần có **SLO độ trễ thu hồi** và chiến lược invalidation nếu yêu cầu chặt hơn.
- `active:false` có thể cache rất ngắn theo chính sách, nhưng **không cache lỗi TLS/timeout/5xx như token inactive**.
- Không giữ raw token trong cache key dễ nhìn thấy ở log/metrics; HMAC và cache data vẫn phải bảo vệ.
- Không biến metadata scope được cache thành quyền sở hữu mọi bản ghi; RS phải kiểm tra ACL/tenant hiện hành.

### HTTP cache và introspection cache là hai lớp tách biệt

`Cache-Control: no-store` trên token response hoặc API response không phải cách duy nhất để giới hạn **cache introspection nội bộ**. Cần cấu hình cache kết quả xác minh riêng và nêu rõ nơi đặt, TTL, cơ chế thu hồi, quyền đọc và dữ liệu có thể nhạy cảm.

Một token bị lộ hoặc bị revoke không trở nên “an toàn” chỉ vì giá trị của nó là chuỗi opaque khó giải mã. Những thành phần đang giữ kết quả `active:true` phải chấp hành giới hạn cache.

## 18. Token type và những trường hợp không được gửi bằng Bearer

Khi AS trả `token_type`, client phải tuân cách sử dụng tương ứng. **Không đổi mọi token type thành Bearer cho tiện**.

### 18.1. Bearer token thông thường

~~~http
Authorization: Bearer <access-token>
~~~

Bên giữ token có thể trình credential; RS xác minh token và quyền.

### 18.2. DPoP-bound access token

Với **RFC 9449 — Demonstrating Proof of Possession**, khi token được phát hành để dùng dưới kiểu `DPoP`, request tại RS có dạng:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-dpop-proof-jwt>
~~~

RS phải xác minh proof (chữ ký, phương thức, URL đích, thời điểm, nonce nếu áp dụng, ràng buộc khóa và token) theo RFC 9449. **Chỉ sao chép giá trị access token sang header Bearer mà bỏ proof không đáp ứng bảo vệ DPoP**.

DPoP proof có thông tin về request, nhưng không thay audience/scope hoặc kiểm tra quyền đối tượng. Nếu cả private key và token bị lấy cắp, rủi ro vẫn còn.

### 18.3. mTLS certificate-bound access token

Với **RFC 8705**, token có thể bị **ràng buộc với chứng chỉ client**. Một triển khai có thể vẫn truyền access token trong `Authorization: Bearer <token>`, nhưng RS **phải xác minh TLS client certificate và binding với token**.

Điều này làm rõ hai trục: nhìn thấy Bearer header **không đủ** để kết luận token không sender-constrained nếu hợp đồng AS–RS còn yêu cầu mTLS. Không đánh đồng mTLS client authentication ở token endpoint với việc RS thực thi **certificate-bound token** khi sử dụng.

### 18.4. ID token hoặc refresh token không phải access token để gọi RS

Không gửi **OIDC ID token** như Bearer access token tại API trừ khi API có một giao thức khác được thiết kế rất cụ thể; trong OAuth/OIDC thông thường ID token dành cho client, audience của nó là client. **Refresh token** phải được gửi tới endpoint AS hỗ trợ refresh grant theo hợp đồng, không gửi vào Authorization header của Resource Server.

## 19. Ví dụ triển khai và kiểm soát ở client

### 19.1. cURL gọi API qua header

~~~bash
curl --request GET \
  --url "https://api.example.com/orders/123" \
  --header "Authorization: Bearer ${ACCESS_TOKEN}" \
  --header "Accept: application/json"
~~~

Trong ví dụ, `ACCESS_TOKEN` phải được quản lý an toàn trong môi trường thực thi. **Đừng copy token thật vào shell history hoặc tài liệu hỗ trợ.** Cân nhắc rằng một số hệ thống có thể nhìn thấy đối số process hoặc command logs; hạn chế quyền truy cập host và sử dụng secret management thích hợp. Không bật `-v`/verbose trong môi trường thu thập logs mà chưa che Authorization.

### 19.2. JavaScript backend HTTP client

~~~javascript
async function requestOrder(accessToken, orderId) {
  const target = new URL(
    "/orders/" + encodeURIComponent(orderId),
    "https://api.example.com"
  );
  if (target.origin !== "https://api.example.com") {
    throw new Error("Untrusted resource origin");
  }

  const response = await fetch(target, {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "application/json"
    },
    redirect: "error"
  });

  if (response.status === 401) {
    throw new Error("Access token not accepted");
  }
  if (response.status === 403) {
    throw new Error("Insufficient permission");
  }
  if (!response.ok) {
    throw new Error("Resource request failed");
  }
  return response.json();
}
~~~

Đây là **ví dụ về transport và xử lý lỗi**, không phải OAuth client hoàn chỉnh. Caller vẫn cần nhận token qua grant hợp lệ, không log `accessToken`, chống injection của `orderId` và xử lý retry/token refresh theo chính sách. `redirect:"error"` giúp tránh một dạng chuyển token qua redirect; client khác có thể có cách chặn redirect riêng.

### 19.3. Không tự thêm token vào mọi request toàn ứng dụng

Anti-pattern:

~~~text
global_http_client.default_headers["Authorization"] =
    "Bearer " + access_token

global_http_client.get(user_supplied_url)   # Nguy hiểm nếu URL ngoài AS/RS tin cậy
~~~

Một shared HTTP client có thể bị dùng để gọi **API của bên thứ ba** và làm lộ Bearer token trong Authorization header. Nên ràng buộc token với **specific audience/origin** và tạo HTTP client riêng cho từng resource server.

Nếu cần token cho một API khác, xin token đúng audience thay vì tái sử dụng một Bearer token đang có.

## 20. Ví dụ Spring Security Resource Server

Trong Spring Boot/Spring Security, Resource Server có thể xử lý header Bearer và gọi introspection để xác minh opaque token.

Ví dụ `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
~~~

Credential introspection nằm ở **backend RS** và phải lấy từ secret manager hoặc biến môi trường an toàn, không hardcode vào source hoặc browser. Ví dụ giả định AS hỗ trợ client authentication của RS bằng Basic; nếu AS yêu cầu mTLS/private-key JWT, phải cấu hình introspector HTTP client tương ứng.

Ví dụ cấu hình endpoint:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Ví dụ trên cần các import, dependency và cấu hình method/path phù hợp version Spring Security thực tế. Spring Security thường ánh xạ scope introspection thành authority có tiền tố `SCOPE_`.

**Điểm dễ bỏ sót:** cấu hình `hasAuthority("SCOPE_orders.read")` **không tự xác minh audience/issuer theo policy riêng của API**. Với opaque introspection, cần cấu hình một lớp kiểm tra bổ sung ở `OpaqueTokenIntrospector` hoặc điểm mở rộng xác thực tương đương:

~~~text
function validating_introspector(raw_token):
    principal = trusted_delegate.introspect(raw_token)

    require trusted_issuer_contract(principal)
    require expected_audience_match_or_verified_caller_binding(principal)
    require expiry_and_sender_binding_pass(principal)

    return principal    # Chỉ authorities từ scope đã được AS xác nhận
~~~

Mã trên là **pseudocode**, không phải Java compile trực tiếp. Chính sách xác minh phải chạy **trước khi coi Authentication là hợp lệ**, và controller/service vẫn kiểm tra quyền sở hữu đơn hàng.

### 20.1. Bảo vệ dữ liệu đầu ra khi nhận Bearer token

Ví dụ:

~~~java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(
        @PathVariable String orderId,
        Authentication authentication) {
    return orderService.findOrderVisibleToVerifiedCaller(
        orderId, authentication);
}
~~~

Hàm service phải kiểm tra tenant/subject/ACL; token có `orders.read` không cấp quyền đọc mọi bản ghi. Không lấy `X-Username`, `X-Scope` hoặc `order.owner_id` từ input chưa tin cậy làm căn cứ bỏ qua quyền.

## 21. Khi token không còn hạn hoặc bị thu hồi, client truyền gì?

Client có thể gặp HTTP 401 `invalid_token` khi access token hết hạn hoặc bị vô hiệu. Hành vi tùy grant:

1. **Không gửi lại token invalid liên tục** để mong RS thay đổi kết quả.
2. Nếu có refresh token hợp lệ, client trao đổi với **AS token endpoint** theo refresh grant, có ràng buộc client/rotation và chính sách bảo mật.
3. Nếu refresh bị từ chối hoặc grant kết thúc, client quay lại luồng authorization phù hợp hoặc yêu cầu người dùng đăng nhập lại nếu ứng dụng cần.
4. Token mới phải được dùng đúng **token_type** và **audience**; không chuyển tiếp token cũ tới resource khác.
5. Khi logout hoặc phát hiện lộ token, dùng cơ chế **revocation** và làm sạch dữ liệu local theo chính sách.

Không gửi:

~~~http
Authorization: Bearer <refresh-token>
~~~

đến Resource Server để “thay” access token. Refresh token là credential của **luồng client–AS**, không phải access token dành cho API.

### 21.1. Xử lý retry

Client có thể retry một request khi gặp timeout nhưng cần phân biệt:

- **401 token invalid:** có thể phải xin access token mới, không retry cùng token vô hạn.
- **403 insufficient_scope:** token mới cùng quyền có thể vẫn bị từ chối; cần quyền/grant phù hợp.
- **503 AS verification unavailable:** có thể retry sau backoff có giới hạn; đổi token không nhất thiết sửa được sự cố AS.
- **POST/PATCH có side effect:** không retry mù quáng; cần idempotency key, transaction hoặc phương án chống tạo trùng theo hợp đồng nghiệp vụ.

Khi retry, vẫn áp dụng audience, origin và redirect policy. Không tự gửi token tới URL redirect hoặc endpoint phụ không được xác nhận.

## 22. Threat model và nguyên tắc bảo vệ ở từng lớp

| Lớp | Rủi ro nổi bật | Kiểm soát |
| --- | --- | --- |
| **Authorization Server** | Cấp token quá quyền, response bị cache/log | Client/grant policy, scope/audience tối thiểu, no-store, secrets management |
| **OAuth Client** | Token bị XSS, lộ trong local storage, shell history hoặc URL | Chọn kiến trúc BFF/nơi lưu phù hợp, CSP, không log token, giới hạn lifetime |
| **HTTP library** | Auto-redirect hoặc global headers gửi token sai origin | Per-resource client, allowlist origin, hạn chế redirect |
| **Edge / Reverse proxy** | Log Authorization/query, sai routing, cache trộn user | Redaction, TLS, auth policy, không shared cache dữ liệu riêng tư |
| **Gateway / service mesh** | Tin headers tự khai báo, forward token sang audience khác | Gateway identity và assertion tin cậy, token exchange nếu cần |
| **Resource Server** | Chỉ parse Bearer header, bỏ qua active/audience/scope/ACL | RFC 7662 introspection/validation, least privilege, deny-by-default |
| **Introspection call** | RS dùng sai credential, AS timeout/5xx, leak token qua mạng | HTTPS, xác thực RS, timeout/retry giới hạn, fail closed |
| **Cache / telemetry** | Dữ liệu xác minh cũ hoặc token xuất hiện ở metrics/logs | TTL, phân vùng theo issuer/audience, che credential, quyền đọc chặt |

### Ghi sự kiện bảo mật mà không ghi token

Ví dụ audit:

~~~json
{
  "event": "api.auth.rejected",
  "request_id": "req-204",
  "service": "orders-api",
  "reason_code": "WRONG_AUDIENCE",
  "route": "GET /api/orders/{id}",
  "timestamp": "2026-12-05T02:00:00Z"
}
~~~

Mẫu này **không ghi Bearer token, client secret hoặc nguyên response introspection**. Nếu cần liên kết nhiều sự kiện về cùng token trong vận hành, có thể dùng fingerprint HMAC trong nội bộ, nhưng phải bảo vệ khóa và giảm retention theo chính sách dữ liệu.

Không để URL chứa token, `Authorization`, `DPoP` proof hoặc credentials chạy vào distributed tracing span attributes mà không có cơ chế redact.

## 23. Case study: Shop Web, Orders API, Gateway và Reports Worker

### Bối cảnh

- Authorization Server: `https://auth.example.com`, phát hành opaque access token dạng Bearer.
- Orders API: `https://api.example.com/orders`, yêu cầu `orders.read`/`orders.write`.
- Reports API: `https://api.example.com/reports`, yêu cầu `reports.read`.
- `shop-web`: sử dụng Authorization Code + PKCE, người dùng `user-42`.
- `reports-worker`: confidential client dùng Client Credentials.
- Tất cả request bên ngoài đi qua API Gateway có TLS termination; gateway và RS liên lạc trong mạng dịch vụ được bảo vệ.

### Tình huống A — Truyền header đúng

AS cấp token `T1` cho `shop-web`, scope `orders.read`, audience Orders, TTL 10 phút. Client gửi `Authorization: Bearer T1` qua HTTPS đến Orders. Gateway che header khỏi log, forward đúng route. RS introspect, xác minh `active:true`, audience, scope và user ACL đối với đơn hàng, sau đó trả kết quả.

**Kết luận:** truyền đúng chỉ giúp credential đến đúng nơi; **RS vẫn phải xác minh**.

### Tình huống B — SDK đưa token vào query

Một SDK cũ gọi `GET /orders/123?access_token=T1`. Proxy ghi URL và APM thu thập full URL. Đây là nguy cơ lộ credential ngay cả khi kết nối HTTPS.

**Xử lý:** tắt phương thức query cho API mới, chuyển SDK sang header, xóa hoặc che token khỏi logs/telemetry, đánh giá sự cố và thu hồi token có nguy cơ đã lộ.

### Tình huống C — Redirect cross-origin

Orders API trả HTTP 302 sang `https://reporting.partner.invalid` do cấu hình sai. Client không được chuyển `Authorization: Bearer T1` tới origin lạ. Nếu HTTP library mặc định follow redirect, cần cấu hình hoặc wrapper ngăn chuyển credential cross-origin, có test regression.

**Kết luận:** TLS vẫn không bảo vệ token nếu chính client gửi token tới host sai.

### Tình huống D — Hai nguồn token

Một request chứa `Authorization: Bearer T1` và `?access_token=T2`. Gateway parse header còn backend parse query.

**Xử lý:** từ chối request nhiều nguồn, ghi mã lỗi không lộ token. Không cho hai tầng xây Authentication từ hai credential khác nhau.

### Tình huống E — Token đúng cú pháp nhưng sai audience

`T1` được gửi tới Reports API. Introspection có thể vẫn trả `active:true`, nhưng `aud=Orders`. Reports API phải từ chối, không dựa vào scope trông giống hoặc client đã đăng nhập.

### Tình huống F — Token được thu hồi nhưng RS còn cache

AS nhận yêu cầu revoke `T1`, trong khi Orders API đang cache `active:true` còn 8 giây. Theo chính sách TTL, request có thể còn được chấp nhận trong cửa sổ này. Đội vận hành cần đo **revocation lag**, bổ sung invalidation nếu rủi ro yêu cầu và không mô tả việc thu hồi là tức thời tuyệt đối.

### Tình huống G — AS introspection mất kết nối

RS nhận Bearer header hợp lệ nhưng AS timeout và không có cache còn hạn. RS **fail closed**, có thể trả 503. Không tự coi token hợp lệ vì prefix `ot_`, vì token trước đó từng được chấp nhận hoặc vì client gửi `X-User`.

### Tình huống H — Dịch vụ backend gửi đúng audience

`reports-worker` được AS cấp token `T2` cho Reports API, scope `reports.read`. Worker dùng Bearer header với HTTP client chỉ gọi Reports origin. RS xác minh token dịch vụ và tạo **service principal**, không tự coi worker là người dùng cuối.

## 24. Ma trận kiểm thử quy tắc truyền token

| Kiểm thử | Đầu vào | Hành vi mong đợi |
| --- | --- | --- |
| Authorization header chuẩn | `Authorization: Bearer T`, token hợp lệ | RS trích một token và tiếp tục xác minh |
| Thiếu Authorization ở endpoint bảo vệ | Không có token | HTTP 401 + Bearer challenge |
| Header sai scheme | `Authorization: Basic ...` | Không nhận là Bearer token |
| Token rỗng hoặc placeholder | `Bearer` / `Bearer null` | Không tạo Authentication thành công |
| Header có cú pháp bất thường | Nhiều khoảng trắng/giá trị ngoài contract | Parser xử lý theo chuẩn hoặc từ chối |
| Token khác độ dài/prefix nhưng hợp lệ | AS đổi opaque handle | RS không chặn chỉ vì shape nếu còn đúng quy tắc giới hạn |
| JWT có hai dấu chấm | JWT chưa xác minh | Không tự coi là token hợp lệ |
| Token trong form body đúng điều kiện legacy | `application/x-www-form-urlencoded`, method phù hợp | Chỉ xử lý khi RS hỗ trợ và hợp đồng cho phép |
| Token trong JSON body ở API Bearer chuẩn | `{"access_token":"T"}` | Không tự xem là phương thức RFC 6750 $2.2 |
| Token trong form body với GET | GET + body | Từ chối/không hỗ trợ truyền token kiểu này |
| Token trong query | `?access_token=T` | API mới từ chối; legacy áp dụng giảm rủi ro và kế hoạch loại bỏ |
| Header và query cùng lúc | Hai nguồn credential | Từ chối `invalid_request` |
| Header và form body cùng lúc | Hai nguồn credential | Từ chối `invalid_request` |
| Nhiều Authorization header | Credential nhập nhằng | Từ chối an toàn, không chọn ngẫu nhiên |
| Chuyển HTTPS sang HTTP | Redirect hoặc URL downgrade | Không gửi credential trên HTTP |
| Cross-origin redirect | Đích không thuộc allowlist | Không forward Bearer token |
| Proxy access log | Header Authorization | Token được redact |
| URL/query log | Có `access_token` trong legacy URL | Redaction, cảnh báo và remediation |
| CORS preflight | Cross-origin browser có Authorization | CORS policy đúng, RS vẫn xác minh token |
| Gateway giả mạo principal | Client tự gửi `X-Authenticated-User` | Không tin header bên ngoài |
| Token Orders tới Reports | `active:true`, wrong audience | RS từ chối |
| Có scope nhưng không sở hữu dữ liệu | ACL sai | RS từ chối quyền nghiệp vụ |
| Introspection HTTP 200 nhưng inactive | `{"active":false}` | RS từ chối token |
| Introspection trả active kiểu string | `{"active":"true"}` | Không ép thành Boolean hợp lệ |
| Token thiếu required scope | Token active/đúng audience | 403 `insufficient_scope` |
| Token hết hạn | `exp` đã qua | Từ chối, không dùng cache quá hạn |
| Token revoked | AS trả `active:false` | Từ chối khi đã xác minh trạng thái mới |
| Cache của API khác | Same token, khác issuer/RS/audience | Không dùng kết quả chéo context |
| AS timeout, cache đúng context còn TTL | Có kết quả tin cậy | Có thể dùng theo TTL, kiểm tra time/ACL |
| AS timeout, không có cache hợp lệ | Không thể xác minh | Fail closed; có thể 503 |
| Introspection credential RS sai | AS trả 401 tới RS | Lỗi vận hành; không cấp quyền hoặc lộ secret |
| Refresh token bị gửi tới RS | Không phải access token đúng contract | RS từ chối |
| DPoP token thiếu proof | Token type là DPoP | RS từ chối |
| mTLS-bound token không đúng certificate | Proof khác binding | RS từ chối dù access token text đúng |
| HTTP 401 và 403 | Token invalid vs thiếu scope | Status và WWW-Authenticate phù hợp |
| Retry POST sau timeout | Request có thể đã ghi dữ liệu | Idempotency/concurrency policy được thực thi |

**Ưu tiên kiểm thử** các trường hợp mà nhiều tầng HTTP diễn giải khác nhau: header + query, redirect cross-origin, token trong logs, gateway-forwarded identity, token đúng nhưng wrong audience và AS outage.

## 25. Checklist đưa Bearer token transport vào production

1. **Token type:** Client có tôn trọng `token_type` AS trả, không mặc định mọi token đều được gửi qua Bearer?
2. **Header:** API mới có dùng `Authorization: Bearer` qua HTTPS làm phương thức chuẩn?
3. **Một nguồn/request:** Có từ chối header + body/query và nhiều Authorization header nhập nhằng?
4. **Body legacy:** Nếu hỗ trợ form body, có tuân đúng `application/x-www-form-urlencoded`, HTTP method và giới hạn RFC 6750 $2.2?
5. **Query legacy:** Có kế hoạch loại bỏ `?access_token=` và redaction trên logs, analytics, CDN/URL cache?
6. **TLS:** Có xác minh server certificate, không HTTP downgrade, bảo vệ cả các hop sau gateway?
7. **Redirect:** HTTP client không chuyển token tới origin ngoài allowlist hoặc endpoint không tin cậy?
8. **Origin/CORS:** Browser app có CORS policy đúng, nhưng RS vẫn xác thực token độc lập với CORS?
9. **BFF/session:** Nếu giữ token ở backend, có chống CSRF, session fixation và bảo vệ cookie?
10. **Proxy/gateway:** Header Authorization được forward đúng nơi, không ghi log hoặc chuyển sang third-party?
11. **Gateway assertion:** Nếu auth offload, downstream có xác minh gateway identity và chặn spoofed headers?
12. **Audience:** Token chỉ đến RS đích, backend không forward token Orders sang Payments khi sai audience?
13. **Introspection:** RS dùng endpoint AS tin cậy, TLS và credential riêng; không gửi Bearer token tới URL do client khai báo?
14. **Validation:** RS kiểm tra `active` Boolean, issuer, audience, thời hạn/sender constraint, scope rồi đến quyền nghiệp vụ?
15. **No-store:** Token response và dữ liệu riêng tư có HTTP caching policy phù hợp; shared cache không trộn người dùng?
16. **Introspection cache:** Cache key phân vùng issuer/RS/audience, TTL không vượt `exp` và mục tiêu thu hồi?
17. **Revocation:** Có cơ chế thu hồi access token và đo cửa sổ RS còn chấp nhận cache cũ?
18. **Fail closed:** Khi AS timeout/5xx hoặc cache hết hạn, RS không bỏ qua authentication?
19. **Errors:** HTTP 401/400/403/503 và Bearer challenge phù hợp ngữ cảnh, không lộ secret?
20. **Observability:** Redact credential trong application logs, proxy, APM, tracing, crash report và tooling?
21. **Non-HTTP clients:** gRPC/WebSocket/SSE có cơ chế xác thực được thiết kế riêng, không nhét token dài hạn vào URL?
22. **Sender constraints:** Nếu AS cấp DPoP/mTLS-bound token, RS kiểm tra proof/chứng chỉ bắt buộc?
23. **Retry:** Khi token hết hạn hoặc request ghi bị retry, có xử lý idempotency và refresh đúng nơi?
24. **Test regression:** Có negative tests cho nhiều nguồn token, redirect, wrong audience, cache stale và AS outage?

**Kết luận:** Bearer access token cần được **truyền qua kênh bảo mật, tới đúng Resource Server, với duy nhất một phương thức truyền trên mỗi request**. Đối với HTTP API, phương án ưu tiên là **`Authorization: Bearer <access-token>` qua HTTPS**; cách form-body chỉ dùng đúng điều kiện của chuẩn và query URL cần tránh. Với opaque token, quá trình truyền đúng **chưa đủ**: Resource Server còn phải xác minh token qua introspection tin cậy, kiểm tra issuer/audience/scope/hạn dùng/thu hồi, áp dụng quyền nghiệp vụ và **fail closed** khi không thể xác minh. Việc bảo vệ credential khỏi logs, redirect, cache, browser và proxy quan trọng không kém thuật toán tạo token.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): $2.1 Authorization header, $2.2 form body, $2.3 URI query, $3 WWW-Authenticate, $5 security considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token response, `token_type`, grant, scope và yêu cầu truyền credential an toàn.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS xác minh opaque access token qua AS và xử lý `active`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước hạn.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn access token cho Resource Server đích.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation/token exchange giữa các tài nguyên.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ authorization code, không biến access token thành sender-constrained.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): ràng buộc access token với certificate.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof và token type `DPoP`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): biện pháp bảo mật OAuth 2.0 hiện đại.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): Authorization, WWW-Authenticate và HTTP authentication.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): ví dụ cấu hình RS với opaque Bearer access token và introspection.
