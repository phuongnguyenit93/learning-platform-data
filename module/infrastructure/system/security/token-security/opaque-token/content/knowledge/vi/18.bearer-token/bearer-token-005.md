# Không gửi bearer token qua URL: bảo vệ opaque access token trong OAuth 2.0

## 1. Vì sao một URL chứa access token là lỗ hổng?

Một ứng dụng có thể muốn gọi API bằng đường dẫn tiện sao chép:

```http
GET /orders/42?access_token=otk_secret_example HTTP/1.1
Host: orders-api.example.test
```

Về mặt chức năng, nếu API chấp nhận tham số `access_token` và token còn hiệu lực, request có thể đọc được đơn hàng. Về mặt bảo mật, cách làm này đưa **bearer credential** vào URL, nơi nó có thể bị ghi vào **access log, proxy, CDN, analytics, lịch sử trình duyệt, bookmark, công cụ giám sát, ảnh chụp màn hình hoặc đường dẫn được chia sẻ**.

**Bearer token** nghĩa là bên nắm được token có thể sử dụng token để yêu cầu tài nguyên trong phạm vi quyền còn hiệu lực, nếu không có cơ chế ràng buộc bên gửi bổ sung. Kẻ tấn công không cần biết mật khẩu của người dùng hay client secret nếu đã có một bearer access token hợp lệ.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, access token có thể ở dạng **opaque**, tức chuỗi token không công bố các claim để Resource Server (RS) tự đọc. Tuy nhiên, **opaque không đồng nghĩa không cần bảo mật**: một chuỗi ngẫu nhiên không lộ email, scope hoặc audience vẫn là credential có giá trị. Khi bị sao chép từ URL, nó vẫn có thể được dùng để gọi RS cho đến khi hết hạn, bị thu hồi hoặc bị cơ chế bảo vệ khác chặn.

**Quy tắc thực hành:** Truyền OAuth bearer access token tới RS bằng **header `Authorization: Bearer ...` qua HTTPS**, thay vì đặt token vào query string, đường dẫn, fragment hoặc URL dùng để chuyển hướng.

## 2. Chuẩn RFC 6750 nói gì về các cách truyền bearer token?

**RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage** mô tả các cách Client có thể gửi bearer token đến RS. Ba cơ chế được nhắc đến không có nghĩa chúng **an toàn và nên dùng ngang nhau**.

| Cách truyền | Ví dụ | Đánh giá triển khai |
| --- | --- | --- |
| **HTTP `Authorization` header** | `Authorization: Bearer <token>` | **Ưu tiên** cho HTTP API được bảo vệ |
| Form-encoded request body | `access_token=<token>` trong body | Cơ chế có điều kiện hạn chế của RFC 6750; không phải mặc định |
| **URI query parameter** | `GET /orders?access_token=<token>` | **Không nên sử dụng**; rủi ro token bị lộ trong URL |

RFC 6750 mục 2.3 có định nghĩa cơ chế dùng query parameter vì lý do tương thích, nhưng văn bản chuẩn **không khuyến nghị sử dụng** cơ chế này, trừ những tình huống không thể truyền token bằng header hoặc form body phù hợp. Điều đó **không phải lý do** để một hệ thống mới lựa chọn URL cho tiện.

Ngoài ra, Client **không được dùng nhiều hơn một phương thức truyền bearer token trong cùng một request**. Ví dụ vừa gửi `Authorization: Bearer token-A` vừa gửi `?access_token=token-B` có thể gây mơ hồ về credential nào được kiểm tra và tạo ra bề mặt tấn công.

### Cách truyền nên dùng

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_secret_example
Accept: application/json
```

Kết nối phải dùng HTTPS/TLS và được xác minh đúng chứng chỉ. `Authorization` header **không tự che giấu token** nếu mạng không được bảo vệ hoặc gateway/proxy ghi nguyên header vào log; vì vậy cần kết hợp TLS, lọc log và kiểm soát endpoint nhận token.

## 3. Vì sao URL bị sao chép tới nhiều nơi ngoài ý muốn?

URL không chỉ được gửi tới máy chủ đích. Nó thường được dùng làm **định danh request**, đối tượng quan sát, liên kết có thể chia sẻ và khóa cache. Nếu token nằm trong URL, credential sẽ đi qua nhiều hệ thống mà nhóm phát triển API không trực tiếp kiểm soát.

| Bề mặt lộ lọt | Cơ chế | Rủi ro |
| --- | --- | --- |
| **Access log của web server** | Ghi request target gồm path/query | Nhân viên hoặc hệ thống phân tích log có thể đọc token |
| **API gateway, reverse proxy, WAF** | Lưu URL đầy đủ để điều tra, rate limit hoặc lọc request | Token tồn tại ở nhiều bản sao log và kho lưu trữ |
| **CDN và edge network** | Log URI, cache key, debug request | Credential bị nhân bản ra hạ tầng phân phối |
| **Browser history/bookmark** | Lưu URL người dùng đã mở | Token tồn tại sau khi tab đóng hoặc bị chia sẻ |
| **Referer** | Trình duyệt có thể gửi thông tin URL nguồn khi chuyển trang/tải tài nguyên | Token có thể bị tiết lộ tùy Referrer-Policy, origin và trình duyệt |
| **Analytics, APM, tracing** | Gắn URL vào sự kiện, span, error report | Credential hiện trong dashboard hoặc dữ liệu xuất ra |
| **Chat, email, ticket, screenshot** | Con người sao chép URL để báo lỗi | Một người nhận link vô tình nhận luôn quyền truy cập |
| **Monitoring/alert** | Mẫu request chứa full URI khi lỗi | Token vào thông báo gửi cho nhiều người |
| **Prefetch, crawler, link preview** | Hệ thống tự truy cập URL được dán hoặc dự đoán | Token có thể bị sử dụng ngoài ý định ban đầu |
| **Trình duyệt hoặc extension bị xâm nhập** | Đọc URL, history hoặc tab đang mở | Credential được thu thập dù không đọc được response API |

Không phải mọi trình duyệt đều gửi **toàn bộ URL** trong mọi `Referer`: chính sách referrer hiện đại có thể loại bỏ path/query khi đi cross-origin. Tuy nhiên, **một số tình huống same-origin, chính sách được cấu hình lỏng hoặc các hệ thống ghi URL trước khi điều hướng vẫn có thể làm lộ token**. Không dựa vào hành vi mặc định của một trình duyệt để biện minh cho việc đưa bearer token vào URL.

### URL có vòng đời khác access token

Access token có thể chỉ còn hiệu lực vài phút, trong khi URL chứa token có thể tồn tại **nhiều tháng** trong log, backup, ticket hoặc screenshot. Khi token hết hạn, người xem bản ghi cũ có thể không sử dụng được token đó nữa, nhưng dữ liệu về hành vi truy cập vẫn bị phơi bày. Nếu token còn hạn dài hoặc hệ thống vô tình cho phép tái sử dụng, hậu quả có thể nghiêm trọng hơn.

## 4. Kịch bản tấn công: một đường dẫn debug làm lộ bearer token

Giả sử Client gọi endpoint xuất báo cáo:

```text
https://reports-api.example.test/export
    ?access_token=otk_report_ABC
    &format=csv
