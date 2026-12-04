# Token revocation endpoint và xác thực client

OAuth 2.0 định nghĩa revocation endpoint để client yêu cầu authorization server thu hồi một token đã được cấp. Client gửi token cùng thông tin nhận diện cần thiết; authorization server xác thực client theo cấu hình đăng ký, kiểm tra quyền sở hữu hoặc mối liên hệ giữa client và token, rồi xử lý thu hồi theo chính sách.

Endpoint này giúp ứng dụng chủ động kết thúc khả năng sử dụng token, chẳng hạn khi người dùng logout, gỡ ứng dụng, thay đổi tài khoản hoặc phát hiện thiết bị bị mất. Tuy nhiên, việc gọi endpoint thành công và việc mọi resource server ngừng chấp nhận token là hai khâu có thể khác thời điểm. Cách API áp dụng trạng thái thu hồi phụ thuộc vào loại token, cách authorization server quản lý grant và cơ chế xác minh token ở resource server.

## 1. Vai trò của revocation endpoint

Trong OAuth 2.0, authorization server phát hành access token và có thể phát hành refresh token. Client giữ các token này để truy cập tài nguyên hoặc xin access token mới. Khi không còn muốn token được sử dụng, client gửi yêu cầu đến revocation endpoint.

Một luồng thu hồi cơ bản:

1. Client xác định token cần thu hồi, thường là refresh token khi kết thúc phiên hoặc access token khi cần chặn một credential cụ thể.
2. Client gửi request HTTPS đến revocation endpoint được công bố bởi authorization server.
3. Client xác thực bằng phương thức đã đăng ký nếu là confidential client; public client gửi định danh client và phải được authorization server kiểm tra mối liên hệ với token.
4. Authorization server tìm token, kiểm tra client và áp dụng chính sách thu hồi.
5. Authorization server trả phản hồi theo quy tắc của giao thức.
6. Client xóa bản sao token khỏi nơi lưu trữ và cập nhật trạng thái phiên ở ứng dụng.

Revocation endpoint thuộc authorization server. Resource server thường không trực tiếp nhận request thu hồi; nó cần có cách nhận biết token đã bị thu hồi, chẳng hạn introspection, denylist, sự kiện hoặc trạng thái phiên. Với JWT được xác minh hoàn toàn ngoại tuyến, chữ ký và claim của token đã phát hành không tự thay đổi sau khi endpoint ghi nhận thu hồi.

Thu hồi cũng cần được phân biệt với việc xóa token khỏi thiết bị. Xóa bản sao cục bộ ngăn ứng dụng hiện tại tiếp tục gửi token, nhưng không vô hiệu hóa bản sao đã bị sao chép trước đó. Gọi revocation endpoint nhằm thay đổi trạng thái token ở phía authorization server.

## 2. Khám phá và cấu hình endpoint

Client cần biết chính xác revocation endpoint của authorization server. Nếu máy chủ công bố OAuth Authorization Server Metadata hoặc OpenID Provider Metadata tương thích, client có thể đọc trường `revocation_endpoint` từ tài liệu metadata. Trường này có thể không được công bố; khi đó endpoint phải được cấu hình theo tài liệu và thông tin onboarding chính thức của nhà cung cấp.

Ví dụ metadata rút gọn:

```json
{
  "issuer": "https://identity.example",
  "authorization_endpoint": "https://identity.example/authorize",
  "token_endpoint": "https://identity.example/token",
  "jwks_uri": "https://identity.example/.well-known/jwks.json",
  "revocation_endpoint": "https://identity.example/revoke"
}
```

Đây là ví dụ minh họa. Client cần xác minh issuer của metadata khớp với issuer dự kiến, lấy metadata qua HTTPS và chỉ sử dụng endpoint thuộc authorization server tin cậy. Không lấy URL revocation tùy ý từ dữ liệu người dùng, token hoặc redirect chưa được kiểm tra.

