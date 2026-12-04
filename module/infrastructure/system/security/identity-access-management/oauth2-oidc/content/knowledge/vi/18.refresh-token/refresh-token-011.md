# Thu hồi, consent bị rút và tác động tới phiên ứng dụng

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Refresh token**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Refresh token cho phép client tiếp tục yêu cầu access token theo một authorization grant đã được cấp. Khi người dùng rút consent, grant hết hạn, tài khoản bị khóa hoặc phát hiện credential bị lộ, Authorization Server cần có khả năng thu hồi quyền sử dụng token. Ứng dụng cũng cần xử lý tác động đó đến phiên cục bộ của mình.

Ba hành động thường bị nhầm lẫn là:

- **Token revocation**: yêu cầu Authorization Server vô hiệu hóa token và có thể cả các token liên quan trong cùng grant.
- **Consent withdrawal**: người dùng rút lại quyền đã cho ứng dụng; OP/Authorization Server áp dụng chính sách để thu hồi grant hoặc quyền tương ứng.
- **Application logout**: RP kết thúc phiên cục bộ, xóa cookie/session và credential lưu tại client. Việc này không tự động đồng nghĩa token đã bị thu hồi hoặc phiên SSO tại OP đã kết thúc.

Các hành động có thể được phối hợp, nhưng không thay thế nhau. Sau bài học, người học có thể:

- Gửi yêu cầu thu hồi refresh token đến Revocation Endpoint đúng cách.
- Giải thích phạm vi thu hồi token và các token khác trong cùng grant.
- Phân biệt rút consent, thu hồi refresh token, đăng xuất RP và đăng xuất OP.
- Dự đoán tác động lên access token đã phát hành và phiên ứng dụng.
- Xử lý lỗi refresh sau khi grant bị thu hồi mà không lặp retry vô hạn.
- Thiết kế logout, xóa token, propagation và kiểm tra sau thu hồi phù hợp với web, mobile và dịch vụ.

## Revocation Endpoint và RFC 7009

OAuth 2.0 Token Revocation theo RFC 7009 định nghĩa endpoint để client yêu cầu Authorization Server thu hồi token. Endpoint được công bố qua metadata của Authorization Server khi hỗ trợ, thường bằng trường `revocation_endpoint` trong Authorization Server Metadata. Client nên lấy endpoint từ metadata của issuer đã tin cậy hoặc cấu hình được quản trị; không tự suy ra URL từ Token Endpoint.

Client gửi token cần thu hồi bằng HTTPS qua POST với `application/x-www-form-urlencoded`. Nếu client là confidential, nó xác thực theo phương thức client authentication đã đăng ký. Public client gửi `client_id` theo yêu cầu của server và không dùng secret giả.

Ví dụ yêu cầu thu hồi refresh token:

```http
POST /revoke HTTP/1.1
Host: identity.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=rt_opaque_value&token_type_hint=refresh_token
```

`token` là giá trị refresh token thực tế; ví dụ chỉ dùng placeholder. `token_type_hint` giúp Authorization Server biết loại token client đang gửi. Đây là hint, không phải bằng chứng để server bỏ qua việc xác định token.

Ví dụ response thành công:

```http
HTTP/1.1 200 OK
Content-Length: 0
```

Theo RFC 7009, nếu token đã bị thu hồi hoặc token không hợp lệ, endpoint vẫn thường trả HTTP 200 để tránh làm lộ trạng thái token. Vì vậy, HTTP 200 có nghĩa yêu cầu đã được xử lý theo giao thức; client không thể suy ra token ban đầu chắc chắn còn hiệu lực trước request.

### Phạm vi thu hồi token

Khi refresh token bị thu hồi, Authorization Server cần ngăn việc dùng token đó để lấy access token mới. RFC 7009 cũng khuyến nghị Authorization Server vô hiệu hóa các access token được cấp từ cùng authorization grant khi thu hồi refresh token, nếu server hỗ trợ việc đó. Tương tự, khi access token bị thu hồi, server nên vô hiệu hóa refresh token liên quan cùng grant.

