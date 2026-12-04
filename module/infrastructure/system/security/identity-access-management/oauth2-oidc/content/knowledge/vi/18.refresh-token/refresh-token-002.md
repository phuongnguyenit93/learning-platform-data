# Refresh Token Grant và phạm vi quyền được giữ lại

Refresh Token Grant cho phép OAuth client yêu cầu access token mới khi access token hiện tại hết hạn hoặc sắp hết hạn mà không cần người dùng thực hiện lại toàn bộ luồng đăng nhập. Refresh token được authorization server cấp trong một grant trước đó và đại diện cho quyền tiếp tục xin token trong phạm vi đã được chấp thuận. Nó không phải bằng chứng rằng người dùng đang hoạt động, không phải access token để gọi API và không tự cấp thêm quyền mới.

Điểm cần hiểu rõ là phạm vi quyền được giữ lại khi refresh. Theo OAuth 2.0, nếu client không gửi tham số `scope` trong refresh request, authorization server xử lý yêu cầu theo scope ban đầu đã được resource owner cấp. Nếu client gửi `scope`, phạm vi yêu cầu không được vượt quá phạm vi đã cấp trước đó; client có thể yêu cầu phạm vi hẹp hơn. Muốn có quyền mới, client phải thực hiện một authorization request mới theo chính sách consent và authorization của provider.

## 1. Refresh token thuộc grant đã được cấp

Trong Authorization Code Flow, sau khi người dùng xác thực và chấp thuận, authorization server có thể cấp access token và refresh token. Access token được gửi đến resource server để truy cập API; refresh token được gửi đến token endpoint để xin access token mới.

Các thành phần có vai trò khác nhau:

| Thành phần | Mục đích | Nơi sử dụng |
|---|---|---|
| Access token | Trình bày quyền truy cập tài nguyên trong audience và scope được cấp. | Resource server/API. |
| Refresh token | Xin access token mới trong phạm vi grant còn hiệu lực. | Authorization server/token endpoint. |
| `scope` | Mô tả phạm vi quyền mà client yêu cầu hoặc token được cấp. | Authorization request, token request/response và chính sách API. |
| Consent/grant | Ghi nhận quyền đã được người dùng hoặc tổ chức chấp thuận theo chính sách. | Authorization server và quy trình quản lý quyền. |

Refresh token thường gắn với client và grant đã phát hành nó. Authorization server có thể ràng buộc token với client, người dùng, thiết bị, resource hoặc chính sách nội bộ. Client phải gửi refresh token đến đúng token endpoint của issuer đã cấp; không gửi refresh token đến API/resource server.

Việc có refresh token không có nghĩa client được quyền tùy ý xin bất kỳ scope nào. Authorization server vẫn phải kiểm tra tính hợp lệ của token, client, grant, trạng thái consent và các chính sách hiện hành trước khi phát hành token mới.

## 2. Gửi Refresh Token Grant request

Client gửi HTTP POST đến token endpoint với `grant_type=refresh_token` và refresh token đã được cấp:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_ENCODED_CLIENT_CREDENTIALS

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN_VALUE
```

Confidential client phải xác thực theo phương thức đã đăng ký, ví dụ `client_secret_basic`, `private_key_jwt` hoặc mTLS. Public client không gửi client secret nhúng trong ứng dụng; authorization server xác định client theo cơ chế dành cho public client và áp dụng các biện pháp bảo vệ refresh token phù hợp.

Client có thể gửi thêm `scope` nếu muốn yêu cầu access token mới với phạm vi hẹp hơn:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN_VALUE&
scope=orders.read
```

Ví dụ này chỉ hợp lệ nếu `orders.read` nằm trong phạm vi quyền đã được cấp cho grant ban đầu. Việc gửi scope không phải cách xin thêm quyền mới. Nếu authorization server không chấp nhận phạm vi yêu cầu, nó có thể trả lỗi `invalid_scope`.

