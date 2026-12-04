# Back-Channel Logout và xác minh logout token

Một người dùng có thể đăng nhập vào nhiều ứng dụng dựa trên cùng một OpenID Provider (OP). Khi phiên đăng nhập tại OP kết thúc, các ứng dụng (Relying Party - RP) cần biết để đóng phiên cục bộ tương ứng. Back-Channel Logout cho phép OP gửi thông báo đăng xuất trực tiếp đến endpoint phía máy chủ của từng RP, không cần trình duyệt của người dùng tham gia.

Thông báo này được mang trong một Logout Token là JWT có chữ ký. RP phải xác minh token theo quy tắc riêng của Back-Channel Logout trước khi vô hiệu hóa phiên. Bài học trình bày cách đăng ký endpoint, cấu trúc Logout Token, quy trình xác minh và cách ánh xạ thông báo đến phiên ứng dụng. Đây là cơ chế của OpenID Connect dùng cho web, mobile backend và dịch vụ; cách triển khai cụ thể không phụ thuộc một ngôn ngữ hay framework.

## 1. Vì sao cần Back-Channel Logout?

Trong OIDC, OP thực hiện xác thực người dùng và phát hành ID Token cho RP. Sau khi đăng nhập thành công, RP thường tạo phiên cục bộ riêng, chẳng hạn cookie phiên của ứng dụng và bản ghi phiên trong kho dữ liệu. Phiên ở RP có vòng đời độc lập với phiên tại OP.

Nếu người dùng đăng xuất khỏi OP, chỉ xóa cookie của OP không tự động xóa cookie hay phiên ở các RP. Người dùng có thể vẫn được xem là đăng nhập trong một ứng dụng khác cho đến khi phiên cục bộ hết hạn hoặc ứng dụng tự kiểm tra lại trạng thái. Back-Channel Logout bổ sung một kênh thông báo từ OP đến RP để RP kết thúc những phiên liên quan.

Luồng tổng quát:

```text
Người dùng       OP (OpenID Provider)          RP (ứng dụng)
    |                    |                           |
    |---- đăng xuất ---->|                           |
    |                    |                           |
    |                    |--- POST Logout Token ---->|
    |                    |                           |-- xác minh JWT
    |                    |                           |-- tìm phiên theo sid/sub
    |                    |                           |-- vô hiệu hóa phiên
    |                    |<------ phản hồi HTTP ------|
    |                    |                           |
```

Thông báo đi trực tiếp từ máy chủ OP đến máy chủ RP. Trình duyệt không phải mở trang logout của từng RP và RP không thể dựa vào cookie trình duyệt đang gửi kèm để nhận diện phiên. Vì vậy, RP cần lưu mối liên hệ giữa danh tính OIDC, Session ID do OP cung cấp và các phiên cục bộ ngay từ lúc đăng nhập.

Back-Channel Logout đặc biệt hữu ích khi người dùng có nhiều ứng dụng, nhiều thiết bị hoặc khi RP không thể dựa vào luồng điều hướng trình duyệt. Cơ chế này cũng hỗ trợ OP thông báo kết thúc phiên do chính sách hoặc thao tác quản trị. Việc một thông báo được gửi trong trường hợp nào phụ thuộc vào hành vi và chính sách của OP.

## 2. Đăng ký endpoint logout

RP công bố một endpoint có thể nhận yêu cầu HTTP POST từ OP. Trong metadata đăng ký OIDC của client, RP khai báo `backchannel_logout_uri` là URI nhận thông báo. URI này phải sử dụng HTTPS trong môi trường triển khai thực tế và phải định tuyến đến đúng ứng dụng nhận thông báo.

RP có thể khai báo thêm `backchannel_logout_session_required`. Đây là giá trị boolean cho biết RP có yêu cầu OP đưa claim `sid` vào Logout Token để xác định phiên OIDC cụ thể hay không. Nếu không khai báo, giá trị mặc định là `false`. Khi RP cần kết thúc đúng một phiên đăng nhập trong số nhiều phiên của cùng người dùng, việc yêu cầu và lưu `sid` giúp ánh xạ chính xác hơn.