```

Đường đi rò rỉ có thể diễn ra như sau:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant L as Logging/APM
    participant R as reports-api
    participant X as Bên truy cập log trái phép
    C->>G: GET /export?access_token=otk_report_ABC
    G->>L: Ghi request URL đầy đủ
    G->>R: Chuyển tiếp request
    R-->>C: Báo cáo nếu hệ thống chấp nhận query token
    X->>L: Đọc bản ghi log bị lộ
    L-->>X: URL chứa otk_report_ABC
    X->>R: Dùng Bearer otk_report_ABC trong thời gian còn hiệu lực
    R-->>X: Có thể trả dữ liệu trong phạm vi token nếu không có ràng buộc khác
```

Kẻ tấn công có thể **không cần đánh cắp từ browser**; một quyền đọc log cấu hình sai hoặc token nằm trong ticket hỗ trợ đã đủ mở đường cho việc sử dụng lại.

Với token bị ràng buộc bên gửi bằng **mTLS hoặc DPoP** theo cơ chế triển khai đúng, việc chỉ sao chép giá trị token có thể không đủ để sử dụng. Nhưng ràng buộc này **không biến việc đặt token trong URL thành thực hành tốt**: URL vẫn làm lộ credential, metadata và có thể trở thành mục tiêu khai thác bổ sung.

## 5. Sử dụng header `Authorization: Bearer` đúng cách

Một yêu cầu HTTP đến RS nên có bearer token trong header `Authorization`, theo cú pháp `Bearer` của RFC 6750:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_value
Accept: application/json
```

**Không thêm bearer token vào URL**, kể cả khi Client đã gửi header:

```http
GET /orders/42?access_token=otk_example_value HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_value
```

Request thứ hai vừa tăng rủi ro rò credential, vừa dùng hơn một cơ chế truyền token. RS nên có chính sách kiểm tra **một nguồn credential hợp lệ**, tránh cố “chọn token có nhiều quyền hơn” khi nhận nhiều giá trị.

### Đường truyền phải có TLS

TLS giúp bảo vệ dữ liệu trên đường truyền giữa các điểm kết thúc TLS, nhưng hệ thống còn có thể có **gateway, sidecar, load balancer, service mesh hoặc proxy**. Nếu TLS bị kết thúc ở một gateway, cần bảo vệ hop tiếp theo bằng cơ chế phù hợp, giới hạn ai có thể đọc header và xác định nơi nào được phép ghi log.

Không tắt kiểm tra chứng chỉ TLS để “sửa nhanh” lỗi kết nối AS/RS. Client cũng không nên tự động chuyển header `Authorization` qua redirect tới host không tin cậy.

### Phân biệt `Authorization` và các header tự đặt

Một số Client dùng `X-Access-Token` hoặc `X-Auth`. Đây là hợp đồng riêng, không phải cách truyền Bearer mặc định của RFC 6750. Nếu nền tảng chọn cơ chế tùy chỉnh, cần chuẩn hóa middleware, CORS, proxy và log; không nên dùng một header tùy ý chỉ để né kiểm soát bảo mật của `Authorization`.

## 6. Ví dụ gọi API an toàn bằng JavaScript

Một ứng dụng frontend hoặc backend đã nhận access token theo flow OAuth phù hợp có thể gọi API bằng `fetch`:

```javascript
async function getOrder(accessToken, orderId) {
  // Chỉ đường dẫn tài nguyên nằm trong URL; token trong header.
  const response = await fetch(
    "https://orders-api.example.test/orders/" + encodeURIComponent(orderId),
    {
      method: "GET",
      headers: {
        "Authorization": "Bearer " + accessToken,
        "Accept": "application/json"
      },
      // Với dữ liệu nhạy cảm, tránh cache không mong muốn ở Client.
      cache: "no-store"
    }
  );
  if (!response.ok) {
    throw new Error("orders_api_request_failed_" + response.status);
  }
  return response.json();
}
```

Đoạn code trên minh họa **vị trí đặt access token**, không thay thế cả thư viện OAuth. Một triển khai thực phải giải quyết nơi lưu token, cách refresh, XSS, CORS, CSP, chọn issuer, timeout và quyền truy cập API.

**Mẫu không nên dùng:**

```javascript
// SAI: token thành query parameter.
const url = "https://orders-api.example.test/orders/42" +
            "?access_token=" + encodeURIComponent(accessToken);
