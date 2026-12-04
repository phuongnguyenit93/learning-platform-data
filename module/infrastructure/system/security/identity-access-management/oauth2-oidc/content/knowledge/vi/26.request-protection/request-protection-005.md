# Resource Indicators và ràng buộc API đích

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi. Bài này tập trung vào cách chỉ rõ API đích khi client xin access token, nhờ đó authorization server có thể cấp token phù hợp với resource server cần truy cập.

OAuth 2.0 Resource Indicators được chuẩn hóa trong RFC 8707. Tham số `resource` cho phép client chỉ ra protected resource mà access token được yêu cầu sử dụng. Đây là một phần của thiết kế least privilege: token dành cho API nào cần được xác định rõ, và API nhận token phải kiểm tra token có thực sự được phát hành cho mình hay không.

Các nguyên tắc trong bài áp dụng cho mọi ngôn ngữ, framework và nhà cung cấp. Không phải authorization server nào cũng hỗ trợ Resource Indicators; cần kiểm tra khả năng và chính sách của hệ thống trước khi triển khai.

## Vấn đề: token hợp lệ nhưng dành cho API khác

Giả sử một ứng dụng cần truy cập hai dịch vụ:

- Orders API quản lý đơn hàng.
- Billing API quản lý hóa đơn và thanh toán.

Nếu authorization server phát hành một access token có phạm vi sử dụng quá rộng, nhiều API có thể vô tình chấp nhận cùng token đó. Điều này làm tăng tác động khi token bị lộ, cấu hình scope sai hoặc một dịch vụ bị xâm nhập. Một chữ ký JWT hợp lệ chỉ cho biết token được ký bởi issuer tương ứng và chưa bị sửa đổi; nó không tự chứng minh token được dành cho API đang nhận request.

Resource Indicators giúp client nêu rõ API đích khi yêu cầu token. Authorization server có thể dùng thông tin đó để áp dụng chính sách cấp token, giới hạn audience và gắn token với resource phù hợp. Resource server tiếp tục kiểm tra audience hoặc cơ chế ràng buộc tương đương trước khi chấp nhận token.

## Resource Indicator là gì?

Resource Indicator là định danh của protected resource mà client muốn truy cập. Trong OAuth, client truyền định danh này bằng tham số `resource` trong authorization request hoặc token request theo hỗ trợ của authorization server. Giá trị là một URI tuyệt đối và không được chứa fragment.

Ví dụ:

```text
resource=https://api.example.test/orders
```

URI này nhận diện Orders API trong hệ thống OAuth. Nó không nhất thiết phải là URL của một endpoint cụ thể, không có nghĩa client sẽ gọi URI đó để lấy dữ liệu, và không phải một URL mà authorization server cần truy cập. Hãy dùng định danh ổn định, được thống nhất giữa client, authorization server và resource server.

Một resource indicator thường biểu diễn một protected resource hoặc một API logic. Không nên chọn một URL tùy ý do người dùng nhập hoặc do request không đáng tin cung cấp. Authorization server phải kiểm tra resource được yêu cầu có hợp lệ và client có được phép xin token cho resource đó hay không.

## Phân biệt resource, scope và audience

Ba khái niệm liên quan nhưng trả lời những câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Resource Indicator (`resource`) | Client muốn token dành cho API hoặc tài nguyên nào? | `https://api.example.test/orders` |
| Scope (`scope`) | Client muốn thực hiện những quyền nào trên resource đó? | `orders.read orders.update` |
| Audience (`aud`) | Token được phát hành cho bên nhận nào? | `https://api.example.test/orders` |

Resource Indicator là đầu vào của yêu cầu cấp token. Audience là thông tin trong token hoặc kết quả introspection mà resource server dùng để xác định token có dành cho mình hay không. Hai giá trị có thể giống nhau theo thiết kế, nhưng không được mặc định rằng mọi nhà cung cấp ánh xạ chúng theo cùng một cách.

Scope mô tả quyền. Scope `orders.read` không tự nói token dành cho Orders API hay một API khác. Một token có scope hợp lệ nhưng audience sai vẫn phải bị API từ chối. Ngược lại, audience đúng nhưng scope không đủ cũng không cho phép thao tác.

Ví dụ, một client có thể yêu cầu:

```text
resource=https://api.example.test/orders
scope=orders.read
```