Mọi token request phải đi qua TLS. Refresh token là credential có giá trị cao; không đặt nó trong URL, không ghi vào log, không đưa vào command history hoặc dữ liệu telemetry.

## 3. Quy tắc giữ lại và thu hẹp scope

RFC 6749 quy định cách diễn giải scope trong Refresh Token Grant:

- Nếu client **không gửi `scope`**, authorization server coi yêu cầu là sử dụng scope ban đầu đã được resource owner cấp.
- Nếu client **có gửi `scope`**, scope yêu cầu không được bao gồm quyền nằm ngoài scope đã được cấp trước đó.
- Client có thể yêu cầu tập scope hẹp hơn để access token mới có ít quyền hơn.
- Authorization server không được xem refresh request là cơ hội tự động tăng quyền vượt quá grant ban đầu.

Ví dụ grant ban đầu được cấp:

```text
openid profile email orders.read orders.write
```

Các trường hợp:

| Refresh request | Kết quả theo phạm vi quyền |
|---|---|
| Không gửi `scope` | Yêu cầu tiếp tục dùng scope ban đầu của grant. |
| `scope=orders.read` | Yêu cầu hẹp hơn; có thể được cấp nếu grant và chính sách vẫn cho phép. |
| `scope=openid orders.read` | Yêu cầu một tập con của scope ban đầu. |
| `scope=orders.read payments.write` | Không hợp lệ nếu `payments.write` chưa được cấp trong grant; authorization server phải từ chối phạm vi vượt quyền. |

Việc scope nằm trong grant ban đầu không buộc authorization server phải luôn cấp lại toàn bộ scope đó. Provider vẫn có thể áp dụng chính sách mới, trạng thái consent, giới hạn tenant, trạng thái tài khoản hoặc resource policy. Quy tắc refresh đặt ra giới hạn trên: client không thể dùng refresh token để vượt phạm vi đã được cấp; provider vẫn có thể từ chối hoặc cấp ít hơn khi chính sách cho phép.

### Phân biệt scope ban đầu, scope yêu cầu và scope thực tế

| Khái niệm | Ý nghĩa |
|---|---|
| Original granted scope | Phạm vi quyền đã được resource owner cấp cho grant ban đầu. |
| Requested refresh scope | Scope client gửi trong refresh request; có thể bỏ trống hoặc yêu cầu hẹp hơn. |
| Issued token scope | Scope thực tế gắn với access token mới, theo phản hồi và chính sách authorization server. |

Theo RFC 6749, nếu scope được cấp trong token response khác scope yêu cầu, authorization server phải trả trường `scope` để thông báo phạm vi thực tế. Nếu scope được cấp giống hệt scope yêu cầu, trường này có thể được lược bỏ. Khi client không gửi scope, cần diễn giải phản hồi theo quy tắc refresh và grant đã biết; không tự suy luận rằng một trường `scope` vắng mặt đồng nghĩa không có quyền.

Client nên lưu và sử dụng phạm vi thực tế của token theo hợp đồng API/provider. Không dùng danh sách scope trong cấu hình ứng dụng làm bằng chứng rằng access token hiện tại có quyền đó.

## 4. Ví dụ phản hồi thành công và scope thực tế

Một phản hồi refresh thành công có thể như sau:

```json
{
  "access_token": "NEW_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "orders.read"
}
```

Trong ví dụ, client đã yêu cầu `orders.read` và authorization server phát hành access token với scope đó. Phản hồi có thể chứa `refresh_token` mới nếu server thực hiện rotation hoặc chính sách cấp lại token yêu cầu.

Ví dụ khi server cấp lại refresh token:

```json
{
  "access_token": "NEW_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "ROTATED_REFRESH_TOKEN",
  "scope": "openid profile orders.read"
}
```