Phạm vi và tốc độ vô hiệu hóa phụ thuộc triển khai. Client không nên giả định mọi access token đã phát hành lập tức bị vô hiệu hóa ở mọi resource server. Cần xem xét cách API kiểm tra token, cache và cơ chế truyền trạng thái thu hồi.

## Consent withdrawal khác với logout

Consent là quyết định cho phép client truy cập dữ liệu hoặc thực hiện hành động trong phạm vi nhất định. Khi người dùng rút consent, OP/Authorization Server có thể thu hồi grant hoặc token gắn với consent đó. Nhưng trạng thái phiên RP và OP là các trạng thái riêng.

| Hành động | Điều được thay đổi | Điều không tự động được bảo đảm |
|---|---|---|
| Thu hồi refresh token | Token đó không còn dùng để refresh | Phiên cookie tại RP không nhất thiết tự biến mất. |
| Rút consent tại OP | Quyền/grant được người dùng cấp có thể bị thu hồi theo policy | Mọi access token đã phát hành không nhất thiết bị chặn tức thời ở API tự xác minh JWT. |
| RP logout | Phiên cục bộ của ứng dụng kết thúc | Grant, refresh token và phiên SSO tại OP không tự động bị thu hồi. |
| OP logout | Phiên SSO tại OP kết thúc theo cơ chế OIDC logout | Mọi phiên RP ở mọi ứng dụng không tự động đóng nếu không có cơ chế phối hợp logout. |

Người dùng có thể rút consent trong trang quản lý ứng dụng của OP mà không mở lại RP. RP thường không nhận được một callback tức thời trong mọi cấu hình. Ứng dụng cần xử lý khi token refresh bị từ chối, khi nhận được sự kiện logout/revocation được hỗ trợ, hoặc khi kiểm tra trạng thái grant theo cơ chế của hệ thống.

### Khi consent bị rút

Một chuỗi hành vi phù hợp thường là:

1. OP ghi nhận việc người dùng rút consent và áp dụng chính sách thu hồi grant/token tương ứng.
2. Các lần refresh tiếp theo bị từ chối, thường với lỗi `invalid_grant` hoặc phản hồi phù hợp theo giao thức/provider.
3. RP đánh dấu authorization grant không còn dùng được, ngừng tác vụ nền và xóa refresh token liên quan.
4. RP quyết định theo policy có cần kết thúc phiên ứng dụng cục bộ hay chỉ vô hiệu hóa chức năng cần consent đó.
5. Nếu người dùng muốn dùng lại tính năng, RP bắt đầu authorization flow mới để xin quyền và consent lại.

Không được âm thầm tiếp tục truy cập bằng token cũ sau khi biết consent đã bị rút. Cũng không nên diễn giải một lỗi mạng tạm thời là consent đã bị rút; phân loại lỗi trước khi thay đổi trạng thái tài khoản.

## Tác động đến access token đã phát hành

Thu hồi refresh token chắc chắn ngăn việc sử dụng chính refresh token đã thu hồi để làm mới theo trạng thái của Authorization Server. Tác động đến access token phụ thuộc cách resource server xác minh token.

| Cách API kiểm tra access token | Tác động có thể xảy ra sau khi grant bị thu hồi |
|---|---|
| JWT tự xác minh chữ ký và claim offline | JWT có thể tiếp tục được chấp nhận đến `exp` nếu API không kiểm tra trạng thái thu hồi bổ sung. |
| Opaque token qua introspection | Authorization Server có thể trả `active=false` sau khi token bị thu hồi; hiệu lực phụ thuộc cache và tần suất introspection. |
| JWT kết hợp denylist hoặc trạng thái principal/grant | API có thể từ chối token trước `exp` nếu thông tin thu hồi được truyền và kiểm tra kịp thời. |
| Sender-constrained token | API còn kiểm tra bằng chứng sở hữu khóa/chứng thư; điều này giảm replay nhưng không tự thay thế kiểm tra grant/revocation. |

Vì vậy, thu hồi ở Authorization Server và chặn token tại resource server là hai phần của cùng một thiết kế. Hệ thống rủi ro cao có thể dùng access token ngắn hạn, introspection, denylist, event propagation hoặc kiểm tra trạng thái grant. Cache cần có TTL phù hợp với thời gian thu hồi tối đa mà nghiệp vụ chấp nhận.