Ví dụ metadata client minh họa:

```json
{
  "client_id": "orders-web",
  "backchannel_logout_uri": "https://orders.example.com/oidc/backchannel-logout",
  "backchannel_logout_session_required": true
}
```

OP chỉ gửi thông báo đến URI đã đăng ký cho RP tương ứng. RP phải bảo vệ endpoint như một giao diện nhận lệnh thay đổi trạng thái xác thực: giới hạn phương thức, kích thước request, timeout và tốc độ xử lý; không để endpoint trở thành một đường dẫn thực hiện hành động logout tùy ý khi chưa xác minh token.

Endpoint cần có khả năng truy cập từ hạ tầng của OP. Trong hệ thống có nhiều môi trường hoặc nhiều OP, mỗi issuer cần được gắn với cấu hình tin cậy và client ID tương ứng. Không lấy issuer, khóa xác minh hay địa chỉ metadata tùy ý từ dữ liệu request để tự cấu hình endpoint.

## 3. OP gửi Logout Token như thế nào?

Khi cần thông báo đăng xuất, OP tạo Logout Token và gửi đến `backchannel_logout_uri` bằng HTTP POST với nội dung `application/x-www-form-urlencoded`. Tham số form có tên `logout_token` và giá trị là JWT.

Ví dụ request minh họa:

```http
POST /oidc/backchannel-logout HTTP/1.1
Host: orders.example.com
Content-Type: application/x-www-form-urlencoded

logout_token=eyJhbGciOiJSUzI1NiIsImtpZCI6Im9wLWtleS0yMDI2In0...
```

RP đọc đúng tham số `logout_token`, giới hạn độ dài đầu vào và xử lý JWT theo profile Logout Token. Không coi một request POST đến đúng URL là bằng chứng OP đã gửi; bất kỳ máy khách nào cũng có thể thử gọi endpoint nếu mạng cho phép.

Logout Token là JWT được OP ký. Theo OIDC Back-Channel Logout, token phải được ký bằng JWS và có thể được mã hóa bằng JWE. Nếu triển khai dùng cả mã hóa và chữ ký lồng nhau, RP giải mã lớp mã hóa theo cấu hình đã đăng ký rồi vẫn phải xác minh chữ ký của JWT bên trong. Việc giải mã thành công không thay thế việc kiểm tra chữ ký.

## 4. Cấu trúc Logout Token

Logout Token có một số claim giống ID Token nhưng mục đích khác nhau. Các claim bắt buộc gồm `iss`, `aud`, `iat`, `jti` và `events`. Token phải có ít nhất một trong hai claim `sub` hoặc `sid`, và không được chứa claim `nonce`.

Claim `events` phải có một thành viên với tên URI chính xác `http://schemas.openid.net/event/backchannel-logout`; giá trị của thành viên đó là một JSON object rỗng. Thành viên này xác định JWT là thông báo Back-Channel Logout.

Ví dụ payload minh họa:

```json
{
  "iss": "https://login.example.com/",
  "aud": "orders-web",
  "iat": 1796383000,
  "jti": "logout-evt-7d9f2c",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  },
  "sub": "user-8f31a2",
  "sid": "op-session-3c19"
}
```

Ý nghĩa của các claim chính:

| Claim | Vai trò trong Logout Token | Cách RP sử dụng |
|---|---|---|
| `iss` | Định danh OP phát hành thông báo | So khớp chính xác issuer đã cấu hình tin cậy |
| `aud` | Client hoặc các client nhận thông báo | Xác nhận token được gửi cho chính RP |
| `iat` | Thời điểm phát hành token, dạng NumericDate | Kiểm tra thời điểm phát hành và giới hạn độ cũ |
| `jti` | Định danh duy nhất của Logout Token | Phát hiện và xử lý thông báo lặp |
| `events` | Khai báo sự kiện Back-Channel Logout | Xác nhận đúng loại thông báo |
| `sub` | Subject của người dùng tại issuer | Tìm các phiên của subject trong phạm vi issuer/RP |
| `sid` | Định danh phiên tại OP | Tìm phiên cục bộ gắn với phiên OP cụ thể |
| `exp` | Thời điểm hết hạn, nếu được phát hành | Từ chối token đã hết hạn |