const response = await fetch(url);
```

`encodeURIComponent` chỉ biến token thành chuỗi có thể đặt trong URL; **nó không mã hóa bí mật**. Người xem URL có thể giải mã hoặc dùng lại giá trị đã được encode.

### Gọi API từ backend

Một backend/BFF có thể giữ access token server-side và gắn header khi gọi RS. Không phải gửi token ra browser chỉ để browser có thể xây một URL dùng chung. Kiến trúc BFF có thể giảm phạm vi token xuất hiện trong JavaScript frontend, nhưng vẫn cần bảo vệ session cookie, chống CSRF theo mô hình, XSS và log tại backend.

## 7. Vì sao không nên đưa token vào path hay fragment?

Một số hệ thống cố tránh tên tham số `access_token` bằng cách chuyển giá trị sang nơi khác của URL:

```text
KHÔNG NÊN: /api/otk_secret_example/orders/42
KHÔNG NÊN: /orders/42?auth=otk_secret_example
KHÔNG NÊN: /orders/42#access_token=otk_secret_example
```

**Path** và **query** đều thường nằm trong log, hệ thống route, tracing, analytics và những đường dẫn được chia sẻ. Đổi tên `access_token` thành `auth`, `key`, `ticket` hoặc `session` **không làm giảm bản chất credential**.

**Fragment (`#...`)** thường không được browser gửi trong HTTP request tới server, nhưng vẫn có thể xuất hiện trong URL ở thanh địa chỉ, history hoặc được JavaScript trên trang đọc. Việc đặt access token trong fragment từng xuất hiện trong **OAuth implicit grant**, nhưng đây không phải cách khuyến nghị cho ứng dụng hiện đại; **Authorization Code Flow + PKCE** thường phù hợp hơn với public Client.

Không diễn giải “fragment không đến server” thành “fragment là nơi lưu bearer token an toàn”. Nếu JavaScript của trang bị tấn công bằng XSS hoặc script bên thứ ba, token trong fragment có thể bị đọc.

## 8. OAuth redirect/callback: authorization code khác access token

Trong **Authorization Code Flow**, AS có thể chuyển hướng trình duyệt về redirect URI cùng một **authorization code** và `state`:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?code=code_example&state=opaque_state
Cache-Control: no-store
```

Ở đây **`code` không phải bearer access token**. Authorization code là credential ngắn hạn dùng để đổi token tại AS, phải được bảo vệ bằng các ràng buộc thích hợp như `redirect_uri`, PKCE, Client authentication khi áp dụng và cơ chế chống CSRF dùng `state`. Code trong URL vẫn **nhạy cảm**; không được log, chia sẻ hoặc để tồn tại lâu không cần thiết.

Sau callback, Client đổi authorization code lấy access token qua **token endpoint**, rồi lưu và sử dụng access token theo chính sách. Không đổi bước callback thành:

```text
KHÔNG NÊN:
https://app.example.test/callback?access_token=otk_example
```

Nếu ứng dụng vẫn đang dùng **implicit flow** trả access token qua fragment, cần đánh giá chuyển sang Authorization Code + PKCE theo profile an ninh hiện hành. Không thay thế fragment bằng query để “truyền thẳng access token tới backend”.

### Làm sạch URL callback

Ứng dụng có thể loại bỏ code/state khỏi URL hiển thị **sau khi đã xử lý** theo thiết kế, ví dụ dùng `history.replaceState` trên trang callback trong ngữ cảnh phù hợp. Đây chỉ là **giảm lưu dấu URL**, không thay thế PKCE, state validation, log redaction hoặc việc giới hạn thời hạn của code.

## 9. Form body trong RFC 6750 có phải cách thay thế tốt?

RFC 6750 mục 2.2 mô tả việc đặt `access_token` trong **body dạng `application/x-www-form-urlencoded`** với các điều kiện cụ thể. Cơ chế này không nên bị nhầm với cách **Client gửi access token tới token endpoint của AS**: đây là **cách Client dùng bearer token khi gọi RS**.

```http
POST /legacy-resource HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

access_token=otk_example_value&operation=read
```

Cơ chế này chỉ có thể áp dụng khi yêu cầu thỏa điều kiện của tiêu chuẩn, ví dụ request có entity body phù hợp, body được form-encode, không dùng cho GET và không đồng thời gửi token bằng cơ chế khác. Nó **không phải lựa chọn phổ biến nên ưu tiên** cho API hiện đại.

| Vấn đề | Header Bearer | Form body | Query URL |
| --- | --- | --- | --- |
| Được RFC 6750 mô tả | Có | Có, với điều kiện | Có, nhưng không khuyến nghị |
| Phù hợp GET | **Có** | Không | Có về mặt kỹ thuật nhưng nên tránh |
| Dễ lộ qua access log URI | Không trực tiếp | Không trực tiếp | **Có** |
| Có thể bị log bởi middleware | Có nếu log header | Có nếu log body | Có nếu log URL |
| Ưu tiên cho API mới | **Có** | Chỉ khi có lý do và hợp đồng phù hợp | **Không** |

Không chuyển token vào body JSON tùy ý như `{"access_token":"..."}` rồi coi là tự động tương thích RFC 6750. Nếu hệ thống dùng giao thức tùy chỉnh, cần thiết kế riêng và không làm mất các biện pháp bảo vệ credential.

## 10. Browser, CORS, preflight và proxy

Một lý do thường được viện dẫn để gửi token qua URL là “trình duyệt không cho đặt Authorization header khi gọi cross-origin”. Với `fetch`/XHR, ứng dụng có thể đặt header `Authorization`; điều kiện là **API phải cấu hình CORS phù hợp**.

Ví dụ browser gọi từ `https://app.example.test` sang `https://orders-api.example.test`. Do `Authorization` không phải một CORS-safelisted request header, trình duyệt thường gửi **preflight OPTIONS** trước khi thực hiện request thực tế.

