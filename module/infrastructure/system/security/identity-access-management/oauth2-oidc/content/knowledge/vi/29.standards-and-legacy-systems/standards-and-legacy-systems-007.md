# Khác biệt grant type với response type

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này làm rõ hai khái niệm thường bị nhầm trong OAuth 2.0 và OIDC: **grant type** và **response type**. Chúng xuất hiện ở hai giai đoạn khác nhau của giao thức, được gửi tới hai endpoint khác nhau và trả lời hai câu hỏi khác nhau.

- Grant type mô tả loại authorization grant mà client sử dụng để xin token; với các grant được xử lý tại token endpoint, client khai báo nó bằng tham số grant_type.
- Response type mô tả loại kết quả mà client yêu cầu authorization endpoint trả về trong authorization response.

Ngoài ra, response mode là một khái niệm thứ ba: nó xác định cách authorization response được chuyển về client, chẳng hạn query, fragment hoặc form_post. Response type và response mode không thể thay thế cho nhau.

Sau bài học, người học có thể:

- Phân biệt authorization grant, grant type, response type và response mode.
- Xác định endpoint và thời điểm mỗi tham số được gửi.
- Ghép đúng response_type=code với grant_type=authorization_code trong Authorization Code Flow.
- Hiểu vì sao client credentials và refresh token grant không cần response_type.
- Nhận diện implicit và OIDC hybrid response types trong hệ thống cũ.
- Phân biệt OAuth grant với OIDC authentication response.
- Đọc client registration và server metadata để kiểm tra khả năng hỗ trợ.
- Chẩn đoán lỗi unsupported_response_type, unsupported_grant_type và invalid_grant.
- Thiết kế cấu hình mới theo thực hành bảo mật hiện đại và xử lý tương thích legacy có kiểm soát.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát, áp dụng cho web app, SPA, BFF, mobile/native và dịch vụ. Không sử dụng hướng dẫn riêng cho Java, Spring hoặc Spring Security.

## 2. Hai câu hỏi ở hai giai đoạn khác nhau

Một OAuth/OIDC flow có thể có nhiều bước. Trong Authorization Code Flow, client trước hết yêu cầu người dùng đi qua authorization endpoint. Sau khi người dùng xác thực và cấp quyền, authorization server trả authorization code. Client tiếp tục gửi code tới token endpoint để đổi lấy token.

Hai tham số xuất hiện ở hai thời điểm:

| Tham số | Endpoint | Câu hỏi được trả lời | Ví dụ |
|---|---|---|---|
| response_type | Authorization endpoint | Client muốn nhận loại kết quả authorization nào? | code |
| grant_type | Token endpoint | Client đang dùng loại grant nào để yêu cầu token? | authorization_code |
| response_mode | Authorization endpoint/authorization response | Kết quả được gửi về client bằng cách nào? | query, fragment, form_post |

Vì vậy, trong Authorization Code Flow:

1. Authorization request gửi response_type=code.
2. Authorization response trả về code.
3. Token request gửi grant_type=authorization_code cùng code.
4. Token response trả access token và, nếu là OIDC, thường có ID token.

Không gửi response_type thay cho grant_type ở token endpoint. Không gửi grant_type thay cho response_type trong authorization request.

## 3. Authorization grant và grant type

Authorization grant là bằng chứng hoặc cơ chế mà client dùng để yêu cầu access token. RFC 6749 định nghĩa các grant ban đầu, còn những RFC mở rộng bổ sung các grant type mới.

Với các grant được xử lý tại token endpoint, grant type được biểu diễn bằng tham số grant_type trong token request. Nó cho authorization server biết client đang sử dụng cơ chế nào để xin token. Implicit Grant là trường hợp legacy đặc biệt: nó vẫn được phân loại là một authorization grant trong OAuth và có thể xuất hiện trong client registration, nhưng access token được trả trực tiếp ở authorization response nên không có token-endpoint request mang grant_type=implicit.

Một số grant type thường gặp:

| Grant type | Giá trị grant_type | Mục đích |
|---|---|---|
| Authorization Code | authorization_code | Đổi authorization code lấy token |
| Client Credentials | client_credentials | Lấy token đại diện cho confidential client/workload |
| Refresh Token | refresh_token | Dùng refresh token để yêu cầu access token mới |
| Device Authorization | urn:ietf:params:oauth:grant-type:device_code | Hoàn tất device authorization flow bằng device_code |
| Token Exchange | urn:ietf:params:oauth:grant-type:token-exchange | Đổi security token đầu vào thành token khác theo policy |

