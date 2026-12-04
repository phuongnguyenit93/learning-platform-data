# Không gửi refresh token tới resource server

Refresh token là credential mà OAuth client dùng để yêu cầu Authorization Server cấp access token mới. Resource Server (API) chỉ cần access token dành cho chính API đó để xác minh quyền truy cập. Vì vậy, client **không được gửi refresh token đến Resource Server**, kể cả trong header `Authorization`, query string, request body, cookie hoặc metadata của request API.

Nếu refresh token bị gửi đến API, token có thể bị lưu trong access log, APM, trace, proxy, error report hoặc bị xử lý bởi thành phần không có trách nhiệm quản lý vòng đời token. Bên nhận có refresh token có thể thử đổi token tại Authorization Server để lấy access token mới. Điều này mở rộng phạm vi lộ credential và làm tăng nguy cơ chiếm quyền kéo dài. Nguyên tắc cốt lõi là phân tách đúng đích: **refresh token chỉ đi đến endpoint được Authorization Server chỉ định; access token đi đến Resource Server có audience phù hợp**.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Phân biệt access token và refresh token

Hai token có vai trò, đích nhận và vòng đời khác nhau.

| Thuộc tính | Access token | Refresh token |
|---|---|---|
| Mục đích | Trình bày quyền truy cập khi gọi Resource Server/API. | Xin access token mới từ Authorization Server. |
| Bên nhận dự kiến | Resource Server có audience/resource phù hợp. | Authorization Server tại token endpoint; một số endpoint quản trị như revocation/introspection cũng có thể nhận theo đặc tả. |
| Ai sử dụng? | OAuth client gửi token cùng request API; Resource Server xác minh. | OAuth client gửi token trong refresh grant. |
| Nội dung quyền | Thường biểu thị audience/resource, scope, subject/client và thời hạn theo token profile. | Đại diện cho grant/ủy quyền có thể tiếp tục được dùng; có thể opaque và không chứa claim đọc được. |
| Vòng đời | Thường ngắn hơn; API kiểm tra thời hạn. | Có thể dài hơn, chịu absolute lifetime, inactivity lifetime, rotation và revocation policy. |
| Nếu bị lộ | Có thể bị dùng gọi API trong phạm vi token và thời hạn. | Có thể bị đổi lấy access token mới, làm ảnh hưởng kéo dài hơn. |
| Gửi đến API? | Có, nếu token được phát hành cho API đó. | Không. |

Refresh token không phải access token có thời hạn dài. Nó là một loại credential khác, được gửi đến Authorization Server để thực hiện refresh grant. Không được dùng refresh token thay access token chỉ vì API và Authorization Server thuộc cùng một sản phẩm hoặc cùng một domain.

## 2. Luồng đúng: refresh ở Authorization Server, gọi API bằng access token

Sau khi người dùng hoàn tất authorization, client có thể nhận access token và refresh token. Khi access token hết hạn hoặc cần token mới, client gửi refresh token đến token endpoint. Sau đó client dùng access token mới gọi Resource Server.

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization Server / Token endpoint
    participant RS as Resource Server / API
    C->>AS: Refresh grant + refresh_token
    AS->>AS: Xác minh client, grant, expiry, rotation và policy
    AS-->>C: Access token mới (+ refresh token mới nếu rotation)
    C->>RS: API request + Authorization: Bearer access_token
    RS->>RS: Xác minh access token, audience, thời hạn và quyền
    RS-->>C: API response
```

Ví dụ request refresh:

```http
POST /token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded
Cache-Control: no-store

grant_type=refresh_token&refresh_token=<refresh_token>
```

Confidential client phải xác thực theo phương thức đã đăng ký, chẳng hạn client authentication bằng private key hoặc mTLS. Public client không thể giữ client secret tĩnh; Authorization Server có thể yêu cầu sender-constrained token hoặc rotation theo chính sách. Client phải gửi refresh token đến token endpoint chính thức lấy từ cấu hình/metadata tin cậy của Authorization Server, qua HTTPS.

Sau khi nhận access token mới, client gọi API:

```http
GET /v1/invoices HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

API chỉ nhận access token dành cho resource của nó. Client không thêm refresh token vào header, body hoặc query của request này.

## 3. Vì sao Resource Server không cần refresh token?

Resource Server có nhiệm vụ kiểm tra access token và quyết định có cho phép thao tác API hay không. Nó không có trách nhiệm gia hạn grant của client. Nếu access token hết hạn, API trả lỗi xác thực phù hợp; client xử lý bằng cách gọi token endpoint để lấy token mới rồi thử lại request theo chính sách.