Trong quá trình đăng ký client, cần xác định:

- Client là confidential hay public.
- Phương thức xác thực client được authorization server hỗ trợ và đã đăng ký.
- Client có được phép thu hồi loại token nào.
- Authorization server xử lý token theo grant, phiên và các token liên quan ra sao.
- Endpoint có được công bố qua metadata và có yêu cầu đặc biệt về sender constraint hay không.

Cấu hình endpoint và phương thức xác thực phải thống nhất giữa môi trường phát triển, kiểm thử và production. Không nên dùng endpoint hoặc client credential của môi trường này trong môi trường khác.

## 3. Cấu trúc request thu hồi

Theo OAuth 2.0 Token Revocation (RFC 7009), client gửi HTTP POST với nội dung dạng `application/x-www-form-urlencoded`. Tham số quan trọng nhất là `token`, chứa token cần thu hồi. Client có thể gửi thêm `token_type_hint` để gợi ý loại token.

| Tham số | Bắt buộc | Ý nghĩa |
|---|---|---|
| `token` | Có | Chuỗi token cần thu hồi |
| `token_type_hint` | Không | Gợi ý token là `access_token` hay `refresh_token` |
| `client_id` | Khi client không xác thực | Định danh public client gửi yêu cầu |

Các giá trị hint phổ biến là `access_token` và `refresh_token`. Hint chỉ giúp authorization server tìm token hiệu quả hơn; nó không chứng minh token thuộc loại được khai báo. Server có thể bỏ qua hint không nhận biết và tìm trong các loại token được hỗ trợ. Client không nên dựa vào hint để thay thế kiểm tra quyền hoặc xác thực.

Ví dụ request của confidential client dùng HTTP Basic:

```http
POST /revoke HTTP/1.1
Host: identity.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<url-encoded-token>&token_type_hint=refresh_token
```

Ví dụ public client không có client secret:

```http
POST /revoke HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded

token=<url-encoded-token>&token_type_hint=refresh_token&client_id=mobile-app
```

Các giá trị trong ví dụ là placeholder. Token phải được gửi trong body theo giao thức, không đưa vào query string hoặc URL vì URL có thể xuất hiện trong lịch sử trình duyệt, access log, proxy log và hệ thống giám sát. Request và response phải đi qua TLS; client phải kiểm tra chứng thư máy chủ.

## 4. Xác thực client tại revocation endpoint

Xác thực client giúp authorization server biết ai đang yêu cầu thu hồi token và kiểm tra client có quyền thực hiện thao tác đó hay không. Cách xác thực phụ thuộc loại client và phương thức đã đăng ký.

### 4.1. Confidential client

Confidential client có khả năng giữ credential ở môi trường được bảo vệ, ví dụ backend của ứng dụng web hoặc dịch vụ chạy trong hạ tầng do tổ chức quản lý. Authorization server thường yêu cầu client xác thực tại revocation endpoint bằng một trong các phương thức đã đăng ký.

Các phương thức có thể gồm:

- `client_secret_basic`: gửi client ID và client secret qua HTTP Basic, trên TLS.
- `client_secret_post`: gửi client ID và secret trong body nếu authorization server hỗ trợ; cần cân nhắc vì secret có thể dễ bị ghi log cùng body.
- `private_key_jwt`: client ký JWT assertion bằng khóa riêng đã đăng ký.
- TLS client authentication hoặc phương thức bất đối xứng khác nếu authorization server hỗ trợ.

Client phải dùng đúng phương thức đã đăng ký và tuân theo metadata hoặc tài liệu của authorization server. Không tự chuyển sang một phương thức yếu hơn khi phương thức chính thất bại. Với hệ thống mới, nên ưu tiên phương thức có khả năng bảo vệ credential tốt và tránh lưu secret lâu dài ở nhiều nơi.

### 4.2. Public client