Authorization server chỉ chấp nhận grant type đã triển khai và được cho phép cho client đó. Một client có thể được đăng ký với nhiều grant type, nhưng không có nghĩa mọi grant đều phù hợp với mọi ứng dụng.

### 3.1. Grant type được dùng tại token endpoint

Ví dụ request đổi authorization code:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &code=AUTHORIZATION_CODE
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
    &code_verifier=PKCE_CODE_VERIFIER

Authorization server đọc grant_type để chọn cách xử lý request. Với authorization_code, server kiểm tra code, client, redirect URI, PKCE verifier và các ràng buộc của authorization transaction.

### 3.2. Grant type không phải tên của toàn bộ sản phẩm hoặc giao thức

Một flow có thể bao gồm nhiều endpoint và nhiều thông điệp. Grant type chỉ xác định cách token endpoint xử lý yêu cầu cấp token. Nó không mô tả toàn bộ giao diện đăng nhập, consent, redirect hay cách browser truyền response.

Ví dụ, Authorization Code Flow gồm authorization request, authorization response, token request và token response. Grant type authorization_code chỉ xuất hiện ở bước token request.

## 4. Response type

Response type là tham số trong authorization request gửi tới authorization endpoint. Nó cho authorization server biết client muốn nhận loại kết quả nào trong authorization response.

Trong OAuth 2.0 ban đầu:

- code yêu cầu authorization code.
- token yêu cầu access token được trả trực tiếp trong authorization response theo implicit grant.

OIDC mở rộng response type để có thể yêu cầu ID token cùng hoặc không cùng authorization code/access token. Các response type được hỗ trợ phụ thuộc profile và flow.

Ví dụ authorization request:

    GET /authorize?
      response_type=code
      &client_id=web-client
      &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
      &scope=openid%20profile
      &state=RANDOM_STATE
      &nonce=RANDOM_NONCE

Ở đây response_type=code có nghĩa authorization server được yêu cầu trả authorization code trong authorization response nếu request được chấp thuận. Nó chưa phải yêu cầu trực tiếp cấp access token ở token endpoint.

### 4.1. Response type không phải loại token

Response type mô tả kết quả authorization response. Một response type có thể yêu cầu code, token, ID token hoặc kết hợp một số giá trị theo profile.

Không suy ra rằng response_type=code có nghĩa response chứa access token. Trong Authorization Code Flow, code được trả trước; access token được trả ở token response sau khi client đổi code.

Tương tự, response_type=id_token là yêu cầu OIDC về ID token trong authorization response; nó không đồng nghĩa với một grant_type=id_token tại token endpoint.

## 5. Response mode

Response mode xác định cách authorization server gửi authorization response về redirect URI. Nó trả lời câu hỏi “gửi bằng phương thức nào?”, trong khi response type trả lời “gửi loại kết quả gì?”.

Một số response mode thường gặp:

| Response mode | Cách truyền | Ghi chú |
|---|---|---|
| query | Tham số được đặt trong query string của redirect URI | Thường dùng với response_type=code |
| fragment | Tham số nằm sau dấu # trong URI | Từng được dùng phổ biến với implicit flow |
| form_post | Browser gửi HTML form POST tới redirect URI | Là extension được nhiều OP hỗ trợ; cần kiểm tra cookie SameSite và CSRF/correlation |

Ví dụ:

    response_type=code
    response_mode=query

và:

    response_type=code
    response_mode=form_post

Cả hai đều yêu cầu authorization code; khác nhau ở cách browser chuyển response về client.

Response mode không biến code thành token hoặc biến token thành code. Nó cũng không thay đổi grant type mà client sẽ dùng ở token endpoint.

## 6. Ánh xạ trong Authorization Code Flow

Đây là cặp thường gặp nhất:

| Giai đoạn | Tham số | Giá trị | Ý nghĩa |
|---|---|---|---|
| Authorization request | response_type | code | Yêu cầu authorization code |
| Authorization response | code | mã ngắn hạn | Authorization server trả code |
| Token request | grant_type | authorization_code | Yêu cầu đổi code lấy token |
| Token response | access_token | token | Credential gọi resource server |
| Token response trong OIDC | id_token | JWT ID token | Assertion về xác thực người dùng dành cho OIDC client |

Sơ đồ:

    Client
      |
      | response_type=code
      v
    Authorization Endpoint
      |
      | người dùng xác thực/consent
      v
    Authorization Response
      |
      | code + state
      v
    Client
      |
      | grant_type=authorization_code
      | code + code_verifier
      v
    Token Endpoint
      |
      | access_token (+ id_token trong OIDC)
      v
    Client

PKCE bổ sung code_challenge trong authorization request và code_verifier trong token request. PKCE không phải response type hoặc grant type; nó là cơ chế bảo vệ authorization code.

## 7. Client Credentials Flow: có grant type nhưng không có response type

Client Credentials phù hợp với confidential client hoặc workload gọi API bằng danh tính của chính client, không đại diện người dùng cuối.

Client gửi trực tiếp token request:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Authorization: Basic BASE64(client_id:client_secret)
    Content-Type: application/x-www-form-urlencoded

    grant_type=client_credentials
    &scope=reports.read

Không có authorization request qua browser, không có authorization response và không cần response_type. Client xác thực tại token endpoint theo phương thức đã đăng ký.

Token được cấp đại diện cho client/workload theo policy. Không nên dùng Client Credentials khi API cần biết người dùng nào đang thực hiện thao tác hoặc cần áp dụng quyền của người dùng đó.

## 8. Refresh Token Flow: grant type khác, không có response type

Khi access token hết hạn hoặc sắp hết hạn, client có thể dùng refresh token nếu authorization server đã cấp và client được phép sử dụng.

Ví dụ:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Content-Type: application/x-www-form-urlencoded

    grant_type=refresh_token
    &refresh_token=REFRESH_TOKEN

Đây là token request trực tiếp. Không có response_type vì client không yêu cầu authorization response từ authorization endpoint.

Authorization server kiểm tra refresh token, client binding, rotation/reuse policy, scope và các điều kiện của grant. Nếu dùng refresh-token rotation, client cần xử lý cập nhật token set nguyên tử để tránh race giữa các request.

Refresh token không phải response type. Nó là credential đầu vào của một grant tại token endpoint.

## 9. Device Authorization Grant

Device Authorization Grant (RFC 8628) dành cho thiết bị có khả năng nhập liệu hạn chế, ví dụ TV hoặc thiết bị hiển thị mã.

Luồng khái quát:

1. Thiết bị gửi device authorization request.
2. Authorization server trả device_code, user_code, verification_uri và thời hạn.
3. Người dùng dùng thiết bị khác mở verification_uri và nhập user_code.
4. Thiết bị định kỳ gửi token request với grant_type là device-code grant URN và device_code.
5. Khi người dùng hoàn tất xác thực/consent, token endpoint trả token.

Token request:

    POST /oauth2/token
    Content-Type: application/x-www-form-urlencoded

    grant_type=urn:ietf:params:oauth:grant-type:device_code
    &device_code=DEVICE_CODE

Flow này không dùng response_type=code như Authorization Code Flow. Device authorization response và user verification page là các phần riêng; token endpoint nhận device_code theo grant type tương ứng.

Thiết bị phải tuân thủ polling interval, xử lý authorization_pending, slow_down, access_denied và expired_token theo RFC 8628. Không polling quá nhanh hoặc để device_code/user_code xuất hiện trong log.

## 10. Token Exchange Grant

Token Exchange theo RFC 8693 cho phép client gửi subject token và tùy chọn actor token để yêu cầu token mới theo target và policy.

Token request có dạng:

    POST /oauth2/token
    Content-Type: application/x-www-form-urlencoded

    grant_type=urn:ietf:params:oauth:grant-type:token-exchange
    &subject_token=SUBJECT_TOKEN
    &subject_token_type=urn:ietf:params:oauth:token-type:access_token
    &requested_token_type=urn:ietf:params:oauth:token-type:access_token
    &audience=orders-api
    &scope=orders.read

Đây là grant type mở rộng ở token endpoint. Không có response_type vì client không yêu cầu authorization response qua browser.