Khi refresh token mới được trả về theo rotation, client phải thay thế token cũ theo quy tắc của provider. Không tiếp tục dùng refresh token cũ sau khi server đã xoay vòng và vô hiệu hóa nó. Client cần xử lý việc lưu token mới nguyên tử để tránh mất token trong trường hợp tiến trình bị dừng giữa chừng.

Nếu server trả scope ít hơn mong đợi, client cần xác định chức năng nào còn hoạt động. Không được tiếp tục gọi API yêu cầu scope đã mất với giả định rằng token mới kế thừa toàn bộ quyền cũ. Resource server vẫn là nơi thực thi authorization dựa trên token thực tế.

## 5. Muốn có quyền mới phải thực hiện authorization mới

Giả sử ứng dụng ban đầu chỉ được cấp:

```text
openid profile orders.read
```

Sau đó sản phẩm bổ sung tính năng sửa đơn hàng cần `orders.write`. Client không được gửi refresh request với:

```text
scope=openid profile orders.read orders.write
```

để tự mở rộng quyền. `orders.write` chưa thuộc grant ban đầu nên refresh request không thể dùng để xin quyền đó.

Thay vào đó, client khởi tạo authorization request mới theo Authorization Code Flow, yêu cầu scope bổ sung và để authorization server áp dụng consent/chính sách. Người dùng hoặc quản trị viên có thể chấp thuận, từ chối hoặc chỉ cấp một phần. Sau khi grant được cập nhật, authorization server mới có thể cấp token có quyền mới.

Luồng khái niệm:

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant U as User
    participant API as Resource Server
    C->>AS: Refresh request (refresh_token, optional narrower scope)
    AS->>AS: Validate token, client, grant and scope boundary
    alt Scope nằm trong grant và chính sách cho phép
        AS-->>C: New access token with effective scope
        C->>API: API request with new access token
        API->>API: Enforce audience, scope and resource policy
    else Scope vượt grant
        AS-->>C: invalid_scope
    end
    Note over C,U: Muốn thêm quyền mới, client khởi tạo authorization request mới
    C->>AS: New authorization request with additional scope
    AS->>U: Authenticate/consent as required
    U->>AS: Approve or deny
    AS-->>C: New authorization result / updated grant
