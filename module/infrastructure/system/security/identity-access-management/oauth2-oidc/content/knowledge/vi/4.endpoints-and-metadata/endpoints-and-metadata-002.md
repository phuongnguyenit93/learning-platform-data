# UserInfo, revocation, introspection và end-session endpoint

OAuth 2.0 và OpenID Connect (OIDC) sử dụng nhiều endpoint để các thành phần trao đổi token, thông tin người dùng, trạng thái cấp quyền và trạng thái phiên. Mỗi endpoint có một mục đích và bên gọi riêng. Client thường gọi UserInfo hoặc revocation; resource server gọi introspection để kiểm tra access token; ứng dụng OIDC khởi tạo đăng xuất qua end-session endpoint của OpenID Provider (OP).

Hiểu đúng các endpoint này giúp ứng dụng web, mobile và dịch vụ quản lý danh tính, quyền truy cập và phiên đăng nhập nhất quán. OAuth 2.0 tập trung vào ủy quyền truy cập tài nguyên; OIDC bổ sung cách xác thực người dùng và trao đổi claim danh tính. Endpoint chỉ là điểm giao tiếp: việc gọi đúng URL không tự chứng minh token hợp lệ hoặc người dùng có quyền thực hiện hành động.

## 1. Endpoint và metadata của authorization server

Một endpoint là địa chỉ giao thức mà thành phần tham gia gọi để thực hiện một chức năng xác định. Ví dụ, authorization endpoint nhận yêu cầu ủy quyền, token endpoint phát hành token, UserInfo endpoint trả claim người dùng, còn revocation endpoint nhận yêu cầu thu hồi token.

Thay vì tự suy đoán hoặc ghép URL từ tên miền, client và resource server nên lấy endpoint từ cấu hình tin cậy hoặc metadata do nhà cung cấp công bố. Với OIDC, OpenID Provider Discovery cung cấp tài liệu JSON tại địa chỉ discovery được xác định từ issuer, thường có dạng `https://id.example.com/.well-known/openid-configuration`. OAuth Authorization Server Metadata được định nghĩa riêng trong RFC 8414 và sử dụng quy ước discovery của OAuth.

Ví dụ tài liệu metadata OIDC rút gọn:

```json
{
  "issuer": "https://id.example.com",
  "authorization_endpoint": "https://id.example.com/authorize",
  "token_endpoint": "https://id.example.com/token",
  "userinfo_endpoint": "https://id.example.com/userinfo",
  "jwks_uri": "https://id.example.com/.well-known/jwks.json",
  "revocation_endpoint": "https://id.example.com/revoke",
  "introspection_endpoint": "https://id.example.com/introspect",
  "end_session_endpoint": "https://id.example.com/logout"
}
```

Đây là ví dụ minh họa; endpoint thực tế phụ thuộc nhà cung cấp và tính năng được hỗ trợ. Một số trường là thành phần cốt lõi của metadata OIDC, trong khi revocation, introspection hoặc end-session có thể được công bố khi OP/authorization server triển khai các chức năng tương ứng. Không được giả định mọi nhà cung cấp đều có tất cả endpoint.

| Endpoint | Thành phần thường gọi | Mục đích |
|---|---|---|
| `userinfo_endpoint` | OIDC client | Lấy claim về người dùng bằng access token. |
| `introspection_endpoint` | Resource server hoặc thành phần được ủy quyền kiểm tra token | Hỏi authorization server token có còn active và các thuộc tính liên quan. |
| `revocation_endpoint` | OAuth client | Yêu cầu authorization server thu hồi access token hoặc refresh token. |
| `end_session_endpoint` | OIDC relying party (RP), tức ứng dụng client | Khởi tạo đăng xuất phiên tại OP theo cơ chế RP-Initiated Logout. |

Khi xử lý metadata, cần kiểm tra `issuer` khớp chính xác với issuer đã cấu hình hoặc đã được tin cậy. Chỉ lấy metadata qua HTTPS từ nguồn đáng tin cậy; xác minh endpoint thuộc đúng nhà cung cấp và không để dữ liệu issuer tùy ý do người dùng nhập dẫn đến yêu cầu mạng ngoài dự kiến. Trong hệ thống đa tenant, cần kiểm soát danh sách issuer, miền được phép và chính sách phân giải địa chỉ để tránh SSRF hoặc nhầm lẫn nhà cung cấp. Metadata và khóa công khai có thể thay đổi theo thời gian, vì vậy cần hỗ trợ cập nhật và luân chuyển khóa có kiểm soát.