`sub` và `sid` không phải hai giá trị thay thế tùy ý. `sub` nhận diện chủ thể trong phạm vi issuer; `sid` nhận diện một phiên OP. Nếu token có `sid`, RP có thể kết thúc phiên cục bộ gắn với phiên OP đó. Nếu chỉ có `sub`, RP cần áp dụng chính sách logout theo subject, thường là kết thúc tất cả phiên cục bộ của subject đó trong phạm vi RP và issuer tương ứng.

Không dùng riêng `sub` làm khóa toàn cục. Cùng một chuỗi `sub` từ hai issuer khác nhau có thể đại diện cho hai người dùng khác nhau. Khóa định danh nên bao gồm ít nhất cặp `(iss, sub)`. Tương tự, `sid` phải được hiểu trong phạm vi issuer đã phát hành nó.

## 5. Xác minh Logout Token

RP chỉ được thay đổi trạng thái phiên sau khi Logout Token vượt qua tất cả bước xác minh bắt buộc. Quy trình dưới đây là một chuỗi kiểm tra; thiếu một bước quan trọng có thể khiến endpoint chấp nhận thông báo giả hoặc phát lại.

1. **Đọc request an toàn.** Chỉ chấp nhận phương thức và kiểu nội dung đã quy định, lấy `logout_token` từ form body, giới hạn kích thước và từ chối token sai định dạng.
2. **Chọn cấu hình OP tin cậy.** Xác định issuer dự kiến từ cấu hình của RP hoặc client đăng ký. Không dùng `iss`, `jku` hay URL trong token làm nguồn cấu hình tin cậy mới.
3. **Giải mã nếu có JWE.** Nếu triển khai nhận Logout Token đã mã hóa, giải mã bằng khóa riêng của RP theo thuật toán cho phép. Sau đó tiếp tục xác minh chữ ký JWS của token.
4. **Xác minh chữ ký.** Dùng khóa công khai lấy từ JWKS của issuer tin cậy, chọn khóa theo `kid` trong tập khóa đã cấu hình và chỉ chấp nhận thuật toán nằm trong allowlist. Từ chối chữ ký không hợp lệ, thuật toán không được phép hoặc khóa không phù hợp.
5. **Kiểm tra issuer và audience.** `iss` phải khớp chính xác issuer đã cấu hình. `aud` phải chứa `client_id` của RP hiện tại. Nếu có nhiều audience, áp dụng thêm quy tắc kiểm tra `azp` phù hợp với quy tắc xác minh OIDC và chính sách client.
6. **Kiểm tra thời gian.** `iat` phải là NumericDate hợp lệ, không ở tương lai ngoài sai lệch đồng hồ cho phép và không quá cũ theo cửa sổ nhận thông báo của RP. Nếu có `exp`, phải từ chối token đã hết hạn.
7. **Kiểm tra định danh và sự kiện.** `jti` phải có kiểu và giá trị hợp lệ; `events` phải chứa đúng URI Back-Channel Logout với giá trị object rỗng; token phải có ít nhất `sub` hoặc `sid`; token không được chứa `nonce`.
8. **Chống phát lại.** Theo dõi `jti` đã xử lý theo phạm vi issuer, với thời hạn lưu đủ để bao phủ cửa sổ token có thể được gửi lại. Việc xử lý trùng phải có tính idempotent.
9. **Ánh xạ phiên.** Dùng `(iss, sid)` hoặc `(iss, sub)` cùng client/RP hiện tại để xác định các phiên cần kết thúc. Không dùng claim trước khi chữ ký và các kiểm tra token đã thành công.