Ứng dụng mobile, ứng dụng chạy trong trình duyệt và ứng dụng desktop phân phối đến người dùng thường là public client. Mã nguồn và cấu hình của chúng có thể bị kiểm tra, nên không thể giữ client secret như một bí mật đáng tin cậy. Nhúng một secret chung vào ứng dụng không biến ứng dụng thành confidential client.

Public client thường gửi `client_id` trong request nếu không thực hiện client authentication. Authorization server vẫn phải bảo đảm token được cấp cho đúng client đang yêu cầu thu hồi, thông qua dữ liệu sở hữu token, grant, phiên hoặc một cơ chế tương đương. Chỉ biết `client_id` không đủ để cho phép một ứng dụng thu hồi token của ứng dụng khác.

PKCE bảo vệ authorization code trong luồng cấp token. PKCE không phải là client authentication cho revocation endpoint và không thay thế việc authorization server xác định token thuộc client nào.

### 4.3. Xác thực client và quyền sở hữu token là hai kiểm tra

Xác thực client trả lời câu hỏi “client nào đang gửi request?”. Kiểm tra mối liên hệ token trả lời “client này có quyền thu hồi token cụ thể này không?”. Một confidential client xác thực thành công vẫn không nên được phép thu hồi token không thuộc phạm vi của nó nếu chính sách không cho phép.

Authorization server cần ràng buộc token với client, grant hoặc phiên khi phát hành, rồi dùng quan hệ đó khi xử lý revocation. Với public client, bước này đặc biệt quan trọng vì không có secret để chứng minh danh tính bằng phương thức truyền thống.

## 5. Phản hồi của endpoint

Một đặc điểm quan trọng của RFC 7009 là authorization server trả HTTP 200 khi token được thu hồi thành công **hoặc token gửi lên vốn đã không hợp lệ**. Phản hồi thành công thường không có nội dung.

Cách phản hồi thống nhất này giúp tránh tiết lộ token có tồn tại hay không, đã hết hạn hay đã bị thu hồi. Client không nên diễn giải HTTP 200 là bằng chứng token từng tồn tại; nó chỉ cho biết server đã xử lý request theo ngữ nghĩa thành công của endpoint.

Các lỗi thường gặp:

| Trạng thái / mã lỗi | Ý nghĩa | Hành động của client |
|---|---|---|
| `200 OK` | Token đã được xử lý; có thể đã thu hồi hoặc vốn không còn hợp lệ | Hoàn tất luồng thu hồi theo chính sách |
| `400 invalid_request` | Thiếu tham số hoặc request không hợp lệ | Kiểm tra định dạng và tham số |
| `400 unsupported_token_type` | Authorization server không hỗ trợ thu hồi loại token được gửi | Kiểm tra loại token và khả năng của server |
| `401 invalid_client` | Xác thực client thất bại | Kiểm tra credential, phương thức và đăng ký client |
| `503 Service Unavailable` | Server tạm thời không thể xử lý yêu cầu | Giả định token có thể vẫn còn hiệu lực; retry có backoff phù hợp |

Không nên dùng response body hoặc khác biệt thời gian phản hồi để suy đoán token có tồn tại. Authorization server cần hạn chế khả năng dò tìm token và không trả thông tin nội bộ không cần thiết.

Khi trả thành công, authorization server cần gửi các header chống cache phù hợp như `Cache-Control: no-store` và `Pragma: no-cache`. Token và credential không được lưu trong cache trung gian.

Nếu client nhận lỗi mạng hoặc timeout, nó không biết server đã xử lý request trước khi kết nối đứt hay chưa. Vì vậy, cần phân biệt timeout với phản hồi 200. Có thể gửi lại cùng yêu cầu theo chính sách retry; thao tác thu hồi token đã không còn hợp lệ phải được xử lý an toàn như một yêu cầu thành công. Với phản hồi 503, client cần giả định token vẫn tồn tại và thử lại sau khoảng chờ có giới hạn.