Điều này thể hiện mong muốn nhận token dành cho Orders API với quyền đọc đơn hàng. Authorization server vẫn quyết định có cấp token hay không dựa trên client, người dùng, consent, grant, chính sách và quyền được phép.

## Resource Indicators trong Authorization Code Flow

Với ứng dụng web hoặc native, client thường dùng Authorization Code Flow với PKCE. Resource Indicator có thể được gửi trong authorization request để chỉ rõ API đích ngay trong bước yêu cầu ủy quyền.

Ví dụ authorization request đã rút gọn:

```http
GET /authorize?
  response_type=code&
  client_id=web-client&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&
  scope=orders.read&
  resource=https%3A%2F%2Fapi.example.test%2Forders&
  code_challenge=<S256-challenge>&
  code_challenge_method=S256&
  state=<random-state>
```

Trong ví dụ, client yêu cầu quyền đọc đơn hàng cho resource đã định danh. Authorization server xác thực người dùng, kiểm tra client có được phép yêu cầu resource đó hay không, xử lý consent và phát authorization code theo chính sách. Client vẫn phải xác minh `state` khi nhận callback và dùng `code_verifier` tương ứng khi đổi code.

Ở token endpoint, client gửi authorization code cùng verifier. RFC 8707 cũng định nghĩa việc sử dụng tham số `resource` trong token request và refresh token request. Cách phối hợp giữa resource trong authorization request, token request và grant đã cấp phải tuân theo quy tắc của authorization server; nếu client chỉ rõ resource ở bước token hoặc refresh, server phải kiểm tra resource đó thuộc phạm vi được phép của grant và chính sách client. Không tự ý đổi sang API khác rồi giả định quyền cũ vẫn áp dụng.

Ví dụ token request minh họa khi authorization server hỗ trợ Resource Indicators tại token endpoint:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=web-client&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&
code_verifier=<original-verifier>&
resource=https%3A%2F%2Fapi.example.test%2Forders
```

Đây là ví dụ giao thức. Public client không gửi client secret; confidential client xác thực theo phương thức đã đăng ký. Token endpoint và chính sách resource cụ thể phụ thuộc authorization server.

## Luồng cấp token theo resource

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant RS as Orders API
    C->>AS: Authorization request: scope + resource + PKCE
    AS->>AS: Xác thực người dùng, consent, kiểm tra client/resource
    AS-->>C: Authorization code
    C->>AS: Token request: code + verifier (+ resource nếu dùng)
    AS->>AS: Kiểm tra grant và xác định audience/resource
    AS-->>C: Access token dành cho Orders API
    C->>RS: API request với access token
    RS->>RS: Kiểm tra issuer, audience, hạn và scope
    RS-->>C: Chấp nhận hoặc từ chối request
```

Resource Indicator không thay thế PKCE, `state`, xác minh token hay kiểm tra quyền. Nó bổ sung thông tin về đích đến của token để authorization server và resource server có thể ràng buộc quyền truy cập rõ ràng hơn.

## Authorization server cần kiểm tra gì?

Authorization server không nên phát hành token chỉ vì client gửi một chuỗi `resource`. Server cần:

1. Kiểm tra URI resource đúng định dạng tuyệt đối và không chứa fragment.
2. Xác định resource có nằm trong danh sách hoặc chính sách resource được hỗ trợ hay không.
3. Kiểm tra client có được phép yêu cầu resource đó hay không.
4. Kiểm tra user grant, consent, scope và các giới hạn quyền áp dụng cho resource.
5. Ràng buộc access token với resource được chấp thuận theo định dạng token và chính sách phát hành.
6. Khi nhận resource trong token request hoặc refresh request, kiểm tra yêu cầu vẫn nằm trong phạm vi grant và không làm tăng quyền ngoài ý muốn.
7. Từ chối resource không được hỗ trợ, không được client yêu cầu hoặc không được grant cho phép.

Resource URI là định danh logic, không phải chỉ thị để authorization server tải URL hoặc gọi máy chủ đó. Không dùng giá trị này làm URL fetch, webhook hay địa chỉ introspection một cách tự động; điều đó có thể tạo SSRF hoặc khiến server truy cập tài nguyên ngoài dự kiến.