RP phải kiểm tra kiểu dữ liệu của claim, không chỉ kiểm tra sự hiện diện của tên claim. Ví dụ `iat` là NumericDate, `events` là object, `sub` và `sid` là chuỗi. Token thiếu claim bắt buộc, có `nonce`, sai issuer, sai audience hoặc sai sự kiện phải bị từ chối mà không làm thay đổi phiên người dùng.

Ví dụ logic xác minh ở mức khái niệm:

```text
function handleBackchannelLogout(form):
    token = requireString(form["logout_token"])
    claims = verifyLogoutJwt(token, trustedIssuerConfig)

    require(claims.iss == configuredIssuer)
    require(configuredClientId in claims.aud)
    require(validIssuedAt(claims.iat))
    require(notExpiredIfPresent(claims.exp))
    require(validJti(claims.jti))
    require(validBackchannelLogoutEvent(claims.events))
    require(notPresent(claims.nonce))
    require(has(claims.sub) or has(claims.sid))

    if alreadyProcessed(claims.iss, claims.jti):
        return success

    invalidateMappedSessions(claims.iss, claims.sub, claims.sid)
    markProcessed(claims.iss, claims.jti)
    return success
```

Đây là pseudocode mô tả thứ tự và điều kiện, không phải thư viện JWT hoàn chỉnh. Trong triển khai thật, hàm `verifyLogoutJwt` phải thực hiện xác minh chữ ký bằng cấu hình issuer đáng tin, kiểm tra thuật toán, khóa và các quy tắc JWT/OIDC cần thiết. Việc đánh dấu `jti` và vô hiệu hóa phiên nên được thiết kế có tính nguyên tử hoặc có thể khôi phục an toàn khi một bước thất bại.

## 6. Liên kết `sid` và `sub` với phiên cục bộ

Để xử lý Back-Channel Logout, RP cần lưu dữ liệu phiên OIDC khi người dùng đăng nhập. Tối thiểu, bản ghi phiên nên liên kết issuer, subject, session ID của OP nếu có, client ID và định danh phiên cục bộ của ứng dụng.

Ví dụ cấu trúc dữ liệu khái niệm:

| Trường lưu trong RP | Mục đích |
|---|---|
| `issuer` | Phân biệt các OP khác nhau |
| `subject` | Liên kết với claim `sub` |
| `op_session_id` | Liên kết với claim `sid` nếu OP cung cấp |
| `client_id` | Giới hạn trong đúng RP/client nhận thông báo |
| `local_session_id` | Tìm phiên ứng dụng cần vô hiệu hóa |
| `created_at` / `expires_at` | Quản lý vòng đời và dọn dẹp dữ liệu phiên |

Khi xác thực ID Token trong luồng đăng nhập, RP nên lưu `sid` nếu OP phát hành claim này. Không thể suy ra `sid` từ `sub`, vì một người dùng có thể có nhiều phiên OP trên nhiều trình duyệt hoặc thiết bị. Nếu RP đăng ký yêu cầu session ID, quy trình đăng nhập cần bảo đảm có thể nhận và lưu giá trị này để xử lý logout chính xác.

Quy tắc ánh xạ thường dùng:

- Nếu Logout Token có `sid`, tìm các phiên cục bộ của đúng `(iss, sid)` trong RP hiện tại và vô hiệu hóa chúng. Nếu `sub` cũng có mặt, có thể kiểm tra tính nhất quán với subject đã lưu.
- Nếu token không có `sid` nhưng có `sub`, tìm và vô hiệu hóa tất cả phiên cục bộ của `(iss, sub)` thuộc RP hiện tại theo chính sách logout.
- Nếu không tìm thấy phiên phù hợp, xử lý như một thông báo đã hoàn tất với kết quả không có thay đổi. Điều này giúp endpoint an toàn khi nhận thông báo lặp hoặc phiên đã hết hạn.

