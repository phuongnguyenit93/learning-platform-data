# TLS khi truyền Bearer token trong hệ thống opaque access token

> **Chương:** Bearer token  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu tại sao **TLS/HTTPS** là điều kiện cốt lõi để bảo vệ **Bearer access token** trên đường truyền; biết thiết lập và xác minh TLS đúng cách ở các luồng **Client → Authorization Server**, **Client → Resource Server** và **Resource Server → introspection endpoint**; phân biệt mã hóa trên từng kết nối với bảo vệ token tại điểm cuối; biết phòng tránh rò rỉ token qua URL, log, proxy, redirect, downgrade và xử lý lỗi TLS an toàn. Kết hợp với **scope, audience, expiration, revocation, introspection, caching và fail closed** trong OAuth 2.0.

## 1. Vì sao truyền Bearer token cần TLS?

Trong OAuth 2.0, **Bearer token** là credential có tính chất quan trọng: **bất kỳ ai sở hữu token đều có thể thử sử dụng nó**, không cần chứng minh có một khóa bí mật khác, trừ khi token được thiết kế thêm cơ chế ràng buộc người gửi.

Ví dụ Client gọi Resource API:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer yR8pK2vN5tL4cQ7mH9sF3dA6zW1eJ0xU
~~~

Nếu request được gửi bằng **HTTP không có TLS**, người có khả năng quan sát hoặc can thiệp vào đường truyền có thể lấy giá trị trong header **Authorization** rồi gửi lại nó. Với bearer token, việc lộ credential có thể chuyển thành truy cập trái phép trong thời gian token còn hiệu lực.

TLS bảo vệ ba thuộc tính trên **kết nối đã được xác thực và mã hóa**:

1. **Confidentiality — tính bí mật:** bên thứ ba quan sát đường truyền không dễ đọc header, body và token trong request.
2. **Integrity — tính toàn vẹn:** dữ liệu không thể bị sửa đổi âm thầm trên kết nối mà không bị phát hiện.
3. **Server authentication — xác thực máy chủ:** Client kiểm tra đang kết nối tới đúng server được tin cậy, thay vì gửi token cho endpoint giả mạo.

**TLS là điều kiện cần, không phải điều kiện đủ**. Nếu token bị ghi trong log, đánh cắp từ trình duyệt, lộ ở reverse proxy, gửi tới host sai hoặc bị tái sử dụng ngay tại Resource Server đúng audience, TLS tự nó không giải quyết được.

### 1.1. Opaque token có cần TLS không?

**Có.** Tính chất **opaque** chỉ nói Resource Server không được suy nội dung từ chuỗi token. Nó **không có nghĩa chuỗi đã được mã hóa hay vô dụng đối với kẻ lấy cắp**.

Một opaque reference token có thể được tạo từ 32 byte CSPRNG và biểu diễn bằng Base64url. Dù token có entropy 256 bit, người đánh cắp được **toàn bộ chuỗi** không cần đoán nữa: họ chỉ cần thử trình token trong giới hạn hiệu lực và quyền đã cấp.

So sánh:

| Thuộc tính | Opaque access token | JWT access token |
|---|---|---|
| RS tự đọc metadata từ chuỗi? | Thường không; dùng introspection | Có thể đọc claims, nhưng phải xác minh JWT |
| Nếu bị lộ nguyên token thì có rủi ro replay? | **Có** với Bearer | **Có** với Bearer |
| Có cần TLS khi truyền? | **Có** | **Có** |
| Có thể giới hạn scope/audience/expiration? | Có, qua trạng thái AS và metadata | Có, theo claims/profile đã xác minh |
| TLS tự đảm bảo token chưa bị thu hồi? | Không | Không |
| TLS tự chứng minh bên gửi sở hữu khóa ràng buộc token? | Không | Không |

**Độ mạnh sinh token chống đoán**, còn **TLS chống nghe lén và can thiệp trên đường truyền**. Hai kiểm soát này phục vụ hai rủi ro độc lập.

### 1.2. Chuẩn OAuth nói gì?