Nếu client gửi nhiều tham số `resource`, authorization server phải áp dụng chính sách rõ ràng cho nhiều protected resource. Một số hệ thống có thể từ chối yêu cầu nhiều resource hoặc cấp token theo cách riêng; hệ thống khác có thể cho phép token bao phủ nhiều resource. Client không được giả định kết quả nếu tài liệu của authorization server không quy định.

## Resource server xác minh token như thế nào?

Resource server phải tự xác định định danh resource của mình từ cấu hình tin cậy. Không lấy định danh API từ header request hoặc tham số do client tùy ý gửi rồi dùng nó làm tiêu chuẩn chấp nhận token.

Với JWT access token, resource server thường kiểm tra:

- Chữ ký hợp lệ bằng khóa tin cậy của issuer và thuật toán nằm trong allowlist.
- `iss` khớp issuer được cấu hình.
- `aud` chứa định danh resource server hiện tại hoặc audience được chính sách cho phép. Theo định dạng JWT, `aud` có thể là một chuỗi hoặc một mảng; thư viện xác minh cần xử lý đúng kiểu dữ liệu và so khớp định danh chính xác.
- `exp`, `nbf` và các điều kiện thời gian liên quan.
- Scope hoặc quyền đủ cho thao tác đang thực hiện.
- Các claim bổ sung theo chính sách như client, subject, token type hoặc sender constraint nếu hệ thống sử dụng.

Token có chữ ký đúng nhưng `aud` dành cho Billing API không được Orders API chấp nhận. Việc hai API cùng tin một issuer không có nghĩa chúng phải chấp nhận token của nhau.

Với opaque access token, resource server có thể dùng introspection theo cấu hình tin cậy. Ngoài trạng thái `active`, cần kiểm tra audience hoặc thông tin resource tương đương nếu authorization server cung cấp và chính sách yêu cầu. Không coi `active=true` là đủ nếu token không dành cho API đang gọi.

Ví dụ logic kiểm tra ở mức khái niệm:

```text
token = receiveBearerToken(request)
claims = verifyTokenUsingTrustedIssuer(token)

require(claims.iss == configuredIssuer)
require(audienceContains(normalizeAudience(claims.aud), configuredResourceId))
require(tokenIsCurrentlyValid(claims))
require(requiredScope in tokenScopes(claims))

processOrdersRequest()
```

Tên hàm và cấu trúc chỉ để minh họa. `normalizeAudience` biểu diễn việc xử lý `aud` ở dạng chuỗi hoặc mảng theo thư viện và định dạng token. Trong triển khai thực tế, dùng thư viện xác minh access token đã được kiểm chứng và áp dụng quy tắc audience theo định dạng token cùng hợp đồng của authorization server. Với OIDC, `aud` của ID token xác định client nhận kết quả xác thực; nó không phải resource indicator của API.

## Ràng buộc token theo từng API

Trong kiến trúc nhiều API, mỗi API nên có định danh resource ổn định và chính sách audience riêng. Ví dụ:

| API | Resource Indicator | Scope ví dụ |
|---|---|---|
| Orders API | `https://api.example.test/orders` | `orders.read`, `orders.update` |
| Billing API | `https://api.example.test/billing` | `billing.read`, `billing.pay` |
| Profile API | `https://api.example.test/profile` | `profile.read`, `profile.update` |

Client chỉ nên xin token cho API sắp gọi. Nếu ứng dụng cần gọi Orders API rồi Billing API, nó có thể cần hai access token với audience khác nhau. Không chuyển token dành cho Orders API sang Billing API chỉ vì cả hai token do cùng authorization server phát hành.

Ràng buộc audience theo từng API giúp:

- Giảm tác động khi access token bị lộ ở một dịch vụ.
- Hạn chế token bị sử dụng nhầm giữa các API cùng issuer.
- Cho phép mỗi resource server áp dụng scope và chính sách riêng.
- Hỗ trợ phân tích log và điều tra sự cố theo resource đích.
- Giảm phụ thuộc giữa các API khi quyền hoặc vòng đời token thay đổi.

Nếu một API gateway đại diện cho nhiều dịch vụ phía sau, cần xác định rõ resource server thực sự được token nhắm tới. Gateway có thể là resource server ở ranh giới bên ngoài; các dịch vụ nội bộ nên có cơ chế ủy quyền tiếp theo và không mặc nhiên tin token chỉ vì request đến từ gateway.

## Resource Indicators với refresh token