## 2. UserInfo endpoint: lấy claim về người dùng

UserInfo endpoint là một protected resource của OIDC. Sau khi hoàn tất xác thực và nhận access token, client có thể gửi token đến endpoint này để lấy các claim về người dùng đã đăng nhập. OP quyết định claim nào được trả về dựa trên scope, consent, chính sách và dữ liệu sẵn có.

Các scope OIDC thường gặp gồm:

- `openid`: bắt buộc để yêu cầu xác thực OIDC và nhận ID token.
- `profile`: yêu cầu các claim hồ sơ như tên hiển thị, tên riêng hoặc ảnh đại diện nếu OP cung cấp và cho phép.
- `email`: yêu cầu claim email và trạng thái xác minh email nếu được hỗ trợ.
- `address`, `phone`: yêu cầu nhóm claim địa chỉ hoặc số điện thoại tương ứng.

Scope chỉ thể hiện nhóm claim được yêu cầu; nó không bảo đảm OP phải trả mọi claim trong nhóm. Consent và chính sách của OP có thể giới hạn dữ liệu. Client nên chỉ yêu cầu những thông tin cần cho chức năng của ứng dụng.

Client thường gọi UserInfo bằng HTTP GET và gửi access token trong header `Authorization`:

```http
GET /userinfo HTTP/1.1
Host: id.example.com
Authorization: Bearer ACCESS_TOKEN
Accept: application/json
```

Phản hồi có thể là JSON chứa các claim:

```json
{
  "sub": "user-2481",
  "name": "Nguyen An",
  "given_name": "An",
  "email": "an@example.com",
  "email_verified": true
}
```

Các giá trị trên chỉ là dữ liệu giả định. Claim `sub` là định danh chủ thể do OP cấp và là claim bắt buộc trong phản hồi UserInfo phù hợp OIDC. Nếu client đã nhận ID token, client phải so sánh `sub` trong phản hồi UserInfo với `sub` trong ID token. Nếu hai giá trị không khớp, client phải từ chối sử dụng phản hồi vì dữ liệu có thể không thuộc cùng người dùng hoặc cùng issuer.

UserInfo không thay thế việc xác minh ID token. Client vẫn phải xác minh chữ ký, issuer, audience, thời hạn và các claim cần thiết của ID token trước khi tạo phiên đăng nhập. Access token được gửi đến UserInfo; ID token không phải bearer credential để gọi endpoint này. Không đưa access token vào query string vì URL có thể bị ghi vào log, lịch sử trình duyệt hoặc hệ thống phân tích.

Một access token có thể là opaque token hoặc JWT; client không nên tự giải mã rồi suy luận quyền từ nội dung token nếu giao thức không quy định điều đó. Client cần gửi token qua TLS, xử lý lỗi `401`/`403` phù hợp và không ghi token vào log. Nếu access token hết hạn hoặc bị thu hồi, OP có thể từ chối yêu cầu UserInfo.

## 3. Introspection endpoint: kiểm tra trạng thái access token

Token introspection được định nghĩa trong RFC 7662. Resource server gửi token đến introspection endpoint của authorization server để hỏi token có đang active hay không và nhận thêm metadata nếu được phép. Cách này hữu ích với opaque token vì resource server không thể tự xác minh nội dung token bằng chữ ký.

Introspection endpoint là endpoint được bảo vệ. Thành phần gọi thường là resource server hoặc một hệ thống được ủy quyền; nó phải xác thực theo phương thức mà authorization server yêu cầu. Không nên công khai endpoint để bất kỳ người dùng nào cũng có thể gửi token và dò trạng thái. Khi resource server gọi, yêu cầu thường được gửi bằng HTTP POST với dữ liệu form:

```http
POST /introspect HTTP/1.1
Host: id.example.com
Authorization: Basic BASE64_RESOURCE_SERVER_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

token=ACCESS_TOKEN&token_type_hint=access_token
```

Phương thức xác thực trong ví dụ chỉ minh họa. Resource server phải dùng phương thức đã đăng ký và được authorization server hỗ trợ; không tự giả định mọi hệ thống đều dùng HTTP Basic. Không đưa token vào URL hoặc ghi request chứa token vào log.

Một phản hồi active có thể có dạng:

```json
{
  "active": true,
  "scope": "orders.read profile",
  "client_id": "orders-web",
  "sub": "user-2481",
  "aud": "orders-api",
  "iss": "https://id.example.com",
  "exp": 1796400000,
  "iat": 1796396400,
  "token_type": "Bearer"
}
```