```http
OPTIONS /orders/42 HTTP/1.1
Host: orders-api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Server có thể trả các header CORS phù hợp với origin đáng tin cậy và chính sách API, ví dụ `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers`.

**Không “sửa lỗi CORS” bằng cách đưa token vào query string.** CORS là cơ chế browser giới hạn quyền đọc cross-origin, **không phải token validation**. RS vẫn phải xác minh bearer token và quyền truy cập trên mọi request thực tế.

### Đừng để proxy làm rơi header

Nếu API gateway không chuyển tiếp `Authorization`, cách sửa phù hợp là cấu hình gateway/proxy có kiểm soát, không thay thế bằng tham số URL. Cần kiểm thử từ client qua CDN, gateway, load balancer đến RS:

1. Header `Authorization` có được chuyển đến đúng service không?
2. Gateway có tự log toàn bộ header không?
3. Redirect sang domain khác có thể làm rò credential không?
4. Có nhiều header `Authorization` hoặc nhiều cơ chế truyền token trong cùng request không?
5. Token có vô tình được đưa vào query khi service A gọi service B không?

## 11. WebSocket, Server-Sent Events và giới hạn của một số API trình duyệt

Một số môi trường có API hạn chế việc tự đặt header. Ví dụ **WebSocket API của browser** không cung cấp tham số chung để gắn `Authorization` header tùy ý như `fetch`; `EventSource` chuẩn cũng không hỗ trợ tự đặt tất cả custom header theo cách `fetch`.

Điều này **không có nghĩa OAuth bearer token phải được đặt vào URL**:

- **WebSocket từ browser:** cân nhắc BFF/endpoint cùng origin dùng phiên cookie có bảo vệ, xác minh `Origin`, kiểm soát CSRF/cross-site WebSocket hijacking, xác thực khi handshake hoặc thiết kế giao thức xác thực đã được thẩm định.
- **Server-Sent Events:** có thể dùng luồng request do `fetch` quản lý nếu môi trường hỗ trợ streaming, BFF cùng origin hoặc một kiến trúc phiên được bảo vệ.
- **Ứng dụng native/backend:** có thể có thư viện WebSocket/HTTP hỗ trợ đặt header trong handshake và quản lý credential phù hợp.

Trong một số hệ thống legacy, người ta dùng **ticket một lần, thời hạn rất ngắn và giới hạn resource** để bắt đầu WebSocket khi không có lựa chọn khác. Nếu ticket nằm trong URL, **nó vẫn là credential và vẫn có rủi ro bị log**. Cần xem đây là ngoại lệ được phê duyệt, có anti-replay, TTL cực ngắn, log redaction, ràng buộc phiên và kiểm thử; không lấy một access token OAuth còn hạn dài đặt thẳng vào `wss://...?...`.

**Không mặc định `Sec-WebSocket-Protocol` là nơi giấu token an toàn**: proxy, server và telemetry cũng có thể ghi header này; việc dùng nó để truyền credential cần một thiết kế giao thức có kiểm soát, không chỉ đổi chỗ rò rỉ.

## 12. Một URL ký sẵn có phải bearer token không?

Nhiều hệ thống có **presigned URL** hoặc **signed download link** để người dùng tải tài liệu. Đây là một cơ chế cấp quyền **bằng liên kết mang bí mật**; không đồng nhất nó với OAuth bearer access token của RFC 6750.

Ví dụ một URL ký riêng chỉ cho phép tải **một file**, hết hạn trong thời gian ngắn và được kiểm tra chữ ký tại storage/CDN. Nó có thể phù hợp với một tình huống chia sẻ tài nguyên được thiết kế rõ, nhưng vẫn có khả năng bị lộ qua log, history hoặc chuyển tiếp liên kết.

| OAuth bearer access token | Signed/presigned URL |
| --- | --- |
| Credential thường dùng gọi nhiều endpoint trong scope/audience được cấp | Thường giới hạn một thao tác/tài nguyên theo chữ ký |
| Nên gửi bằng `Authorization` header tới RS | Bản chất quyền truy cập có thể được mã hóa vào URL |
| RS có thể introspect opaque token để kiểm tra `active` | Máy chủ đích thường kiểm chữ ký và điều kiện của URL |
| Không nên đặt vào URL | Nếu buộc dùng signed URL thì phải bảo vệ chính URL và giới hạn rủi ro |

**Không chuyển toàn bộ OAuth access token thành một “signed URL” bằng cách đổi tên tham số.** Nếu cần chia sẻ một file bằng link, nên thiết kế **credential riêng có quyền và thời hạn hẹp**, không tái sử dụng access token quyền rộng.

## 13. Xác minh opaque token vẫn bắt buộc sau khi sửa cách truyền

Đặt token trong header `Authorization` chỉ giải quyết **một phần của bài toán bảo mật**. RS vẫn phải kiểm tra access token có hợp lệ và được phép dùng tại API hiện tại.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: GET /orders/42 + Authorization: Bearer opaque-token
    R->>R: Parse đúng một Bearer credential từ header
    R->>A: POST /introspect + xác thực RS
    A->>A: Kiểm tra trạng thái, expiry, grant và revocation
    A-->>R: active + metadata được phép công bố
    R->>R: Kiểm tra issuer, audience, scope, hạn và quyền bản ghi
    alt Đủ điều kiện
        R-->>C: 200 với dữ liệu được phép
    else Không đáp ứng
        R-->>C: 401/403 theo nguyên nhân
    end
```

Ví dụ introspection request từ RS tới AS:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=otk_example_value&token_type_hint=access_token
```

