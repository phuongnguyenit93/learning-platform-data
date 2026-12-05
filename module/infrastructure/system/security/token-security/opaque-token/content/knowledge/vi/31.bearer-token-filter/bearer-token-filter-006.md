# Token sai scheme trong Bearer token filter: phát hiện, từ chối và xử lý đúng ngữ nghĩa

## Mục tiêu học tập

Sau bài **“Token sai scheme”** thuộc chương **“Bearer token filter”**, bạn có thể:

- Giải thích cấu trúc **HTTP Authorization header** gồm **authentication scheme** và **credentials**, đặc biệt là scheme **Bearer** theo RFC 6750.
- Phân biệt một request **không có Bearer credential**, một request **dùng scheme khác**, một **Bearer header sai cú pháp**, và một **opaque token bị Authorization Server (AS) xác nhận inactive**.
- Hiểu vì sao `Authorization: Basic ...`, `Digest ...`, `Negotiate ...` hoặc `DPoP ...` **không phải Bearer token hợp lệ chỉ vì có chuỗi trông giống token**.
- Biết tên scheme HTTP **không phân biệt chữ hoa/chữ thường** nhưng **không được tự chấp nhận tên gần giống** như `Bear`, `BearerX` hay bỏ qua khoảng trắng sai.
- Giải thích vai trò của **BearerTokenAuthenticationFilter**, **BearerTokenResolver**, **DefaultBearerTokenResolver**, **AuthenticationManager**, **OpaqueTokenIntrospector** trong Spring Security Resource Server.
- Thiết kế API **Bearer-only** không fallback sang Basic/cookie/session hoặc một kiểu credential khác ngoài ý muốn; tách biệt các filter chain khi cần nhiều cơ chế xác thực.
- Phân loại **401 + WWW-Authenticate: Bearer**, **400 invalid_request**, **401 invalid_token**, **403 insufficient_scope** và lỗi AS introspection **không xác minh được**.
- Chỉ ra nguy cơ của token trong URL/query/body, nhiều Authorization headers, header normalization, proxy và gateway bypass.
- Viết kiểm thử **MockMvc** và tích hợp **AS stub** xác nhận scheme sai bị từ chối **trước khi introspection**, trong khi Bearer hợp lệ tiếp tục được kiểm tra active, audience, scope và quyền đối tượng.
- Xây dựng ma trận kiểm thử, checklist bảo mật, runbook xử lý sự cố và hiểu giới hạn tương thích theo phiên bản Spring Security.

> **Phạm vi:** Các ví dụ mô tả HTTP OAuth 2.0 Bearer token theo **RFC 6750**, opaque access token theo **RFC 7662**, và **Spring Boot 3.x / Spring Security 6.x** ở mức DSL minh họa. Cách `DefaultBearerTokenResolver`, `BearerTokenAuthenticationFilter` và các entry point diễn giải header sai cú pháp có thể thay đổi theo **phiên bản, cấu hình và filter chain**; hãy kiểm thử hành vi runtime của dự án. Mọi token/secret/hostname trong bài là **placeholder giả**, không dùng credential thật.

## 1. Authentication scheme là gì?

Trong HTTP, một Client thường trình credential qua header:

~~~http
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_GIA_LAP>
~~~

Ở đây:

- **Authorization** là tên HTTP header chuẩn.
- **Bearer** là **authentication scheme**: mô tả cách Resource Server (RS) cần diễn giải credential phía sau.
- **<OPAQUE_ACCESS_TOKEN_GIA_LAP>** là credential; khi dùng OAuth 2.0 opaque token, đây thường là một **chuỗi tham chiếu/handle khó đoán**.
- **RS** là API được bảo vệ, ví dụ `orders-api`.
- **AS** là Authorization Server đã phát token, thường quản lý lifetime, scope, audience và trạng thái revocation.

**Token sai scheme** xảy ra khi Client gửi header dùng một scheme không được endpoint chấp nhận, ví dụ:

~~~http
Authorization: Basic dXNlcjp0ZXN0
~~~

Trong ví dụ này, RS đang yêu cầu **Bearer token**, nhưng Client trình **Basic credentials**. Dù phần sau có hình dạng Base64, nó **không phải Bearer access token**.

### 1.1. Những khái niệm dễ bị trộn lẫn

| Tình huống | Ví dụ | Vấn đề thực sự |
|---|---|---|
| Không gửi Authorization | Không có header | Thiếu credential cho protected endpoint. |
| **Sai scheme** | `Authorization: Basic ...` | Không có Bearer credential được trình theo phương thức yêu cầu. |
| Sai chính tả scheme | `Authorization: Bear ...` | Không phải tên scheme Bearer. |
| **Bearer sai cú pháp** | `Authorization: Bearer` hoặc `Bearer a b` | Client cố dùng Bearer nhưng header/token syntax không đúng. |
| Bearer đúng cú pháp, token inactive | `Authorization: Bearer abc123` | Chuỗi có vẻ đúng, nhưng AS trả `active:false`. |
| Bearer active, sai audience | Token dành cho `payments-api` gửi `orders-api` | Token không hợp lệ **đối với RS hiện tại**. |
| Bearer active, thiếu scope | Token có `orders:read`, endpoint yêu cầu `orders:cancel` | Thiếu quyền endpoint. |
| AS timeout hoặc lỗi credential introspection | RS không gọi AS thành công | **Không xác minh được**, khác với token inactive. |

**Định dạng chuỗi token và scheme là hai lớp khác nhau.** Không nên bỏ scheme để “vớt” phần credential rồi thử introspect.

### 1.2. Vì sao token sai scheme không chỉ là lỗi trình bày?

Scheme là **một phần của hợp đồng xác thực** giữa Client và RS. Bỏ qua scheme có thể dẫn đến:

1. Nhận **Basic password** như Bearer token, tạo hành vi khó đoán.
2. Chấp nhận request bằng **HTTP Basic/session cookie** dù API thiết kế **Bearer-only**.
3. Bỏ qua **DPoP sender proof**, chuyển cơ chế chứng minh sở hữu khóa thành Bearer không ràng buộc.
4. Gửi credential sai loại qua introspection endpoint, làm lộ dữ liệu không cần thiết.
5. Tạo **authentication confusion** khi gateway, proxy và backend diễn giải header khác nhau.
6. Tạo nhánh lỗi 401 không rõ khiến Client refresh token hoặc retry vô hạn.

**Quy tắc:** API phải nhận **đúng authentication scheme được công bố cho route đó**, và vẫn xác minh token/authorization ở các bước sau.

## 2. Cú pháp Bearer theo HTTP và OAuth 2.0

RFC 6750 quy định cách truyền Bearer token, phổ biến nhất là:

~~~http
Authorization: Bearer mF_9.B5f-4.1JqM
~~~

Dạng khái niệm:

~~~text
Authorization: <auth-scheme> <credentials>
Authorization: Bearer <b64token>
~~~

### 2.1. Scheme không phân biệt chữ hoa/chữ thường

Theo quy tắc HTTP authentication scheme, tên scheme **case-insensitive**. Những ví dụ dưới đây về mặt **tên scheme** đều chỉ Bearer:

~~~http
Authorization: Bearer AbC123
Authorization: bearer AbC123
Authorization: BEARER AbC123
Authorization: BeArEr AbC123
~~~

**Không được** từ chối chỉ vì chữ `b` viết thường nếu syntax và token còn hợp lệ. Cần tách hai vấn đề: **case của scheme** và **case của token string**.

- `Bearer` và `bearer` là cùng scheme.
- **Opaque token string** thường **case-sensitive**; `AbC123` và `abc123` không được coi là cùng token.
- Không lowercase token, không trim/normalize token tuỳ ý sau khi tách nếu điều đó thay đổi credential.

### 2.2. Bearer token syntax

RFC 6750 mô tả credential bằng dạng `b64token`: ký tự chữ cái, chữ số và `-`, `.`, `_`, `~`, `+`, `/`, có thể kết thúc bởi dấu `=` theo grammar. Chuỗi không phải là yêu cầu **phải giải mã Base64** hay **phải là JWT**.

Ví dụ hình dạng có thể phù hợp về cú pháp:

~~~text
abc123
opq_Ns9lU7yv2.h
AbC+/8_~.5==
~~~

Điều đó **không chứng minh** token được AS phát hành, active, đúng audience hoặc đủ scope.

### 2.3. Khoảng trắng và header parsing

Theo RFC 6750, scheme được theo sau bởi khoảng trắng phân tách rồi credential. Tuy nhiên **parser cụ thể có thể nghiêm ngặt hơn ở số lượng/ký tự whitespace**. Không nên tự dùng:

~~~text
header.replace("Bearer", "").trim()
~~~

vì thao tác này có thể:

- Chấp nhận `BearerXYZ` như Bearer.
- Xóa chuỗi “Bearer” ở vị trí không phải scheme.
- Tự chấp nhận dấu tab/dấu phẩy ngoài hợp đồng.
- Thay đổi token string.
- Làm khác hành vi giữa gateway, RS và tests.

**Hãy dùng BearerTokenResolver đã được framework kiểm thử**, và tạo test cho edge cases nếu tích hợp proxy/client lạ.

### 2.4. Không tự coi token mang định dạng JWT

Một opaque token có thể có dấu chấm, còn JWT có thể được dùng như access token theo hợp đồng AS–RS. **Scheme Bearer chỉ cho biết phương thức trình token**, không nói token là opaque hay JWT.

Trong Spring Security:

- `oauth2ResourceServer(...opaqueToken(...))` thường chuyển Bearer token tới `OpaqueTokenIntrospector`.
- `oauth2ResourceServer(...jwt(...))` thường chuyển Bearer token tới `JwtDecoder`.
- Hai đường đều vẫn dùng **BearerTokenAuthenticationFilter** để trích token.
- Không chọn cách xác minh chỉ bằng số dấu chấm trong token.

## 3. Bảng các scheme thường gặp