Một người dùng có thể có nhiều phiên cục bộ cho cùng một phiên OP, ví dụ nhiều tab hoặc nhiều phiên thiết bị của ứng dụng. Cần xác định rõ mô hình phiên của RP để một thông báo theo `sid` đóng đúng toàn bộ phiên cục bộ liên kết với nó. Nếu không có `sid`, logout theo `sub` có phạm vi rộng hơn và có thể đóng nhiều phiên của cùng người dùng.

## 7. Vô hiệu hóa phiên và phạm vi tác động

Khi nhận Logout Token hợp lệ, RP nên vô hiệu hóa trạng thái phiên ở phía máy chủ. Chỉ xóa một cookie trong trình duyệt không đủ vì request Back-Channel Logout không chạy trong trình duyệt và không thể trực tiếp xóa cookie trên thiết bị người dùng.

Các bước xử lý cục bộ có thể bao gồm:

1. Đánh dấu bản ghi phiên là đã kết thúc hoặc xóa nó khỏi kho phiên đang hoạt động.
2. Vô hiệu hóa refresh token hoặc credential cục bộ gắn với phiên nếu RP tự quản lý chúng.
3. Xóa cache xác thực và quyền được lập chỉ mục theo phiên hoặc subject.
4. Đảm bảo request tiếp theo dùng cookie phiên cũ sẽ bị từ chối ở phía máy chủ; khi đó RP có thể yêu cầu trình duyệt xóa cookie.
5. Ghi audit event tối thiểu gồm issuer, loại định danh đã dùng, thời điểm xử lý và kết quả, không ghi nguyên Logout Token.

Back-Channel Logout kết thúc phiên RP được ánh xạ đến thông báo. Nó không tự động bảo đảm access token đã phát hành bị thu hồi ở mọi resource server. Nếu access token còn hiệu lực và API chỉ xác minh JWT cục bộ, API đó có thể tiếp tục chấp nhận token đến khi hết hạn trừ khi có cơ chế thu hồi hoặc kiểm tra trạng thái khác. Vì vậy, hệ thống cần phối hợp logout với token revocation, introspection, TTL token và quản lý phiên ở các dịch vụ liên quan theo yêu cầu bảo mật.

Đối với ứng dụng mobile, backend thường quản lý phiên và token của ứng dụng. Thông báo back-channel đến backend có thể vô hiệu hóa phiên phía máy chủ, nhưng không thể tự xóa dữ liệu hay cookie đang nằm trên thiết bị. Ứng dụng cần xử lý trạng thái phiên không còn hợp lệ ở request tiếp theo hoặc qua một kênh đồng bộ trạng thái khác.

## 8. Xử lý lặp, đồng thời và lỗi giao nhận

Thông báo logout có thể được gửi lại do timeout, retry hoặc sự cố mạng. RP cần thiết kế thao tác logout idempotent: xử lý cùng một thông báo nhiều lần không gây lỗi hoặc tác động ngoài phạm vi. Claim `jti` giúp nhận diện một Logout Token cụ thể, nhưng chỉ hữu ích khi RP lưu trạng thái đã xử lý.

Kho replay nên dùng khóa kết hợp issuer và `jti`, tránh xung đột giữa các OP. TTL của bản ghi replay phải đủ dài để bao phủ thời hạn chấp nhận token và khả năng gửi lại thông báo. Nếu cùng `jti` đã được xử lý, RP có thể trả kết quả thành công mà không thực hiện lại các thao tác phụ.

Vô hiệu hóa phiên và ghi nhận `jti` cần được phối hợp để tránh trạng thái nửa chừng. Ví dụ, nếu phiên đã bị vô hiệu hóa nhưng ghi replay thất bại, request gửi lại vẫn phải xử lý an toàn. Có thể dùng transaction cho kho dữ liệu chung, hoặc một quy trình retry có thể lặp lại mà không gây tác động xấu.

Không giả định thông báo đến đúng thứ tự. Nếu người dùng đăng nhập lại ngay sau khi phiên cũ kết thúc, một thông báo cũ đến trễ không được vô hiệu hóa nhầm phiên mới. Cách an toàn là ánh xạ theo `sid` cụ thể khi có, kiểm tra issuer và client, đồng thời dùng định danh phiên riêng thay vì chỉ dựa trên `sub` khi yêu cầu phạm vi logout chính xác.