## Phiên RP, phiên OP và token có vòng đời riêng

Trong OIDC, RP tạo phiên ứng dụng sau khi xác minh ID Token. OP có thể duy trì phiên SSO riêng bằng cookie của domain OP. Access token và refresh token lại có vòng đời riêng do Authorization Server quản lý.

```mermaid
flowchart TD
    A[OP xác thực End-User] --> B[RP xác minh ID Token]
    B --> C[RP tạo phiên ứng dụng]
    A --> D[OP duy trì phiên SSO]
    B --> E[Authorization Server cấp access/refresh token]
    C --> F[RP cookie/session]
    D --> G[OP cookie/session]
    E --> H[Token grant]
    I[Người dùng rút consent] --> J[OP thu hồi grant/token theo policy]
    J --> H
    J --> K[Refresh bị từ chối]
    K --> L[RP dừng tác vụ và xử lý phiên cục bộ]
    F -. không tự mất .-> L
    G -. không tự kết thúc .-> J
```

Một số hệ quả quan trọng:

- RP logout có thể xóa cookie ứng dụng nhưng OP vẫn giữ phiên SSO. Lần đăng nhập tiếp theo có thể không cần nhập lại thông tin xác thực.
- Thu hồi refresh token có thể ngăn cấp access token mới nhưng cookie RP vẫn tồn tại cho đến khi ứng dụng kết thúc phiên.
- Rút consent có thể không gửi thông báo trực tiếp đến RP; RP có thể chỉ biết khi refresh hoặc truy cập API bị từ chối.
- OP logout có thể được phối hợp qua RP-Initiated Logout, Front-Channel Logout hoặc Back-Channel Logout khi các bên hỗ trợ và đăng ký đúng.
- Logout protocol không tự thay thế token revocation; nếu cần chấm dứt quyền truy cập API, phải áp dụng cả cơ chế thu hồi grant/token phù hợp.

## Thiết kế RP logout khi cần thu hồi token

Khi người dùng chọn đăng xuất, RP cần xác định chính sách: chỉ kết thúc phiên cục bộ, thu hồi refresh token, hoặc đồng thời yêu cầu OP logout. Với ứng dụng lưu refresh token, quy trình an toàn thường gồm:

1. Đánh dấu phiên đang kết thúc để không tạo thêm request refresh song song.
2. Lấy refresh token từ kho lưu trữ server-side hoặc secure storage phù hợp.
3. Gửi yêu cầu đến Revocation Endpoint qua HTTPS, xác thực client nếu cần.
4. Xóa refresh token và access token khỏi kho lưu trữ sau khi xử lý yêu cầu theo chính sách; không giữ token để retry tùy tiện.
5. Hủy phiên RP, rotate/invalidate session identifier và xóa cookie bằng thuộc tính phù hợp (`Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain` theo thiết kế).
6. Nếu yêu cầu đăng xuất khỏi OP, điều hướng đến End Session Endpoint theo OIDC RP-Initiated Logout và kiểm tra redirect URI đã đăng ký.
7. Hiển thị trạng thái logout rõ ràng; không tuyên bố mọi phiên OP hoặc mọi access token đã biến mất nếu chưa có bảo đảm tương ứng.

Nếu revocation request thất bại do lỗi mạng, RP vẫn nên kết thúc phiên cục bộ theo policy và ghi nhận trạng thái cần xử lý. Không để người dùng tiếp tục phiên chỉ vì OP tạm thời không truy cập được. Credential cần được xóa/đánh dấu không dùng ở client; backend có thể đưa yêu cầu thu hồi vào hàng đợi retry có giới hạn nếu còn giữ token theo quy trình bảo mật.

## Xử lý lỗi refresh sau khi thu hồi

Khi refresh request trả lỗi, client phải phân biệt lỗi có tính quyết định với lỗi tạm thời:

| Lỗi/tình huống | Cách xử lý |
|---|---|
| `invalid_grant` | Refresh token không còn hợp lệ, đã hết hạn, bị thu hồi, không khớp grant/client hoặc bị reuse. Dừng dùng token đó, xóa/đánh dấu grant không hợp lệ và yêu cầu authorization mới nếu cần. |
| `invalid_client` | Client authentication thất bại. Kiểm tra registration/credential; không thử fallback sang phương thức yếu hơn. |
| `invalid_scope` | Scope yêu cầu không hợp lệ hoặc vượt quyền đã cấp. Không retry cùng yêu cầu; xin authorization mới nếu cần quyền bổ sung. |
| `temporarily_unavailable`, timeout hoặc lỗi mạng | Có thể retry có backoff và jitter nếu request có thể được xử lý an toàn; chú ý response mơ hồ khi rotation. |
| `interaction_required` hoặc yêu cầu đăng nhập lại từ provider | Chuyển sang authorization flow tương tác phù hợp, không lặp refresh vô hạn. |

Nếu refresh token bị rotation, response thành công có thể đã làm token cũ mất hiệu lực. Nếu kết nối bị đứt sau khi Authorization Server xử lý nhưng trước khi client nhận token mới, client không biết chắc token nào còn hiệu lực. Không nên tiếp tục gửi token cũ liên tục vì có thể kích hoạt phát hiện reuse và thu hồi cả token family. Cần thiết kế xử lý trạng thái mơ hồ theo chính sách provider, ví dụ buộc authorization lại khi không thể khôi phục an toàn.

## Đồng bộ nhiều request và nhiều thiết bị

Một ứng dụng có thể gửi nhiều request đồng thời khi access token sắp hết hạn. Nếu mỗi request cùng dùng một refresh token dạng rotation, có thể xảy ra race condition:

1. Request A và B cùng đọc refresh token R1.
2. A refresh thành công, nhận R2; Authorization Server vô hiệu hóa R1.
3. B gửi R1 sau đó và bị coi là replay/reuse.
4. Theo chính sách phát hiện reuse, Authorization Server có thể thu hồi token family hoặc grant.

Để giảm rủi ro:

- Dùng single-flight/refresh lock theo session hoặc grant để chỉ một request refresh tại một thời điểm.
- Lưu token mới và trạng thái grant một cách nguyên tử trước khi cho request khác tiếp tục.
- Dùng version/compare-and-swap hoặc transaction để ngăn ghi đè token mới bằng dữ liệu cũ.
- Phân tách refresh token theo thiết bị hoặc session nếu provider hỗ trợ; không chia sẻ một token rotation giữa nhiều thiết bị độc lập.
- Nếu refresh response không rõ đã thành công hay chưa, không gửi lại token cũ vô hạn; thực hiện recovery theo policy.

Mỗi thiết bị có thể có consent/session riêng hoặc cùng thuộc một grant tùy provider. Khi người dùng rút consent toàn ứng dụng, cần thu hồi phạm vi tương ứng trên tất cả thiết bị; khi người dùng chỉ đăng xuất một thiết bị, không nhất thiết thu hồi các phiên khác nếu chính sách không yêu cầu.

## Khôi phục quyền sau khi consent bị rút

Sau khi consent bị rút, RP không được tự tạo grant mới hoặc âm thầm xin lại quyền nền. Nếu người dùng chủ động bật lại tính năng:

1. Giải thích dữ liệu và hành động ứng dụng cần truy cập.
2. Bắt đầu authorization request mới với scope tối thiểu.
3. Dùng state, nonce và PKCE transaction mới.
4. Cho OP xử lý xác thực/consent theo chính sách.
5. Chỉ lưu token mới sau khi authorization hoàn tất và xác minh token thành công.
6. Ghi nhận grant mới như một authorization lifecycle mới; không tái sử dụng refresh token cũ.

Nếu người dùng từ chối, ứng dụng phải giữ chức năng bị giới hạn hoặc thông báo rõ tính năng không thể hoạt động. Không tiếp tục gọi API bằng access token cũ khi biết quyền đã bị thu hồi.

## Ví dụ tổng hợp

Một ứng dụng lưu trữ tài liệu có quyền đọc và đồng bộ tệp nền theo consent của người dùng. Ứng dụng dùng Authorization Code Flow, nhận access token và refresh token.