[**RFC 6750 — OAuth 2.0 Bearer Token Usage**](https://www.rfc-editor.org/rfc/rfc6750) mô tả cách sử dụng bearer token và các mối đe dọa như lộ token, đánh cắp và redirect. Chuẩn yêu cầu bảo vệ bằng **TLS** đối với việc sử dụng bearer token và nhấn mạnh việc xác minh chứng thư máy chủ.

Các hướng dẫn TLS hiện đại như [RFC 9325](https://www.rfc-editor.org/rfc/rfc9325) và thực hành bảo mật OAuth [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700) giúp lựa chọn phiên bản/cấu hình an toàn hơn so với những triển khai TLS lịch sử. **Không nên sao chép máy móc danh sách cipher hoặc phiên bản giao thức cũ từ một ví dụ HTTP lâu năm**.

## 2. Ba luồng truyền token cần bảo vệ

Một hệ thống opaque OAuth thường có ít nhất ba luồng:

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"① HTTPS: xin token"| A["Authorization Server"]
    A -->|"② HTTPS: cấp opaque token"| C
    C -->|"③ HTTPS: Bearer token"| R["Resource Server"]
    R -->|"④ HTTPS + xác thực RS: introspection"| A
    A -->|"⑤ HTTPS: active, scope, aud, exp"| R
    A --> S[("Token state store")]
~~~

| Luồng | Dữ liệu nhạy cảm | Cần bảo vệ gì? |
|---|---|---|
| **Client → AS token endpoint** | Authorization code, Client credentials, refresh token, request scope/resource | TLS, đúng AS, grant/Client authentication |
| **AS → Client token response** | **Access token**, refresh token nếu có, expires_in | TLS, không cache response nhạy cảm, không log |
| **Client → Resource Server** | **Bearer access token** trong Authorization header | TLS, đúng API, không redirect rò token |
| **RS → AS introspection** | Opaque token được hỏi và credential của RS | TLS, đúng issuer/endpoint, xác thực/phân quyền RS |
| **AS → RS introspection response** | active, scope, audience, chủ thể, expiration | TLS, metadata tối thiểu, chống cache/log sai |

Không được chỉ bật HTTPS cho **trang đăng nhập** mà để **token endpoint**, **Resource API** hoặc **introspection endpoint** hoạt động qua HTTP.

### 2.1. Hai kết nối có thể mang cùng một access token

Khi Client trình token tại RS:

~~~http
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

RS có thể gọi AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Lúc này **cùng access token** có thể xuất hiện trên cả đoạn Client–RS lẫn đoạn RS–AS. Vì vậy, bảo vệ kết nối Client–RS **chưa đủ**; introspection cũng cần HTTPS và xác thực server.

Thêm nữa, **Authorization: Basic** ở request introspection là credential giúp **RS xác thực với AS**; tham số **token** trong body là credential **đang được kiểm tra**. Không nhầm hai vai trò.

## 3. TLS thực sự bảo vệ phần nào của HTTP?

### 3.1. Header và body nằm trong kênh mã hóa

Khi HTTP request được truyền trong một kết nối TLS bảo vệ đúng cách, nội dung HTTP như:

~~~text
Authorization: Bearer <access_token>
Cookie: ...
POST form body: refresh_token=...
POST form body: client_secret=...
~~~

được mã hóa trên **đoạn kết nối TLS đó**. Người đứng giữa trên mạng không thể đơn giản bắt gói rồi đọc token như khi truyền HTTP thuần.

**Tuy nhiên**, TLS không bảo vệ dữ liệu sau khi một endpoint đã **giải mã TLS**: ứng dụng, WAF, reverse proxy, service mesh sidecar hoặc thư viện HTTP có quyền xử lý nội dung có thể nhìn thấy token.

### 3.2. Địa chỉ IP, DNS và thông tin kết nối không biến mất

TLS không làm mọi metadata mạng trở thành bí mật. Tùy phiên bản TLS và hạ tầng, bên quan sát vẫn có thể biết địa chỉ IP, port, kích thước lưu lượng, thời điểm kết nối và một số metadata bắt tay như tên máy chủ nếu không dùng các công nghệ bảo vệ tương ứng.

**Token trong HTTP header/body** được bảo vệ bởi kết nối TLS; nhưng **việc API nào đang được kết nối** không nhất thiết được che hoàn toàn. Không dựa vào TLS để hứa rằng mọi chi tiết của luồng OAuth đều vô hình.

### 3.3. TLS không biến Bearer thành proof-of-possession

TLS thông thường cho phép Client xác minh server. Nó **không bắt buộc Client chứng minh một khóa riêng** gắn với access token. Nếu attacker lấy được token từ log hoặc máy Client đã bị chiếm quyền, họ có thể thiết lập **một kết nối TLS hợp lệ mới** tới RS rồi trình token.

Để ràng buộc access token với bên gửi, cần profile khác như:

- **mTLS certificate-bound access token** theo [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705).
- **DPoP-bound access token** theo [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449).

TLS và sender-constraining có thể bổ sung cho nhau; không thay thế cho nhau.

## 4. HTTPS, HTTP và thuật ngữ cần hiểu đúng

**HTTPS** là việc truyền HTTP qua một kết nối được bảo vệ bởi TLS. Với một API:

~~~text
https://api.example.vn/orders
~~~

thư viện HTTP cần:

1. Kết nối tới endpoint dự kiến.
2. Thực hiện TLS handshake.
3. Xác minh chứng thư và danh tính server.
4. Thiết lập các khóa phiên an toàn.
5. Mới gửi HTTP request có Authorization header.

**HTTP không TLS**:

~~~text
http://api.example.vn/orders
~~~

không cung cấp các thuộc tính bảo vệ đường truyền nói trên.

### 4.1. URL HTTPS không bảo đảm việc xác minh thực sự đúng

Một ứng dụng có thể gọi URL HTTPS nhưng vẫn nguy hiểm nếu:

- Tắt **certificate verification**.
- Tắt **hostname verification**.
- Tin vô điều kiện chứng thư tự ký do attacker đưa ra.
- Chấp nhận chứng thư hết hạn hoặc không hợp lệ.
- Gửi token sau khi tự động **follow redirect** sang host khác.
- Cho phép fallback từ HTTPS sang HTTP khi lỗi.
- TLS chỉ được bật ở Gateway nhưng hop phía sau không được bảo vệ theo threat model.

Vì vậy, câu hỏi cần kiểm tra không chỉ là **“URL có https:// không?”** mà còn là **“Client có thực sự xác minh đúng máy chủ, và mọi hop xử lý token có được bảo vệ không?”**.

### 4.2. HTTP/2 và HTTP/3

HTTP/2 thường được sử dụng qua TLS cho các trình duyệt và API công khai. HTTP/3 dùng QUIC, tích hợp cơ chế bảo mật dựa trên TLS 1.3.

Dù là HTTP/1.1, HTTP/2 hay HTTP/3, **Bearer credential vẫn cần được bảo vệ và server identity vẫn phải được xác minh**. Chuyển lên HTTP/2/3 không loại bỏ rủi ro token bị log, rò rỉ tại gateway hoặc sử dụng sai audience.

## 5. TLS handshake và kiểm tra danh tính server

Một sơ đồ khái niệm:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant S as HTTPS Server
    C->>S: Bắt đầu TLS handshake
    S-->>C: Thông tin chứng thư và handshake
    C->>C: Kiểm tra chuỗi tin cậy, tên host, hạn, chính sách
    alt Chứng thư hoặc handshake không hợp lệ
        C--xS: Hủy kết nối; không gửi Bearer token
    else Máy chủ đã được xác minh
        C->>S: Kết thúc handshake, thiết lập khóa phiên
        C->>S: HTTP request đã mã hóa + Bearer token
        S-->>C: HTTP response đã mã hóa
    end
~~~

Đây là mô hình đơn giản hóa cho dễ học, không thể hiện mọi thông điệp của TLS 1.2/1.3.

### 5.1. Certificate chain và trust anchors

Client cần xác minh chứng thư server được xây dựng từ một chuỗi có thể tin cậy tới **trust anchor** được cấu hình, đồng thời chứng thư phù hợp mục đích TLS server authentication.

Nếu một chứng thư được ký bởi CA không được tin, không nên tự chấp nhận chỉ vì API cần kết nối được ngay. Với private PKI nội bộ, CA có thể được thêm vào **trust store có quản trị**, không vô hiệu hóa toàn bộ xác minh TLS.

### 5.2. Hostname verification

Khi Client gọi:

~~~text
https://auth.example.vn/oauth2/token
~~~

chứng thư server phải hợp lệ cho **auth.example.vn** theo thuật toán xác minh tên áp dụng cho stack TLS. Không chấp nhận chứng thư chỉ dành cho **another.example.vn**.

Hiện nay, danh tính DNS thường được biểu diễn qua **Subject Alternative Name (SAN)**. Không dựa vào việc chỉ kiểm tra một chuỗi Common Name hay một phần hostname khi thư viện TLS đã có cơ chế xác minh chuẩn.

### 5.3. Expired, revoked và certificate rotation

Chứng thư có thời hạn riêng, **khác với expiration của OAuth access token**. Một chứng thư TLS hết hạn phải khiến kết nối thất bại theo cấu hình xác minh, chứ không được “cho phép tạm” chỉ vì access token vẫn còn active.

Cần có:

- Theo dõi chứng thư sắp hết hạn.
- Gia hạn/luân chuyển chứng thư có kiểm soát.
- Quản lý trust roots và intermediate certificates.
- Kiểm tra certificate chain mới với mọi Client SDK, RS và Gateway.
- Chính sách revocation của chứng thư theo hạ tầng PKI và profile TLS được dùng.

### 5.4. Không khuyến khích tự tắt xác minh khi debug

Ví dụ Python:

~~~python
# NGUY HIỂM: KHÔNG dùng với Client secrets hoặc Bearer access tokens.
requests.post(
    "https://auth.example.vn/oauth2/token",
    data={"grant_type": "client_credentials"},
    verify=False,
)
~~~

**verify=False** tắt xác minh chứng thư máy chủ. Người kiểm soát mạng có thể làm giả endpoint để lấy credential dù URL bắt đầu bằng https://.

Cách đúng là cấu hình trust store phù hợp; nếu dùng private CA, cung cấp bundle CA tin cậy thay vì bỏ qua TLS verification.

## 6. Lựa chọn phiên bản và cấu hình TLS

Lựa chọn hiện đại thường là:

- **Ưu tiên TLS 1.3** khi các thành phần hỗ trợ.
- **TLS 1.2** có thể được cho phép với bộ mật mã và cấu hình an toàn, khi tương thích thực tế cần.
- **Không sử dụng SSLv2, SSLv3, TLS 1.0, TLS 1.1** cho các kết nối mang OAuth credentials.
- Không cho phép thuật toán, cipher suite hoặc cơ chế trao đổi khóa lỗi thời theo chính sách an toàn hiện hành.
- Dùng thư viện TLS còn được hỗ trợ, được cập nhật bản vá và áp cấu hình từ hướng dẫn đáng tin cậy.

Tham khảo [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325) và [RFC 8996 — Deprecating TLS 1.0 and TLS 1.1](https://www.rfc-editor.org/rfc/rfc8996).

**Không có một danh sách cấu hình TLS duy nhất phù hợp mọi reverse proxy, JVM, hệ điều hành hoặc phiên bản framework.** Nên dùng security baseline do tổ chức duy trì và kiểm tra bằng công cụ cấu hình được phê duyệt.

### 6.1. Forward secrecy

**Forward secrecy** giúp bảo vệ các phiên TLS đã ghi lại khi một số khóa dài hạn về sau bị lộ, tùy cipher suite và thiết kế handshake. TLS 1.3 sử dụng cơ chế trao đổi khóa hiện đại, còn TLS 1.2 cần chọn cấu hình phù hợp để tránh trao đổi khóa không có forward secrecy.

Không nhầm forward secrecy với chính sách thu hồi access token: nó bảo vệ **dữ liệu trên phiên truyền**, không tự ngăn sử dụng token đã bị đánh cắp tại endpoint.

### 6.2. Downgrade phải thất bại an toàn

Một Client cấu hình HTTPS không được tự thử HTTP khi TLS handshake lỗi:

~~~text
Thử HTTPS -> chứng thư lỗi -> thử HTTP -> gửi Client secret/token
~~~

Đây là **fail open ở tầng truyền tải**. Hành vi đúng là **dừng gửi dữ liệu nhạy cảm**, báo lỗi kết nối và khắc phục cấu hình chứng thư/trust.

### 6.3. TLS 1.3 0-RTT và replay

TLS 1.3 có cơ chế **early data (0-RTT)** trong một số triển khai. Dữ liệu 0-RTT có những đặc điểm về **replay**; không nên cho các thao tác OAuth nhạy cảm, không idempotent như **cấp token, refresh token rotation hoặc thu hồi token** xử lý trong early data nếu chưa có thiết kế chống replay đúng và chính sách rõ.

Một lựa chọn bảo thủ là **không cho xử lý 0-RTT với token endpoint và các POST nhạy cảm**, hoặc yêu cầu Gateway/AS từ chối early data rồi xử lý lại sau handshake đầy đủ.

Đây là rủi ro **replay của request truyền tải**, khác với replay của Bearer access token bị đánh cắp; cả hai cần được hiểu riêng.

## 7. Gửi Bearer token ở đâu trong HTTP?

Theo [RFC 6750, mục 2.1](https://www.rfc-editor.org/rfc/rfc6750#section-2.1), phương pháp được khuyến nghị cho Resource API là **Authorization header**:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
Accept: application/json
~~~

Khi dùng TLS, HTTP header được bảo vệ trên kết nối đó. Tuy nhiên, cách đặt token ở đâu vẫn quan trọng vì **URL thường được ghi lại ở nhiều nơi hơn**.

### 7.1. Không truyền Bearer token qua query string

Ví dụ nguy hiểm:

~~~http
GET /orders/123?access_token=<OPAQUE_ACCESS_TOKEN> HTTP/1.1
Host: api.example.vn
~~~

Dù request dùng HTTPS, URL vẫn có thể bị ghi vào:

- Access log của reverse proxy hoặc Gateway.
- Browser history và bookmark.
- Referer/Referrer trong một số ngữ cảnh chuyển hướng.
- Tracing, analytics, error report.
- Link được sao chép, chụp màn hình hoặc gửi qua chat.
- Monitoring và các công cụ phân tích HTTP request.

RFC 6750 mô tả URI query parameter như một cách sử dụng trong những trường hợp giới hạn nhưng **không khuyến nghị** do rủi ro rò rỉ. Hệ thống API hiện đại nên **ưu tiên Authorization header** và từ chối truyền token qua URL nếu không có nhu cầu tương thích đặc biệt được đánh giá.

**TLS không xóa lịch sử URL hay log ứng dụng.**

### 7.2. Access token trong form body

RFC 6750 cũng mô tả cách đặt Bearer token vào **form body** với điều kiện cụ thể. Không nên tự chuyển tất cả API sang body token, vì:

- Không áp dụng cho mọi phương thức như GET.
- Dễ bị ghi body bởi middleware/tracing.
- Gây nhập nhằng khi đồng thời có Authorization header.
- Có thể khiến một endpoint xử lý token ngoài ý định.

Với Resource API thông thường, chọn **Authorization: Bearer** là quy tắc dễ nhất để triển khai an toàn.

### 7.3. Không trộn nhiều phương thức truyền token

Một request có thể đồng thời chứa:

~~~text
Authorization: Bearer token-A
?access_token=token-B
~~~

Không để tầng Gateway chọn token-A nhưng backend chọn token-B. Framework nên có **một nguồn credential thống nhất** và từ chối yêu cầu nhập nhằng theo hợp đồng API.

### 7.4. Không dùng raw token làm log key

Ngay cả với Authorization header, một số hệ thống vẫn ghi toàn bộ request để debug. Điều này làm TLS không còn giúp giữ bí mật token sau điểm giải mã.

Nếu cần nhận diện kỹ thuật để đối chiếu sự cố, cân nhắc **HMAC digest** của token với secret chỉ dùng cho logging/observability, có retention và quyền truy cập phù hợp; tránh lưu raw token hoặc chỉ lưu tiền tố cố định quá dài.

## 8. TLS termination tại Reverse Proxy/API Gateway

Một hệ thống thực tế thường không có kết nối trực tiếp Client–API. Ví dụ:

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS #1"| W["CDN / WAF / Ingress"]
    W -->|"TLS #2 hoặc kết nối nội bộ"| G["API Gateway"]
    G -->|"TLS #3 hoặc kết nối nội bộ"| R["Resource API"]
    R -->|"TLS #4"| A["AS introspection"]
~~~

**TLS bảo vệ từng kết nối/hop mà nó bao phủ.** Khi WAF/Ingress kết thúc TLS #1, nó có thể đọc Authorization header. Nếu hop WAF–Gateway chạy HTTP, token tồn tại dưới dạng rõ trên hop ấy.

### 8.1. Mã hóa ở edge không đủ trong mọi threat model

Một kiến trúc:

~~~text
Internet --HTTPS--> Ingress --HTTP--> Backend
~~~

có thể được một số tổ chức chấp nhận trong **môi trường hoàn toàn tin cậy và có kiểm soát**, nhưng **không được tự giả định** kết nối nội bộ luôn an toàn. Phải đánh giá khả năng nghe lén nội bộ, lateral movement, shared network, multi-tenant cluster, node compromise và compliance.

Khi yêu cầu bảo vệ token trên mọi đoạn mạng không đáng tin, sử dụng **TLS được xác minh lại giữa các hop** hoặc **mTLS service-to-service**.

### 8.2. TLS re-encryption

Một hướng:

~~~text
Client --HTTPS/TLS--> Gateway --HTTPS/TLS--> Resource API
~~~

Gateway giải mã request đầu vào để định tuyến, rồi thiết lập một **kết nối TLS mới** tới backend. Cần xác minh:

- Gateway tin đúng CA/chứng thư backend.
- Backend name/SNI/hostname verification đúng.
- Không dùng HTTPS ở edge rồi tắt TLS ở backend do lỗi cấu hình.
- Secret và token không bị ghi vào log Gateway.
- Chính sách timeout, retry và redirect không phát tán Authorization header tới đích khác.

**Re-encryption không có nghĩa end-to-end TLS duy nhất**; Gateway vẫn nhìn được token. Đây là **bảo vệ từng hop** cùng với ranh giới tin cậy rõ ràng.

### 8.3. Service mesh và mTLS nội bộ

Service mesh có thể dùng sidecar thực hiện mTLS giữa các service. Điều đó giúp xác thực workload và mã hóa lưu lượng trên mạng nội bộ.

Tuy nhiên:

- Sidecar, node và ứng dụng vẫn có thể đọc dữ liệu trước/sau TLS.
- Gateway và outbound traffic phải được kiểm tra riêng.
- Workload identity không tự chứng minh access token đúng audience/scope.
- Chính sách **cho phép giao tiếp giữa service** khác với **phân quyền người dùng trên Resource API**.

**mTLS service-to-service bổ sung bảo vệ đường truyền**, không thay thế introspection, kiểm tra OAuth token hoặc quyền tài nguyên.

### 8.4. Header X-Forwarded-Proto không phải bằng chứng TLS

Một số framework đọc **X-Forwarded-Proto: https** để biết request gốc đến Gateway qua HTTPS. Nếu Client có thể tự gửi header này và backend tin không kiểm tra, attacker có thể giả rằng request đã an toàn.

Phải cấu hình **trusted proxies**, cho Gateway xóa/ghi đè các forwarded headers từ nguồn không tin cậy và bảo vệ kênh giữa Gateway–backend.

Một middleware phía backend không nên kết luận request có TLS chỉ bằng header tự khai mà không có ranh giới xác thực phù hợp.

## 9. Token endpoint: bảo vệ Client secret, authorization code và refresh token

Token endpoint thường nhận credential nhạy cảm hơn một access token đơn lẻ:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>
~~~

Bảo vệ bằng TLS cần bao gồm:

1. **Xác minh danh tính AS** để Client không gửi Client secret/refresh token đến máy chủ giả.
2. **Mã hóa body và Authorization header** trên đường truyền.
3. **Ngăn redirect sang host lạ**, tránh tự chuyển credential tới endpoint ngoài trust boundary.
4. **Giới hạn request-body/header logs** ở proxy, thư viện và AS.
5. **Bảo vệ token response** chứa access_token/refresh_token, dùng Cache-Control thích hợp.
6. **Xác thực Client/grant độc lập**: TLS an toàn không chứng minh Client được phép xin mọi scope/audience.

### 9.1. Cùng dùng HTTPS nhưng vẫn sai endpoint

Ví dụ:

~~~text
Đúng: https://auth.example.vn/oauth2/token
Sai:  https://fake-auth.example.vn/collect
~~~

Cả hai URL đều có thể hỗ trợ HTTPS với chứng thư hợp lệ **cho chính hostname của chúng**. TLS chỉ chứng minh Client kết nối đúng host được nêu trong URL, **không chứng minh host đó là Authorization Server được hệ thống cho phép**.

Vì vậy, **token endpoint phải lấy từ cấu hình/issuer metadata tin cậy**, không lấy từ phản hồi API, redirect tùy ý hay tham số do Client bên ngoài điều khiển.

### 9.2. HTTPS cho authorization code flow

Trong Authorization Code + PKCE, authorization code và code_verifier có giá trị bảo mật. HTTPS bảo vệ request tới token endpoint; PKCE ràng buộc code với Client đã khởi tạo flow.

TLS **không thay thế PKCE**, cũng không thay thế kiểm tra redirect URI, code single-use hoặc Client authentication ở confidential Client.

### 9.3. Refresh token rotation

Với refresh token rotation, một request bị replay có thể ảnh hưởng đến trạng thái refresh token. TLS giúp chống nghe lén trên đường truyền nhưng không giải quyết mọi khả năng replay từ endpoint bị chiếm quyền hoặc 0-RTT.

AS cần atomic rotation, phát hiện reuse theo chính sách, liên kết refresh token với Client, giới hạn scope/audience và theo dõi hành vi bất thường.

## 10. Resource Server: HTTPS vẫn phải đi cùng kiểm tra quyền

Một opaque token được truyền an toàn tới Resource API chưa có nghĩa nó được cấp cho API đó. RS phải xác minh qua AS hoặc nguồn tin cậy:

~~~json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "client_id": "order-web",
  "sub": "user-42",
  "exp": 1893489300
}
~~~

Điều kiện ở Resource API:

| Kiểm tra | Vì sao vẫn cần dù TLS đã đúng? |
|---|---|
| **Token class** | Refresh token/ID token không được dùng thay access token |
| **active** | Token có thể đã bị thu hồi hoặc vô hiệu hóa |
| **exp** | TLS không ngăn dùng token quá hạn |
| **audience** | Token của payments-api không được dùng tại orders-api |
| **scope** | Token chưa chắc có quyền orders:write |
| **Sender constraint** | Nếu có mTLS/DPoP, phải xác minh khóa/chứng thư |
| **Tenant/ownership** | Có scope không có nghĩa đọc được đơn hàng người khác |

### 10.1. TLS không thay thế xác thực ứng dụng

Client truy cập qua TLS nhưng không có token hợp lệ → RS phải từ chối. TLS với chứng thư server hợp lệ chỉ xác thực **server đối với Client** theo mô hình HTTPS thông thường; nó không tự xác thực user/API caller.

### 10.2. Phân biệt audience với hostname

Một Gateway có thể dùng chung host **api.example.vn** cho cả:

~~~text
/orders/...
/payments/...
~~~

Nếu Resource Server chỉ so token aud với hostname và cho phép mọi route, token của orders-api có thể bị dùng sai ở payments-api. Audience phải được xác định theo **Resource Server/route policy đáng tin cậy**, không theo Host do Client có thể tác động.

### 10.3. TLS không hạn chế scope

Ngay cả khi Client đã xác thực TLS và token active, RS vẫn phải kiểm tra quyền operation. Ví dụ scope **orders:read** không cho phép **POST /orders** nếu route yêu cầu **orders:write**.

## 11. Introspection: kết nối TLS và caller authentication

Opaque token thường được RS xác minh qua introspection theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Kênh RS–AS phải dùng HTTPS/TLS đáng tin cậy:

- RS xác minh chứng thư và hostname **AS introspection endpoint**.
- AS yêu cầu cơ chế **ủy quyền truy cập introspection endpoint** nhằm chống dò token; có thể dùng xác thực Client/RS theo chính sách.
- Không để RS bị điều khiển gửi token và credential tới URL introspection do Client tự khai.
- Không log body token hoặc Authorization header của RS.
- AS chỉ trả metadata **cần thiết và được phép** cho caller, có thể giới hạn theo audience/tenant.
- RS xử lý response thành công theo **active**, **scope**, **aud**, **exp**, không cấp quyền chỉ vì HTTP status 200.

### 11.1. Có nên dùng mTLS cho introspection?

Có thể. Với mTLS, RS dùng chứng thư Client riêng để **xác thực với AS**; AS xác minh chain, danh tính RS đã đăng ký và quyền dùng endpoint.

Một phương án khác là **client_secret_basic** hoặc **private_key_jwt**. Chọn phương thức theo yêu cầu bảo mật và khả năng sản phẩm.

**TLS server authentication là nền tảng; mTLS/Client authentication bổ sung xác thực caller**. Một kết nối HTTPS không tự cho phép mọi caller truy vấn metadata của mọi token.

### 11.2. Introspection error không phải token expired

| Tình huống | RS nên hiểu thế nào |
|---|---|
| **200 + active=true** | Có dữ liệu để tiếp tục kiểm tra quyền |
| **200 + active=false** | Token không được AS xác nhận hoạt động |
| **401/403 từ introspection** | Credential/quyền RS gọi AS có vấn đề |
| **TLS handshake thất bại** | **Không thể xác minh**, chưa có kết luận token sai |
| **AS timeout hoặc 5xx** | Không có kết quả xác minh mới |
| **Metadata sai issuer/audience** | Không chấp nhận token theo policy |

Nếu TLS lỗi và RS không có cache đã xác minh còn hạn, phải **fail closed**. Không biến mọi lỗi TLS thành **invalid_token** khiến Client làm mới token liên tục mà không khắc phục sự cố kết nối.

### 11.3. Không bỏ qua TLS khi AS lỗi

Thiết kế sai:

~~~text
Introspection HTTPS timeout hoặc certificate error
    -> thử HTTP
    -> gửi opaque token + RS credentials
    -> cho phép nếu nhận active=true
~~~

Đây là cách làm giảm bảo vệ credential. Hệ thống phải dừng request nhạy cảm khi kênh xác minh không tin cậy, đồng thời báo sự cố cho vận hành.

## 12. Redirect, downgrade và rò rỉ Authorization header

### 12.1. Redirect tới host khác

Giả sử Client gọi:

~~~text
https://api.example.vn/orders
~~~

Server trả HTTP 302 sang:

~~~text
https://another.example/collect
~~~

Nếu HTTP library tự mang **Authorization: Bearer** theo redirect tới host mới, token có thể bị lộ. Kể cả URL đích dùng HTTPS, **nó vẫn là endpoint không được cấp quyền nhận token**.

**Không gửi token qua cross-origin/cross-host redirect** nếu không có cơ chế kiểm soát và cho phép cụ thể. Kiểm tra hành vi redirect của từng HTTP client; mặc định an toàn thường là không tự chuyển Authorization header sang host khác.

### 12.2. Redirect từ HTTPS xuống HTTP

Một redirect:

~~~text
https://api.example.vn/orders
    -> http://api.example.vn/orders
~~~

làm mất bảo vệ đường truyền nếu Client tiếp tục gửi Bearer token. Client cần từ chối downgrade và không gửi token vào kết nối không bảo vệ.

### 12.3. HTTP 301/302/307/308

Các mã redirect có khác biệt về cách Client xử lý method/body. Với token endpoint, việc tự follow redirect mang theo **Client secret, refresh token hoặc authorization code** còn nguy hiểm hơn request GET thông thường.

Nên cấu hình OAuth Client:

- **Không tự follow redirect** ở token/introspection endpoint trừ khi đã được thiết kế và kiểm soát rất chặt.
- **Không mang credential tới host mới**.
- **Không chuyển HTTPS sang HTTP**.
- **Không chọn URL token/introspection theo dữ liệu chưa xác thực**.

### 12.4. HSTS và HTTPS-first

**HTTP Strict Transport Security (HSTS)** giúp trình duyệt nhớ rằng một origin phải được truy cập bằng HTTPS trong thời gian policy có hiệu lực. HSTS hữu ích cho các trang và origin browser-accessible, nhưng:

- HSTS không thay thế TLS certificate verification.
- Không phải mọi HTTP library/server-to-server Client đều áp dụng HSTS như trình duyệt.
- HSTS không tự bảo vệ hop nội bộ sau TLS termination.
- Cấu hình **includeSubDomains** hoặc preload cần xem xét phạm vi tên miền và khả năng triển khai HTTPS thật.

Một API Client server-to-server vẫn phải cấu hình endpoint HTTPS rõ ràng và chặn downgrade.

## 13. CORS, CSP và browser storage không phải TLS

Với ứng dụng web, token có thể bị lộ **ngay trong trình duyệt** dù HTTPS được triển khai đúng.

Các ví dụ:

- **XSS** đánh cắp token từ JavaScript-accessible storage.
- Extension độc hại hoặc dependency bị chiếm quyền đọc token.
- Log console, error telemetry hoặc network debugging lưu token.
- Lưu token trong URL fragment/query rồi vô tình chuyển tiếp/ghi lại.
- Cấu hình CORS sai làm tăng bề mặt tương tác giữa các origin, dù CORS tự nó không phải cơ chế bảo vệ toàn bộ token.

**TLS bảo vệ đường truyền, không bảo vệ JavaScript runtime khỏi mã độc cùng origin.**

Với frontend/browser Client:

- Tránh để token ở URL và log.
- Giảm thời gian lưu token và phạm vi script được phép truy cập credential.
- Áp **CSP**, phòng XSS, quản lý dependency và cookie/session chính sách phù hợp kiến trúc.
- Dùng Authorization Code + PKCE cho public Client.
- Cân nhắc kiến trúc backend-for-frontend (BFF) khi nhu cầu bảo mật cao và phù hợp; phải xử lý cookie session và CSRF đúng cách.

**HTTPS, CORS, CSP, SameSite cookie và OAuth token validation** giải quyết các vấn đề khác nhau; không nên dùng một cơ chế để thay thế toàn bộ cơ chế còn lại.

## 14. mTLS-bound và DPoP-bound token: lớp bảo vệ khi TLS không đủ

Bearer access token có thể bị tái sử dụng bởi người sở hữu. Khi threat model yêu cầu giảm replay nếu token lộ, AS có thể phát hành **sender-constrained access token**.

### 14.1. mTLS certificate-bound access token

Theo [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705), AS có thể ràng buộc access token với một chứng thư Client. Introspection có thể cung cấp metadata ràng buộc, ví dụ:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "cnf": {
    "x5t#S256": "BASE64URL_CERT_THUMBPRINT"
  }
}
~~~

Resource Server phải xác minh chứng thư Client được trình trên kết nối phù hợp và đối chiếu thumbprint với binding tin cậy. **Chỉ TLS server-authenticated thông thường không thực hiện bước này**.

### 14.2. DPoP-bound access token

[**RFC 9449**](https://www.rfc-editor.org/rfc/rfc9449) mô tả DPoP, dùng proof JWT ký bằng khóa của Client gắn với request và access token.

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

RS cần xác minh chữ ký proof, htm/htu, thời gian, jti/nonce khi áp dụng, **ath** liên kết access token và **cnf.jkt** ràng buộc khóa theo profile.

**DPoP proof là JWT, nhưng access token vẫn có thể opaque.** Không được bỏ qua proof rồi cho token chạy như Bearer chỉ vì introspection trả active=true.

### 14.3. TLS vẫn bắt buộc

Sender constraint **không thay TLS**: token, proof, metadata và dữ liệu API vẫn cần tính bí mật/toàn vẹn trên đường truyền. Sender-constrained token giảm một phần rủi ro replay khi token bị lộ, nhưng không đảm bảo mọi dữ liệu hay tài khoản đều an toàn nếu Client bị xâm nhập.

## 15. Tương tác giữa TLS, scope, audience, expiration và revocation

Một mô hình bảo vệ nhiều lớp:

~~~mermaid
flowchart TD
    T["TLS/HTTPS tin cậy"] --> C["Nhận credential an toàn"]
    C --> A["Introspection hoặc validation từ nguồn tin cậy"]
    A --> S{"active và token class đúng?"}
    S -->|"Không"| X["Từ chối"]
    S -->|"Có"| E{"Chưa hết hạn?"}
    E -->|"Không"| X
    E -->|"Có"| U{"Audience khớp Resource API?"}
    U -->|"Không"| X
    U -->|"Có"| P{"Scope đủ?"}
    P -->|"Không"| Y["403 insufficient_scope"]
    P -->|"Có"| B{"Sender binding nếu có?"}
    B -->|"Không"| X
    B -->|"Có"| D{"Quyền trên tài nguyên/tenant?"}
    D -->|"Không"| X
    D -->|"Có"| OK["Cho phép"]
~~~

Mỗi tầng giải quyết một câu hỏi:

| Tầng | Rủi ro chính |
|---|---|
| **TLS** | Nghe lén/chỉnh sửa trên đường truyền, giả server nếu kiểm tra sai |
| **CSPRNG token** | Đoán token bằng brute force |
| **Client authentication** | Client giả mạo để xin token |
| **Introspection / token validation** | Dùng token không tồn tại, inactive, sai loại |
| **Audience** | Token được dùng ở API khác với API được cấp |
| **Scope** | Token được dùng cho thao tác ngoài quyền OAuth |
| **Expiration** | Token dùng quá thời hạn |
| **Revocation** | Token bị vô hiệu hóa trước hạn |
| **Caching policy** | RS sử dụng metadata active cũ quá lâu |
| **Sender constraint** | Token bị lấy cắp rồi replay từ bên không có khóa |
| **Domain authorization** | Chủ thể đọc/ghi tài nguyên không thuộc quyền |

**Một kết nối TLS tốt không thể bù đắp cho audience sai**, và một token có scope hẹp không thể bù đắp cho Client tắt certificate validation.

## 16. Introspection cache khi TLS hoặc AS xảy ra lỗi

Đối với opaque token, RS thường cần introspection. Cache đã xác minh giúp giảm tải AS, nhưng có thể làm giảm độ tươi mới của trạng thái token.

### 16.1. TTL tối đa

Khi metadata chứa exp:

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(
        max_ttl_by_resource_policy,
        remaining - clock_safety_margin
    )
)
~~~

Cache hit vẫn phải kiểm tra **active, exp, audience, scope** và chính sách request hiện tại.

Ví dụ:

~~~text
14:00:00  AS trả active=true, exp=14:01:00
14:00:00  RS lưu cache tối đa 20 giây
14:00:05  AS revoke token
14:00:12  RS có thể còn cache active=true
14:00:20  RS introspect lại, nhận active=false
~~~

TLS bảo vệ request đến AS nhưng **không làm thu hồi có hiệu lực tức thì ở mọi cache**.

### 16.2. Dùng cache khi TLS handshake thất bại?

Chỉ có thể cân nhắc **metadata đã được xác minh trước đó** nếu:

- Entry còn **TTL hợp lệ theo policy**.
- Chưa vượt **exp**.
- Gắn đúng **token, issuer, audience, tenant và policy version**.
- Không vi phạm chính sách thu hồi/tình trạng thay đổi bảo mật.
- Quyết định vẫn qua kiểm tra quyền trên tài nguyên.

Nếu cache đã hết hạn, **không dùng stale cache để duy trì quyền vô thời hạn**. TLS lỗi của introspection không phải lý do “cho phép tạm” token chưa từng xác minh.

### 16.3. Không cache kết quả chỉ theo prefix token

Một cache key nên dùng giá trị dẫn xuất an toàn từ toàn bộ token, kết hợp ngữ cảnh:

~~~text
cache_key = HMAC(cache_secret, raw_access_token)
          + trusted_issuer_id
          + resource_server_audience
          + tenant_or_policy_context
~~~

Phải ghép các thành phần theo cấu trúc không nhập nhằng. Tránh token gốc trong key dễ bị log, và không dùng vài ký tự đầu token làm key vì nguy cơ collision hoặc lộ thông tin.

### 16.4. Fail closed khi không có bằng chứng hợp lệ

Nếu introspection gặp TLS error, credential error, timeout hoặc 5xx mà không có cache còn hiệu lực:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error":"token_validation_unavailable"}
~~~

Đây là phản hồi hạ tầng minh họa. Không cấp quyền, không thử HTTP, không bỏ qua kiểm tra audience/scope, và không đánh đồng với **401 invalid_token** khi AS đã xác nhận access token không hợp lệ.

## 17. Ví dụ Client Python gọi Resource API qua TLS

Dưới đây là mã minh họa dùng thư viện HTTP được cấu hình xác minh chứng thư:

~~~python
import requests

def fetch_order(access_token: str, order_id: str):
    url = f"https://api.example.vn/orders/{order_id}"

    response = requests.get(
        url,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        },
        timeout=5,
        allow_redirects=False,
    )

    if response.status_code == 401:
        raise RuntimeError("access token not accepted")
    if response.status_code == 403:
        raise RuntimeError("insufficient API permission")
    if response.status_code >= 500:
        raise RuntimeError("API temporarily unavailable")

    response.raise_for_status()
    return response.json()
~~~

**Điểm cần lưu ý:**

- URL được tạo từ **API base URL tin cậy**, không từ Client không đáng tin.
- **requests** mặc định kiểm tra chứng thư server; không dùng verify=False.
- **allow_redirects=False** giúp tránh việc thư viện tự xử lý chuyển hướng cho request mang token mà ứng dụng chưa đánh giá.
- **order_id** cần được xử lý/encode như path segment theo hợp đồng; không để giá trị tùy ý biến URL thành endpoint khác.
- Không log access_token, request Authorization header hoặc toàn bộ HTTP dumps.
- Mã chỉ minh họa TLS và Bearer usage; các lớp xác minh token vẫn do Resource Server thực hiện.

### 17.1. Xử lý lỗi TLS riêng với invalid_token

Một OAuth Client nên phân biệt:

~~~text
TLSHandshakeError / CertificateVerificationError
    -> Không gửi lại token qua HTTP
    -> Kiểm tra chứng thư, trust store, server name, endpoint
    -> Báo lỗi kết nối và bảo vệ token

HTTP 401 invalid_token từ Resource API tin cậy
    -> Token bị từ chối theo API policy
    -> Có thể xin token mới theo grant hợp lệ, retry có giới hạn

HTTP 403 insufficient_scope
    -> Thiếu quyền, xin scope phù hợp nếu được phép
    -> Không lặp refresh vô hạn
~~~

Không nên tự xử lý mọi ngoại lệ mạng bằng logic “token expired”, vì điều đó làm Client xin token liên tục khi vấn đề là TLS.

## 18. Mã giả Resource Server đảm bảo transport và validation

Ví dụ sau giả định TLS kết thúc tại Gateway đã được kiểm soát và backend chỉ nhận request qua ranh giới tin cậy. Nếu backend có thể được gọi trực tiếp, nó phải áp transport authentication riêng hoặc loại bỏ đường bypass.

~~~python
def handle_orders_api_request(request, now_epoch_seconds):
    # Transport context đến từ kết nối hoặc Gateway đã xác thực.
    # Không chỉ tin X-Forwarded-Proto do Client tự khai.
    if not trusted_https_transport_context(request):
        return reject(400, "secure_transport_required")

    auth = parse_one_authorization_header(request)
    if auth is None or auth.scheme.lower() != "bearer":
        return reject(401, "invalid_token")

    token = auth.value
    if not bounded_bearer_token(token):
        return reject(401, "invalid_token")

    context = {
        "issuer": "https://auth.example.vn",
        "audience": "orders-api",
        "policy_version": "orders-v3",
    }
    key = protected_cache_key(token, context)
    metadata = verified_cache.get_valid(key, now_epoch_seconds)

    if metadata is None:
        try:
            # HTTPS được xác minh, endpoint AS từ cấu hình tin cậy.
            metadata = trusted_as.introspect(
                token=token,
                caller_authentication=True,
                tls_certificate_verification=True,
                timeout_ms=300,
            )
        except (TlsHandshakeError, NetworkError, UpstreamError):
            return reject(503, "token_validation_unavailable")

        if not trusted_introspection_schema(metadata):
            return reject(503, "invalid_introspection_response")

        cache_miss = True
    else:
        cache_miss = False

    if metadata.get("active") is not True:
        return reject(401, "invalid_token")

    if not verified_access_token_class(metadata):
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(metadata.get("aud")):
        return reject(401, "invalid_token")

    exp = metadata.get("exp")
    if type(exp) is not int or now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    scopes = set(metadata.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    if not sender_constraint_valid_if_required(request, metadata):
        return reject(401, "invalid_token")

    if cache_miss:
        cache_ttl = max(0, min(20, exp - now_epoch_seconds - 2))
        if cache_ttl > 0:
            verified_cache.put(key, metadata, ttl_seconds=cache_ttl)

    return authorize_order_resource(
        principal=trusted_principal(metadata),
        order_id=request.path_params["order_id"],
    )
~~~

**Lưu ý:** đây là pseudocode, không phải framework đầy đủ. **trusted_https_transport_context**, certificate verification, introspection caller auth, cache key và policy phải được triển khai thực sự, không chỉ là biến Boolean do caller tự cung cấp.

Giá trị timeout **300 ms**, TTL **20 giây** và safety margin **2 giây** là ví dụ, không phải con số bắt buộc trong OAuth. Policy mẫu yêu cầu exp/aud có mặt; RFC 7662 cho phép các metadata này tùy chọn, vì thế AS–RS cần hợp đồng rõ hoặc bảo đảm tương đương.

### 18.1. Không thực hiện introspection qua một URL do Client chỉ định

Mã sai về thiết kế:

~~~python
# NGUY HIỂM: Client có thể khiến RS gửi access token và secret tới attacker.
url = request.headers["X-Introspection-URL"]
response = requests.post(url, data={"token": token}, auth=rs_credentials)
~~~

Cách đúng: endpoint AS phải đến từ cấu hình tin cậy và ràng buộc issuer/RS, có TLS verification. Không cho một token, header hoặc query parameter của Client thay đổi đích introspection một cách không kiểm soát.

## 19. Quan sát, logging và phát hiện rò rỉ token

### 19.1. Những gì tuyệt đối không nên log

- Raw **Authorization: Bearer** header.
- Raw opaque access token trong request body/query.
- Refresh token, authorization code và Client secret.
- Introspection request chứa cả token đang hỏi và credential của RS.
- DPoP proof/JWT hoặc mTLS metadata nhạy cảm nếu không cần.
- Full HTTP dump hoặc tracing payload mang credential.

TLS **không bảo vệ token khỏi hệ thống log đã nhận plaintext**; log cần redaction, kiểm soát truy cập, thời hạn retention và giám sát truy cập.

### 19.2. Dữ liệu quan sát nên thu thập

Có thể thu thập theo nguyên tắc tối thiểu:

| Tín hiệu | Mục đích |
|---|---|
| TLS handshake error rate | Phát hiện certificate/trust/cipher incompatibility |
| Certificate days-to-expire | Gia hạn trước khi chứng thư hết hạn |
| TLS protocol version distribution | Kiểm tra còn Client dùng phiên bản cũ |
| HTTP→HTTPS redirect/downgrade attempts | Phát hiện cấu hình sai hoặc thử tấn công |
| Requests rejected for insecure transport | Đo việc Client dùng HTTP |
| Introspection 200 active=false rate | Theo dõi token không còn hoạt động |
| Introspection 401/403 caller errors | Phát hiện credential/quyền RS có vấn đề |
| Introspection timeout/5xx rate | Phát hiện AS outage hoặc quá tải |
| Cache hit/miss và revocation lag | Theo dõi tải AS và độ trễ thu hồi |
| API invalid_token / insufficient_scope | Chẩn đoán đúng loại lỗi |
| Token appearing in URL/log detection | Phát hiện leak qua pipeline quan sát |

**Không dùng raw token làm label metrics**. Nếu cần đối chiếu nhiều sự kiện liên quan token, sử dụng identifier dẫn xuất an toàn, phân quyền và xóa dữ liệu theo chính sách.

### 19.3. Khi phát hiện token bị ghi log

Một quy trình phản ứng:

1. **Ngừng ghi log credential**, sửa cấu hình redact ở tất cả tầng liên quan.
2. **Giới hạn truy cập** vào log đã có và xác định cửa sổ rò rỉ.
3. **Đánh giá thu hồi token/grant** bị ảnh hưởng theo mức độ nhạy cảm và khả năng truy cập log.
4. Nếu lộ **refresh token hoặc Client secret**, thực hiện rotation/revocation của credential thích hợp.
5. Rà soát dấu hiệu sử dụng bất thường theo audience, Client, IP/context và thời gian.
6. Kiểm tra lại pipeline logging bằng test không chứa token thật.

**Bật HTTPS rồi vẫn để log raw bearer token** là mô hình có một lỗ hổng quan trọng chưa được khắc phục.

## 20. Những cấu hình và hành vi nguy hiểm

| Sai lầm | Vì sao nguy hiểm? | Cách xử lý |
|---|---|---|
| Gửi access token qua **http://** | Token đọc được trên đường truyền | HTTPS/TLS bắt buộc |
| HTTPS nhưng **verify=False** | Có thể gửi token tới server giả | Kiểm tra chứng thư và hostname |
| Tự downgrade HTTPS → HTTP | Lộ credential khi TLS lỗi | Fail closed, không fallback |
| Follow redirect sang host lạ kèm Authorization | Credential tới sai đích | Chặn cross-host credential forwarding |
| Đặt access_token trong query URL | Token đi vào logs/history | Ưu tiên Authorization header |
| TLS chỉ tới Gateway, hop nội bộ không tin cậy | Token plaintext trên mạng nội bộ | Re-encrypt TLS hoặc mTLS theo threat model |
| Tin X-Forwarded-Proto từ Client | Giả thông tin HTTPS | Trusted proxies, xóa/ghi đè header |
| Log full Authorization header | Token lộ ngay tại endpoint | Redaction và hạn chế payload logging |
| Tắt TLS validation khi AS introspection lỗi | RS lộ token và Client credential | Khắc phục PKI/endpoint, fail closed |
| Coi mTLS service-to-service thay OAuth audience | Token sai API được chấp nhận | Kiểm tra aud/scope/active riêng |
| Coi TLS đã ngăn mọi replay | Token lộ tại endpoint vẫn dùng được | TTL, revocation, sender constraint |
| Chỉ kiểm tra active=true | Token có thể sai scope/audience | Kiểm tra metadata và quyền |
| Cache active=true quá exp | Token hết hạn vẫn được nhận | TTL <= remaining, recheck exp |
| Dùng cache của orders-api cho payments-api | Cross-audience confusion | Cache theo issuer/audience/policy |
| Dùng Client secret trên Resource API | Lộ Client credential, sai luồng | Chỉ gửi access token |
| Không xác thực caller introspection | Dò token và lộ metadata | AuthN/AuthZ RS khi introspect |
| Không kiểm soát TLS 1.3 early data | Replay request cấp/đổi token | Không xử lý 0-RTT với POST nhạy cảm |
| “Sửa lỗi” chứng thư bằng allow-all trust manager | Bỏ xác thực server | Quản lý CA trust store đúng |
| Cho phép token qua public diagnostic endpoint | Rò Bearer qua tooling | Chặn ghi nhận/thu thập token |
| Coi HTTPS là chứng minh user identity | Bỏ qua access token validation | Xác minh người gọi và tài nguyên |

## 21. Ma trận kiểm thử TLS khi truyền token

| Kịch bản | Kết quả mong đợi |
|---|---|
| Client gọi Resource API bằng HTTPS, cert hợp lệ | Kết nối có TLS, mới gửi Authorization header |
| Client gọi bằng HTTP | Không gửi Bearer token; API/proxy từ chối hoặc điều hướng an toàn không mang credential |
| API certificate hết hạn | Client từ chối gửi token |
| API certificate sai hostname | Client từ chối |
| API certificate ký bởi CA không tin | Client từ chối |
| Dùng private CA đã đăng ký trust đúng | Kết nối thành công nếu chain/hostname hợp lệ |
| Client cấu hình verify=False | Test/policy phát hiện, không được dùng production |
| TLS handshake bị lỗi | Không fallback HTTP |
| Server chỉ hỗ trợ TLS 1.0/1.1 | Bị từ chối theo baseline |
| TLS 1.2 cấu hình an toàn, tương thích | Hoạt động khi policy cho phép |
| TLS 1.3 | Hoạt động với xác minh danh tính và cấu hình chuẩn |
| Token endpoint HTTPS nhưng redirect sang host lạ | Không gửi Client secret/refresh token sang host mới |
| API HTTPS redirect sang HTTP | Không truyền token xuống HTTP |
| API HTTPS redirect cross-host | Không forward Authorization header |
| Token trong URL query | Bị kiểm tra/phát hiện; không dùng làm chuẩn |
| Gateway ghi Authorization header | Cấu hình kiểm thử phải ngăn raw token xuất hiện |
| Gateway kết thúc TLS, backend dùng HTTP ngoài trust boundary | Bị phát hiện, bảo vệ hop nội bộ |
| Gateway re-encrypt TLS, backend cert sai | Gateway từ chối kết nối |
| Client tự gửi X-Forwarded-Proto=https | Backend không tin nếu không qua proxy đã xác thực |
| Backend được gọi bypass Gateway | Không bỏ qua transport/authentication checks |
| Service mesh mTLS đúng, token sai audience | API vẫn từ chối |
| Token có entropy mạnh nhưng bị ghi log | Vẫn được coi là lộ credential và cần ứng cứu |
| HTTPS hoạt động nhưng access token expired | API từ chối |
| HTTPS hoạt động nhưng access token revoked | Introspection mới inactive, RS từ chối |
| HTTPS hoạt động nhưng scope thiếu | 403 insufficient_scope khi phù hợp |
| HTTPS hoạt động nhưng sai audience | Token không được chấp nhận ở API đó |
| HTTPS hoạt động nhưng sai tenant/ownership | API từ chối theo domain policy |
| RS→AS introspection qua TLS hợp lệ | RS xác thực AS và gửi credential an toàn |
| RS→AS introspection cert mismatch | Không gửi token tới AS giả, fail closed |
| Introspection 401 vì credential RS sai | RS phân loại lỗi caller, không suy token expired |
| Introspection active=false | RS từ chối |
| Introspection timeout không có cache hợp lệ | Fail closed, lỗi hạ tầng |
| Introspection timeout có cache còn hạn, đúng aud/exp | Có thể dùng theo policy, không vượt expiry |
| Cache active=true khi now >= exp | RS từ chối dù cache entry còn |
| Revoke trước exp trong lúc cache active | Độ trễ nhận biết trong ngân sách rủi ro |
| DPoP token thiếu proof nhưng TLS hợp lệ | Vẫn từ chối |
| mTLS-bound token thiếu Client certificate phù hợp | Vẫn từ chối |
| Token endpoint nhận TLS 1.3 0-RTT với POST refresh | Không xử lý early data thiếu chống replay |
| Rotate TLS certificate của AS | Client/RS tin đúng chuỗi mới, không cần tắt verification |
| Log/trace chứa raw token | Test redaction phát hiện thất bại |
| Token endpoint URL lấy từ user input | Bị chặn, không exfiltrate credential |

### 21.1. Kiểm thử theo ba ranh giới

**Client–AS:** xác minh hostname/certificate, không gửi Client secret/refresh token qua HTTP, không follow redirect nguy hiểm, xử lý token response bí mật.

**Client–RS:** chỉ gửi Bearer trên HTTPS, xác minh API host, bảo vệ header, không chấp nhận token sai audience/scope/exp.

**RS–AS:** xác minh introspection endpoint, credential của RS, response active/metadata, cache TTL và fail closed.

Kiểm thử chỉ một cổng HTTPS ở Ingress **chưa chứng minh toàn bộ đường đi của opaque token được bảo vệ**.

### 21.2. Chaos test và certificate rotation

Có thể mô phỏng:

- Chứng thư sắp hết hạn, chứng thư hết hạn và chain không đầy đủ.
- Rollout CA mới khi một số Client chưa tin.
- Gateway mất khả năng kết nối TLS với backend.
- AS introspection bị timeout trong khi cache RS sắp hết hạn.
- Bật sai redirect giữa HTTP và HTTPS.
- Log tracing bất ngờ thu toàn bộ Authorization header.

Kỳ vọng chung: **không làm lộ credential, không tự chuyển về HTTP, không fail open**; sự cố phải được phân loại và có tín hiệu quan sát rõ ràng.

## 22. Checklist triển khai TLS cho Bearer token

- [ ] Tất cả endpoint mang OAuth credential dùng HTTPS/TLS phù hợp.
- [ ] Client và RS xác minh chứng thư, hostname và CA trust của endpoint đích.
- [ ] Không tắt TLS/certificate verification trong production hoặc môi trường có token thật.
- [ ] Ưu tiên TLS 1.3; TLS 1.2 nếu cần và được cấu hình an toàn.
- [ ] Không dùng SSLv2/v3, TLS 1.0/1.1 hoặc crypto cấu hình lỗi thời.
- [ ] Không downgrade HTTPS sang HTTP khi lỗi handshake.
- [ ] Không tự mang Authorization header/Client secret qua redirect sang host khác.
- [ ] Token endpoint/introspection URL xuất phát từ issuer/config tin cậy, không từ input attacker.
- [ ] Client gửi Bearer access token trong **Authorization header**, tránh query string URL.
- [ ] Không đồng thời dùng nhiều vị trí credential nhập nhằng trong một request.
- [ ] Không log raw access token, refresh token, Client secret, authorization code hoặc introspection body.
- [ ] Đánh giá TLS termination ở CDN/WAF/Gateway và bảo vệ mọi hop theo trust boundary.
- [ ] Với nội bộ không tin cậy, áp re-encryption TLS hoặc mTLS service-to-service.
- [ ] Forwarded headers chỉ được tin từ proxy đã xác thực; ngăn bypass Gateway.
- [ ] Nếu dùng service mesh, không coi workload mTLS thay thế OAuth authorization.
- [ ] Giám sát certificate expiry, trust store, TLS errors và protocol versions.
- [ ] Không xử lý OAuth POST nhạy cảm qua 0-RTT nếu thiếu chống replay phù hợp.
- [ ] RS xác minh token qua AS/nguồn tin cậy và kiểm tra **active, exp, aud, scope, token class**.
- [ ] Nếu token ràng buộc DPoP/mTLS, xác minh proof/chứng thư; TLS thông thường không thay thế.
- [ ] Cache introspection giới hạn TTL theo expiration và revocation budget.
- [ ] Lỗi TLS hoặc AS không khiến RS cho phép token chưa được xác minh.
- [ ] Phân biệt lỗi TLS/introspection 401/5xx với **invalid_token** do RS xác nhận.
- [ ] Đánh giá quy trình ứng cứu khi token bị lộ trong log/tracing.
- [ ] Test đủ Client–AS, Client–RS, RS–AS và từng đoạn sau TLS termination.

## 23. Câu hỏi ôn tập

1. Vì sao opaque token đủ 256 bit entropy vẫn phải truyền qua TLS?
2. Bearer token khác token ràng buộc người gửi ở điểm nào?
3. TLS cung cấp ba thuộc tính bảo vệ nào trên kết nối?
4. Vì sao một URL bắt đầu bằng https:// chưa đủ đảm bảo Client đang kết nối tới **AS đáng tin**?
5. Certificate verification và hostname verification khác nhau thế nào?
6. Vì sao **verify=False** nguy hiểm dù request vẫn sử dụng HTTPS?
7. HSTS có tự bảo vệ một REST Client server-to-server và các hop nội bộ không?
8. Khi Gateway kết thúc TLS, bearer token còn được bảo vệ trên hop Gateway–backend hay không?
9. Service mesh mTLS có thay việc kiểm tra audience/scope tại Resource API không?
10. Vì sao không nên gửi access token trong URL query dù TLS đã được bật?
11. Một 302 redirect HTTPS sang host khác có thể làm token rò rỉ như thế nào?
12. Vì sao token endpoint và introspection endpoint cũng cần TLS chứ không chỉ Resource API?
13. Credential của RS khi introspect khác token đang được hỏi như thế nào?
14. Một TLS handshake error khi RS introspect có chứng minh access token người dùng đã hết hạn không?
15. Vì sao không được fail open khi AS certificate bị sai?
16. TLS có ngăn một token đã bị lộ trong log được replay tại chính API đúng audience không?
17. DPoP proof cung cấp bảo vệ gì mà TLS server authentication thông thường không cung cấp?
18. TLS 1.3 0-RTT có rủi ro gì khi dùng cho các POST cấp token/refresh?
19. positive introspection cache TTL có được vượt exp của token không?
20. Tại sao kiểm thử HTTPS ở Ingress chưa đủ chứng minh token được bảo vệ toàn tuyến?
21. Nếu AS thu hồi token trước hạn nhưng RS còn cache active=true, TLS có làm RS cập nhật tức thì không?
22. Khi phát hiện access token xuất hiện trong trace, những hành động ứng cứu nào cần thực hiện?

**Ghi nhớ:** **TLS/HTTPS bảo vệ Bearer token trên đường truyền, nhưng không biến token thành credential không thể bị đánh cắp hoặc tái sử dụng.** Với **opaque access token**, cần bảo vệ **mọi kết nối mang token hoặc credential**: Client–AS, Client–RS và RS–AS introspection, đồng thời xác minh server identity và quản lý từng hop sau proxy/Gateway. **Không gửi token qua HTTP, query URL, redirect không tin cậy hay logging plaintext**. Resource Server vẫn phải kiểm tra **active, token class, audience, scope, expiration, revocation, sender constraint khi có và quyền tài nguyên**. Khi TLS/AS lỗi mà không có dữ liệu xác minh còn hiệu lực, hệ thống phải **fail closed**.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách truyền Bearer token, TLS và bảo vệ chống rò rỉ/replay.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, Client authentication, grant, yêu cầu TLS khi mang credential.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác minh opaque token và quyền truy cập introspection endpoint.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325): cấu hình và phiên bản TLS an toàn.
- [RFC 8996 — Deprecating TLS 1.0 and TLS 1.1](https://www.rfc-editor.org/rfc/rfc8996): không tiếp tục dùng phiên bản TLS lỗi thời.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS 1.3 và các đặc tính của early data.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): xác thực mTLS và ràng buộc access token với chứng thư.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession của access token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước thời hạn.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource binding khi cấp token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth 2.0 hiện đại.