Nếu token không hợp lệ, đã hết hạn, đã bị thu hồi hoặc không được authorization server nhận diện, phản hồi thường cho biết `active: false`. Các trường bổ sung có thể xuất hiện tùy loại token và chính sách công bố. Resource server không được giả định mọi trường luôn có mặt.

`active: true` chỉ cho biết authorization server xem token còn active tại thời điểm introspection. Resource server vẫn phải kiểm tra token có dành cho API của mình hay không, scope có đủ cho endpoint không, chủ thể có quyền trên đối tượng cụ thể không và các chính sách truy cập khác có được đáp ứng không. Ví dụ, token active nhưng chỉ có `orders.read` không thể dùng để thực hiện thao tác xóa đơn hàng.

Introspection thường được dùng với opaque token hoặc khi resource server cần trạng thái mới nhất từ authorization server. Với JWT có chữ ký, resource server có thể xác minh cục bộ bằng khóa công khai lấy từ `jwks_uri`, nhưng cách này khó phản ánh thu hồi ngay lập tức nếu không có cơ chế trạng thái bổ sung. Có thể cache kết quả introspection để giảm tải, song cache càng lâu thì thay đổi trạng thái token càng chậm được phản ánh. Thời gian cache phải cân bằng giữa hiệu năng và yêu cầu thu hồi nhanh.

## 4. Revocation endpoint: yêu cầu thu hồi token

Revocation endpoint được định nghĩa trong RFC 7009. OAuth client dùng endpoint này để yêu cầu authorization server vô hiệu hóa token đã cấp, thường là refresh token hoặc access token. Thu hồi hữu ích khi người dùng đăng xuất, hủy kết nối một ứng dụng, quản trị viên phát hiện credential bị lộ hoặc ứng dụng muốn kết thúc quyền truy cập đã cấp.

Yêu cầu revocation thường dùng HTTP POST với token trong phần thân:

```http
POST /revoke HTTP/1.1
Host: id.example.com
Authorization: Basic BASE64_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

token=REFRESH_TOKEN&token_type_hint=refresh_token
```

Confidential client cần xác thực theo phương thức đã đăng ký. Public client không thể dùng client secret nhúng; khi không xác thực client, yêu cầu cần định danh client theo quy tắc của RFC 7009 và cấu hình của authorization server. `token_type_hint` chỉ là gợi ý loại token để server xử lý hiệu quả hơn, không thay thế việc xác định token thực tế.

Theo RFC 7009, endpoint thường trả phản hồi thành công ngay cả khi token được gửi không hợp lệ hoặc đã bị thu hồi. Hành vi này giúp tránh tiết lộ cho bên gọi biết một token cụ thể có tồn tại hay không. Vì vậy, client không nên diễn giải phản hồi thành công là bằng chứng rằng một token hợp lệ đã bị thu hồi lần đầu; client nên xóa bản sao token cục bộ và cập nhật trạng thái phiên theo chính sách.

Việc thu hồi refresh token ngăn client tiếp tục dùng refresh token đó để xin access token mới. Theo RFC 7009, khi thu hồi refresh token, authorization server SHOULD vô hiệu hóa cả các access token được cấp dựa trên cùng authorization grant; khi thu hồi access token, server MAY vô hiệu hóa refresh token liên quan. Cách thực hiện và thời điểm hiệu lực cần được kiểm chứng theo chính sách của nhà cung cấp. Nếu dùng refresh token rotation, việc phát hiện token cũ bị sử dụng lại có thể khiến authorization server thu hồi cả nhóm token liên quan.

Thu hồi và hết hạn là hai cơ chế khác nhau. Hết hạn là trạng thái token không còn hợp lệ sau thời điểm `exp`; thu hồi là hành động chủ động làm token không còn được chấp nhận trước hoặc tại thời điểm hết hạn. Với JWT tự chứa được resource server xác minh ngoại tuyến, token đã bị thu hồi có thể vẫn được chấp nhận cho đến khi hết hạn nếu resource server không kiểm tra trạng thái hoặc không nhận tín hiệu thu hồi. Vì vậy, hệ thống cần chọn thời hạn access token, introspection, denylist, sự kiện thu hồi hoặc cơ chế khác phù hợp với mức độ nhạy cảm.

## 5. End-session endpoint: đăng xuất khỏi phiên tại OpenID Provider

End-session endpoint là endpoint OP công bố để relying party (RP), tức ứng dụng OIDC, khởi tạo quy trình đăng xuất theo đặc tả OpenID Connect RP-Initiated Logout. Endpoint này thường được công bố trong metadata với tên `end_session_endpoint`; không phải OP nào cũng triển khai hoặc công bố chức năng này.