Authorization server phải xác minh subject token, client, actor nếu có, audience/resource và scope. Không phải mọi authorization server đều hỗ trợ Token Exchange hoặc cùng một tập token type.

## 11. Implicit Grant và response_type=token trong hệ thống cũ

Implicit Grant từng được dùng cho browser-based client không có khả năng giữ client secret. Authorization server trả access token trực tiếp trong authorization response thay vì trả code để đổi ở token endpoint.

Authorization request thường dùng:

    response_type=token

Token thường được trả trong URI fragment theo response mode fragment. Vì access token đi qua browser/front-channel, token có thể có nguy cơ lộ qua browser history, script, extension, redirect handling hoặc các thành phần xử lý URL.

Trong mô hình này, không có bước token request dùng grant_type=authorization_code vì không có authorization code được đổi. Không nên tạo một grant_type=implicit token request giả định ở token endpoint để mô phỏng flow này.

Implicit Grant không còn là lựa chọn khuyến nghị cho triển khai mới. OAuth 2.0 Security Best Current Practice khuyến nghị tránh implicit grant vì rủi ro rò rỉ và replay access token qua front-channel. Ứng dụng mới nên dùng Authorization Code Flow với PKCE.

Khi duy trì hệ thống cũ:

- Xác định chính xác response_type và response_mode đang được sử dụng.
- Kiểm tra token có bị đặt trong fragment hoặc URL log hay không.
- Hạn chế quyền và thời hạn token.
- Lập kế hoạch chuyển sang Authorization Code Flow với PKCE.
- Không bật implicit cho client mới chỉ vì server còn hỗ trợ.

## 12. OIDC response type và Hybrid Flow

OIDC mở rộng response type để client có thể nhận ID token và/hoặc access token từ authorization endpoint cùng với authorization code.

Một số response type OIDC:

| response_type | Kết quả authorization response | Mô hình |
|---|---|---|
| code | Authorization code | Authorization Code Flow |
| id_token | ID token | OIDC Implicit Flow |
| id_token token | ID token và access token | OIDC Implicit Flow |
| code id_token | Authorization code và ID token | OIDC Hybrid Flow |
| code token | Authorization code và access token | OIDC Hybrid Flow |
| code id_token token | Code, ID token và access token | OIDC Hybrid Flow |

Các giá trị cụ thể phải được OP hỗ trợ và client registration cho phép. Không phải mọi authorization server đều bật mọi response type.

### 12.1. Hybrid Flow

Hybrid Flow kết hợp một phần kết quả được trả ở authorization endpoint với phần token được lấy tại token endpoint. Ví dụ response_type=code id_token có thể trả code và ID token ở authorization response; client sau đó đổi code tại token endpoint bằng grant_type=authorization_code.

Vì có ID token xuất hiện ở front-channel, client phải áp dụng các kiểm tra OIDC tương ứng như chữ ký, issuer, audience, nonce và các hash claim theo flow khi áp dụng. Không được coi việc ID token đến từ redirect URI là bằng chứng đủ tin cậy.

Hybrid Flow có use case đặc thù và độ phức tạp cao hơn. Với triển khai mới thông thường, Authorization Code Flow với PKCE là lựa chọn đơn giản và được khuyến nghị hơn.

### 12.2. Response type không phải grant type

Ví dụ:

    response_type=code id_token

được gửi tới authorization endpoint. Sau khi nhận code, token request vẫn dùng:

    grant_type=authorization_code

Không có grant_type=code_id_token. Chuỗi response type kết hợp không được chuyển nguyên sang token endpoint.

## 13. So sánh tổng hợp theo flow

| Flow | Authorization endpoint? | response_type | Token endpoint? | grant_type |
|---|---|---|---|---|
| Authorization Code | Có | code | Có | authorization_code |
| OIDC Authorization Code | Có | code | Có | authorization_code |
| Client Credentials | Không cần browser authorization | Không có | Có | client_credentials |
| Refresh Token | Không cần browser authorization | Không có | Có | refresh_token |
| Device Authorization | Có device authorization endpoint và user verification | Không dùng response_type cho device grant | Có | Device-code grant URN |
| Token Exchange | Không cần browser authorization | Không có | Có | Token-exchange grant URN |
| OAuth Implicit (legacy) | Có | token | Không đổi code tại token endpoint | Không có token-endpoint grant_type cho bước trả token trực tiếp; registration legacy có thể vẫn khai báo implicit |
| OIDC Hybrid | Có | Tổ hợp code/id_token/token được hỗ trợ | Có nếu response có code | authorization_code |