Tách vai trò giúp giới hạn quyền của từng thành phần:

- Authorization Server quản lý client, grant, consent, refresh token, token issuance, revocation và policy.
- Resource Server xác minh access token, audience/resource, scope/permission và quyền trên dữ liệu.
- Client giữ refresh token trong vùng lưu trữ được bảo vệ, điều phối refresh và chỉ gửi access token đến API.

Một hệ thống có thể triển khai Authorization Server và Resource Server trên cùng hạ tầng hoặc cùng domain. Tuy nhiên, vai trò endpoint vẫn khác nhau. Refresh token chỉ được gửi đến token endpoint hoặc endpoint Authorization Server được chỉ định rõ cho thao tác tương ứng; không được gửi đến route API nghiệp vụ.

## 4. Rủi ro khi gửi refresh token đến Resource Server

### Rò rỉ qua log và telemetry

Resource Server và hạ tầng xung quanh thường ghi request metadata để giám sát. Nếu refresh token xuất hiện trong URL, header hoặc body, nó có thể bị lưu vào:

- CDN, reverse proxy, load balancer và API gateway.
- Web server access log, application log và exception trace.
- APM, distributed tracing, crash report và session replay.
- SIEM, hệ thống lưu log tập trung và bản sao lưu.
- Công cụ debug, packet capture hoặc support bundle.

Việc xóa token khỏi log sau đó có thể khó vì dữ liệu đã được sao chép sang nhiều hệ thống.

### Mở rộng phạm vi sử dụng credential

Resource Server có thể là dịch vụ bên thứ ba, microservice do nhóm khác vận hành hoặc API có chính sách lưu trữ riêng. Khi gửi refresh token đến đó, client trao một credential có giá trị cao hơn mức API cần. Nếu API bị xâm nhập, refresh token có thể bị lấy và dùng tại token endpoint nếu kẻ tấn công đáp ứng được các ràng buộc còn lại.

### Token confusion và lỗi thiết kế API

Nếu API chấp nhận cả access token lẫn refresh token mà không phân biệt rõ, các endpoint có thể vô tình dùng credential sai mục đích. Điều này làm mờ ranh giới giữa xác thực client với Authorization Server và xác thực request API. API nên chỉ chấp nhận access token theo profile được thiết kế cho resource của nó.

### Khó thu hồi và điều tra

Refresh token có thể thuộc một token family hoặc grant được dùng bởi nhiều request. Nếu nó bị phát tán qua nhiều dịch vụ, tổ chức phải tìm toàn bộ bản sao và nơi đã xử lý token để đánh giá sự cố. Điều này làm tăng chi phí thu hồi và điều tra.

## 5. Không đặt refresh token trong các thành phần của API request

Các vị trí sau đều không phù hợp để gửi refresh token đến Resource Server:

| Vị trí | Vì sao không an toàn/không đúng mục đích |
|---|---|
| `Authorization: Bearer <refresh_token>` | API có thể coi nhầm token là bearer access token; refresh token không dành cho resource. |
| Query string `?refresh_token=...` | URL có thể xuất hiện trong log, browser history, referrer, cache và analytics. |
| JSON request body | Middleware, body logging hoặc error reporting có thể thu thập token. |
| Cookie gửi đến API | Cookie có thể bị chuyển tiếp tới domain/route không cần credential này; dễ tạo nhầm lẫn với session cookie. |
| Custom header như `X-Refresh-Token` | Vẫn là credential trong request API và có thể bị proxy/APM ghi lại. |
| URL WebSocket hoặc query khi mở kết nối | Token có thể bị lưu trong log handshake hoặc telemetry. |
| Header forwarding giữa microservice | Refresh token có thể lan truyền qua nhiều service không cần quyền refresh. |

Không có cách mã hóa hoặc đổi tên header nào làm cho việc gửi refresh token đến Resource Server trở nên đúng mục đích. Nếu một API cần gọi API khác, nó nên nhận access token phù hợp hoặc dùng cơ chế token exchange/workload identity được thiết kế riêng.

## 6. Khi access token hết hạn: client xử lý thế nào?

Một API thường trả `401 Unauthorized` khi access token hết hạn hoặc không hợp lệ. Client cần phân biệt lỗi token với lỗi quyền:

1. Nếu access token hết hạn và refresh token còn hợp lệ, client gửi refresh grant đến token endpoint.
2. Nếu refresh thành công, client lưu access token mới và refresh token mới nếu provider bật rotation.
3. Client thử lại request API một lần bằng access token mới, nếu thao tác có thể retry an toàn.
4. Nếu API trả `403 Forbidden` do thiếu scope/quyền, refresh token không tự bổ sung quyền; client cần luồng authorization/consent phù hợp.
5. Nếu token endpoint trả `invalid_grant`, client dừng dùng refresh token đó và yêu cầu người dùng authorization lại khi cần.
6. Nếu lỗi mạng hoặc provider tạm thời không khả dụng, client retry có giới hạn với backoff và không gửi refresh token sang API để “thử” ở nơi khác.

```mermaid
flowchart TD
    A[Client gọi API bằng access token] --> B{API response}
    B -- 2xx --> C[Tiếp tục]
    B -- 401 token hết hạn --> D[Client gọi token endpoint bằng refresh token]
    D --> E{Refresh thành công?}
    E -- Có --> F[Lưu token mới an toàn]
    F --> G[Retry request API theo chính sách]
    E -- invalid_grant --> H[Dừng token cũ và yêu cầu authorization lại]
    E -- Lỗi tạm thời --> I[Backoff có giới hạn]
    B -- 403 thiếu quyền --> J[Không refresh để mở rộng quyền; xử lý authorization/consent]
```

Không retry vô hạn. Nếu request API có side effect, cần idempotency key hoặc cơ chế bảo đảm không thực hiện thao tác hai lần khi client không biết request trước đã thành công hay chưa.

## 7. Refresh token rotation và xử lý token cũ

Khi Authorization Server bật refresh token rotation, mỗi lần refresh thành công có thể trả refresh token mới và vô hiệu hóa token cũ. Client phải thay thế token cũ bằng token mới trong kho lưu trữ một cách nguyên tử.

Ví dụ:

```text
Client giữ RT-1
    |
    +-- POST /token đến Authorization Server
            |
            +-- nhận AT-2 và RT-2
                    |
                    +-- lưu RT-2, ngừng dùng RT-1
```

Nếu client gửi refresh token đến Resource Server, API có thể lưu lại token cũ trong log hoặc trace. Khi client tiếp tục rotation, bản sao token cũ vẫn có thể tồn tại ở hạ tầng API và tạo sự kiện reuse nếu bị thử dùng lại tại token endpoint. Vì vậy, không gửi refresh token đến API cũng giúp giảm nguy cơ reuse do credential bị sao chép.

Client cần tránh refresh đồng thời bằng cùng một token nếu provider không hỗ trợ. Nhiều request cùng lúc có thể khiến một request rotate token trong khi request khác vẫn gửi token cũ. Dùng cơ chế single-flight/lock theo phiên, lưu token mới an toàn và xử lý lỗi mạng theo chính sách provider.

## 8. Revocation và introspection: endpoint của Authorization Server, không phải API nghiệp vụ

Một số endpoint OAuth khác có thể nhận token làm tham số, nhưng chúng có vai trò khác Resource Server:

- **Token endpoint:** nhận refresh token trong refresh grant để cấp access token mới.
- **Revocation endpoint:** nhận token cần thu hồi theo RFC 7009; client gửi token đến Authorization Server/revocation endpoint được công bố.
- **Introspection endpoint:** cho bên được phép kiểm tra trạng thái token theo RFC 7662; endpoint này thuộc Authorization Server hoặc hệ thống được ủy quyền.
- **Resource Server/API:** nhận access token để bảo vệ tài nguyên; không nhận refresh token.

Ví dụ revocation request:

```http
POST /revoke HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

token=<refresh_token>&token_type_hint=refresh_token
```

Ví dụ này gửi refresh token đến revocation endpoint của Authorization Server, không phải API nghiệp vụ. Client phải xác thực theo yêu cầu endpoint, dùng HTTPS và không ghi request body vào log. `token_type_hint` là gợi ý; Authorization Server vẫn phải xác định token theo quy tắc của mình.

## 9. Kiến trúc lưu trữ theo loại client

### Web backend hoặc Backend-for-Frontend (BFF)

Backend giữ refresh token trong server-side session store hoặc secret store có kiểm soát truy cập. Trình duyệt thường chỉ giữ cookie phiên ứng dụng `Secure`, `HttpOnly` và `SameSite` phù hợp. Khi backend gọi API, backend lấy access token phù hợp và chỉ gửi access token đến Resource Server.

Không đưa refresh token vào HTML, JavaScript bundle, browser storage hoặc cookie mà JavaScript có thể đọc. Không chuyển refresh token đến API downstream khi API chỉ cần access token.