**Điểm phân biệt quan trọng:** Introspection **được định nghĩa là POST form body có tham số `token`** tới AS đã được tin cậy; đó **không phải** việc Client gửi access token trong URL tới RS. AS cần xác thực và phân quyền RS gọi introspection, đồng thời bảo vệ nội dung body khỏi log và APM.

AS có thể trả:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "exp": 1893456000
}
```

Hoặc với token không hoạt động:

```json
{
  "active": false
}
```

`active` là trường bắt buộc trong introspection response thành công theo RFC 7662; các trường khác **tùy chọn theo chuẩn** nhưng có thể **bắt buộc theo hợp đồng RS–AS**. `active: true` không tự cấp quyền: RS phải xác minh đúng issuer/audience, scope, thời hạn và quyền trên **đơn hàng 42**.

## 14. Xử lý URL mang token từ hệ thống cũ

Nhiều API lâu đời đã chấp nhận `?access_token=...`. Khi chuyển sang header Bearer, cần kế hoạch **migration**, vì chỉ thay Client mà RS vẫn chấp nhận query có thể để lại điểm rò rỉ.

### Giai đoạn 1: phát hiện và hạn chế rủi ro

1. Rà soát route, gateway, SDK, web frontend, mobile app và integration partner.
2. Tìm các endpoint đang đọc token từ query/path/fragment do giao thức riêng.
3. Thống kê **số lượng** request legacy; không ghi lại giá trị token để đo.
4. Chặn/che token tại điểm log **sớm nhất** mà hệ thống kiểm soát được, gồm proxy/WAF/APM.
5. Đặt kế hoạch thông báo và thời hạn ngừng hỗ trợ có kiểm soát cho Client.

### Giai đoạn 2: Client chuyển sang Authorization header

Ví dụ:

```text
TRƯỚC:
GET /orders?access_token=otk_secret_value

SAU:
GET /orders
Authorization: Bearer otk_secret_value
```

Cập nhật SDK và middleware để đặt `Authorization` header, kiểm thử các request có redirect, timeout, retry và cross-origin. Không gửi cả header lẫn query song song trong giai đoạn chuyển đổi.

### Giai đoạn 3: RS từ chối token trong URL

Với endpoint đã chuyển xong, RS có thể **từ chối request có query parameter `access_token`** hoặc cơ chế URL credential không được phép trước khi xử lý nghiệp vụ. Cần cân nhắc mã lỗi HTTP phù hợp và thông báo chuyển đổi mà **không nhắc lại token**.

Trong quá trình chuyển đổi legacy có thể có ngoại lệ bị ràng buộc bởi chính sách. Một endpoint còn hỗ trợ query token phải có biện pháp giảm rủi ro, danh sách Client được phép, thời hạn ngừng, log redaction và giới hạn quyền. Nhưng **ngoại lệ không biến cách truyền token trong URL thành an toàn**.

### Giai đoạn 4: xác minh không còn đường rò

Kiểm tra các thành phần **trước RS**, vì middleware RS không thể xóa token khỏi access log của proxy nếu log đã được ghi. Có thể cần xử lý lịch sử log/backup theo chính sách bảo mật, đồng thời đánh giá việc thu hồi token đã bị lộ.

## 15. Middleware: từ chối bearer token trong query string

Ví dụ JavaScript/Node.js giả định một API chỉ cho phép **Bearer credential trong header**. Mục tiêu là biểu diễn quy tắc từ chối, không phải cung cấp một framework đầy đủ:

```javascript
function rejectBearerTokenInUrl(request) {
  // request.url thường là path + query trong nhiều HTTP framework;
  // lấy URL có base cố định để parse mà không truy cập host từ client.
  const url = new URL(request.url, "https://api.internal.invalid");

  const forbiddenQueryNames = new Set([
    "access_token",
    "bearer_token",
    "auth_token"
  ]);

  for (const [key] of url.searchParams) {
    if (forbiddenQueryNames.has(key.toLowerCase())) {
      // Tuyệt đối không ghi lại URL/token nguyên văn trong log lỗi.
      return {
        allowed: false,
        status: 400,
        reason: "credential_in_url_disallowed"
      };
    }
  }

  return { allowed: true };
}

function readAuthorizationHeader(request) {
  // Chỉ minh họa. Production cần xử lý header trùng,
  // giới hạn kích thước và cú pháp RFC 6750 chặt chẽ hơn.
  const header = request.headers.authorization;
  if (typeof header !== "string") return null;
  if (!header.startsWith("Bearer ")) return null;
  const token = header.slice("Bearer ".length);
  if (!token || token.includes(" ")) return null;
  return token;
}
```

**Lưu ý:** Các tên tham số bị cấm là **chính sách ứng dụng minh họa**, không phải danh sách chuẩn đầy đủ; không thể phát hiện mọi cách “giấu” token bằng việc chỉ so tên query. Nên xác định **contract nguồn credential duy nhất**, audit các middleware cũ và từ chối các cơ chế khác, kể cả token trong path hoặc các tham số được đổi tên.

**Thứ tự xử lý rất quan trọng:** Nếu load balancer/proxy ghi full URL trước khi request đến middleware, token đã bị lưu. Vì vậy việc cấu hình **redaction tại gateway, ingress, WAF, CDN và tracing** vẫn cần thực hiện độc lập.

## 16. Thiết kế log và observability không làm lộ credential

Ứng dụng vẫn cần log request, đo latency, phân tích lỗi và rate limit. Nhưng không nhất thiết phải lưu **URL đầy đủ** hoặc header `Authorization` để quan sát hệ thống.

```text
KHÔNG AN TOÀN:
INFO GET /orders/42?access_token=otk_secret_value 200

AN TOÀN HƠN:
INFO request_id=req-a3e1
     route=/orders/{id}
     method=GET
     auth_result=authorized
     status=200
     latency_ms=12