Bảng này mô tả các luồng phổ biến. Extension hoặc profile riêng có thể thêm endpoint, tham số và grant type; phải đọc đúng đặc tả thay vì suy luận từ tên.

## 14. Client registration: grant_types và response_types

Client registration thường có hai nhóm cấu hình riêng:

- grant_types: những grant type client được phép dùng tại token endpoint.
- response_types: những response type client được phép yêu cầu tại authorization endpoint.

Ví dụ cấu hình khái niệm:

    {
      "client_id": "web-client",
      "grant_types": [
        "authorization_code",
        "refresh_token"
      ],
      "response_types": [
        "code"
      ]
    }

Trong cấu hình này, client có thể yêu cầu response_type=code và đổi code bằng grant_type=authorization_code; nếu được cấp refresh token thì có thể dùng grant_type=refresh_token theo policy.

Với client sử dụng Client Credentials, grant_types có thể gồm client_credentials và response_types có thể không cần khai báo response type vì client không dùng authorization endpoint trong flow đó.

Không cấu hình response_types và grant_types như hai danh sách đồng nghĩa. Chúng cần nhất quán với flow thực tế, nhưng biểu diễn các khả năng khác nhau.

## 15. Metadata và discovery

Authorization server metadata theo RFC 8414 và OpenID Provider Configuration theo OIDC Discovery có thể công bố các khả năng được hỗ trợ, bao gồm những trường riêng cho grant type và response type.

Các trường thường cần xem:

| Metadata | Ý nghĩa |
|---|---|
| grant_types_supported | Grant type token endpoint được hỗ trợ |
| response_types_supported | Response type authorization endpoint được hỗ trợ |
| response_modes_supported | Response mode được hỗ trợ nếu metadata công bố |
| token_endpoint_auth_methods_supported | Phương thức client authentication tại token endpoint |
| code_challenge_methods_supported | Phương thức PKCE được hỗ trợ nếu metadata công bố |

Metadata là thông tin năng lực của server, không tự cấp quyền cho một client cụ thể. Client registration và policy của OP vẫn quyết định client đó được dùng những giá trị nào.

Khi đọc metadata:

1. Xác minh issuer và nguồn metadata đã được tin cậy.
2. Đọc response_types_supported để biết authorization endpoint hỗ trợ gì.
3. Đọc grant_types_supported để biết token endpoint hỗ trợ gì.
4. Đối chiếu với client registration.
5. Kiểm thử flow thật ở môi trường phù hợp.

Không lấy metadata từ issuer URL do token chưa xác minh cung cấp rồi tự động tin mọi endpoint được công bố.

## 16. Phân biệt lỗi ở hai endpoint

Do grant type và response type được xử lý ở endpoint khác nhau, mã lỗi cũng khác nhau.

| Lỗi | Endpoint thường gặp | Ý nghĩa |
|---|---|---|
| unsupported_response_type | Authorization endpoint | Server không hỗ trợ response type được yêu cầu hoặc client không được phép dùng |
| invalid_request | Authorization endpoint hoặc token endpoint | Request thiếu/sai tham số hoặc không hợp lệ |
| unauthorized_client | Tùy endpoint/flow | Client không được phép dùng flow/grant tương ứng |
| unsupported_grant_type | Token endpoint | Server không hỗ trợ grant_type được gửi |
| invalid_grant | Token endpoint | Authorization code, refresh token, device code hoặc grant đầu vào không hợp lệ |
| invalid_scope | Thường ở token endpoint hoặc authorization endpoint theo request | Scope không hợp lệ hoặc không được phép |

Ví dụ chẩn đoán:

- Authorization request gửi response_type=code id_token nhưng OP chỉ hỗ trợ code: xem response_types_supported và client registration.
- Token request gửi grant_type=code: sai giá trị; với authorization code phải dùng authorization_code.
- Token request gửi grant_type=authorization_code nhưng code đã dùng hoặc redirect_uri không khớp: có thể nhận invalid_grant.
- Client Credentials request gửi response_type=token: tham số này không thuộc flow client credentials.