Khi client dùng refresh token để xin access token mới, RFC 8707 cho phép gửi `resource` trong refresh token request nếu authorization server hỗ trợ. Điều này hữu ích khi client cần access token cho một resource đã được grant cho phép.

Refresh token không phải giấy phép để mở rộng quyền tùy ý. Authorization server phải kiểm tra resource được yêu cầu có nằm trong grant và chính sách áp dụng hay không. Client nên xin scope và resource cần thiết cho tác vụ hiện tại, đồng thời xử lý lỗi nếu authorization server từ chối resource.

Ví dụ minh họa:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
client_id=web-client&
refresh_token=<refresh-token>&
resource=https%3A%2F%2Fapi.example.test%2Fbilling
```

Ví dụ chỉ hợp lệ khi Billing API nằm trong phạm vi grant và authorization server hỗ trợ cách dùng này. Không ghi refresh token vào log hoặc URL. Nếu server cấp access token mới, client phải sử dụng token đúng với resource được cấp và resource server vẫn xác minh audience.

## Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nhầm `resource` với `scope` | Biết quyền nhưng không ràng buộc API đích. | Chỉ rõ resource và scope như hai chiều độc lập. |
| Nghĩ chữ ký JWT hợp lệ là đủ | API có thể chấp nhận token dành cho dịch vụ khác. | Kiểm tra audience của chính API nhận request. |
| Dùng một audience chung cho mọi API | Token bị lộ ở một API có thể bị dùng ở API khác. | Định danh resource riêng và cấp token theo từng API khi phù hợp. |
| Client gửi resource do người dùng tùy ý nhập | Có thể yêu cầu token cho resource ngoài dự kiến. | Dùng allowlist resource theo cấu hình và kiểm tra ở authorization server. |
| Coi resource URI là URL để server truy cập | Có thể gây SSRF hoặc truy cập đích ngoài ý muốn. | Xem resource là định danh logic, không phải địa chỉ fetch. |
| Yêu cầu nhiều resource mà không hiểu chính sách | Token có thể bị từ chối hoặc có phạm vi rộng hơn dự kiến. | Chỉ yêu cầu resource cần thiết và xác nhận hành vi AS. |
| Refresh token để xin resource ngoài grant | Có thể dẫn đến hiểu nhầm rằng refresh token cho phép tăng quyền. | Authorization server phải kiểm tra grant; client xử lý từ chối an toàn. |
| Resource server chỉ kiểm tra `active=true` | Opaque token còn hiệu lực nhưng có thể dành cho API khác. | Kiểm tra audience/resource theo introspection contract. |
| Dùng ID token cho API | Nhầm token xác thực OIDC với access token. | Dùng access token dành cho resource server; ID token dành cho OIDC client. |

## Checklist triển khai

- [ ] Xác nhận authorization server hỗ trợ Resource Indicators theo RFC 8707.
- [ ] Định nghĩa resource URI ổn định cho từng protected resource/API.
- [ ] Client chỉ gửi resource đã được cấu hình và cần cho tác vụ.
- [ ] Scope mô tả quyền; resource mô tả API đích; không trộn hai khái niệm.
- [ ] Authorization server kiểm tra client, resource, grant, consent và scope trước khi phát token.
- [ ] Resource được gửi trong token/refresh request phải phù hợp với grant và chính sách AS.
- [ ] Access token được ràng buộc với audience/resource theo hợp đồng phát hành.
- [ ] Resource server xác minh issuer, chữ ký/trạng thái, audience, thời hạn và scope.
- [ ] API từ chối token có chữ ký hợp lệ nhưng audience dành cho API khác.
- [ ] Opaque token được introspect tại endpoint tin cậy và kiểm tra audience/resource nếu có.
- [ ] Không dùng resource URI làm URL fetch hoặc lấy từ input không đáng tin.
- [ ] Kiểm thử token cho từng API, yêu cầu nhiều resource, refresh token và resource ngoài grant.
- [ ] Không ghi access token, refresh token, authorization code hoặc dữ liệu nhạy cảm vào log.

Resource Indicators giúp client nêu rõ access token được yêu cầu cho API nào; audience binding giúp API xác nhận token thực sự dành cho mình. Kết hợp resource, scope, PKCE và xác minh token ở resource server sẽ giảm việc sử dụng token nhầm đích và thu hẹp tác động khi credential bị lộ.