### SPA chạy trực tiếp trong trình duyệt

SPA là public client và khó bảo vệ credential lâu dài trước XSS hoặc extension độc hại. Cần đánh giá BFF để giữ refresh token phía server. Nếu provider cho phép SPA dùng refresh token, phải tuân theo yêu cầu rotation/sender constraint và lưu trữ theo hướng dẫn hiện hành; không đưa refresh token vào request API.

### Mobile native

Lưu refresh token trong kho lưu trữ bảo mật do hệ điều hành cung cấp. Chỉ gửi token đến token endpoint của Authorization Server. Khi gọi API, dùng access token. Khi logout hoặc unlink thiết bị, xóa token cục bộ và gọi revocation endpoint nếu được hỗ trợ.

### CLI và thiết bị

Lưu token trong credential store của hệ điều hành hoặc kho bí mật phù hợp; tránh plaintext trong file cấu hình, shell history và biến môi trường kéo dài. Nếu thiết bị dùng chung hoặc có rủi ro bị trích xuất dữ liệu, cân nhắc không lưu refresh token lâu dài.

### Machine-to-machine

Client Credentials Grant theo RFC 6749 không sử dụng refresh token trong token response. Workload thường xác thực lại với Authorization Server để lấy access token mới. Không tự tạo refresh token cho workload hoặc gửi credential của workload đến Resource Server.

## 10. Resource Server nên từ chối refresh token như thế nào?

Resource Server cần có hợp đồng token rõ ràng:

1. Chỉ chấp nhận access token theo issuer, audience/resource và token profile đã cấu hình.
2. Kiểm tra chữ ký hoặc introspection, thời hạn, scope/permission và các claim bắt buộc.
3. Không chấp nhận ID token hoặc refresh token như access token.
4. Nếu token là JWT, dùng profile access token được thống nhất; ví dụ RFC 9068 định nghĩa JWT Profile for Access Tokens với typ `at+jwt`. Không suy ra token type chỉ từ việc payload là JWT.
5. Nếu token opaque, dùng introspection hoặc cơ chế xác minh được provider hỗ trợ; không cố giải mã chuỗi token.
6. Trả lỗi xác thực phù hợp khi token sai loại, sai audience hoặc hết hạn; không phản chiếu token vào thông báo lỗi.
7. Đảm bảo gateway và middleware không tự chuyển tiếp refresh token hoặc credential không cần thiết đến downstream service.

OAuth không buộc mọi access token phải là JWT, và refresh token thường opaque. Vì vậy, API không nên dựa vào một quy tắc chuỗi đơn giản để phân loại token. Cách an toàn là chỉ chấp nhận token được phát hành theo profile dành cho resource và từ chối credential không đúng hợp đồng.

## 11. Kiểm soát log, tracing và hỗ trợ vận hành

Refresh token phải được loại khỏi mọi telemetry. Dùng allowlist trường log thay vì ghi toàn bộ request/response.

Không ghi:

- `refresh_token` và `access_token`.
- Header `Authorization`, cookie hoặc client assertion.
- Body của token request, refresh request hoặc revocation request.
- URL chứa token trong query string.
- Token response thô từ Authorization Server.

Có thể ghi các trường an toàn hơn như:

```json
{
  "event": "oauth_token_refresh",
  "client_id": "invoice-web",
  "result": "success",
  "provider": "primary-idp",
  "request_id": "req-2c7e91",
  "duration_ms": 84
}
```

Không ghi giá trị token hoặc hash token làm correlation ID mặc định. Dùng request ID ngẫu nhiên do hệ thống tạo để liên kết log. Cần rà soát CDN, proxy, API gateway, application logger, APM, SIEM và hệ thống backup.

## 12. Xử lý khi refresh token đã bị gửi nhầm đến Resource Server

Nếu phát hiện refresh token xuất hiện trong request API, log hoặc telemetry:

1. Xác định token có thực sự được gửi đến hệ thống nào, trong khoảng thời gian nào và có bị ghi lại hay không.
2. Xác định provider hỗ trợ token rotation, reuse detection và revocation ở mức token/grant/family nào.
3. Nếu có nguy cơ token bị lộ, thu hồi refresh token hoặc grant liên quan qua Authorization Server; nếu cần, kết thúc phiên và yêu cầu authorization lại.
4. Nếu rotation bật, kiểm tra sự kiện reuse và xử lý khả năng provider đã thu hồi token family.
5. Xóa hoặc giới hạn truy cập bản ghi có token theo quy trình xử lý dữ liệu nhạy cảm; kiểm tra bản sao trong SIEM, APM, backup và support bundle.
6. Sửa client để chỉ gửi refresh token đến token endpoint/revocation/introspection endpoint phù hợp.
7. Sửa API gateway và middleware để không chuyển tiếp credential không thuộc hợp đồng API.
8. Tạo giao dịch kiểm thử mới và xác minh token không còn xuất hiện trong request API hoặc telemetry.