Không sửa lỗi bằng cách thay ngẫu nhiên response_type hoặc grant_type. Hãy xác định request đang tới endpoint nào và flow nào đang được triển khai.

## 17. Bảo mật và lựa chọn flow hiện đại

Với ứng dụng web, SPA và native app mới:

- Ưu tiên Authorization Code Flow với PKCE.
- Dùng response_type=code ở authorization endpoint.
- Dùng grant_type=authorization_code ở token endpoint.
- Dùng PKCE S256 và xác minh state; với OIDC, dùng nonce theo yêu cầu của flow.
- Đăng ký redirect URI chính xác.
- Dùng external user-agent cho native app.
- Tránh implicit flow và không trả access token qua front-channel nếu không có lý do tương thích đặc biệt.
- Không dùng Resource Owner Password Credentials grant cho hệ thống mới; RFC 9700 khuyến nghị không sử dụng grant này.
- Dùng Client Credentials cho workload/confidential client khi không đại diện người dùng.
- Dùng Refresh Token khi cần duy trì quyền đã cấp, theo rotation và reuse detection policy.
- Dùng Token Exchange khi cần chuyển token sang audience hoặc delegation context khác và authorization server hỗ trợ.

Response type và grant type phải phản ánh flow được chọn. Không cố chuyển một legacy flow sang flow mới chỉ bằng cách đổi một chuỗi tham số; cần thay cả quy trình endpoint, lưu trữ credential và validation.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế | Cách ghi nhớ |
|---|---|---|
| response_type=code chính là grant_type=authorization_code | Hai giá trị nằm ở hai endpoint và hai bước khác nhau | Authorization endpoint chọn response; token endpoint chọn grant |
| response_type=token có nghĩa token endpoint nhận grant_type=token | Implicit trả token ở authorization response; không đổi code tại token endpoint | Token response và authorization response là hai thông điệp khác nhau |
| response_mode=form_post là một grant type | Nó chỉ cách chuyển authorization response | Mode là cách truyền |
| Client Credentials cần response_type=code | Client Credentials gọi token endpoint trực tiếp | Không có browser authorization response |
| Refresh Token là response type | Refresh token là credential đầu vào của refresh_token grant | Dùng ở token endpoint |
| PKCE là grant type | PKCE ràng buộc code với verifier | PKCE là lớp bảo vệ Authorization Code |
| OIDC Hybrid response_type=code id_token có grant_type tương ứng | Code vẫn được đổi bằng authorization_code | Không ghép response type thành grant type |
| Client registration chỉ cần grant_types | Authorization endpoint còn có response_types | Cấu hình hai danh sách riêng |
| Server hỗ trợ một giá trị nghĩa là mọi client đều được dùng | Client policy/registration vẫn giới hạn | Server capability không phải client authorization |

## 19. Ví dụ chẩn đoán một hệ thống legacy

Giả sử log của một ứng dụng cho thấy:

    /authorize?response_type=token&client_id=legacy-spa

và không có request đổi code ở token endpoint. Đây có thể là dấu hiệu ứng dụng đang dùng implicit flow. Cần kiểm tra token được trả ở fragment hay response mode khác, nơi token được lưu và nguy cơ rò rỉ.

Một hệ thống khác có:

    /authorize?response_type=code&client_id=web-app

    POST /token
    grant_type=authorization_code

Đây là cặp phù hợp với Authorization Code Flow. Nếu request token không có code_verifier trong một client public hoặc flow yêu cầu PKCE, cần xem lại cấu hình PKCE.

Một service chỉ gửi:

    POST /token
    grant_type=client_credentials

Đây là flow service-to-service không cần authorization response từ browser. Nếu log cho thấy response_type được gửi trong request này, có thể client đang trộn tham số của hai giai đoạn.

Khi điều tra, ghi lại:

- Endpoint nhận request.
- HTTP method và content type.
- Tham số response_type hoặc grant_type thực tế.
- Client registration.
- Metadata server.
- Response/error từ đúng endpoint.
- Flow được tài liệu hóa cho client đó.

Không ghi authorization code, access token, refresh token, client secret hoặc PKCE verifier vào log chẩn đoán.