Endpoint cần có timeout xử lý hợp lý. Nếu không thể hoàn tất việc vô hiệu hóa phiên do kho dữ liệu tạm thời lỗi, RP nên trả lỗi phù hợp để OP hoặc tầng giao nhận có thể áp dụng chính sách retry; không báo thành công khi chưa đạt trạng thái cần thiết. Nếu thông báo hợp lệ nhưng không tìm thấy phiên, đó là trường hợp không có gì để vô hiệu hóa và có thể được xử lý thành công.

## 9. Bảo vệ endpoint và dữ liệu logout

Logout Token là một thông điệp có khả năng làm kết thúc phiên người dùng. Endpoint phải xác minh thông điệp và giới hạn tác động trước khi thay đổi trạng thái.

- **TLS và nguồn tin cậy:** chỉ nhận request qua HTTPS; cấu hình issuer, client ID và JWKS từ nguồn tin cậy đã đăng ký. Không tin địa chỉ khóa hoặc issuer do token tự chỉ định.
- **Allowlist thuật toán:** chỉ chấp nhận thuật toán ký đã cấu hình. Không cho phép `alg: none`, thuật toán yếu hoặc thay đổi thuật toán chỉ dựa vào header không đáng tin.
- **Kiểm tra đầy đủ claim:** xác minh `iss`, `aud`, `iat`, `jti`, `events`, `sub`/`sid`, `exp` nếu có và sự vắng mặt của `nonce`.
- **Chống replay:** lưu dấu `jti` đã xử lý và áp dụng cửa sổ thời gian cho token cũ. Đồng hồ máy chủ cần được đồng bộ.
- **Giới hạn tác động:** chỉ vô hiệu hóa phiên thuộc issuer, client và định danh đã xác minh. Không dùng `sub` hoặc `sid` từ request chưa xác thực làm truy vấn xóa phiên.
- **Giới hạn tài nguyên:** đặt giới hạn kích thước body, tốc độ request, thời gian xác minh và số phiên có thể bị ảnh hưởng bởi một thông báo.
- **Không tiết lộ thông tin:** response không nên tiết lộ người dùng hoặc phiên có tồn tại hay không. Log không ghi JWT, token bí mật hoặc dữ liệu hồ sơ không cần thiết.
- **Giám sát:** theo dõi số thông báo hợp lệ, không hợp lệ, lặp, lỗi JWKS, độ trễ xử lý và số phiên bị vô hiệu hóa bằng metric không chứa dữ liệu nhạy cảm.

Chữ ký JWT xác nhận thông điệp được phát hành bởi bên nắm khóa tương ứng; nó không tự chứng minh mọi request đến endpoint đều an toàn. RP vẫn cần chống lạm dụng tài nguyên, cấu hình đúng issuer và kiểm tra audience dành cho chính mình.

## 10. Back-Channel Logout, Front-Channel Logout và RP-Initiated Logout

OIDC có nhiều cơ chế phối hợp đăng xuất. Chúng khác nhau ở bên khởi tạo và kênh thông báo:

| Cơ chế | Cách hoạt động | Đặc điểm |
|---|---|---|
| RP-Initiated Logout | RP điều hướng hoặc gửi yêu cầu đến OP để kết thúc phiên OP | Người dùng thường bắt đầu logout từ ứng dụng đang dùng |
| Front-Channel Logout | OP dùng trình duyệt người dùng để tải hoặc điều hướng đến endpoint logout của các RP | Phụ thuộc trình duyệt và chính sách cookie/tracking của trình duyệt |
| Back-Channel Logout | OP gửi HTTP POST trực tiếp đến endpoint máy chủ của RP | Không cần trình duyệt tham gia; RP xác minh Logout Token |