```

Authorization request mới có thể dùng `state`, PKCE và OIDC `nonce` khi có yêu cầu xác thực. Không nên tự động lặp yêu cầu mới để gây áp lực cho người dùng nếu họ đã từ chối scope trước đó.

## 6. Scope được giữ lại không đồng nghĩa dữ liệu claim luôn có mặt

Trong OIDC, scope có thể đại diện cho nhóm claim như `profile`, `email`, `address` hoặc `phone`. Tuy nhiên, scope được giữ lại không bảo đảm mọi claim trong nhóm sẽ có mặt trong ID token hoặc UserInfo response.

Ví dụ grant ban đầu có:

```text
openid profile email
```

Sau refresh, token hoặc UserInfo có thể không chứa `email` nếu hồ sơ không có email, provider không được phép phát hành hoặc chính sách hiện tại hạn chế dữ liệu. `email_verified` cũng có thể là `false`. Client phải kiểm tra claim thực tế, không tự điền dữ liệu giả hoặc suy luận rằng scope `email` đồng nghĩa email đã được xác minh.

Đối với scope API, quyền truy cập được thực thi tại resource server theo audience, scope và chính sách nghiệp vụ. Đối với scope OIDC, claim được phát hành theo đặc tả và chính sách OP. Không nhầm quyền API với dữ liệu hồ sơ người dùng.

Refresh token cũng không phải bằng chứng xác thực mới của người dùng. Nếu cần biết người dùng vừa xác thực gần đây hoặc cần mức xác thực cao hơn, client phải sử dụng cơ chế OIDC phù hợp như `max_age`, kiểm tra `auth_time` hoặc yêu cầu xác thực lại; refresh thành công không thay thế bước đó.

## 7. Bảo mật refresh token và rotation

Refresh token có thể sống lâu hơn access token và cho phép xin token mới, vì vậy cần được bảo vệ nghiêm ngặt.

- **Lưu trữ an toàn:** backend lưu trong kho bí mật được kiểm soát; mobile dùng secure storage của hệ điều hành; SPA cân nhắc BFF để token không phải nằm trong JavaScript runtime.
- **Giới hạn phạm vi:** chỉ xin và lưu scope cần thiết; dùng refresh request scope hẹp hơn khi chức năng không cần toàn bộ quyền cũ.
- **Rotation:** authorization server có thể cấp refresh token mới mỗi lần sử dụng và vô hiệu hóa token cũ.
- **Reuse detection:** nếu token cũ đã bị thay thế nhưng xuất hiện lại, server có thể phát hiện replay và thu hồi token family hoặc grant liên quan theo chính sách.
- **Sender constraint:** với public client, RFC 9700 khuyến nghị refresh token phải được ràng buộc với người gửi bằng cơ chế như DPoP hoặc mTLS, hoặc dùng rotation với phát hiện replay phù hợp.
- **Expiration và revocation:** refresh token cần có giới hạn thời gian, chính sách không hoạt động và khả năng thu hồi khi người dùng đăng xuất, thu hồi consent hoặc thiết bị bị mất.
- **Không ghi log:** không ghi refresh token vào log, trace, crash report, analytics, URL hoặc shell history.

Khi nhiều request đồng thời cùng refresh một token có rotation, một request có thể làm token cũ mất hiệu lực trong khi request khác vẫn đang dùng nó. Client nên điều phối refresh theo từng grant/session, tránh nhiều lần refresh song song và lưu token mới một cách nguyên tử. Nếu phát hiện reuse hoặc trạng thái token không còn rõ ràng, cần xử lý theo chính sách an toàn, có thể yêu cầu người dùng xác thực lại.

## 8. Xử lý lỗi và thay đổi trạng thái grant

Một refresh request có thể thất bại vì nhiều lý do:

| Lỗi/tình huống | Ý nghĩa thường gặp | Cách client xử lý |
|---|---|---|
| `invalid_grant` | Refresh token hết hạn, bị thu hồi, không hợp lệ, không còn gắn với grant hoặc bị reuse theo chính sách. | Dừng refresh, xóa token không còn hợp lệ và yêu cầu authorization/đăng nhập lại khi phù hợp. |
| `invalid_scope` | Scope yêu cầu không hợp lệ hoặc vượt phạm vi được cấp. | Không retry cùng scope; dùng scope được phép hoặc thực hiện authorization request mới để xin quyền bổ sung. |
| `invalid_client` | Client authentication thất bại hoặc client không được nhận diện. | Kiểm tra credential/configuration phía client; không lặp vô hạn. |
| `temporarily_unavailable` hoặc lỗi mạng | Authorization server tạm thời không sẵn sàng hoặc kết nối gặp sự cố. | Retry có backoff, giới hạn số lần và không làm lộ refresh token. |
| Người dùng thu hồi consent/grant | Authorization server không còn cho phép cấp token theo grant cũ. | Dừng refresh và yêu cầu người dùng cấp quyền lại nếu chức năng cần. |

Client không nên biến mọi lỗi refresh thành yêu cầu đăng nhập lặp lại ngay lập tức. Lỗi tạm thời cần retry có giới hạn; lỗi credential/grant cần kết thúc luồng cũ. Không được tiếp tục dùng access token hết hạn chỉ vì refresh thất bại.

Khi scope thực tế bị thu hẹp, client cần cập nhật trạng thái quyền và giao diện. Ví dụ, nếu `orders.write` không còn trong token, ẩn hoặc vô hiệu hóa chức năng ghi và giải thích quyền cần thiết nếu người dùng muốn kích hoạt lại. Resource server vẫn phải từ chối request không đủ quyền, kể cả khi giao diện chưa cập nhật.

## 9. Áp dụng cho backend, SPA, mobile và dịch vụ

### Website có backend/BFF

Backend giữ refresh token và gọi token endpoint. Nó lưu scope grant ban đầu cùng thông tin scope thực tế của access token mới. Khi refresh, backend không được tự thêm scope; nếu tính năng cần quyền mới, nó khởi tạo authorization flow tương tác. Token được giữ phía máy chủ và không gửi refresh token xuống trình duyệt.

### SPA

SPA là public client và không có client secret an toàn. Nếu trực tiếp quản lý refresh token, cần theo hướng dẫn bảo mật hiện đại cho public client: rotation với reuse detection hoặc sender-constrained token, lưu trữ hạn chế và xử lý XSS. BFF là lựa chọn để giữ refresh token phía server. Scope yêu cầu khi refresh phải nằm trong grant ban đầu.

### Mobile/desktop

Ứng dụng native lưu refresh token trong secure storage do hệ điều hành cung cấp khi có thể. Refresh token không được ghi vào backup/log không bảo vệ. Nếu người dùng gỡ thiết bị, đăng xuất hoặc thiết bị bị mất, ứng dụng cần xóa token cục bộ và thực hiện revocation khi có thể. Việc refresh nền không được xem là người dùng đã tái xác thực.

### Dịch vụ và workload

Dịch vụ máy-máy nên cân nhắc client credentials hoặc workload identity thay vì dùng refresh token gắn với một người dùng nếu không có nhu cầu truy cập thay mặt người dùng. Nếu tác vụ cần tiếp tục grant của người dùng, phải giới hạn scope, thời hạn, danh tính workload và audit. Không dùng refresh token của người dùng như credential dùng chung cho nhiều dịch vụ.

## 10. Checklist triển khai

Trước khi triển khai Refresh Token Grant, hãy xác nhận:

1. Refresh token chỉ được gửi đến token endpoint của authorization server đã cấp nó qua TLS.
2. Client hiểu refresh token gắn với grant và client; không coi token là access token hoặc bằng chứng người dùng đang hiện diện.
3. Nếu không gửi `scope`, client hiểu yêu cầu theo scope ban đầu đã được cấp.
4. Nếu gửi `scope`, client chỉ yêu cầu tập quyền bằng hoặc hẹp hơn grant; không dùng refresh để tăng quyền.
5. Client đọc và sử dụng scope thực tế của access token mới; xử lý trường `scope` bị lược bỏ theo RFC 6749.
6. Muốn có scope mới, client khởi tạo authorization request mới và để OP xử lý consent/chính sách.
7. Claim OIDC được kiểm tra từ ID token/UserInfo thực tế; không giả định scope bảo đảm mọi claim có mặt hoặc đã được xác minh.
8. Refresh token được lưu an toàn, không xuất hiện trong URL, log, telemetry hoặc command history.
9. Có rotation/reuse detection hoặc sender-constraining phù hợp với loại client và hướng dẫn bảo mật hiện hành.
10. Các lần refresh đồng thời được điều phối để không gây race condition làm mất token mới.
11. `invalid_grant`, `invalid_scope`, `invalid_client` và lỗi tạm thời được xử lý khác nhau; retry có giới hạn.
12. Có quy trình hết hạn, logout, thu hồi consent/grant, mất thiết bị và xác thực lại.

Refresh Token Grant duy trì quyền trong giới hạn của grant đã được chấp thuận. Không gửi `scope` nghĩa là tiếp tục theo scope ban đầu; gửi `scope` chỉ cho phép yêu cầu tập quyền không vượt quá grant đó. Muốn mở rộng quyền, client phải thực hiện authorization request mới. Kết hợp quy tắc scope với bảo vệ refresh token, rotation, phát hiện replay và xử lý lỗi đúng cách giúp client duy trì truy cập API mà không âm thầm mở rộng quyền của người dùng.