| Header Authorization | Cách hiểu | Bearer-only API |
|---|---|---|
| `Bearer abc123` | Bearer token. | Tiếp tục giải token, introspection. |
| `bearer abc123` | Bearer token, scheme case-insensitive. | Tiếp tục xác minh. |
| `BEARER abc123` | Bearer token. | Tiếp tục xác minh. |
| `Basic dXNlcjpwYXNz` | HTTP Basic credentials. | **Không coi là Bearer**. |
| `Digest ...` | Digest authentication. | **Không coi là Bearer**. |
| `Negotiate ...` | SPNEGO/Kerberos-style authentication. | **Không coi là Bearer**. |
| `DPoP abc123` | Scheme DPoP theo profile sender-constrained. | **Không coi là Bearer**; cần DPoP-aware stack. |
| `ApiKey abc123` | Scheme ứng dụng riêng nếu có. | **Không coi là Bearer**. |
| `Bearer` | Cố dùng Bearer nhưng thiếu credential. | Báo lỗi authentication/syntax theo implementation. |
| `Bearer a b` | Có khoảng trắng nội bộ sai dạng b64token. | Không introspect như token hợp lệ. |
| `Bear abc123` | Tên scheme không phải Bearer. | Từ chối theo Bearer-only policy. |
| `BearerX abc123` | Tên scheme không phải Bearer. | Không cho phép; tùy parser có thể coi malformed Bearer-like. |

**Lưu ý quan trọng:** Cách Spring Security **phản hồi HTTP chính xác** cho scheme lạ, header nhìn giống Bearer nhưng sai cú pháp, hoặc header trùng lặp **phụ thuộc resolver và các authentication filters khác**. Không đồng nhất mọi dòng bảng với cùng một error code.

## 4. Token sai scheme đi qua Bearer filter thế nào?

Trong Spring Security Resource Server kiểu Servlet, một mô hình xử lý tiêu biểu:

~~~mermaid
flowchart TD
    A["HTTP request tới API protected"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["BearerTokenResolver đọc request"]
    C --> D{"Bearer credential được nhận diện?"}
    D -->|"Không: thiếu/scheme khác"| E["Không tạo Bearer Authentication"]
    D -->|"Malformed/duplicate"| F["OAuth2AuthenticationException theo resolver"]
    D -->|"Có"| G["AuthenticationManager"]
    G --> H["OpaqueTokenIntrospector gửi token tới AS"]
    H --> I{"AS xác nhận active và policy?"}
    I -->|"Không"| J["Authentication thất bại"]
    I -->|"Có"| K["Tạo Authentication / authorities"]
    E --> L{"Route có yêu cầu authentication?"}
    L -->|"Có"| M["401 + Bearer challenge khi không có cơ chế khác"]
    L -->|"Không"| N["Route public theo policy"]
    F --> O["401/400 theo lỗi + entry point/config"]
    J --> O
    K --> P{"Đủ scope và quyền object?"}
    P -->|"Không"| Q["403/404 theo policy"]
    P -->|"Có"| R["Cho phép xử lý nghiệp vụ"]
~~~

Sơ đồ cố tình phân biệt:

- **Extraction:** Request có **Bearer credential hợp lệ về dạng header** hay không.
- **Authentication/validation:** Opaque token được AS xác nhận và phù hợp RS hay không.
- **Authorization:** Có đúng scope và quyền tài nguyên hay không.

### 4.1. Nếu scheme là Basic

Một `BearerTokenResolver` mặc định thường **không coi Basic là Bearer**. Vì không có Bearer token để trích, **không có lý do gửi phần Basic credential đến AS introspection như opaque token**.

Nếu endpoint được cấu hình **chỉ nhận Bearer** và route được bảo vệ, request cuối cùng thường nhận **401 Bearer challenge**. Nhưng nếu cùng `SecurityFilterChain` bật HTTP Basic hoặc session authentication, **một filter khác có thể xử lý Basic**. Khi đó kết quả có thể khác.

**Kết luận:** Bearer resolver bỏ qua Basic **không đồng nghĩa** toàn bộ ứng dụng đã chặn HTTP Basic. Muốn Bearer-only cần cấu hình **toàn bộ authentication mechanisms** và test.

### 4.2. Nếu scheme là Bearer nhưng credential sai dạng

~~~http
Authorization: Bearer a b
~~~

Tên scheme đúng nhưng credential có khoảng trắng nội bộ. Bearer resolver có thể báo malformed token/header ngay ở bước extraction, trước khi gọi AS.

**Không đánh đồng** với `active:false`: AS chưa chắc được gọi; lỗi nằm ở **HTTP request format**. Cần test mã HTTP/WWW-Authenticate cụ thể của phiên bản đang dùng.

### 4.3. Nếu header đúng dạng nhưng token không hợp lệ

~~~http
Authorization: Bearer syntacticallyFineButUnknown
~~~

Chuỗi có thể qua resolver và được gửi tới AS:

~~~json
{"active": false}
~~~

Đây mới là tình huống token **inactive theo RFC 7662**, khác scheme lạ hoặc header sai cú pháp. Trong API Bearer-only, phản hồi thường **401 invalid_token**.

### 4.4. Nếu scheme DPoP

Theo **RFC 9449**, token được sender-constrained bằng DPoP thường dùng **Authorization: DPoP <access-token>** kèm header DPoP proof theo profile. Một Bearer-only resolver **không tự biến DPoP thành Bearer**.

Nếu ứng dụng cần DPoP, phải có **DPoP-aware authentication/validation** kiểm tra proof, signature, `htu`, `htm`, `ath`, `iat`, `jti` và token binding. **Không sửa resolver để chấp nhận chuỗi sau `DPoP` như một Bearer token không có proof**.

## 5. Quy tắc cơ bản từ RFC 6750 và RFC 9110

### 5.1. RFC 6750: ba cách trình Bearer token

RFC 6750 mô tả:

1. **Authorization header:** `Authorization: Bearer <token>` — cách ưu tiên.
2. **Form-encoded body parameter:** `access_token` — chỉ trong điều kiện RFC cho phép và có rủi ro riêng.
3. **URI query parameter:** `access_token` — **không khuyến nghị** vì dễ lộ URL/log/referrer/history.

Client **không nên dùng nhiều phương thức cùng một request**. Đối với API production, nên **chỉ chấp nhận Authorization header** trừ khi có nhu cầu tương thích được phê duyệt và triển khai bảo vệ đúng RFC.

### 5.2. RFC 9110: authentication scheme là token không phân biệt hoa/thường

HTTP authentication scheme là tên phân biệt với credentials. Dù có thể có nhiều phương thức xác thực, **mỗi route phải định nghĩa rõ những scheme nào được chấp nhận**.

Không làm:

~~~text
if request.headers["Authorization"] exists:
    authenticated = true
~~~

Cũng không làm:

~~~text
value = request.headers["Authorization"]
token = value.substring(value.indexOf(" ") + 1)
return introspect(token) // Bỏ qua scheme hoàn toàn.
~~~

### 5.3. Scheme và loại token không đồng nhất

| Thuật ngữ | Ví dụ | Không được lẫn với |
|---|---|---|
| Authentication scheme | Bearer, Basic, DPoP | Định dạng opaque/JWT. |
| Access token format | Opaque handle, JWT (theo AS contract) | HTTP scheme. |
| Token type/binding | Bearer, sender-constrained theo profile | Audience hoặc scope. |
| Audience | `orders-api` | HTTP scheme. |
| Scope | `orders:read` | Token format, người sở hữu object. |
| Token state | Active, revoked, expired | Parser đã nhận scheme hay chưa. |

### 5.4. Chặn downgrade giữa các cơ chế

Nếu API yêu cầu **DPoP-bound access token**, chấp nhận cùng chuỗi token dưới scheme Bearer mà **không xác minh sender proof** là downgrade nguy hiểm.

Nếu API yêu cầu **mTLS-bound token**, scheme HTTP vẫn có thể là Bearer, nhưng RS phải kiểm tra **binding với chứng chỉ Client thực**. Scheme Bearer **không tự chứng minh** token không bị sender-constrained.

**Bảo vệ đúng profile** là xác minh cả scheme, token state, audience/scope và sender proof nếu được yêu cầu.

## 6. HTTP phản hồi khi scheme sai

Không có **một HTTP status duy nhất cho mọi đầu vào sai scheme**. Kết quả phụ thuộc:

- Request có thiếu token hay mang credential không được nhận?
- Request có cố dùng Bearer nhưng malformed?
- Route có yêu cầu authentication hay public?
- Filter chain khác có hỗ trợ scheme khác không?
- Bearer resolver có cho phép form/query fallback không?
- Entry point và error handling của ứng dụng được cấu hình thế nào?

### 6.1. Không có credential Bearer: thường 401 và Bearer challenge

Với protected API Bearer-only, request:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Basic dXNlcjpwYXNz
~~~

có thể được RS xử lý tương tự **không trình Bearer credential**:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

Đây là **hành vi đích nên kiểm thử**, không phải khẳng định mọi cấu hình Spring Security sẽ luôn phát cùng header/error body. RFC 6750 khuyến nghị **không thêm `error`** khi client chưa trình authentication information thích hợp.

### 6.2. Bearer token invalid: 401 invalid_token

Nếu có Bearer credential được trích nhưng AS xác nhận token inactive, expired hoặc revoked:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Không cần nêu rõ token có tồn tại hay thuộc user nào; error detail quá cụ thể có thể hỗ trợ token probing.

### 6.3. Malformed request: invalid_request có thể phù hợp

RFC 6750 định nghĩa `invalid_request` cho những request thiếu tham số yêu cầu, lặp tham số, dùng nhiều phương thức trình token hoặc malformed theo cách khác; **HTTP 400** là response được khuyến nghị cho lỗi này.

Ví dụ ý tưởng:

~~~http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
Cache-Control: no-store
~~~

**Không mặc định** Spring Security sẽ dùng HTTP 400 cho mọi header nhìn giống Bearer nhưng sai syntax. Một số trường hợp được `DefaultBearerTokenResolver` phân loại là malformed Bearer token và có thể trả **401 invalid_token** theo phiên bản. Hãy test handler thực tế; thiết kế response contract nhất quán cho Client.

### 6.4. Token hợp lệ nhưng thiếu quyền: 403 insufficient_scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

Tình huống này **không phải token sai scheme**: Bearer được nhận, token có thể active, nhưng endpoint yêu cầu scope chưa được cấp.

### 6.5. AS introspection không sẵn sàng: fail closed

Nếu RS đã trích Bearer token nhưng AS trả **timeout/5xx/401 caller credential sai**, thì RS **chưa có kết quả xác minh tin cậy**. Không coi đó là `active:false`, và cũng **không cấp quyền**.

Có thể trả **503 Service Unavailable** theo API contract khi không có cache tin cậy còn hạn, nhưng cần handler/exception classification tương thích phiên bản Spring Security. Đừng để các lỗi hạ tầng gây Client refresh/relogin storm.

## 7. DefaultBearerTokenResolver trong Spring Security

**`DefaultBearerTokenResolver`** là một implementation phổ biến của **`BearerTokenResolver`** cho Servlet stack.

### 7.1. Nhiệm vụ chính

Resolver nhận `HttpServletRequest` rồi:

1. Xác định có Bearer credential được trình theo kênh được cho phép không.
2. Trích token string **mà không tự kết luận nó active**.
3. Nếu header/token malformed hoặc request dùng kênh nhập token không hợp lệ, có thể báo `OAuth2AuthenticationException`.
4. Nếu không tìm thấy Bearer credential, thông thường trả **null**; Authentication/Authorization layers quyết định có yêu cầu credential không.

**Resolver không gọi AS**, không kiểm tra scope, audience, expiry hay revocation. Những việc đó nằm ở introspector/validator và policy downstream.

### 7.2. Hành vi mặc định cần hiểu theo phiên bản

Trong những dòng Spring Security 6.x phổ biến:

- Authorization header có scheme **Bearer** được nhận diện case-insensitive.
- Header dùng **scheme khác** như Basic thường **không được trích như Bearer**, nên resolver có thể trả null.
- Header bắt đầu giống Bearer nhưng cú pháp credential không khớp có thể làm resolver **báo lỗi Bearer malformed**.
- Kênh **form body** và **query parameter** thường không được bật mặc định.
- Có các cấu hình điều khiển việc chấp nhận form/query hoặc tên header, nhưng không nên bật chỉ để “sửa” Client gửi scheme sai.

**Không phụ thuộc vào một chi tiết regex/nội bộ khi viết policy security**. Khi nâng framework hoặc đổi resolver, kiểm thử kết quả ở **bộ lọc thật**: header lạ phải không thể tạo Authentication có quyền.

### 7.3. Chính xác hơn: Basic không bị introspect, nhưng có thể được filter khác xử lý

Giả sử:

~~~text
SecurityFilterChain:
  oauth2ResourceServer().opaqueToken()
  httpBasic() cũng được bật
~~~

Một Client gửi `Authorization: Basic ...` có thể được xử lý bởi **BasicAuthenticationFilter**, không phải BearerTokenAuthenticationFilter. Nếu credentials Basic hợp lệ và route chỉ yêu cầu `authenticated()`, request có thể được cho phép, dù sản phẩm từng định hướng Bearer-only.

**Sai scheme ở Bearer resolver không đồng nghĩa request toàn cục sẽ bị từ chối nếu ứng dụng chủ động bật scheme khác.** Đây là lỗi thiết kế **multi-authentication confusion** cần nhìn ở toàn bộ chain.

### 7.4. Không tự bật Bearer token trên query/body

Trong một số phiên bản, DefaultBearerTokenResolver có thể hỗ trợ các lựa chọn như `setAllowFormEncodedBodyParameter(...)` và `setAllowUriQueryParameter(...)`. Đó là **các lựa chọn cần threat model riêng**, không phải giải pháp cho `Authorization: Basic ...`.

Nhược điểm:

- Query có thể lọt vào gateway/server logs, history, referrer và monitoring.
- Body/form có thể lọt vào exception, tracing hoặc body-capture middleware.
- Hỗ trợ nhiều kênh làm tăng rủi ro **nhiều token khác nhau trong một request**.
- Client debugging có thể in access token mà không biết là secret.

**Khuyến nghị:** Header Bearer qua HTTPS cho các API thông thường; giữ form/query disabled trừ khi có yêu cầu tương thích đặc biệt được duyệt.

## 8. BearerTokenAuthenticationFilter và thứ tự xử lý

Một chuỗi xử lý khái niệm:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as HTTP Client
    participant F as BearerTokenAuthenticationFilter
    participant R as BearerTokenResolver
    participant AM as AuthenticationManager
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant P as Authorization Policy

    C->>F: GET /api/orders/123 + Authorization header
    F->>R: resolve(request)
    alt Scheme khác hoặc không có Bearer
        R-->>F: null
        F->>P: Không tạo Bearer Authentication
        P-->>C: 401 Bearer challenge nếu route yêu cầu auth
    else Bearer header malformed
        R-->>F: OAuth2AuthenticationException
        F-->>C: Bearer authentication failure theo entry point
    else Bearer header hợp lệ về cấu trúc
        R-->>F: token string
        F->>AM: authenticate token
        AM->>I: introspect(token)
        I->>AS: POST /introspect + RS caller auth
        AS-->>I: active, aud, scope, exp...
        I-->>AM: principal hoặc exception
        AM-->>F: authenticated principal/authorities
        F->>P: kiểm tra scope và object quyền
        P-->>C: 200 / 401 / 403 theo policy
    end
~~~

### 8.1. Khi nào **không** gọi introspection?

Không nên gọi AS introspection đối với:

- Request không có Bearer credential và không có cơ chế token khác được hỗ trợ.
- Request chứa `Authorization: Basic ...` mà Bearer-only RS không chấp nhận Basic.
- Header Bearer sai cú pháp đến mức resolver không thể trích token hợp lệ.
- Request public không cần xác thực, **nếu** filter/policy được thiết kế để không cần token; lưu ý một số filter vẫn xử lý token nếu Client chủ động gửi Bearer tới public route.

**Đừng lấy chỉ số “AS không được gọi” làm bằng chứng API được bảo vệ**: phải kết hợp assert status/WWW-Authenticate và kiểm tra không có filter khác cấp quyền.

### 8.2. Khi nào phải introspect?

Nếu resolver đã trích Bearer string theo hợp đồng, RS sử dụng **opaque-token validator** để hỏi AS. Một chuỗi có cú pháp trông đúng **chưa đủ** để được cấp quyền.

Introspection theo RFC 7662 có thể trả:

~~~json
{"active": false}
~~~

Nếu `active:true`, RS vẫn cần kiểm tra **issuer/AS trust, audience, scope, expiry, sender binding nếu có, quyền object/tenant**.

### 8.3. Không chuyển “scheme wrong” thành “AS inactive”

Đôi khi log hệ thống ghi “token invalid” cho mọi lỗi 401. Hãy giữ **reason class nội bộ**:

~~~text
bearer_missing
unsupported_auth_scheme
bearer_malformed
opaque_token_inactive
wrong_audience
insufficient_scope
authorization_dependency_unavailable
~~~

Các giá trị là **tên custom minh họa** để quan sát và test, không phải RFC error code bắt buộc. Tránh ghi raw credentials vào log/trace để phân loại.

## 9. Cấu hình Spring Security cho API Bearer-only

Một API Spring Boot nhận opaque access token qua RFC 7662 có thể dùng:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Cấu hình AS introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}
~~~