Các cơ chế có thể được kết hợp. Ví dụ, người dùng bấm logout tại một RP, RP khởi tạo đăng xuất tại OP; OP sau đó gửi Back-Channel Logout đến các RP có phiên liên quan. Mỗi RP xác minh Logout Token và vô hiệu hóa phiên cục bộ của mình.

Không nên xem việc điều hướng trình duyệt đến trang logout là bằng chứng rằng tất cả RP đã đóng phiên. Tương tự, nhận Back-Channel Logout không có nghĩa OP đã xóa mọi token hoặc dữ liệu cục bộ trong thiết bị. Mỗi thành phần cần quản lý đúng trạng thái mà nó sở hữu.

## 11. Ví dụ tình huống

Một nhân viên đăng nhập vào cổng quản trị và công cụ báo cáo thông qua cùng một OP. Cả hai RP đều lưu `(iss, sub)` và `sid` nhận từ ID Token. Khi nhân viên đăng xuất khỏi OP, OP gửi một Logout Token riêng đến endpoint đã đăng ký của từng RP.

Ở cổng quản trị, RP xác minh chữ ký, issuer, audience, thời gian, `jti`, event claim và sự vắng mặt của `nonce`. Sau đó nó tìm các phiên có `sid` tương ứng và vô hiệu hóa chúng. Ở công cụ báo cáo, RP thực hiện cùng quy trình với client ID và kho phiên của chính nó. Hai RP không chia sẻ cookie phiên, nhưng cả hai đều có thể kết thúc phiên cục bộ dựa trên thông báo đã xác minh.

Nếu công cụ báo cáo nhận cùng Logout Token lần thứ hai do retry, nó nhận ra `(iss, jti)` đã được xử lý và trả kết quả thành công mà không cần lặp lại side effect. Nếu phiên đã hết hạn trước khi thông báo đến, không có phiên đang hoạt động để đóng. Nếu OP chỉ gửi `sub` mà không gửi `sid`, RP áp dụng chính sách kết thúc các phiên thuộc subject đó trong phạm vi client của mình.

## 12. Checklist triển khai

Trước khi bật Back-Channel Logout, nhóm phát triển nên xác nhận:

- [ ] RP đăng ký đúng `backchannel_logout_uri` và cấu hình yêu cầu `sid` phù hợp.
- [ ] RP lưu `iss`, `sub`, `sid` (nếu có), client ID và định danh phiên cục bộ khi đăng nhập.
- [ ] Endpoint nhận HTTP POST với `logout_token` trong form body qua HTTPS.
- [ ] Logout Token được giải mã nếu cần và chữ ký luôn được xác minh bằng khóa của issuer tin cậy.
- [ ] RP kiểm tra `iss`, `aud`, `iat`, `jti`, `events`, `sub` hoặc `sid`, `exp` nếu có và bảo đảm không có `nonce`.
- [ ] RP giới hạn thuật toán, kiểm tra kiểu dữ liệu và không tải khóa từ URL tùy ý trong token.
- [ ] `jti` được dùng để phát hiện replay; xử lý logout có tính idempotent.
- [ ] Phiên được tìm theo issuer cùng `sid` hoặc `sub` trong phạm vi RP; thông báo không thể xóa phiên của issuer/client khác.
- [ ] Phiên cục bộ được vô hiệu hóa ở phía máy chủ; cookie cũ bị từ chối ở request tiếp theo.
- [ ] Có chính sách cho token đến trễ, thông báo trùng, lỗi kho phiên và retry.
- [ ] Nhóm hiểu rằng logout phiên RP không tự động thu hồi mọi access token đã phát hành.
- [ ] Log và metric không lưu Logout Token hoặc dữ liệu nhạy cảm; endpoint có giới hạn tốc độ và giám sát.

Back-Channel Logout giúp các RP nhận biết phiên OIDC đã kết thúc mà không cần trình duyệt của người dùng. Giá trị bảo mật của cơ chế phụ thuộc vào việc xác minh Logout Token đầy đủ, ánh xạ chính xác `sid`/`sub` vào phiên cục bộ và xử lý thông báo lặp hoặc đến trễ một cách an toàn.