```

| Dữ liệu quan sát | Nên lưu | Không nên lưu |
| --- | --- | --- |
| Route | Template `/orders/{id}` hoặc mã route | Full URL có credential/query nhạy cảm |
| Kết quả xác minh | `authorized`, `invalid_token`, `insufficient_scope` | Raw token hoặc toàn bộ introspection response |
| Client/trust domain | Client ID hoặc issuer ID đã kiểm soát và cần thiết | Client secret, refresh token |
| Correlation | Request ID ngẫu nhiên, trace ID | Token hoặc `sub` làm trace ID công khai |
| Hiệu năng | p50/p95/p99, cache hit/miss, lỗi AS theo nhóm | Token dưới dạng nhãn metric có cardinality lớn |
| Incident audit | Fingerprint/HMAC nội bộ được bảo vệ nếu có nhu cầu | Nguyên văn Bearer/Basic header hoặc URL chứa token |

Nếu cần liên kết sự kiện của cùng token, có thể dùng **fingerprint/HMAC nội bộ với khóa được bảo vệ**, giới hạn phạm vi và thời gian lưu. Fingerprint vẫn có thể là định danh dùng để liên kết hành vi; **không tự động an toàn để đưa lên dashboard công khai**.

### Log body của introspection cũng cần bảo vệ

RS gửi `token=<opaque-token>` trong **body** yêu cầu introspection tới AS, theo RFC 7662. Dù bearer token không nằm trong URL, một HTTP body logger hoặc APM tự thu thập form data vẫn có thể lộ token. Vì vậy cần redaction đồng nhất cho:

- Header `Authorization` ở Client → RS và RS → AS;
- Form field `token` của introspection;
- Form field `refresh_token` và credential của token endpoint;
- Cookie phiên, signed URL và các credential bổ sung khi có.

## 17. Cache, CDN và phản hồi API được bảo vệ

Một URL chứa token có thể vô tình trở thành **cache key** tại CDN/proxy. Hậu quả có thể bao gồm:

- Cache lưu nhiều bản sao URL/response chứa credential.
- Chính sách cache bỏ qua query và trả nhầm nội dung giữa người dùng.
- Query bị ghi vào log CDN dù origin RS đã redact log.
- Token bị giữ trong hệ thống quản trị cache hoặc purge request.

Đối với **API trả dữ liệu riêng tư**, cần có chính sách cache rõ và bảo đảm cache không phát tán response được xác thực giữa các principal. Một cấu hình bảo thủ khi không cần cache:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"order_id":42,"status":"confirmed"}
```

`Cache-Control: no-store` giúp hạn chế cache tuân thủ tiêu chuẩn lưu phản hồi, **không xóa access log hoặc bảo đảm mọi công cụ giám sát không giữ URL**. Do đó nó **không phải biện pháp thay thế** cho việc bỏ token khỏi URL.

Nếu sử dụng cache cho dữ liệu có bảo vệ, phải thiết kế rõ key, phân quyền, TTL, đáp ứng `Vary` khi cần và sự tương tác với `Authorization` theo HTTP caching semantics. Không bật shared cache cho một endpoint chỉ vì response HTTP 200.

### Cache introspection là bài toán riêng

Với opaque token, RS có thể cache **metadata đã được xác minh** từ AS. TTL phải giới hạn theo `exp` nếu có, ràng buộc audience/issuer, chính sách revocation và mức độ stale được chấp nhận. Đây là **cache của quyết định xác minh token**, không phải lý do gửi token qua URL hoặc cho phép CDN lưu response người dùng.

## 18. Nếu token đã bị đưa vào URL thì phải làm gì?

Giả sử đội vận hành phát hiện một request `/orders?access_token=...` trong access log. Cần coi đây là **nguy cơ lộ credential**, ngay cả khi chưa chứng minh có người dùng trái phép truy cập.

Quy trình phản ứng:

1. **Xác định phạm vi:** token xuất hiện ở log gateway, CDN, APM, ticket, email, browser hay nguồn nào; ai đã có quyền truy cập dữ liệu đó?
2. **Ngăn rò tiếp:** sửa Client và cấu hình RS để dùng header; bật redaction ở điểm vào trước khi có log mới.
3. **Thu hồi token liên quan** nếu rủi ro yêu cầu; với opaque token, AS có thể đánh dấu revoked và introspection mới trả `active: false`.
4. **Đánh giá grant/refresh token liên quan** theo mô hình đe dọa; không mặc định thu hồi access token sẽ tự thu hồi mọi credential khác.
5. **Kiểm tra sử dụng bất thường:** thời điểm, RS, audience, scope, request/response, vị trí và nguồn gọi dựa trên dữ liệu audit được bảo vệ.
6. **Xử lý log/bản sao:** giới hạn truy cập, lưu giữ bằng chứng theo quy trình incident, xóa/giảm dữ liệu nhạy cảm khi được phép.
7. **Kiểm thử lại:** chứng minh gateway/log không còn ghi raw token và query credential bị từ chối.

Không sao chép giá trị token bị lộ vào báo cáo sự cố hay chat để hỏi ai đó có nhận ra không. Dùng **mã sự cố, request ID hoặc định danh token nội bộ được bảo vệ**.

### Thu hồi không phải tức thì ở mọi RS

Nếu RS đã cache introspection `active: true`, một token bị thu hồi tại AS có thể còn được chấp nhận đến khi TTL hết hoặc cache được invalidation. Trong sự cố lộ token nghiêm trọng, cần xác định **độ trễ chặn end-to-end** ở các RS, chứ không chỉ ghi nhận AS đã thay đổi trạng thái.

## 19. Phân biệt `401`, `403` và `503` khi kiểm soát bearer token

RS cần có hành vi nhất quán khi nhận token ở đúng hoặc sai vị trí:

| Tình huống | Kết quả thường phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| Không có Bearer header trên endpoint yêu cầu xác thực | `401 Unauthorized` với Bearer challenge | Không tự đọc token từ URL |
| Có token trong query mà policy cấm | `400 Bad Request` hoặc mã từ chối được API contract định nghĩa | Không echo URL/token trong response |
| Header token sai/hết hạn/revoked | `401`, có thể `invalid_token` | Không tiếp tục dựa vào scope từ metadata cũ |
| Token còn active nhưng sai issuer/audience | `401` khi được phân loại là token không hợp lệ cho RS | Không dùng token dành cho API khác |
| Token hợp lệ nhưng thiếu scope | `403 Forbidden`, có thể `insufficient_scope` | Scope theo route, không theo lời khai Client |
| Token có scope nhưng không có quyền bản ghi | `403` hoặc `404` theo chính sách API | Tránh lỗi truy cập đối tượng |
| AS introspection timeout/`5xx`, cache đã hết hạn | `503 Service Unavailable` hoặc lỗi hạ tầng phù hợp | **Fail closed**, không tự cho token qua |
| Credential introspection của RS sai | Lỗi giữa RS và AS | Không coi đó là bằng chứng access token Client sai |

Ví dụ RS trả challenge cho request thiếu token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

Với token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Với token hợp lệ nhưng thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

Đây là những ví dụ sử dụng Bearer challenge theo RFC 6750. Không trả chi tiết token, metadata người dùng hoặc chính sách nội bộ vượt nhu cầu của Client.

## 20. Tình huống thực hành: báo cáo CSV tải từ trình duyệt

Một Client cần cho người dùng tải báo cáo CSV. Đội phát triển ban đầu dựng link:

```text
https://reports-api.example.test/export?access_token=otk_long_lived
```

Link tiện vì người dùng có thể bấm trực tiếp, nhưng bearer token nằm trong URL, lịch sử browser, log và có thể bị chia sẻ. Một hướng thiết kế tốt hơn:

1. Ứng dụng sử dụng **Authorization Code + PKCE** hoặc flow phù hợp để lấy access token theo chính sách.
2. Frontend gọi `POST /exports` hoặc `GET /exports/{id}` bằng `fetch` với `Authorization: Bearer ...`.
3. RS xác minh opaque token qua introspection/cơ chế tin cậy, kiểm tra `active`, issuer, audience, scope như `reports.export` và quyền trên báo cáo.
4. Nếu tải nhỏ, Client nhận response qua `fetch`, tạo download từ dữ liệu đã nhận mà **không đặt OAuth token vào URL**.
5. Nếu tải lớn hoặc cần liên kết trực tiếp, backend có thể tạo **signed download link riêng** với TTL, resource và quyền rất hẹp sau khi đã xác thực request. Liên kết này vẫn phải được bảo vệ như credential và có policy log/cache riêng.

Ví dụ JavaScript mô tả tải qua request đã xác thực:

```javascript
async function downloadCsv(accessToken, reportId) {
  const response = await fetch(
    "https://reports-api.example.test/reports/" +
      encodeURIComponent(reportId) + "/export",
    {
      headers: { Authorization: "Bearer " + accessToken },
      cache: "no-store"
    }
  );
  if (!response.ok) throw new Error("csv_export_failed");

  const blob = await response.blob();
  // Ứng dụng có thể tạo object URL từ blob để tải cục bộ.
  // Không nhúng accessToken vào object URL hoặc tên file.
  return blob;
}
```

Ví dụ trên chưa triển khai đầy đủ cơ chế download UI, tên file, kiểm tra Content-Type, giới hạn kích thước hoặc quản lý bộ nhớ. Mục tiêu là **giữ OAuth bearer token trong header của request tới API**, không đưa vào đường dẫn có thể chia sẻ.

## 21. Checklist kiểm thử: không gửi access token qua URL

| Kịch bản | Bước kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Bearer trong header | `GET /orders` với `Authorization` hợp lệ | RS xác minh token, scope và quyền như bình thường |
| Token ở query | `GET /orders?access_token=...` | RS từ chối theo policy; không thực thi API |
| Token ở path | `/access/otk_secret/orders` nếu route cũ còn tồn tại | Không nhận token từ path; route legacy bị xử lý an toàn |
| Token đặt tên khác | `?auth=...`, `?token=...` ở endpoint cũ | Không có cơ chế đọc token ngầm ngoài contract |
| Hai nguồn token | Header token A + query token B | Không chọn một token tùy tiện; từ chối cơ chế mơ hồ |
| Header trùng | Hai header `Authorization` hoặc parser proxy tạo chuỗi mơ hồ | Không chấp nhận ambiguity, không cấp quyền ngoài ý muốn |
| Frontend cross-origin | `fetch` với Authorization đến API khác origin | CORS/preflight đúng; không chuyển token sang query |
| Proxy làm rơi header | Mô phỏng cấu hình gateway sai | Sửa proxy; không fallback URL credential |
| Redirect tới host khác | HTTP redirect trên route đã xác thực | Không rò header/token sang destination không tin cậy |
| Access log | Gọi API thành công và lỗi | Không chứa bearer token trong path/query/header log |
| CDN/WAF/APM | Quan sát trace ở các tầng edge | Không lưu raw token hoặc URL mang credential |
| Browser history/bookmark | Thực hiện thao tác tải báo cáo | Không tạo link OAuth token trong URL |
| Referrer | Mở/tải tài nguyên từ trang chứa URL nhạy cảm trong môi trường test | Không có token trong URL nguồn để bị chia sẻ |
| Error reporting | API trả lỗi, exception hoặc timeout | Log/ticket không echo full URI có credential |
| Introspection body logging | RS gọi `POST /introspect` | Field `token` và Basic credential được che trong log |
| AS trả `active:false` | Token revoke/hết hạn | RS trả `401`, không dựa vào chỗ truyền token |
| Token sai audience | Token hợp lệ cho billing gửi đến orders | RS từ chối |
| Scope không đủ | Token có `orders.read` nhưng gọi route ghi | RS trả `403` theo hợp đồng |
| Introspection outage | AS timeout, cache hết TTL | RS fail closed, không chấp nhận URL token |
| Token bị lộ trong log cũ | Giả lập sự cố và thu hồi token | Có runbook, đo revocation lag end-to-end |
| Mobile deep link | Kiểm tra login callback và đường dẫn mở app | Không gắn bearer access token trực tiếp vào deep link |
| WebSocket handshake | Browser cần xác thực socket | Không chuyển OAuth access token dài hạn sang URL như mặc định |