1. Người dùng vào trang quản lý tài khoản tại OP và rút quyền của ứng dụng lưu trữ.
2. OP ghi nhận consent withdrawal và thu hồi grant/refresh token theo policy.
3. Phiên cookie của RP vẫn còn tồn tại vì RP chưa nhận sự kiện logout. Người dùng có thể vẫn nhìn thấy giao diện ứng dụng, nhưng quyền đồng bộ đã không còn.
4. Khi job nền refresh token, Token Endpoint trả `invalid_grant`. RP dừng job, xóa refresh token, đánh dấu kết nối OP là revoked và không retry token cũ.
5. RP ngừng các request API dựa trên grant đã thu hồi. Nếu resource server còn chấp nhận access token JWT cũ đến `exp`, hệ thống cần token lifetime ngắn hoặc cơ chế introspection/denylist/event để đáp ứng thời gian thu hồi mong muốn.
6. Ứng dụng thông báo rằng quyền truy cập đã bị thu hồi và yêu cầu người dùng kết nối lại nếu họ muốn dùng tính năng. Kết nối lại tạo authorization transaction và grant mới.
7. Nếu người dùng chọn đăng xuất RP, ứng dụng kết thúc phiên cục bộ; nếu cần kết thúc cả SSO tại OP, thực hiện thêm OIDC logout theo cấu hình.

Ví dụ cho thấy consent withdrawal, token revocation và RP logout có liên quan nhưng là các trạng thái riêng cần được phối hợp rõ ràng.

## Lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Nghĩ HTTP 200 của revocation chứng minh token trước đó còn hợp lệ | Diễn giải sai kết quả endpoint | Hiểu 200 là yêu cầu được xử lý; RFC 7009 không tiết lộ trạng thái token ban đầu. |
| Nghĩ thu hồi refresh token luôn vô hiệu hóa JWT access token ngay lập tức | API có thể tiếp tục chấp nhận token cũ | Thiết kế access token lifetime, introspection, denylist/cache hoặc event propagation. |
| Coi RP logout là token revocation | Refresh token vẫn có thể dùng nếu chưa thu hồi | Thu hồi token riêng và xóa phiên RP theo policy. |
| Coi consent withdrawal là OP logout | Phiên SSO tại OP có thể vẫn tồn tại | Phối hợp grant revocation và OIDC logout nếu cần. |
| Không xử lý `invalid_grant` sau refresh | Client lặp lại credential đã bị thu hồi | Dừng refresh, đánh dấu grant revoked và yêu cầu authorization mới. |
| Retry token cũ sau rotation khi response bị mất | Có thể bị phát hiện reuse và thu hồi token family | Single-flight, lưu token nguyên tử và recovery an toàn cho kết quả mơ hồ. |
| Chỉ xóa cookie nhưng giữ refresh token | Token vẫn có thể cấp access token mới | Xóa/thu hồi token và kết thúc session theo một quy trình thống nhất. |
| Giả định mọi RP nhận được sự kiện consent withdrawal tức thời | Phiên hoặc tác vụ nền tiếp tục chạy đến lần kiểm tra sau | Thiết kế xử lý khi refresh/API bị từ chối; dùng event/introspection khi có hỗ trợ. |

## Nguyên tắc ghi nhớ

- Revocation Endpoint theo RFC 7009 nhận token qua HTTPS POST; client authentication áp dụng theo registration và token type hint chỉ là gợi ý.
- HTTP 200 không tiết lộ token ban đầu có hợp lệ hay đã bị thu hồi trước đó.
- Thu hồi refresh token ngăn việc refresh bằng token đó; access token liên quan có thể cần introspection, denylist, event hoặc thời hạn ngắn để bị chặn sớm.
- Consent withdrawal, RP logout và OP logout là ba hành động khác nhau; phải phối hợp theo mục tiêu bảo mật và trải nghiệm.
- Khi refresh trả `invalid_grant`, dừng dùng token, xóa/đánh dấu grant không hợp lệ và yêu cầu authorization mới khi cần.
- Với rotation, đồng bộ refresh bằng single-flight/lock và lưu token mới nguyên tử; tránh gửi đồng thời cùng một token cũ.
- Khi người dùng cấp consent lại, tạo authorization transaction và grant mới; không tái sử dụng refresh token đã bị thu hồi.