## 6. Thu hồi token nào và ảnh hưởng đến token liên quan

Revocation endpoint có thể nhận access token hoặc refresh token nếu authorization server hỗ trợ loại tương ứng. Phạm vi ảnh hưởng phụ thuộc quan hệ giữa token, grant và chính sách của nhà phát hành.

### 6.1. Thu hồi refresh token

Refresh token cho phép client xin access token mới. Khi refresh token bị thu hồi, authorization server phải từ chối việc sử dụng token đó để làm mới. Theo RFC 7009, khi thu hồi refresh token, authorization server SHOULD thu hồi các access token dựa trên cùng authorization grant nếu có thể xác định chúng.

Đây là lựa chọn thường phù hợp khi người dùng logout khỏi một thiết bị, ứng dụng bị gỡ hoặc hệ thống phát hiện refresh token bị lộ. Tuy vậy, client vẫn cần hiểu cách resource server nhận biết access token đã bị thu hồi. Nếu access token là JWT và API chỉ xác minh chữ ký ngoại tuyến, nó có thể còn được chấp nhận đến khi hết hạn nếu không có cơ chế kiểm tra trạng thái bổ sung.

### 6.2. Thu hồi access token

Khi access token bị thu hồi, authorization server ngừng công nhận token đó theo chính sách. RFC 7009 cho phép authorization server thu hồi cả refresh token tương ứng nếu access token thuộc cùng grant. Việc này có thể giúp chặn khả năng cấp token mới sau khi phát hiện access token bị lộ.

Nếu chỉ thu hồi access token mà refresh token vẫn còn hiệu lực, client có thể xin một access token mới. Do đó, khi xử lý sự cố, cần đánh giá token đang bị lộ là access token hay refresh token, và có cần thu hồi toàn bộ grant hoặc phiên liên quan hay không.

### 6.3. Token thuộc cùng grant

Một grant có thể tạo ra nhiều access token trong các lần làm mới và một refresh token đang hoạt động. Hệ thống cần định nghĩa phạm vi thu hồi:

- Chỉ token được gửi lên.
- Token và các token khác dựa trên cùng grant.
- Toàn bộ phiên của người dùng trên một client.
- Tất cả phiên của người dùng trên mọi client, nếu chính sách yêu cầu.

Đây là các phạm vi nghiệp vụ và triển khai khác nhau. Không nên giả định mọi authorization server đều thu hồi toàn bộ phiên hoặc toàn bộ thiết bị khi nhận một request revocation đơn lẻ.

## 7. Revocation, logout và thu hồi consent

Các thao tác sau thường liên quan nhưng không đồng nghĩa:

- **Logout tại ứng dụng:** ứng dụng xóa trạng thái đăng nhập cục bộ và ngừng dùng token.
- **OIDC logout:** relying party và OpenID Provider phối hợp kết thúc phiên đăng nhập theo cơ chế logout được hỗ trợ.
- **Token revocation:** client yêu cầu authorization server vô hiệu hóa token cụ thể hoặc token liên quan theo chính sách.
- **Thu hồi consent hoặc grant:** người dùng hoặc quản trị viên rút lại quyền đã cấp; authorization server có thể vô hiệu hóa các token dựa trên grant đó.

Một ứng dụng có thể cần kết hợp các bước. Ví dụ, khi người dùng chọn “Đăng xuất khỏi thiết bị này”, ứng dụng có thể gọi revocation endpoint với refresh token, xóa access token và refresh token khỏi kho lưu trữ, rồi kết thúc phiên cục bộ. Nếu sản phẩm yêu cầu đăng xuất khỏi OpenID Provider, ứng dụng còn phải thực hiện luồng logout phù hợp.

Không nên gửi ID token đến revocation endpoint như thể đó là access token. ID token là bằng chứng xác thực dành cho client theo OpenID Connect; nó không phải credential truy cập API. Chỉ gửi loại token mà authorization server công bố hỗ trợ thu hồi.