Ngoài unit test middleware, cần **kiểm thử end-to-end qua toàn bộ chuỗi Client → CDN/gateway → RS → AS**, vì một access log tại gateway có thể được ghi **trước khi middleware RS từ chối query token**.

## 22. Những nhầm lẫn cần tránh

1. **“Opaque token chỉ là chuỗi ngẫu nhiên nên để trong URL không sao.”** Sai: bearer token bị sao chép vẫn có thể dùng.
2. **“Encode bằng URL encoding là đã mã hóa bí mật.”** Sai: encoding không bảo vệ credential.
3. **“RFC 6750 có mô tả query token nên đó là lựa chọn khuyến nghị.”** Sai: chuẩn mô tả để tương thích nhưng **không khuyến nghị** sử dụng.
4. **“HTTPS làm token trong URL không thể rò.”** Sai: TLS không xóa browser history, access log, APM hoặc link được chia sẻ.
5. **“Referrer-Policy là đủ để đưa token vào URL.”** Sai: còn nhiều đường rò độc lập với Referer.
6. **“Đổi `access_token` thành `auth` hoặc đưa vào path là an toàn.”** Sai: credential vẫn nằm trong URL.
7. **“Đặt token trong fragment là tuyệt đối an toàn vì server không nhận fragment.”** Sai: JavaScript và history vẫn có thể thấy giá trị.
8. **“Bearer header không cần redaction.”** Sai: server/proxy có thể log header.
9. **“CORS preflight gây lỗi nên phải dùng query token.”** Sai: cần cấu hình CORS phù hợp.
10. **“Một signed download URL là access token OAuth.”** Không nhất thiết; đó là cơ chế credential khác, vẫn phải bảo vệ và giới hạn.
11. **“RS thấy `active:true` là đủ.”** Sai: còn issuer, audience, scope, thời hạn và quyền trên bản ghi.
12. **“AS revoke token là mọi RS chặn ngay.”** Không khi có cache introspection hoặc replication lag.
13. **“AS timeout thì cho qua để không ảnh hưởng người dùng.”** Sai: không có bằng chứng hợp lệ phải fail closed.
14. **“Chặn query tại RS đồng nghĩa gateway không từng ghi token.”** Sai: cần xử lý các tầng trước RS.

## 23. Câu hỏi tự kiểm tra

1. Vì sao opaque bearer access token không chứa PII vẫn cần được bảo vệ như bí mật?
2. RFC 6750 mô tả những cách truyền bearer token nào, và cách nào nên ưu tiên?
3. URL chứa token có thể làm lộ credential qua những lớp hạ tầng hoặc hoạt động người dùng nào?
4. Vì sao HTTPS không giải quyết rò rỉ ở access log hoặc browser history?
5. Đổi tên query `access_token` sang `api_token` có giảm nguy cơ bản chất không?
6. Cú pháp `Authorization: Bearer ...` có vai trò gì khác với HTTP Basic dùng ở token/introspection endpoint?
7. Khi SPA gọi API cross-origin, cách xử lý vấn đề CORS an toàn hơn gửi token qua URL là gì?
8. Vì sao URL fragment dù không gửi trực tiếp tới HTTP server vẫn không phải nơi an toàn để chứa access token?
9. Authorization code xuất hiện trong callback URL có phải chính là bearer access token không? Code cần bảo vệ bằng những cơ chế nào?
10. Nếu WebSocket browser không đặt được header Authorization, nên đánh giá những kiến trúc nào trước khi dùng URL credential?
11. Khác biệt về quyền và rủi ro giữa OAuth access token và signed download URL có TTL ngắn là gì?
12. Vì sao việc chuyển từ query token sang header vẫn cần kiểm tra `active`, scope và audience ở RS?
13. Nếu token đã xuất hiện trong log gateway, nhóm vận hành phải làm gì ngoài sửa Client?
14. Vì sao không nên dùng một request chứa đồng thời header Bearer và query `access_token`?
15. Khi AS introspection bị timeout và cache đã hết TTL, RS nên phản hồi thế nào?
16. Làm sao chứng minh bằng kiểm thử rằng không một gateway/CDN/APM nào còn lưu raw bearer token?

**Ghi nhớ:** **Không gửi OAuth bearer access token qua URL** vì path, query và fragment có thể bị ghi, lưu, sao chép hoặc chia sẻ ngoài ý muốn. Với HTTP API, Client nên dùng **`Authorization: Bearer <token>` qua HTTPS** theo RFC 6750, bảo vệ cả header khỏi log và tránh truyền credential qua redirect đến bên không tin cậy. Với **opaque access token**, RS vẫn phải xác minh token bằng **introspection RFC 7662** hoặc cơ chế đáng tin cậy, kiểm tra **`active`, issuer, audience, thời hạn, scope và quyền tài nguyên**, đồng thời giới hạn cache, xử lý revocation và fail closed khi không xác minh được. **Token không lộ thông tin cá nhân vẫn là bí mật có thể bị sử dụng nếu bị đánh cắp.**