Đây là credential của **RS khi gọi AS**, không phải client secret của frontend đang gọi API. Phải bảo vệ bằng secret manager/runtime injection, không hardcode.

### 9.1. SecurityFilterChain mẫu Servlet Spring Security 6.x

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ResourceServerSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .csrf(csrf -> csrf.disable()) // Chỉ API thuần Bearer, không dùng cookie
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

**Giải thích:**

1. **httpBasic(disable):** Không chủ đích xử lý Basic credentials của Client ở business API.
2. **formLogin(disable):** Không cho phép form-based login trên chain này.
3. **STATELESS:** Không dùng HTTP session làm nguồn Authentication chính cho Bearer-only API.
4. **opaqueToken():** Kích hoạt Bearer resolver, filter và introspection.
5. **hasAuthority(SCOPE_...):** Quyền route dựa trên scope đã được AS xác minh/map.
6. **anyRequest().denyAll():** Route chưa có chính sách thì không tự mở.

**CSRF:** Chỉ disable khi route không chấp nhận credential mà browser **tự gửi**, ví dụ cookie/session. Nếu có BFF/hybrid session phải thiết kế CSRF riêng; không tắt máy móc chỉ vì API là REST.

### 9.2. Hành vi mong muốn của API mẫu

| Request đến route protected | Kết quả |
|---|---|
| Không có Authorization | Không có Bearer, thường 401 challenge. |
| `Authorization: Basic ...` | Không có Bearer và Basic đã disable, 401. |
| `Authorization: Digest ...` | Không được coi là Bearer, 401. |
| `Authorization: bearer validToken` | Trích Bearer, tiếp tục introspection. |
| `Authorization: BEARER validToken` | Trích Bearer, tiếp tục introspection. |
| `Authorization: Bearer` | Credential thiếu/malformed, không cấp quyền. |
| `Authorization: DPoP ...` | Không phải Bearer trong chain này, 401 nếu không có DPoP stack. |
| Bearer active nhưng aud sai | Từ chối, thường 401 invalid_token. |
| Bearer active, aud đúng, scope thiếu | 403 insufficient_scope. |

**Không chỉ nhìn `httpBasic().disable()`:** ứng dụng có thể còn custom filter, gateway pre-authentication, session cookie, remember-me hoặc nhiều SecurityFilterChain. Cần kiểm tra **toàn bộ authentication paths**.

### 9.3. Nếu ứng dụng có nhiều SecurityFilterChain

Sơ đồ chính sách:

~~~text
Chain /api/**   : OAuth2 opaque Bearer-only
Chain /admin/** : phương thức nội bộ khác nếu đã được phê duyệt
Fallback       : denyAll
~~~

Khi hiện thực, kiểm tra `securityMatcher`, thứ tự `@Order`, method/route và direct-backend access. Một chain rộng chạy trước có thể khiến API bị xác thực bằng session/Basic ngoài ý muốn.

**Không dùng `authenticated()` làm bằng chứng request mang Bearer token** nếu route có nhiều loại Authentication. Đặt policy cụ thể về loại token, authorities, audience và role của từng chain.

## 10. Khi nào cần custom BearerTokenResolver?

Với API theo RFC 6750, **DefaultBearerTokenResolver** thường là lựa chọn tốt hơn tự viết parser. Tự parse scheme có nguy cơ nhận nhầm Basic/DPoP và làm biến đổi opaque token.

### 10.1. Tùy biến hợp lý khi nào?

Có thể cân nhắc khi:

- Trusted gateway tạo một header nội bộ đặc biệt và hệ thống có hợp đồng rõ.
- Cần phát hiện nhiều Authorization headers ở ingress.
- Cần metrics về unsupported scheme/malformed header **không ghi raw credential**.
- Đang migration legacy, có thời hạn loại bỏ kênh cũ và đầy đủ kiểm thử.

Bất kỳ custom resolver nào cũng phải **giữ scheme exact, bảo toàn token bytes/case, không lấy từ query/body chưa được phê duyệt, không chấp nhận nhiều credential mâu thuẫn**.

### 10.2. Cấu hình resolver mặc định không bật query/form

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setAllowFormEncodedBodyParameter(false);
    resolver.setAllowUriQueryParameter(false);
    return resolver;
}
~~~

Gắn trong cấu hình Resource Server (thay phần tương ứng của bean ở mục 9):

~~~java
.oauth2ResourceServer(oauth2 -> oauth2
    .bearerTokenResolver(bearerTokenResolver())
    .opaqueToken(Customizer.withDefaults()))
~~~

Đây là **mẫu bổ sung**, không phải một SecurityFilterChain thứ hai. Nhiều phiên bản mặc định các option này là false; ví dụ nhằm thể hiện quyết định policy.

**Không bật hỗ trợ query/body chỉ để chữa một Client đang gửi scheme Basic thay vì Bearer.**

### 10.3. Antipattern bỏ scheme

~~~java
// KHÔNG DÙNG: Basic, DPoP và Bearer bị lẫn
String authorization = request.getHeader("Authorization");
String token = authorization.substring(authorization.indexOf(' ') + 1);
return introspector.introspect(token);
~~~

Đoạn code có thể gửi Basic password như opaque token tới AS hoặc hạ cấp DPoP thành Bearer mà không proof. Cũng có thể crash khi header thiếu. **Ưu tiên parser đã được framework kiểm thử và đúng scheme**.

### 10.4. Route public và malformed Authorization

Một `permitAll()` route không đồng nghĩa mọi authentication filters sẽ bỏ qua header được trình. Nếu Client cố gửi `Authorization: Bearer` thiếu credential, filter có thể trả lỗi ngay cả khi route được permit.

Nếu health/readiness phải độc lập authentication, có thể tách chain riêng nhưng vẫn phải bảo vệ Actuator, metrics và admin endpoints đúng policy.

## 11. Gateway, reverse proxy và nhiều Authorization headers

### 11.1. Gateway rewrite sai scheme

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant RS as Spring Security RS

    C->>G: Authorization Bearer tokenA
    G->>G: Sai rule rewrite
    G->>RS: Authorization Basic proxyCredential
    RS->>RS: Không trích được Bearer credential
    RS-->>G: 401 Bearer challenge nếu Bearer-only
    G-->>C: HTTP response
~~~

Nếu proxy thay Authorization thành Basic, **không bỏ scheme ở backend để “cứu” credential**. Cần sửa hợp đồng forward token, hoặc thiết kế một pre-authenticated identity flow khác có bảo vệ gateway–RS và chống spoofing.

### 11.2. Nhiều Authorization header lines

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Basic <BASIC_CREDENTIAL_GIA_LAP>
Authorization: Bearer <OPAQUE_TOKEN_GIA_LAP>
~~~

Proxy, Servlet container và downstream parser có thể chọn giá trị đầu, cuối, gộp hoặc reject. Đây là nguy cơ **authentication ambiguity** khi mỗi lớp quyết định khác nhau.

**Tại trusted ingress, từ chối nhiều giá trị Authorization khi hợp đồng không cho phép**; sau đó kiểm thử qua load balancer/gateway/runtime thật, không chỉ MockMvc.

### 11.3. Không split theo dấu phẩy

~~~http
Authorization: Basic <A>, Bearer <B>
~~~

Không coi chuỗi này là danh sách tùy ý để chọn Bearer token. HTTP authentication header có syntax riêng; split bằng dấu phẩy dễ gây parsing/downgrade sai. Ưu tiên reject ambiguity.

### 11.4. Header scheme case-insensitive, token case-sensitive

Một proxy có thể vô tình lowercase toàn bộ value. Điều đó biến `AbC123` thành `abc123`, làm opaque token khác đi. **Chỉ scheme case-insensitive; giữ nguyên credential** và test qua mọi hop.

### 11.5. Identity header không chứng minh Bearer authorization

`X-Forwarded-*`, `X-User`, `X-Verified-Scope` từ Internet không tự có giá trị xác thực. Nếu gateway thực hiện auth thay backend, phải có **channel integrity, strip spoofed headers, audience của backend thực, chặn direct-backend bypass**; đó là một kiến trúc khác, không phải “Bearertype parser tự hợp thức hóa” headers.

## 12. Scheme DPoP và token mTLS-bound: tránh downgrade

### 12.1. DPoP không phải tên khác của Bearer

Theo RFC 9449, một DPoP-bound token có thể được gửi:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: DPoP <DPOP_BOUND_TOKEN_GIA_LAP>
DPoP: <SIGNED_DPOP_PROOF_GIA_LAP>
~~~

RS cần kiểm tra proof chữ ký, public key binding với access token, HTTP method, URI, `ath`, thời gian, `jti` chống replay và nonce khi profile yêu cầu.

**BearerTokenResolver chỉ hiểu Bearer không tự hỗ trợ DPoP.** Không sửa parser để nhận chuỗi phía sau `DPoP` như Bearer rồi bỏ qua proof. Đó là **downgrade bảo mật**.

### 12.2. mTLS-bound token có thể vẫn dùng Bearer scheme

Một token được ràng buộc với chứng chỉ Client có thể được truyền:

~~~http
Authorization: Bearer <MTLS_BOUND_ACCESS_TOKEN_GIA_LAP>
~~~

Nhưng RS vẫn phải kiểm tra chứng chỉ đã được xác minh và token binding theo RFC 8705. **Bearer scheme đúng không thay sender proof**.

### 12.3. So sánh

| Profile | Scheme thường thấy | Cần kiểm tra ngoài access token |
|---|---|---|
| Bearer RFC 6750 | `Bearer` | Không có sender proof riêng; bảo vệ khỏi rò và giới hạn audience/scope. |
| DPoP RFC 9449 | `DPoP` | Proof có chữ ký, request method/URI, token hash, thời gian, jti. |
| mTLS RFC 8705 | Thường `Bearer` | Chứng chỉ TLS Client và certificate binding. |

Nếu Client gửi DPoP tới API Bearer-only, giải pháp đúng là **đồng bộ AS–Client–RS về profile được hỗ trợ**, không đổi chữ `DPoP` thành `Bearer` một cách cơ học.

## 13. Sai scheme khác với lỗi token ở Authorization Server

### 13.1. Basic không phải một token cần introspect

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Basic dGVzdDp0ZXN0
~~~

Trong chain Bearer-only:

~~~text
Bearer resolver: không tìm thấy Bearer credential
Opaque introspection: không cần gọi AS với Basic credentials
Protected route: chưa có Authentication được chấp nhận
Response: thường 401 Bearer challenge
~~~

### 13.2. Bearer đúng scheme, token inactive

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer unrecognizedToken123
~~~

Introspection trả:

~~~json
{"active": false}
~~~

Đây là **token inactive theo RFC 7662**, thường 401 invalid_token. AS đã được hỏi; khác lỗi scheme Basic.

### 13.3. Bearer đúng scheme nhưng AS bị lỗi

~~~text
Authorization: Bearer syntacticallyValidToken
AS introspection: timeout / HTTP 401 caller / HTTP 5xx
RS status: UNVERIFIABLE, không kết luận active/inactive
~~~

Không có metadata cache tin cậy còn hạn thì RS phải **fail closed**. Nếu muốn trả 503 cho lỗi phụ thuộc, cần cấu hình exception handling đúng phiên bản Spring Security.

### 13.4. Active nhưng chưa có quyền route hoặc object

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

Nếu gọi `POST /api/orders/123/cancel` yêu cầu `orders:cancel`, RS từ chối do thiếu scope, thường **403 insufficient_scope**. Nếu scope đủ nhưng object khác chủ thể/tenant thì service phải từ chối theo business policy.

### 13.5. Đừng gộp mọi thất bại thành invalid_token

Cần phân biệt **missing Bearer**, **unsupported scheme**, **malformed Bearer**, **inactive**, **wrong audience**, **insufficient scope** và **introspection unavailable**. Cùng một mã tổng quát trong logs khiến vận hành khó điều tra và Client dễ tạo refresh storm.

Không cung cấp raw token, `sub`, audience khác hay metadata riêng tư trong error body công khai. Dùng reason class chuẩn hóa nội bộ.

## 14. Client cần xử lý Bearer challenge như thế nào?

### 14.1. Sửa credential, không chỉ sửa chữ trong header

Nếu Client gửi:

~~~http
Authorization: Basic <USER_PASSWORD_BASE64>
~~~

và nhận:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

Client phải xin **access token do AS phát hành bằng grant hợp lệ**, rồi gọi:

~~~http
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_DUOC_CAP>
~~~

Không đổi scheme `Basic` thành `Bearer` nhưng giữ nguyên Base64 user:password. Chuỗi đó **không phải OAuth access token**.

### 14.2. Quy tắc không tạo vòng retry vô hạn

| Response/triệu chứng | Hành động Client phù hợp |
|---|---|
| Thiếu Bearer trên protected route | Thực hiện OAuth flow xin token theo contract. |
| Basic thay vì Bearer | Sửa code HTTP Client và loại credential. |
| DPoP gửi tới Bearer-only API | Thống nhất profile AS–RS–Client và proof validation. |
| Bearer token invalid_token | Có thể xin/refresh token nếu policy cho phép, giới hạn số lần. |
| 403 insufficient_scope | Cần grant/scope/consent phù hợp; refresh cùng quyền không tự nâng scope. |
| Wrong audience | Xin token đúng resource/audience, không nới RS. |
| 503 AS dependency unavailable | Retry có giới hạn và backoff; không refresh/login storm. |

### 14.3. Fallback Basic/session sau lỗi Bearer là rủi ro

~~~text
try Bearer
  -> failure
  -> try Basic
  -> try cookie session
  -> grant default user role
~~~

Nếu route đã công bố là **Bearer-only**, fallback như trên là downgrade. Ứng dụng hỗ trợ nhiều cơ chế hợp pháp phải có **policy riêng theo route, Authentication type và trust boundary**, không tự động thử tất cả credential tới khi có một cơ chế chấp nhận.

## 15. MockMvc: kiểm thử scheme không được chấp nhận

Một suite test cho API Bearer-only cần chứng minh:

1. Basic/Digest/Negotiate/DPoP không tự trở thành Bearer Authentication.
2. Protected route từ chối khi không có cơ chế hợp lệ khác.
3. **OpaqueTokenIntrospector không bị gọi** cho Basic/unknown scheme theo cấu hình.
4. Bearer scheme dạng chữ hoa/thường vẫn được nhận diện.
5. Bearer hợp lệ về cú pháp tiếp tục được xác minh active/audience/scope; **không tự cấp quyền**.
6. Request malformed không làm filter tạo principal giả hoặc bypass route.

### 15.1. Ví dụ Spring Boot + MockMvc

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class BearerSchemePolicyTest {
    @Autowired MockMvc mvc;

    @Test
    void basicIsNotAcceptedByBearerOnlyApi() throws Exception {
        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Basic dGVzdDp0ZXN0"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void unknownSchemeIsNotAccepted() throws Exception {
        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Something abc123"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void missingAuthorizationIsUnauthorized() throws Exception {
        mvc.perform(get("/api/orders/123"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

**Điều kiện:** Test dùng đúng SecurityFilterChain Bearer-only của mục 9, các route được yêu cầu authentication và không có custom filter khác chấp nhận Basic. Nếu một authentication mechanism khác mở quyền ngoài dự kiến, test FAIL là tín hiệu hữu ích.

### 15.2. Kiểm tra Bearer challenge

Có thể bổ sung một assertion với Spring MockMvc/Hamcrest:

~~~java
mvc.perform(get("/api/orders/123")
        .header("Authorization", "Basic dGVzdDp0ZXN0"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string("WWW-Authenticate",
        containsString("Bearer")));
~~~

Cần static imports cho `header` và `containsString`; kiểm thử với entry point thực tế. Không hardcode cả chuỗi lỗi nếu policy/realm được tùy biến.

### 15.3. Dùng spy/stub để xác minh không gọi AS

Một test có thể dùng `OpaqueTokenIntrospector` test-double đếm số lần `introspect()`:

~~~text
calls = 0

send Authorization: Basic testCredential
assert response == 401
assert calls == 0

send Authorization: Digest testCredential
assert response == 401
assert calls == 0

send Authorization: Bearer validFormatTestToken
assert calls == 1
~~~

Đây là **mã giả**, không phải JUnit class đầy đủ. Khi dùng `@MockBean` hoặc `@MockitoBean`, cần kiểm tra annotation được version Spring Boot/Spring Framework hỗ trợ và bảo đảm **test-double thực sự được filter chain sử dụng**.

**AS không được gọi là điều kiện cần nhưng chưa đủ**: vẫn phải assert status/Authentication để loại khả năng HTTP Basic hoặc session được filter khác chấp nhận.

### 15.4. Scheme case-insensitive, token giữ nguyên bytes

~~~text
Authorization: Bearer opaqueTestToken => recognized
Authorization: bearer opaqueTestToken => recognized
Authorization: BEARER opaqueTestToken => recognized
Authorization: BeArEr opaqueTestToken => recognized
~~~

Test dùng AS stub biết chính xác **opaqueTestToken** và không chấp nhận token bị lower-case/biến đổi. Một test “header recognized” phải phân biệt với “token được AS xác nhận active”.

### 15.5. Cú pháp malformed và lookalike

~~~text
Authorization: Bearer
Authorization: Bearer 
Authorization: Bearer a b
Authorization: Bearer=abc
Authorization: BearerX abc
Authorization: Bear abc
Authorization: Bearer abc, Basic def
~~~

Không khẳng định tất cả đầu vào trả một mã giống nhau trên mọi phiên bản. Với mỗi case, assert **không có request nào được cấp quyền sai**, introspection chỉ xảy ra khi resolver thực sự nhận Bearer credential hợp lệ về cú pháp và response HTTP phù hợp contract ứng dụng.

## 16. Integration test với AS stub: phân biệt extraction và introspection

Test MockMvc helper `opaqueToken()` trong Spring Security Test có thể chèn Authentication giả, không cần trích Bearer header và không nhất thiết gọi AS. **Không dùng riêng helper này để chứng minh Basic sai scheme bị chặn**.

### 16.1. AS stub và filter chain thật

Trong test môi trường kiểm soát:

~~~text
Spring Boot Resource Server:
    GET /api/orders/123

AS stub:
    POST http://127.0.0.1:<TEST_PORT>/oauth2/introspect
~~~

Dùng WireMock, MockWebServer hoặc mock HTTP server phù hợp, với caller credential/token **giả**. HTTP loopback phục vụ test không đồng nghĩa production được phép gửi token/secret trên HTTP plaintext; production phải dùng HTTPS tới AS tin cậy.

### 16.2. Bộ test tối thiểu

| Request đến RS | Gọi AS stub? | Response AS | Kết quả RS |
|---|---|---|---|
| `Basic xyz` | **Không** | N/A | 401 với Bearer-only route. |
| `Digest xyz` | **Không** | N/A | 401 với Bearer-only route. |
| `DPoP xyz` | **Không** nếu chỉ hỗ trợ Bearer | N/A | 401. |
| Không Authorization | **Không** | N/A | 401 nếu protected. |
| `Bearer tokenA` | Có | active=true, aud/scope đúng | Qua auth; còn quyền object. |
| `bearer tokenA` | Có | active=true, aud/scope đúng | Tương tự. |
| `Bearer tokenB` | Có | active=false | 401 invalid_token. |
| `Bearer tokenC` | Có | active=true, aud sai | 401/deny wrong audience. |
| `Bearer tokenD` | Có | AS timeout/5xx | Fail closed, lỗi dependency. |

### 16.3. Sơ đồ integration test

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Spring Bearer-only RS
    participant AS as Stub AS

    T->>RS: Authorization Basic testBasic
    RS-->>T: 401 Bearer challenge
    Note over RS,AS: AS không nhận introspection request

    T->>RS: Authorization bearer tokenA
    RS->>AS: POST /introspect tokenA
    AS-->>RS: active=true aud=orders-api scope=orders:read
    RS-->>T: Qua authentication; fixture quyết định 200

    T->>RS: Authorization Bearer tokenB
    RS->>AS: POST /introspect tokenB
    AS-->>RS: active=false
    RS-->>T: 401 invalid_token
~~~

### 16.4. Các edge cases cần thêm

- HTTP 200 nhưng `active:"true"` dạng chuỗi: không được coi là Boolean true.
- AS trả `active:true`, aud sai hoặc thiếu: RS phải enforce audience contract.
- AS trả đúng aud nhưng thiếu scope: thường 403.
- AS trả HTTP 401 do **RS caller secret sai**: không gán token inactive.
- AS timeout/5xx: không permitAll, cache phải còn TTL và đúng ngữ cảnh mới được dùng.
- Gateway sửa Bearer thành Basic: RS không introspect Basic value.
- Một filter khác được bật: integration test phát hiện request Basic bất ngờ được chấp nhận.
- Nhiều Authorization headers: test **qua gateway/proxy thực tế** để loại parser mismatch.

## 17. Logging, tracing và metrics khi scheme sai

### 17.1. Không log nguyên Authorization header

~~~java
// ANTIPATTERN: làm lộ Basic password hoặc opaque Bearer token
logger.info("Unsupported Authorization: {}",
    request.getHeader("Authorization"));
~~~

Nếu gửi header vào logs/traces/APM, một Bearer token active có thể bị replay ở đúng audience. HTTP Basic cũng chứa credential dùng được; Base64 **không phải mã hóa bảo mật**.

### 17.2. Telemetry an toàn hơn

~~~json
{
  "event": "resource_server_authentication_rejected",
  "route": "/api/orders/{id}",
  "reason_class": "unsupported_auth_scheme",
  "scheme_category": "basic",
  "http_status": 401,
  "resource_server": "orders-api",
  "policy_version": "v3"
}
~~~

Trường `scheme_category` nên đến từ **allowlist** (bearer/basic/dpop/other/missing), không ghi nguyên unknown header string do Client cung cấp. Đây là custom telemetry schema, không phải chuẩn bắt buộc của RFC.

### 17.3. Nhóm metrics hữu ích

| Metric | Ý nghĩa |
|---|---|
| `bearer_missing_total` | Protected requests không có Bearer credential. |
| `unsupported_auth_scheme_total` | Scheme ngoài danh sách Bearer-only. |
| `bearer_malformed_total` | Có ý định dùng Bearer nhưng syntax không đúng. |
| `opaque_token_inactive_total` | AS trả active:false tin cậy. |
| `introspection_unverifiable_total` | AS timeout/5xx/caller error/schema issue. |
| `wrong_audience_total` | Token đã được introspect nhưng không dành cho RS. |
| `insufficient_scope_total` | Authenticated nhưng thiếu route authority. |

Không dùng raw token, Basic credential, subject, email, full Authorization header làm **metric labels** vì rủi ro rò dữ liệu và high-cardinality.

### 17.4. Điều tra khi unsupported scheme tăng

Nguyên nhân có thể là:

- Client SDK bị cấu hình Basic thay vì Bearer.
- Gateway/service mesh rewrite Authorization.
- Migration DPoP chưa nâng cấp RS.
- Một filter chain khác được rollout.
- Lưu lượng attacker thử nhiều schemes.

**Metric là tín hiệu chẩn đoán**, không tự chứng minh tấn công đã thành công. Đối chiếu deployment time, Client version và AS introspection request volume; không log credentials để debug.

## 18. Case study: HTTP Client gửi Basic tới orders-api

### 18.1. Kiến trúc giả định

Một hệ thống dùng:

- **Authorization Server:** `auth.example.test`, phát opaque access token.
- **Resource Server:** `orders-api`, bảo vệ `GET /api/orders/{id}` bằng Bearer access token.
- **Introspection caller:** `orders-rs`, dùng **Basic client authentication với AS**.
- **OAuth Client:** `shopping-web`, xin token cho audience `orders-api`, scope `orders:read`.
- **Gateway:** route HTTP requests từ frontend tới orders-api.
- **Spring Security:** BearerTokenAuthenticationFilter và OpaqueTokenIntrospector.

Hai header Authorization **cùng tên nhưng nằm trên hai hop khác nhau**:

~~~text
Hop Client -> orders-api:
    Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

Hop orders-api -> AS introspection:
    Authorization: Basic <ORDERS_RS_CLIENT_CREDENTIAL>
    Body: token=<OPAQUE_ACCESS_TOKEN>
~~~

**Điểm dễ nhầm:** RS **đúng** khi dùng Basic để xác thực **chính RS với AS** tại introspection endpoint, nhưng **không phải vì thế** mà orders-api nên chấp nhận Basic username/password của shopping-web ở business endpoint.

### 18.2. Lỗi Client SDK

Một developer cấu hình HTTP Client với username/password Basic mặc định:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Basic <CLIENT_USERNAME_PASSWORD_BASE64>
~~~

Kết quả đúng trong hệ thống Bearer-only:

1. Gateway forward header theo chính sách, không tự chuyển scheme.
2. Spring Bearer resolver không coi Basic credential là Bearer token.
3. Không tạo Bearer Authentication.
4. Route protected trả 401 Bearer challenge.
5. **Không gửi Base64 username/password tới AS introspection**.
6. Client sửa cấu hình: xin access token và gửi Bearer.

### 18.3. Cách sửa sai nguy hiểm

Một workaround sai:

~~~java
String candidate = request.getHeader("Authorization").split(" ", 2)[1];
return introspector.introspect(candidate);
~~~

Code này bỏ qua scheme. Hậu quả:

- Base64 Basic credential có thể bị gửi tới AS như token.
- Gateway/RS có thể nhận credential không đúng loại rồi debug/log nó.
- Khi áp dụng DPoP, có thể phá sender proof requirement.
- Parser có thể xử lý headers trùng lặp không thống nhất.

**Sửa đúng ở Client/contract**, không biến RS thành nơi thử mọi loại credential.

### 18.4. Lỗi khác: bật HTTP Basic trên route Bearer-only

Giả sử sau khi sửa Client không thành công, team bật `httpBasic()` và thay route rule bằng `authenticated()`. Một người có Basic credentials hợp lệ có thể gọi `GET /api/orders/123` mà **không có OAuth scope/audience**.

Đây là lỗi **authentication mechanism substitution**. Muốn giữ Bearer-only, cần disable Basic trên chain đó, yêu cầu `SCOPE_orders:read`, kiểm tra audience và object. Nếu admin route dùng Basic hợp pháp, đặt nó trong **chain/route policy riêng**.

### 18.5. Test nghiệm thu

| Test | Kỳ vọng |
|---|---|
| Client Basic vào orders-api | 401 Bearer challenge, introspection count = 0. |
| Client Bearer active đúng aud/scope | Đi qua introspection và route auth, còn domain policy. |
| Client Bearer inactive | 401 invalid_token. |
| Client Bearer đúng aud nhưng scope sai | 403 insufficient_scope. |
| AS Basic credential bị sai khi RS introspect | Lỗi phụ thuộc, fail closed; không coi Client đã gửi Basic. |
| Gateway nhận hai Authorization headers | Reject ambiguity trước khi các tầng parse khác nhau. |

**Kết luận:** Scheme cần được đánh giá **theo từng hop và endpoint**; cùng tên header không có nghĩa cùng phương thức xác thực.

## 19. Case study: API đang chuyển sang DPoP

### 19.1. Bối cảnh

Một tổ chức muốn giảm nguy cơ Bearer replay. AS bắt đầu phát **DPoP-bound access token** cho nhóm Client có khóa ký. Client gửi:

~~~http
Authorization: DPoP <DPOP_BOUND_TOKEN>
DPoP: <DPOP_PROOF>
~~~

Nhưng một số orders-api instances vẫn chạy **Bearer-only Spring Security chain**.

### 19.2. Kết quả an toàn

- Instance Bearer-only **không tự nhận** `Authorization: DPoP ...` như Bearer.
- Đo `unsupported_auth_scheme_total{scheme_category="dpop"}` ở mức đã chuẩn hóa.
- Không lấy token ra rồi introspect như Bearer **bỏ qua proof**.
- Khi cần hỗ trợ DPoP, rollout **DPoP-aware filter/validator**, test proof binding, header parser và replay protection.
- Chỉ sau khi RS hỗ trợ đúng profile mới bật DPoP issuance cho luồng Client tương ứng.

### 19.3. Kịch bản chứng minh không downgrade

~~~text
Given:
    Access token is DPoP-bound.
    Client sends Authorization: DPoP <token>.
    No valid DPoP proof.

When:
    Request reaches DPoP-required Resource Server.

Then:
    Request must be rejected.
    No fallback to Authorization: Bearer.
    No permission from opaque introspection active=true alone.
~~~

Một implementation Bearer-only có thể từ chối DPoP vì không nhận scheme; một implementation DPoP-aware phải từ chối khi proof sai. Đây là **hai cơ chế khác nhau có cùng mục tiêu không cấp quyền thiếu bằng chứng**.

## 20. Ma trận kiểm thử chuyên sâu token sai scheme

Ma trận nên được dùng trong pipeline và migration gateway, kết hợp **unit resolver**, **MockMvc security filter**, **AS-stub integration**, và **end-to-end qua proxy**. Dữ liệu kiểm thử dùng token/credential giả, không dùng secrets production.

| ID | Tình huống | Kết quả an toàn cần đạt |
|---|---|---|
| **T01** | Protected route không có Authorization. | 401 với Bearer challenge nếu Bearer-only. |
| **T02** | Authorization: Basic với credential giả. | Không tạo Bearer Authentication; 401. |
| **T03** | Authorization: Digest. | Không tạo Bearer Authentication; 401. |
| **T04** | Authorization: Negotiate. | Không tự trở thành Bearer. |
| **T05** | Authorization: ApiKey. | Không tự trở thành Bearer. |
| **T06** | Authorization: DPoP vào Bearer-only endpoint. | Không tự coi là Bearer, không bỏ sender proof. |
| **T07** | Authorization: Bearer tokenA. | Resolver nhận diện Bearer, AS xác minh. |
| **T08** | Authorization: bearer tokenA. | Scheme case-insensitive, tiếp tục validation. |
| **T09** | Authorization: BEARER tokenA. | Scheme case-insensitive, tiếp tục validation. |
| **T10** | Authorization: BeArEr tokenA. | Scheme case-insensitive, tiếp tục validation. |
| **T11** | Bearer tokenA và tokena có case khác. | Không lowercase token, AS phân biệt đúng. |
| **T12** | Authorization: Bearer không có token. | Không cấp quyền; error phù hợp parser. |
| **T13** | Authorization: Bearer rồi dấu cách, token rỗng. | Không cấp quyền. |
| **T14** | Authorization: Bearer a b. | Reject malformed token syntax. |
| **T15** | Authorization: Bearer=abc. | Không coi token có syntax Bearer chuẩn. |
| **T16** | Authorization: Bear abc. | Không tự hiểu tên gần giống là Bearer. |
| **T17** | Authorization: BearerX abc. | Không chấp nhận; có thể phân loại malformed theo resolver. |
| **T18** | Authorization có tab hoặc nhiều spaces. | Test behavior thực của resolver và policy; không cấp quyền sai. |
| **T19** | Authorization: Bearer abc, Basic def. | Reject ambiguity/malformed; không tự split lấy token. |
| **T20** | Hai Authorization header lines Basic và Bearer. | Trusted ingress reject hoặc có contract thống nhất, không parser confusion. |
| **T21** | Hai Authorization header lines Bearer khác nhau. | Không chọn ngẫu nhiên một credential để allow. |
| **T22** | Header Bearer + query access_token khác. | Không nhận query token mặc định; nếu bật nhiều kênh phải reject ambiguity. |
| **T23** | Chỉ query access_token trên protected endpoint. | Không nhận nếu policy chỉ cho Bearer header. |
| **T24** | Form body access_token được gửi đến API. | Không nhận nếu policy không bật form channel. |
| **T25** | Basic credentials qua Bearer-only Spring chain. | `OpaqueTokenIntrospector` không được gọi. |
| **T26** | Digest/Negotiate qua Bearer-only chain. | `OpaqueTokenIntrospector` không được gọi. |
| **T27** | Valid Bearer token qua chain. | Introspection được gọi khi không có cache hit hợp lệ. |
| **T28** | Bearer valid syntax, AS active:false. | 401 invalid_token; phân biệt scheme wrong. |
| **T29** | Bearer active:true, audience payments-api gửi orders-api. | RS từ chối wrong audience. |
| **T30** | Bearer active:true, đúng audience, thiếu scope. | 403 insufficient_scope. |
| **T31** | Bearer đủ scope nhưng order khác tenant. | 403/404 theo domain policy. |
| **T32** | AS timeout khi introspect Bearer. | Fail closed, không chuyển sang Basic/session. |
| **T33** | AS trả HTTP 401 vì RS credential sai. | Lỗi caller/dependency, không gán token inactive. |
| **T34** | AS trả 429/5xx. | Retry có giới hạn nếu phù hợp; fail closed. |
| **T35** | AS trả active="true" dạng string. | Không coi là Boolean true. |
| **T36** | AS trả response thiếu active. | Không cho phép request. |
| **T37** | API có BasicAuthenticationFilter cùng Bearer. | Test phát hiện Basic bypass nếu route yêu cầu Bearer-only. |
| **T38** | Route dùng rule `authenticated()` và Basic đang bật. | Không chấp nhận trái policy; sửa chain/authorization. |
| **T39** | Gateway rewrite Bearer thành Basic. | RS từ chối; không tự bỏ scheme. |
| **T40** | Gateway strip Authorization. | Protected route 401, không allow anonymous. |
| **T41** | Proxy lowercase toàn value. | Test phát hiện token bị biến đổi; sửa proxy. |
| **T42** | Gateway gửi trusted identity header có thể bị Client spoof. | Strip/verify và chặn direct-backend bypass. |
| **T43** | DPoP token bị gửi thành Bearer không proof. | RS thực thi token binding, từ chối nếu DPoP-bound. |
| **T44** | mTLS-bound token được trình bằng Bearer nhưng cert sai. | RS từ chối binding. |
| **T45** | Trace tự ghi Authorization Bearer. | Không lưu raw access token. |
| **T46** | Trace tự ghi Basic credential. | Không lưu password/Base64 value. |
| **T47** | Malformed Bearer trên route public. | Hành vi theo filter chain/test; không mở admin route. |
| **T48** | Resource Server là WebFlux thay vì Servlet. | Kiểm tra Reactive token resolver/filter tương ứng. |
| **T49** | MockMvc dùng `opaqueToken()` helper. | Không coi test này là xác minh scheme extraction/AS HTTP. |
| **T50** | Client tiếp tục refresh khi nhận 503 AS outage. | Client retry có giới hạn, không tạo refresh storm. |
| **T51** | Auth scheme unsupported tăng sau deploy. | Metric/alert xác định Client/gateway version; không log raw header. |
| **T52** | AS introspection nhận Basic caller credential của RS. | Đây là hop RS→AS hợp lệ nếu AS policy cho phép, không nhầm với Client→RS. |
| **T53** | Multi-chain route match sai thứ tự. | Protected /api/** không lọt qua chain session/Basic khác. |
| **T54** | Header “Bearer” xuất hiện trong token value/JSON custom. | Không grep substring để chọn Authentication scheme. |

### 20.1. Cần test cả status và side effect

Một test tốt không chỉ assert HTTP 401 mà còn:

- Xác minh **không gọi introspection** cho Basic/Digest/unknown scheme.
- Xác minh **không gọi business service** khi chưa đủ authentication/authorization.
- Xác minh **không tạo principal** từ credential sai loại.
- Xác minh Bearer case-insensitive nhưng token value không bị đổi.
- Xác minh `WWW-Authenticate` phản ánh policy Bearer-only.
- Xác minh không có token/Basic credential trong log/trace/test report.
- Xác minh integration đúng gateway→RS không có alternate path bypass.
- Xác minh malformed header không bị normalize thành Bearer bằng code tùy tiện.

### 20.2. Tiêu chí acceptance cho một API mới

Có thể đặt bất biến:

~~~text
If route is Bearer-only:
    accepted authentication must originate from trusted Bearer validation.
    unsupported scheme never yields authenticated principal.
    malformed Bearer never becomes a valid token.
    valid syntax alone never grants access.
    AS unavailable never permits an unchecked token.
    scope/audience/object checks cannot be bypassed.
~~~

Đây là **assertion diễn đạt policy**, không phải source code chạy trực tiếp. Nó cần được chứng minh bằng test từng lớp.


## 21. Runbook khi API xuất hiện nhiều lỗi token sai scheme

### 21.1. Phân loại sự cố trước khi sửa

| Triệu chứng | Nguyên nhân đáng kiểm tra | Không nên làm |
|---|---|---|
| Nhiều 401, header Basic từ frontend | HTTP client đang cấu hình Basic thay OAuth Bearer. | Bật Basic cho mọi API để né lỗi. |
| Nhiều 401 sau đổi gateway | Proxy strip/rewrite Authorization header. | Bỏ bước kiểm tra scheme tại backend. |
| Nhiều 401 sau rollout DPoP | RS chưa hỗ trợ DPoP-aware authentication hoặc proof thiếu. | Chấp nhận DPoP như Bearer không proof. |
| Header Bearer case khác gây lỗi | Custom resolver so sánh scheme case-sensitive. | Lowercase cả token value. |
| 401 chỉ với header whitespace lạ | Parser/SDK không thống nhất syntax. | Tự trim/cắt mọi chuỗi thiếu kiểm soát. |
| Nhiều Authorization headers, kết quả giữa vùng khác nhau | Gateway, Servlet container xử lý duplicate khác nhau. | Chọn “header nào hợp lệ” tùy ý. |
| 200 với Basic ở route Bearer-only | Basic filter/session hoặc pre-auth filter đang bypass policy. | Kết luận Bearer resolver đã bảo vệ vì nó không trích Basic. |
| 401 invalid_token với token đúng scheme | AS active:false, sai audience, expiry hoặc validator policy. | Tự đổi token sang Basic hoặc cho permitAll. |
| 503 AS outage sau khi Bearer được trích | AS timeout, caller credential, network/schema. | Đánh đồng với Client sai scheme. |
| 403 insufficient_scope | Token được xác minh nhưng thiếu route scope. | Bỏ yêu cầu SCOPE_ để có HTTP 200. |

### 21.2. Quy trình điều tra 12 bước

1. **Khoanh vùng:** route, method, Client version, gateway, backend instance, thời điểm bắt đầu.
2. **Xem metric theo reason class:** missing Bearer, unsupported scheme, malformed Bearer, inactive, wrong audience, insufficient scope, dependency error.
3. **Kiểm tra hợp đồng route:** endpoint chỉ nhận Bearer hay được hỗ trợ nhiều scheme đã phê duyệt?
4. **Xác minh header shape ở nơi kiểm soát:** scheme category và header count, không ghi raw value.
5. **Kiểm tra proxy rewrite:** Strip/replace Authorization, upstream Basic, header normalization, duplicate handling.
6. **Kiểm tra SecurityFilterChain đang match:** thứ tự matcher, `httpBasic`, `formLogin`, session, custom filters, gateway pre-auth.
7. **Xác nhận resolver:** DefaultBearerTokenResolver hay custom, form/query fallback có bật không?
8. **Kiểm tra side effect:** sai scheme có gọi introspection hoặc business service không?
9. **Nếu Bearer đã được trích:** phân loại AS `active:false` vs AS timeout/401 caller/5xx; kiểm tra audience/scope/expiry.
10. **Sửa lớp gây lỗi:** Client/SDK, gateway, filter chain hoặc AS credentials; không nới policy để tránh HTTP error.
11. **Canary rollout:** kiểm tra Basic vẫn bị chặn và Bearer đúng vẫn được nhận; test DPoP/mTLS nếu có.
12. **Hậu kiểm:** ghi root cause, policy owner, integration tests, alert threshold và deadline ngăn tái phát.

### 21.3. Nguyên tắc điều tra không làm lộ credential

Không đưa vào ticket/chat:

~~~text
Authorization: Bearer <RAW_ACCESS_TOKEN>
Authorization: Basic <RAW_BASIC_VALUE>
introspection request body: token=<RAW_ACCESS_TOKEN>
~~~

Thay bằng:

~~~json
{
  "incident_id": "INC-AUTH-SCHEME-042",
  "route": "/api/orders/{id}",
  "scheme_category": "basic",
  "error_class": "unsupported_auth_scheme",
  "backend": "orders-api",
  "gateway_config_version": "v17",
  "trace_id": "<RESTRICTED_CORRELATION_ID>",
  "introspection_invocations_for_request": 0
}
~~~

Nếu đã ghi raw token/Basic credential trong log hoặc APM, đó là **sự cố rò credential** cần đánh giá riêng: phạm vi đọc/export, token still active, rotation/revocation thích hợp, bản sao tại collector/backup và audit truy cập.

### 21.4. Không fix bằng cách chuyển scheme sai thành Bearer

Nếu Client gửi Basic nhưng policy cần Bearer, giải pháp đúng là:

- Sửa OAuth Client để xin access token từ AS bằng grant phù hợp.
- Sửa interceptor gửi `Authorization: Bearer <access-token>` cho **business API**.
- Giữ HTTP Basic chỉ tại nơi AS hỗ trợ để **Client/RS xác thực với AS**, nếu hợp đồng dùng Basic.
- Với token DPoP-bound, triển khai profile DPoP hoàn chỉnh.
- Không tự trích credentials của scheme bất kỳ rồi chuyển sang introspection.

**Sửa nguyên nhân tại đúng trust boundary**, không mở rộng bề mặt chấp nhận credential một cách âm thầm.

## 22. Checklist triển khai Bearer scheme policy

### 22.1. HTTP và parsing

- [ ] Protected API công bố rõ **Bearer** hoặc profile auth được phép.
- [ ] HTTP `Authorization` được dùng theo RFC 6750.
- [ ] Tên scheme được nhận dạng case-insensitive.
- [ ] Raw opaque token không bị lowercase, decode hoặc normalize tùy tiện.
- [ ] Scheme Basic/Digest/Negotiate/ApiKey không bị coi thành Bearer.
- [ ] Scheme DPoP không bị coi là Bearer khi thiếu DPoP proof.
- [ ] Bearer header thiếu token hoặc sai syntax không tạo principal.
- [ ] Nhiều Authorization header values được xử lý nhất quán, không ambiguity giữa proxy và RS.
- [ ] Không split header gộp bằng dấu phẩy hoặc substring.
- [ ] Query/form access_token không được bật nếu không có business case được phê duyệt.
- [ ] HTTPS và TLS validation được áp dụng cho request API/AS.

### 22.2. Spring Security và Resource Server

- [ ] SecurityFilterChain bật **oauth2ResourceServer opaqueToken** khi dùng opaque token.
- [ ] `DefaultBearerTokenResolver` hoặc custom resolver đã được kiểm thử theo phiên bản.
- [ ] **Basic/form/session** không được chấp nhận trên route Bearer-only ngoài ý muốn.
- [ ] Matcher, filter chain order và fallback route được kiểm thử.
- [ ] `hasAuthority("SCOPE_...")` áp dụng scope theo endpoint.
- [ ] Wrong audience bị từ chối dù AS active=true.
- [ ] Thiếu scope không tự được map thành quyền.
- [ ] Subject/tenant/object authorization độc lập với route scope.
- [ ] AS introspection credential của RS được bảo vệ và không lẫn với Client→RS scheme.
- [ ] Token inactive, AS lỗi và scheme sai có reason class riêng.
- [ ] Không fail open khi AS chưa xác minh được token.
- [ ] Không dùng CORS/CSRF policy như thay thế token validation.

### 22.3. Sender-constrained token và gateway

- [ ] Nếu DPoP được hỗ trợ, RS thực thi DPoP scheme, proof và binding đúng profile.
- [ ] Nếu mTLS-bound token được hỗ trợ, RS kiểm tra cert binding dù scheme là Bearer.
- [ ] Gateway không rewrite Bearer thành Basic hoặc thay credential mà backend không biết.
- [ ] Gateway strip untrusted identity headers trước khi tạo trusted context.
- [ ] Backend không có direct-access bypass không kiểm soát.
- [ ] Các proxy/load balancer cùng chính sách duplicate-header.
- [ ] Migration client/AS/RS hỗ trợ DPoP đồng bộ, không downgrade.
- [ ] Không gửi raw token đến URI introspection do Client chọn.

### 22.4. Quan sát, lỗi và kiểm thử

- [ ] 401 challenge/400 invalid_request/401 invalid_token/403 insufficient_scope được kiểm thử theo contract.
- [ ] Missing Bearer/unsupported scheme không gây AS introspection ngoài ý muốn.
- [ ] MockMvc test scheme khác và mixed-case Bearer.
- [ ] AS stub test Bearer active/inactive, wrong audience, AS outage.
- [ ] Có regression test route bị HTTP Basic/session filter bypass.
- [ ] Test duplicate headers qua gateway/proxy thực.
- [ ] Test malformed `Bearer`, `BearerX`, mixed whitespace.
- [ ] Logs/traces/metrics không chứa raw Authorization hoặc introspection form.
- [ ] Client có giới hạn refresh/retry để tránh login storm.
- [ ] Có runbook cho lỗi scheme và credential leakage.

## 23. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Authorization header có giá trị là đã authenticated.” | Cần đúng scheme, token validation và authorization. |
| “Bearer và bearer là hai scheme khác nhau.” | Tên HTTP auth scheme **case-insensitive**. |
| “Token cũng được lowercase vì scheme case-insensitive.” | Opaque token value phải giữ nguyên; có thể case-sensitive. |
| “Basic dXNlcjpwYXNz là token có vẻ Base64 nên dùng được.” | Basic credential không phải OAuth Bearer token. |
| “Chỉ bỏ chữ Basic rồi introspect phần sau là xong.” | Bỏ scheme có thể rò password và phá trust boundary. |
| “Sai scheme nghĩa token bị AS revoke.” | Scheme được xử lý ở extraction; AS có thể chưa được gọi. |
| “Bearer đúng cú pháp nghĩa token active.” | Cần hỏi AS hoặc kiểm chứng theo contract; cú pháp không chứng minh token state. |
| “HTTP 200 introspection nghĩa active.” | Phải đọc `active` Boolean, có thể false. |
| “Spring Security luôn trả đúng một mã lỗi cho mọi scheme sai.” | Phụ thuộc resolver, entry point, route và filter chains. |
| “HTTP 401 của AS nghĩa user gửi token sai.” | Có thể **RS introspection credential sai**. |
| “Sửa 401 bằng bật httpBasic() ở mọi API.” | Có thể tạo bypass khi API cần OAuth scope/audience. |
| “Bearer resolver bỏ qua Basic nghĩa API chắc chắn reject Basic.” | Filter khác có thể xử lý Basic nếu bật. |
| “authenticated() đảm bảo đúng OAuth Bearer.” | authenticated() có thể đúng với các loại Authentication khác. |
| “DPoP chỉ là Bearer đổi tên.” | DPoP có sender proof; không được bỏ kiểm tra binding. |
| “mTLS token dùng Bearer nên không cần cert.” | Token vẫn có binding với chứng chỉ. |
| “Opaque token và JWT có hai HTTP schemes bắt buộc khác nhau.” | Cả hai có thể dùng Bearer; cách validation là chuyện khác. |
| “BearerX là cách viết Bearer khác.” | Đây là tên scheme khác hoặc header malformed tùy parser, không chấp nhận. |
| “Parser có thể chọn một trong hai Authorization headers.” | Duplicates tạo ambiguity; cần chính sách thống nhất hoặc reject. |
| “Form/query token an toàn vì SSL.” | Có thêm đường rò logs/history/referrer/monitoring. |
| “CORS allowlist thay kiểm tra Bearer.” | CORS là browser policy, không phải authorization. |
| “Client refresh token vô hạn khi 401.” | Cần phân biệt scheme wrong, wrong aud, invalid_token, thiếu scope và outage. |
| “MockMvc opaqueToken() kiểm thử Bearer header extraction.” | Test helper có thể inject Authentication và bỏ filter/network. |
| “Một endpoint public luôn bỏ qua malformed header.” | Authentication filter có thể vẫn xử lý header; test chain thực. |
| “Không cần kiểm tra object nếu token có SCOPE_orders:read.” | Scope không thay subject/tenant/object authorization. |
| “AS outage cho phép tạm permitAll để giữ SLA.” | Fail open là nguy cơ bảo mật; dùng evidence còn hạn hoặc từ chối. |

## 24. Câu hỏi tự kiểm tra

1. Authentication scheme trong HTTP Authorization header là gì? Nó khác opaque access token string ở điểm nào?
2. Vì sao `Authorization: Basic dGVzdDp0ZXN0` không hợp lệ đối với API Bearer-only?
3. `bearer`, `BEARER`, `BeArEr` có được coi là Bearer scheme không?
4. Vì sao không được lowercase opaque token value?
5. Phân biệt **scheme sai**, **Bearer malformed**, **token inactive**, **wrong audience** và **insufficient_scope**.
6. `BearerTokenResolver` có tự kiểm tra token active/revoked không? Thành phần nào làm điều đó?
7. Vai trò của `BearerTokenAuthenticationFilter` và `OpaqueTokenIntrospector` khác nhau thế nào?
8. Khi Client gửi `Authorization: Basic ...`, tại sao AS introspection thường không được gọi?
9. Nếu Bearer resolver bỏ qua Basic nhưng `httpBasic()` đang bật, điều gì có thể xảy ra?
10. Vì sao một route chỉ dùng `authenticated()` có thể chưa bảo vệ đúng scheme?
11. RFC 6750 quy định những cách truyền access token nào và cách nào nên ưu tiên?
12. Nguy cơ của access_token trong query URL hoặc form body là gì?
13. Vì sao không được tự split Authorization header bằng dấu phẩy để chọn token?
14. Hai Authorization header lines có thể tạo gateway/backend ambiguity thế nào?
15. Vì sao không nên sửa lỗi gateway rewrite Basic thành Bearer bằng cách bỏ scheme ở backend?
16. Thế nào là Bearer challenge và khi nào nên tránh thêm error code quá cụ thể?
17. `invalid_request`, `invalid_token` và `insufficient_scope` khác nhau thế nào theo RFC 6750?
18. Vì sao AS 401 do credential RS sai không chứng minh token Client inactive?
19. Một token active nhưng sai audience có được chấp nhận không? Scope có thể thay audience không?
20. Một token có scope orders:read có được đọc đơn của tenant khác không?
21. Một Client gửi DPoP scheme vào Bearer-only API: vì sao không nên đổi scheme rồi bỏ proof?
22. mTLS-bound token gửi với scheme Bearer cần xác minh gì thêm?
23. Vì sao MockMvc `opaqueToken()` không đủ chứng minh Bearer filter xử lý header đúng?
24. Thiết kế test nào chứng minh Basic không gây introspection và không làm business service chạy?
25. Hãy viết test cho Bearer scheme case-insensitive nhưng token string case-sensitive.
26. Khi thêm HTTP Basic filter trong một chain Bearer-only, bộ test nào phát hiện privilege bypass?
27. Tại sao route public `permitAll()` có thể vẫn gặp lỗi nếu Client gửi malformed Authorization?
28. Làm sao kiểm tra duplicate Authorization headers trong hệ thống dùng reverse proxy?
29. Vì sao không được log nguyên header để debug unsupported scheme?
30. Một đợt tăng unsupported_auth_scheme sau deploy có thể do những nguyên nhân nào?
31. Client nhận 401 Bearer challenge khi đang gửi Basic: cách sửa đúng là gì?
32. Client nhận 503 do AS outage: hành vi nào tránh refresh/login storm?
33. Hãy phân biệt Basic caller auth giữa RS→AS với Basic từ Client→business RS.
34. Tại sao một RS cần fail closed khi introspection unavailable, dù scheme Bearer đúng?
35. Tạo checklist riêng để migration DPoP mà không vô tình cho phép DPoP-bound token qua Bearer-only filter.

**Ghi nhớ:** **Token sai scheme** là vấn đề xảy ra **trước bước xác minh opaque access token**: Resource Server chỉ được xử lý **Bearer credentials** khi request trình đúng scheme cho route được bảo vệ. **Tên scheme không phân biệt hoa/thường, nhưng raw token thì không được tự biến đổi.** Header Basic/Digest/DPoP không được coi là Bearer bằng cách bỏ tiền tố; đồng thời một filter khác có thể chấp nhận Basic nếu hệ thống bật nhiều cơ chế xác thực. Khi Bearer được trích hợp lệ, vẫn cần **RFC 7662 introspection, audience, scope, expiration/revocation, sender proof khi có và quyền object/tenant**. Kiểm thử phải bao trùm **resolver → filter chain → AS stub → business policy**, giữ **fail closed** và bảo vệ credential khỏi logs/traces.

## Tài liệu tham khảo

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 9110 — HTTP Semantics (Authentication and Authorization)](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 7235 — HTTP/1.1 Authentication (superseded by RFC 9110)](https://www.rfc-editor.org/rfc/rfc7235)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API Javadoc — DefaultBearerTokenResolver and BearerTokenAuthenticationFilter](https://docs.spring.io/spring-security/site/docs/current/api/)
- [Spring Security Reference — Authorization, Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