## 8. Bảo vệ revocation endpoint

Revocation endpoint xử lý bearer token và có thể nhận credential của client, vì vậy cần được bảo vệ như một điểm nhạy cảm của authorization server.

Các yêu cầu chính:

- **Bắt buộc dùng HTTPS/TLS:** token và client credential không được truyền qua kết nối không bảo vệ.
- **Xác thực client đúng phương thức:** kiểm tra phương thức đã đăng ký, trạng thái client và phạm vi token được phép thu hồi.
- **Ràng buộc token với client/grant:** ngăn client thu hồi token của client khác.
- **Không ghi token nguyên văn:** log chỉ nên lưu mã tương quan, client ID, loại thao tác, kết quả tổng quát và định danh đã được băm hoặc bảo vệ.
- **Không đặt token trong URL:** chỉ gửi trong form body.
- **Giới hạn tốc độ và chống lạm dụng:** áp dụng rate limit theo client, địa chỉ mạng và các tín hiệu phù hợp; tránh để endpoint trở thành công cụ gây tải.
- **Phản hồi không tiết lộ token:** dùng quy tắc 200 cho token hợp lệ hoặc không hợp lệ theo RFC 7009.
- **Chống cache:** phản hồi không được lưu trong cache.
- **Quản lý bí mật client:** secret phải được lưu trong secret manager hoặc kho bảo mật, xoay vòng và giới hạn quyền truy cập.
- **Giám sát bất thường:** phát hiện số lượng yêu cầu thu hồi tăng đột biến, client thử nhiều token hoặc lỗi xác thực lặp lại.

Nếu hệ thống dùng sender-constrained token, ví dụ token ràng buộc với chứng thư mTLS hoặc DPoP, cần tuân theo yêu cầu của authorization server cho loại token đó. Không tự giả định request revocation có thể bỏ qua các kiểm tra ràng buộc người gửi.

## 9. Tích hợp revocation vào ứng dụng

Một luồng logout thực tế có thể được triển khai như sau:

```text
Người dùng chọn Đăng xuất
          |
          v
Ứng dụng ngừng tạo request API mới
          |
          v
Lấy refresh token cần thu hồi
          |
          v
POST revocation endpoint qua HTTPS
          |
          v
Xử lý 200 / lỗi xác thực / lỗi tạm thời
          |
          v
Xóa token khỏi kho lưu trữ cục bộ
          |
          v
Kết thúc phiên ứng dụng và cập nhật giao diện
```

Ứng dụng nên xác định trước hành vi khi endpoint không truy cập được. Một giao diện logout có thể cần kết thúc phiên cục bộ ngay để người dùng không tiếp tục sử dụng ứng dụng trên thiết bị đó. Nếu yêu cầu bảo mật đòi hỏi xác nhận thu hồi ở phía server, ứng dụng có thể lưu yêu cầu đang chờ trong một hàng đợi được bảo vệ và thử lại có giới hạn. Không giữ token trong log hoặc hàng đợi không mã hóa chỉ để retry.

Với backend confidential client, credential có thể được lấy từ secret manager và dùng để xác thực request. Với mobile hoặc public client, không nhúng secret; gửi `client_id` và để authorization server kiểm tra token thuộc client đó. Không đưa client secret vào ứng dụng frontend hoặc gói cài đặt.

Ví dụ pseudocode:

```text
function logout():
    stopStartingProtectedRequests()

    token = secureTokenStore.getRefreshToken()

    if token exists:
        result = postForm(
            revocationEndpoint,
            {
                token: token,
                token_type_hint: "refresh_token",
                client_id: publicClientIdIfRequired
            },
            configuredClientAuthentication
        )

        if result is 200:
            markRevocationProcessed()
        else if result is 503 or networkTimeout:
            scheduleBoundedRetryIfPolicyAllows()
        else:
            recordSafeFailureMetadata()

    secureTokenStore.deleteAccessToken()
    secureTokenStore.deleteRefreshToken()
    endLocalApplicationSession()
```