## 20. Checklist thiết kế và vận hành

- [ ] Xác định authorization endpoint và token endpoint riêng biệt.
- [ ] Authorization request dùng response_type được OP hỗ trợ.
- [ ] Token request dùng grant_type được authorization server hỗ trợ.
- [ ] Không gửi response_type thay grant_type hoặc ngược lại.
- [ ] response_mode được chọn riêng theo cách browser chuyển authorization response.
- [ ] Client registration có grant_types và response_types phù hợp flow.
- [ ] Metadata issuer được xác minh trước khi sử dụng.
- [ ] Authorization Code Flow dùng response_type=code và grant_type=authorization_code.
- [ ] PKCE S256 được dùng cho public clients và các client theo policy.
- [ ] State được kiểm tra; OIDC nonce được kiểm tra khi áp dụng.
- [ ] Redirect URI được đăng ký và so khớp chính xác.
- [ ] Client Credentials không dùng response_type của browser flow.
- [ ] Refresh token được xử lý bằng grant_type=refresh_token.
- [ ] Device flow dùng device-code grant URN và tuân thủ polling interval.
- [ ] Token Exchange dùng grant URN riêng và xác minh subject/actor token.
- [ ] Implicit/legacy response types được nhận diện và có kế hoạch migration.
- [ ] Không dùng Resource Owner Password Credentials cho triển khai mới.
- [ ] Lỗi unsupported_response_type được điều tra tại authorization endpoint.
- [ ] Lỗi unsupported_grant_type và invalid_grant được điều tra tại token endpoint.
- [ ] Log không chứa code, token, client secret hoặc verifier.

## 21. Bài tập thực hành

1. Một authorization request có response_type=code. Khi đổi code, client phải gửi grant_type nào? Giải thích hai bước.
2. Một token request gửi grant_type=authorization_code nhưng không có code. Phân loại lỗi có thể xảy ra và lý do.
3. Một ứng dụng dùng response_type=token và nhận access token trong authorization response. Xác định flow và rủi ro chính.
4. Một service dùng grant_type=client_credentials. Vì sao không cần response_type?
5. Một OIDC client dùng response_type=code id_token. Khi token endpoint nhận code, grant_type vẫn là gì?
6. Phân biệt response_mode=form_post với response_type=code.
7. Đọc metadata có grant_types_supported gồm authorization_code và client_credentials, response_types_supported chỉ gồm code. Nêu các flow client có thể cân nhắc và những giới hạn còn phải kiểm tra ở registration.
8. Một client cũ dùng implicit. Lập kế hoạch chuyển sang Authorization Code Flow với PKCE mà không chỉ đổi response_type.

## 22. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Authorization grant | Cơ chế/bằng chứng mà client dùng để yêu cầu token |
| Grant type | Loại grant được khai báo tại token endpoint |
| response_type | Loại kết quả authorization mà client yêu cầu |
| response_mode | Cách authorization response được truyền về client |
| Authorization endpoint | Endpoint xử lý authorization request và tạo authorization response |
| Token endpoint | Endpoint xử lý grant và cấp token |
| Authorization Code | Mã ngắn hạn được đổi lấy token |
| Client Credentials | Grant đại diện cho confidential client/workload |
| Refresh Token | Credential dùng để yêu cầu token mới theo grant hiện có |
| Implicit Grant | Flow legacy trả access token trực tiếp qua authorization response |
| Hybrid Flow | OIDC flow kết hợp code với ID token và/hoặc access token ở authorization response |
| Device Authorization Grant | Flow cho thiết bị nhập liệu hạn chế |
| Token Exchange | Extension grant đổi token theo RFC 8693 |
| Client registration | Cấu hình grant type và response type mà client được phép dùng |

Grant type và response type là hai lựa chọn ở hai giai đoạn khác nhau. Authorization endpoint dùng response_type để xác định loại authorization response; token endpoint dùng grant_type để xác định cách cấp token từ grant đầu vào. Response mode chỉ định cách truyền response. Nắm rõ ba khái niệm này giúp đọc log, cấu hình client và xử lý hệ thống legacy chính xác, đồng thời tránh trộn lẫn Authorization Code, Client Credentials, Refresh Token, Device Authorization, Token Exchange và các response type cũ của implicit/hybrid flow.