Khi người dùng chọn đăng xuất, RP có thể chuyển trình duyệt đến end-session endpoint với các tham số phù hợp. Những tham số thường gặp gồm:

- `id_token_hint`: ID token đã nhận trước đó, giúp OP nhận biết phiên hoặc người dùng liên quan. Đây là tham số được khuyến nghị trong đặc tả RP-Initiated Logout.
- `post_logout_redirect_uri`: URI mà OP có thể chuyển người dùng về sau khi đăng xuất. URI này cần được đăng ký và so khớp với cấu hình của client.
- `state`: giá trị ngẫu nhiên để RP liên kết phản hồi sau đăng xuất với yêu cầu đã khởi tạo.
- `client_id`: có thể được dùng trong trường hợp phù hợp theo đặc tả, chẳng hạn khi không gửi `id_token_hint` và OP cần xác định client.

Ví dụ URL minh họa:

```text
https://id.example.com/logout?
  id_token_hint=ID_TOKEN&
  post_logout_redirect_uri=https%3A%2F%2Fapp.example.com%2Flogged-out&
  state=RANDOM_LOGOUT_STATE
```

Đây là ví dụ khái niệm; ứng dụng phải tạo URL theo metadata và quy tắc mã hóa tham số. Không cho phép redirect đến URI tùy ý do người dùng gửi vào. Sau khi quay lại, RP cần kiểm tra `state` nếu đã gửi và chỉ chấp nhận redirect URI đã đăng ký.

Đăng xuất có nhiều phạm vi khác nhau:

1. **Đăng xuất khỏi ứng dụng (RP):** ứng dụng xóa phiên cục bộ, cookie phiên và dữ liệu xác thực gắn với người dùng.
2. **Đăng xuất khỏi OP:** end-session endpoint yêu cầu OP kết thúc phiên đăng nhập SSO theo chính sách của OP. Việc OP có cần xác nhận người dùng hoặc áp dụng điều kiện bổ sung hay không tùy triển khai.
3. **Thu hồi token:** client gọi revocation endpoint để yêu cầu token không còn được chấp nhận. Đây là thao tác riêng, không tự động xảy ra chỉ vì trình duyệt đã rời khỏi trang ứng dụng hoặc OP đã kết thúc phiên SSO.

Do đó, RP nên xóa phiên cục bộ ngay khi xử lý yêu cầu đăng xuất, đồng thời khởi tạo đăng xuất tại OP nếu cần. Nếu ứng dụng cần ngăn access token hoặc refresh token tiếp tục được dùng, cần thực hiện revocation theo chính sách. Front-Channel Logout và Back-Channel Logout là các cơ chế phối hợp đăng xuất giữa OP và nhiều RP; chúng liên quan đến quản lý phiên nhưng là các đặc tả riêng, không nên đồng nhất với việc gọi end-session endpoint.

## 6. Các endpoint phối hợp trong một kịch bản thực tế

Giả sử người dùng đăng nhập vào ứng dụng đặt hàng bằng OIDC. Ứng dụng nhận ID token và access token. Sau đó:

1. Ứng dụng xác minh ID token và có thể gọi UserInfo để lấy thêm claim được cho phép.
2. Ứng dụng gửi access token đến Orders API.
3. Orders API gọi introspection endpoint nếu cần xác minh trạng thái token tại authorization server; sau đó vẫn kiểm tra audience, scope và quyền trên đơn hàng.
4. Khi người dùng ngắt kết nối ứng dụng hoặc quản trị viên yêu cầu kết thúc quyền truy cập, client gọi revocation endpoint cho refresh token và/hoặc access token theo chính sách.
5. Khi người dùng đăng xuất, ứng dụng xóa phiên cục bộ và có thể chuyển trình duyệt đến end-session endpoint để kết thúc phiên tại OP.

Sơ đồ dưới đây thể hiện các bên gọi endpoint. Tùy hệ thống, một số bước có thể không cần thiết hoặc được thực hiện bởi thành phần backend thay cho trình duyệt.