Đây là pseudocode mô tả trình tự, không phải thư viện có thể chạy trực tiếp. Chi tiết xác thực và retry phải theo phương thức được authorization server công bố. Việc xóa token cục bộ và việc server xác nhận thu hồi là hai trạng thái cần theo dõi riêng nếu sản phẩm cần báo cáo chính xác.

## 10. Kiểm thử và vận hành

Nên kiểm thử revocation endpoint với cả trường hợp thành công, lỗi xác thực và lỗi hạ tầng:

- Thu hồi access token hợp lệ; xác nhận server trả phản hồi theo giao thức và API áp dụng trạng thái theo thiết kế.
- Thu hồi refresh token; xác nhận không thể dùng nó để xin access token mới.
- Gửi token đã hết hạn, không tồn tại hoặc đã thu hồi; xác nhận phản hồi không tiết lộ token có tồn tại hay không.
- Gửi request thiếu `token`, sai content type hoặc tham số không hợp lệ; xác nhận lỗi request.
- Gửi request với client credential sai; xác nhận client không được thu hồi token.
- Dùng public client ID khác với client đã nhận token; xác nhận server từ chối hoặc không thực hiện thu hồi.
- Gửi token thuộc client khác bằng một confidential client đã xác thực; xác nhận kiểm tra quyền sở hữu token.
- Gửi token type hint không phù hợp; xác nhận server xử lý hint theo giao thức và chính sách.
- Mô phỏng timeout hoặc HTTP 503; xác nhận client retry có backoff và không báo thu hồi chắc chắn khi chưa có phản hồi thành công.
- Kiểm tra tác động lên access token cùng grant khi refresh token bị thu hồi.
- Kiểm tra log, trace, proxy và telemetry để bảo đảm không ghi token hoặc secret.
- Kiểm tra TLS, chứng thư, rate limit và khả năng chịu tải khi có nhiều yêu cầu thu hồi.

Các chỉ số vận hành hữu ích gồm số yêu cầu thu hồi theo client và loại token, tỷ lệ phản hồi 200, 400, 401 và 503, độ trễ xử lý, số lần retry, lỗi xác thực client và thời gian từ lúc server ghi nhận thu hồi đến lúc resource server từ chối token. Log không nên chứa bearer token, refresh token, client secret hoặc dữ liệu xác thực nhạy cảm.

## 11. Nguyên tắc cần nhớ

- Revocation endpoint cho phép client yêu cầu authorization server thu hồi token đã cấp theo RFC 7009.
- Request dùng HTTP POST, form URL encoded và gửi token trong body qua TLS.
- Confidential client xác thực bằng phương thức đã đăng ký; public client không dùng secret nhúng và phải được server kiểm tra mối liên hệ với token.
- Xác thực client và kiểm tra quyền sở hữu token là hai bước riêng.
- HTTP 200 có thể có nghĩa token đã được thu hồi hoặc vốn đã không còn hợp lệ; phản hồi không tiết lộ sự tồn tại của token.
- Thu hồi refresh token có thể kéo theo access token cùng grant; phạm vi cụ thể phụ thuộc chính sách và khả năng của authorization server.
- Logout, OIDC logout, thu hồi token và thu hồi consent là các thao tác khác nhau, có thể cần phối hợp.
- Client cần xử lý timeout và 503 như trạng thái chưa chắc chắn, retry có giới hạn và bảo vệ token trong quá trình đó.
- Không log token hoặc client secret; giới hạn tốc độ, bảo vệ endpoint và theo dõi độ trễ áp dụng thu hồi ở resource server.

Một triển khai tốt phải xác định được client nào có thể yêu cầu thu hồi token nào, authorization server xác thực yêu cầu ra sao và các resource server áp dụng kết quả thu hồi trong thời gian bao lâu.