Không chỉ xóa token khỏi log mà bỏ qua việc thu hồi. Nếu credential đã được lưu ở một hệ thống ngoài vùng kiểm soát, cần đánh giá khả năng truy cập và sử dụng token trước khi quyết định mức độ sự cố.

## 13. Những lỗi triển khai thường gặp

- **Gửi mọi token trong cùng header:** refresh token không phải access token; API chỉ nhận access token.
- **Đưa refresh token vào query để API tự refresh:** URL dễ bị lưu trong log, history, referrer và cache; refresh phải diễn ra tại token endpoint.
- **Gửi refresh token trong body API “để tiện”:** mở rộng phạm vi xử lý và logging của API không cần thiết.
- **Chuyển refresh token qua nhiều microservice:** làm tăng số thành phần có thể đọc hoặc lưu credential.
- **Dùng refresh token để gọi introspection/revocation ở API nghiệp vụ:** các endpoint này thuộc Authorization Server hoặc hệ thống được ủy quyền, không phải resource route.
- **Coi `401` và `403` giống nhau:** `401` có thể yêu cầu refresh/reauthentication; `403` thường biểu thị thiếu quyền và không được giải quyết bằng refresh đơn thuần.
- **Retry request có side effect vô hạn:** có thể tạo thao tác trùng lặp; cần idempotency và giới hạn retry.
- **Bỏ qua rotation khi refresh đồng thời:** có thể gây reuse detection và thu hồi token family.
- **Cho rằng mTLS token endpoint làm refresh token an toàn để gửi API:** mTLS bảo vệ client authentication ở endpoint được cấu hình, không thay đổi đích sử dụng refresh token.
- **Cho rằng Client Credentials có refresh token:** theo RFC 6749, Client Credentials Grant không cấp refresh token trong token response. |

## 14. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Client refresh token tại token endpoint đúng | AS xác minh grant/client và cấp access token mới nếu policy cho phép. |
| Client gửi access token đến API đúng audience | API xác minh token và xử lý quyền. |
| Client gửi refresh token trong Authorization header đến API | API từ chối vì sai token profile/loại credential. |
| Client gửi refresh token trong query/body API | API không xử lý; gateway không ghi lại token và request bị từ chối. |
| API trả `401` do access token hết hạn | Client refresh tại AS, sau đó retry an toàn bằng access token mới. |
| API trả `403` do thiếu scope | Client không refresh để tự mở rộng quyền; xử lý authorization/consent phù hợp. |
| Token endpoint trả `invalid_grant` | Client dừng dùng refresh token cũ và yêu cầu authorization mới khi cần. |
| Refresh rotation trả token mới | Client lưu token mới nguyên tử và không dùng lại token cũ. |
| Token endpoint tạm thời không khả dụng | Client retry có giới hạn; không gửi refresh token sang API. |
| Revocation request | Refresh token được gửi đến revocation endpoint của AS, không đến Resource Server. |
| Logging và APM | Không xuất hiện refresh token, access token, Authorization header hoặc raw token body. |
| M2M Client Credentials | Workload lấy access token mới bằng client authentication; không trông đợi refresh token. |

## 15. Ghi nhớ

Refresh token dùng để xin access token mới tại Authorization Server; access token dùng để gọi Resource Server có audience/resource phù hợp. Không gửi refresh token đến API trong header, query, body, cookie, custom header hoặc request downstream. Khi access token hết hạn, client gọi token endpoint bằng refresh token, xử lý rotation và lưu token mới an toàn, rồi gọi API bằng access token. Revocation và introspection cũng là endpoint của Authorization Server hoặc hệ thống được ủy quyền, không phải API nghiệp vụ. Resource Server cần xác minh đúng access-token profile và từ chối token sai loại. Phân tách đích gửi token, bảo vệ refresh token trong storage, lọc telemetry và có quy trình thu hồi nếu token bị lộ sẽ giảm đáng kể phạm vi ảnh hưởng.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, mục 1.5 Refresh Token, 4.1 Authorization Code Grant, 4.4 Client Credentials Grant và 6 Refreshing an Access Token.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
- RFC 9068 — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