```mermaid
sequenceDiagram
    participant RP as OIDC Client / RP
    participant OP as OpenID Provider
    participant API as Resource Server
    RP->>OP: Đọc metadata discovery
    OP-->>RP: userinfo, revocation, end_session và issuer
    RP->>OP: UserInfo với access token
    OP-->>RP: Claim người dùng, gồm sub
    RP->>API: Gọi API với access token
    API->>OP: Introspection token (nếu áp dụng)
    OP-->>API: active và metadata token
    API-->>RP: Kết quả API sau khi kiểm tra quyền
    RP->>OP: Revocation refresh/access token (khi cần)
    OP-->>RP: Phản hồi revocation
    RP->>OP: Chuyển trình duyệt đến end-session endpoint
    OP-->>RP: Kết thúc luồng đăng xuất / redirect đã đăng ký
```

Điểm quan trọng là introspection và revocation có hướng gọi khác nhau: resource server hỏi trạng thái token; client yêu cầu thu hồi token. UserInfo trả dữ liệu người dùng cho client; end-session endpoint phối hợp đăng xuất phiên tại OP.

## 7. Rủi ro bảo mật và lỗi triển khai thường gặp

- **Dùng sai loại token:** gửi ID token đến UserInfo hoặc resource server thay cho access token. Hãy dùng access token cho protected resource và ID token cho client xác minh kết quả xác thực.
- **Bỏ qua `sub` trong UserInfo:** dữ liệu có thể không khớp người dùng trong ID token. Hãy so sánh hai giá trị `sub` và từ chối phản hồi không khớp.
- **Tin `active: true` mà không kiểm tra quyền:** token có thể active nhưng sai audience hoặc thiếu scope. Resource server vẫn phải kiểm tra token dành cho API và quyền trên tài nguyên cụ thể.
- **Công khai introspection endpoint:** kẻ tấn công có thể dò trạng thái token hoặc làm tăng tải. Hãy yêu cầu xác thực resource server, giới hạn quyền gọi và theo dõi truy cập.
- **Ghi token vào log hoặc URL:** token có thể bị thu thập qua log proxy, lịch sử trình duyệt, hệ thống giám sát hoặc referrer. Hãy gửi token trong header/body qua TLS và che dữ liệu nhạy cảm khi log.
- **Giả định revocation lập tức tác động đến mọi API:** resource server có thể cache kết quả hoặc tự xác minh JWT ngoại tuyến. Hãy thiết kế TTL, introspection hoặc cơ chế trạng thái phù hợp yêu cầu thu hồi.
- **Coi đăng xuất OP là thu hồi token:** kết thúc SSO session không nhất thiết làm token đã cấp mất hiệu lực. Hãy xử lý phiên RP, phiên OP và vòng đời token riêng biệt.
- **Cho phép post-logout redirect tùy ý:** kẻ tấn công có thể lợi dụng chuyển hướng để đưa người dùng đến trang giả mạo. Hãy đăng ký và so khớp redirect URI chính xác.
- **Tin metadata từ issuer không đáng tin:** ứng dụng có thể gọi endpoint do kẻ tấn công kiểm soát. Hãy xác minh issuer và giới hạn nguồn metadata.

## 8. Checklist vận hành endpoint

Trước khi đưa tích hợp vào môi trường thật, hãy kiểm tra:

1. Issuer và metadata được lấy từ nguồn tin cậy qua HTTPS, và `issuer` khớp chính xác với cấu hình mong đợi.
2. Client gọi UserInfo bằng access token; xác minh ID token trước khi tạo phiên và so sánh `sub` của UserInfo với `sub` của ID token.
3. Resource server xác thực khi gọi introspection, kiểm tra `active`, issuer, audience, thời hạn và scope; thời gian cache phù hợp yêu cầu thu hồi.
4. Client gọi revocation endpoint bằng phương thức xác thực phù hợp với loại client; token được xóa khỏi kho cục bộ sau khi xử lý yêu cầu.
5. Ứng dụng phân biệt thu hồi refresh token, thu hồi access token, hết hạn token và kết thúc phiên SSO.
6. RP xóa phiên cục bộ, kiểm tra `state` và chỉ dùng `post_logout_redirect_uri` đã đăng ký khi gọi end-session endpoint.
7. Token, credential và dữ liệu nhạy cảm không xuất hiện trong URL, log, telemetry hoặc báo cáo lỗi.
8. Hệ thống có phương án xử lý khi endpoint không khả dụng, metadata thay đổi, khóa được luân chuyển hoặc authorization server trả lỗi.

Khi nắm rõ endpoint nào phục vụ dữ liệu người dùng, endpoint nào xác minh trạng thái token, endpoint nào thu hồi quyền và endpoint nào kết thúc phiên tại OP, nhóm phát triển có thể xây dựng quy trình đăng nhập, gọi API, ngắt kết nối và đăng xuất nhất quán trên ứng dụng web, mobile và các dịch vụ.
